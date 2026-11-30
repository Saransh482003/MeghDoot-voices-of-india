import os
import uuid
from datetime import datetime, timezone
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()

class Neo4jGraphStore:
    def __init__(self):
        self.driver = GraphDatabase.driver(
            os.getenv("NEO4J_URI"),
            auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASSWORD")),
            notifications_min_severity="OFF",
        )
        self.init_constraints()

    def close(self):
        self.driver.close()

    def init_constraints(self):
        """Ensure User phone numbers and Scheme IDs are unique and indexed."""
        with self.driver.session() as session:
            session.run(
                "CREATE CONSTRAINT user_phone_unique IF NOT EXISTS FOR (u:User) REQUIRE u.phone IS UNIQUE"
            )
            session.run(
                "CREATE CONSTRAINT scheme_id_unique IF NOT EXISTS FOR (s:Scheme) REQUIRE s.id IS UNIQUE"
            )

    def upsert_fact(self, phone: str, key: str, value, source: str = "voice") -> dict:
        """Expire any previous active value for this key, then store the new active fact."""
        now = datetime.now(timezone.utc).isoformat()
        query = """
        MERGE (u:User {phone : $phone})
        WITH u
        OPTIONAL MATCH (u)-[old:HAS_FACT {is_current: true}]->(old_f:Fact {key: $key})
        WHERE old_f.value <> $value
        SET old.is_current = false, old.valid_until = $now
        WITH u
        MERGE (f:Fact {key: $key, value: $value})
        MERGE (u)-[cur:HAS_FACT {is_current: true}]->(f)
        ON CREATE SET cur.valid_from = $now, cur.valid_until = null, cur.source = $source
        RETURN f.key AS key, f.value AS value, cur.valid_from AS valid_from
        """
        with self.driver.session() as session:
            return session.run(
                query, 
                phone=phone,
                key=key,
                value=value,
                source=source,
                now=now
            ).single().data()

    def get_active_profile(self, phone: str) -> dict:
        """Fetch all current facts as {key: value} for instant form pre-filling."""
        query = """
        MATCH (u:User {phone: $phone})-[:HAS_FACT {is_current: true}]->(f:Fact)
        RETURN f.key AS key, f.value AS value
        """ 
        with self.driver.session() as session:
            return {r["key"]: r["value"] for r in session.run(query, phone=phone)}

    def record_submission(self, phone: str, scheme_id: str, scheme_title: str) -> dict:
        """Record an active scheme enrollment/submission and return a receipt ID."""
        now = datetime.now(timezone.utc).isoformat()
        receipt_id = f"APP-{uuid.uuid4().hex[:8].upper()}"
        query = """
        MERGE (u:User {phone: $phone})
        MERGE (s:Scheme {id: $scheme_id})
        ON CREATE SET s.title = $scheme_title
        MERGE (u)-[r:RECEIVES]->(s)
        SET r.receipt_id = $receipt_id, r.submitted_at = $now, r.status = "SUBMITTED"
        RETURN r.receipt_id AS receipt_id, s.title AS scheme_title, r.submitted_at AS submitted_at
        """
        with self.driver.session() as session:
            return session.run(
                query,
                phone=phone,
                scheme_id=scheme_id,
                scheme_title=scheme_title,
                receipt_id=receipt_id,
                now=now
            ).single().data()

    def link_family(self, child_phone: str, parent_phone: str, relation: str = "CHILD_OF"):
        """Connect two citizens in the household graph."""
        query = """
        MERGE (c.User {phone: $child_phone})
        MERGE (p:User {phone: $parent_phone})
        MERGE (c)-[r:FAMILY_OF {relation: $relation}]->(p)
        RETURN c.phone AS child, p.phone AS parent, r.relation AS relation
        """
        with self.driver.session() as session:
            return session.run(
                query,
                child_phone=child_phone,
                parent_phone=parent_phone,
                relation=relation
            ).single().data()

    def seed_scheme_graph(self):
        """Seed scheme nodes and dependent subsidy links for multi-hop discovery."""
        query = """
        MERGE (pm:Scheme {id: "pm_kisan_2026"})
        SET pm.title = "PM-KISAN Samman Nidhi",
            pm.source_url = "https://pmkisan.gov.in",
            pm.last_verified_at = datetime()
        MERGE (waiver:Scheme {id: "farmer_ward_fee_waiver"})
        SET waiver.title = "Farmer's Ward Education Fee Waiver",
            waiver.benefit = "100% college tuition waiver + INR 12,000/yr book stipend",
            waiver.last_verified_at = datetime()
        MERGE (pm)-[:UNLOCKS_FOR_DEPENDENT {
            reason: "Parent is a registered PM-KISAN farmer beneficiary"
        }]->(waiver)
        """
        with self.driver.session() as session:
            session.run(query)

    def discover_family_benefits(self, phone: str) -> list[dict]:
        """2-hop traversal: find subsidies unlocked via family members' active schemes."""
        query = """
        MATCH (u:User {phone: $phone})-[:FAMILY_OF*1..2]->(rel:User)
              -[:RECEIVES]->(parent_scheme:Scheme)
              -[edge:UNLOCKS_FOR_DEPENDENT]->(unlocked:Scheme)
        RETURN rel.phone AS relative_phone,
               parent_scheme.title AS parent_scheme,
               unlocked.id AS unlocked_scheme_id,
               unlocked.title AS unlocked_scheme_title,
               unlocked.benefit AS benefit,
               edge.reason AS reason
        """
        with self.driver.session() as session:
            return [r.data() for r in session.run(query, phone=phone)]


    def get_visual_graph(self, phone: str) -> dict:
        query = """
        MATCH (u:User {phone: $phone})
        OPTIONAL MATCH p = (u)-[*1..3]-(m)
        WITH collect(u) + collect(m) AS raw_nodes,
        [r IN apoc.coll.flatten(collect(relationships(p))) | r] AS raw_rels
        RETURN raw_nodes, raw_rels
        """
        simple_query = """
        MATCH (u:User {phone: $phone})
        OPTIONAL MATCH (u)-[r1]-(n1)
        OPTIONAL MATCH (n1)-[r2]-(n2)
        OPTIONAL MATCH (n2)-[r3]-(n3)
        RETURN u, r1, n1, r2, n2, r3, n3
        """
        nodes_map = {}
        links_map = {}

        def add_node(node):
            if node is None:
                return
            nid = node.element_id
            if nid in nodes_map:
                return
            label = list(node.labels)[0] if node.labels else "Node"
            props = dict(node)
            name = (
                props.get("phone") or
                props.get("title") or
                (f"{props.get("key")}: {props.get("value")}" if "key" in props else nid)
            )
            nodes_map[nid] = {"id":nid, "label": label, "name": str(name), "props": props}

        def add_rel(rel):
            if rel is None:
                return
            rid = rel.element_id
            if rid in links_map:
                return
            props = dict(rel)
            links_map[rid] = {
                "source": rel.start_node.element_id,
                "target": rel.end_node.element_id,
                "type": rel.type,
                "is_current": props.get("is_current", True)
            }

        with self.driver.session() as session:
            for rec in session.run(simple_query, phone=phone):
                for n in (rec["u"], rec["n1"], rec["n2"], rec["n3"]):
                    add_node(n)
                for r in (rec["r1"], rec["r2"], rec["r3"]):
                    add_rel(r)
        return {"nodes": list(nodes_map.values()), "links": list(links_map.values())}