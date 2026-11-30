import { useState, useRef, useEffect } from "react";
import ForceGraph2D from "react-force-graph-2d";
import {
  PhoneCall,
  Sparkles,
  CheckCircle2,
  Network,
  Send,
  FileText,
  Code2,
  User,
} from "lucide-react";
import AboutDeveloper from "./AboutDeveloper";
import "./App.css";

const API =
  import.meta.env.VITE_API_URL || "https://meghdoot-voices-of-india.onrender.com";

const NODE_COLORS = {
  User: "#047857",   // Deep Jade
  Fact: "#10b981",   // Sunlit Emerald
  Scheme: "#d97706", // Warm Amber Gold
};

export default function App() {
  const [callbackPhone, setCallbackPhone] = useState("+91");
  const [calling, setCalling] = useState(false);
  const [callError, setCallError] = useState("");
  const [liveCalls, setLiveCalls] = useState([]);
  const [selectedPhone, setSelectedPhone] = useState(null);
  const [schemas, setSchemas] = useState([]);
  const [graphSize, setGraphSize] = useState({ w: 420, h: 520 });
  const [page, setPage] = useState("dashboard");
  const graphWrapRef = useRef(null);

  useEffect(() => {
    fetch(`${API}/api/schemas`)
      .then((r) => r.json())
      .then((d) => setSchemas(d.schemas || []))
      .catch(console.error);
  }, []);

  useEffect(() => {
    if (page !== "dashboard") return;
    const updateSize = () => {
      if (graphWrapRef.current) {
        setGraphSize({
          w: graphWrapRef.current.clientWidth,
          h: graphWrapRef.current.clientHeight,
        });
      }
    };
    updateSize();
    window.addEventListener("resize", updateSize);
    return () => window.removeEventListener("resize", updateSize);
  }, [page]);

  // Poll live Twilio calls every 1.5s
  useEffect(() => {
    const id = setInterval(async () => {
      try {
        const res = await fetch(`${API}/api/calls`);
        const data = await res.json();
        const calls = data.calls || [];
        setLiveCalls(calls);
        if (!selectedPhone && calls.length > 0) {
          setSelectedPhone(calls[0].phone);
        }
      } catch (e) {
        console.error(e);
      }
    }, 1500);
    return () => clearInterval(id);
  }, [selectedPhone]);

  const activeCall =
    liveCalls.find((c) => c.phone === selectedPhone) || liveCalls[0] || null;
  const activeSchema = activeCall?.active_schema || null;
  const profile = activeCall?.profile || {};
  const familyBenefits = activeCall?.family_benefits || [];
  const readyToSubmit = activeCall?.ready_to_submit || false;
  const receipt = activeCall?.submitted_receipt || null;
  const graphData = activeCall?.graph || { nodes: [], links: [] };

  const triggerCallback = async () => {
    if (!callbackPhone.trim()) return;
    setCalling(true);
    setCallError("");
    try {
      const res = await fetch(`${API}/twilio/call-me`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone: callbackPhone }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(
          err.detail || "Could not place call. Check Twilio keys & verified numbers."
        );
      }
      setSelectedPhone(callbackPhone);
    } catch (e) {
      setCallError(e.message);
    } finally {
      setCalling(false);
    }
  };

  const switchSchema = async (schemaId) => {
    if (!activeCall) return;
    await fetch(`${API}/api/session/switch-schema`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone: activeCall.phone, schema_id: schemaId }),
    });
  };

  const submitForm = async () => {
    if (!activeCall || !activeSchema) return;
    await fetch(
      `${API}/api/partner-portal/submit/${activeSchema.id}?phone=${encodeURIComponent(activeCall.phone)}`,
      { method: "POST" }
    );
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-badge">M</div>
          <div>
            <h1>Meghdoot AI</h1>
            <p>Live Telephony DPI Form Bridge &amp; Household Knowledge Graph</p>
          </div>
        </div>

        <div className="topbar-controls">
          <span className={`status-pill ${activeCall?.status === "LIVE" ? "live" : ""}`}>
            {activeCall
              ? `● ${activeCall.status}: ${activeCall.phone}`
              : "● Waiting for Calls"}
          </span>
          <select
            className="schema-select"
            value={activeSchema?.id || ""}
            onChange={(e) => e.target.value && switchSchema(e.target.value)}
            disabled={!activeCall}
          >
            <option value="">Auto-detect scheme from voice...</option>
            {schemas.map((s) => (
              <option key={s.id} value={s.id}>
                {s.title}
              </option>
            ))}
          </select>
          <a
            className="btn-jade-outline topbar-btn"
            href="https://github.com/Saransh482003/meghdoot-ai"
            target="_blank"
            rel="noreferrer"
          >
            <Code2 size={15} /> GitHub
          </a>
          <button
            className={`topbar-btn ${page === "about" ? "btn-jade" : "btn-jade-outline"}`}
            onClick={() => setPage(page === "about" ? "dashboard" : "about")}
          >
            <User size={15} />{" "}
            {page === "about" ? "Live Dashboard" : "About the Developer"}
          </button>
        </div>
      </header>

      {page === "about" ? (
        <AboutDeveloper onBack={() => setPage("dashboard")} />
      ) : (
        <div className="workspace-grid">
          {/* Left: Live Telephony & Transcript */}
          <section className="panel">
            <div className="panel-header">
              <div className="panel-title">
                <PhoneCall size={16} color="#059669" /> Live Calls ({liveCalls.length})
              </div>
            </div>

            <div className="dial-bar">
              <input
                className="phone-input"
                value={callbackPhone}
                onChange={(e) => setCallbackPhone(e.target.value)}
                placeholder="+919876543210"
              />
              <button
                className="btn btn-dial"
                onClick={triggerCallback}
                disabled={calling}
              >
                {calling ? "Dialing..." : "Call Me"}
              </button>
            </div>

            {callError && (
              <div
                style={{
                  background: "#fef3c7",
                  border: "1px solid #f59e0b",
                  color: "#92400e",
                  borderRadius: 10,
                  padding: "8px 12px",
                  fontSize: 12.5,
                  marginBottom: 10,
                }}
              >
                {callError}
              </div>
            )}

            {liveCalls.length > 1 && (
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
                {liveCalls.map((c) => (
                  <button
                    key={c.phone}
                    className={
                      c.phone === activeCall?.phone ? "btn-jade" : "btn-jade-outline"
                    }
                    style={{ padding: "4px 10px", fontSize: 12 }}
                    onClick={() => setSelectedPhone(c.phone)}
                  >
                    {c.phone}
                  </button>
                ))}
              </div>
            )}

            <div className="transcript-box">
              {!activeCall ? (
                <div className="empty-state">
                  Enter a verified <b>+91</b> number and click <b>Call Me</b> for a
                  zero-ISD live AI voice call.
                </div>
              ) : (
                activeCall.messages.map((m, i) => (
                  <div key={i} className={`msg ${m.isAi ? "msg-ai" : "msg-user"}`}>
                    <div className="msg-sender">{m.sender}</div>
                    <div>{m.text}</div>
                  </div>
                ))
              )}
            </div>
          </section>

          {/* Middle: Live Auto-Filling Partner Portal Form */}
          <section className="panel">
            <div className="panel-header">
              <div className="panel-title">
                <FileText size={16} color="#059669" /> Partner Portal Form (Live Sync)
              </div>
            </div>

            {familyBenefits.length > 0 && (
              <div className="family-alert">
                <div className="family-alert-title">
                  <Sparkles size={15} /> Family Graph Discovery
                </div>
                <p>
                  Neo4j 2-hop link found: eligible for{" "}
                  <b>{familyBenefits[0].unlocked_scheme_title}</b>!
                </p>
                <button
                  className="btn btn-amber"
                  onClick={() => switchSchema(familyBenefits[0].unlocked_scheme_id)}
                >
                  Auto-Fill {familyBenefits[0].unlocked_scheme_title}
                </button>
              </div>
            )}

            {!activeSchema ? (
              <div className="empty-state">
                Speak the scheme or admission form on the call — Meghdoot AI will
                auto-route and populate fields in real time.
              </div>
            ) : (
              <>
                <div className="form-authority">{activeSchema.authority}</div>
                <h2 className="form-heading">{activeSchema.title}</h2>

                <div className="fields-list">
                  {activeSchema.fields.map((f) => {
                    const val = profile[f.key];
                    const filled = val !== undefined && val !== null && val !== "";
                    return (
                      <div key={f.key}>
                        <div className="field-label">
                          <span>{f.label}</span>
                          {filled && <span className="field-badge">✓ Verified</span>}
                        </div>
                        <input
                          className={`field-input ${filled ? "filled" : ""}`}
                          value={filled ? String(val) : ""}
                          placeholder="Listening via voice..."
                          readOnly
                        />
                      </div>
                    );
                  })}
                </div>

                {receipt ? (
                  <div className="receipt-box">
                    <CheckCircle2
                      size={16}
                      style={{ verticalAlign: "middle", marginRight: 6 }}
                    />
                    Submitted! Receipt: <b>{typeof receipt === "string" ? receipt : receipt.receipt_id}</b>
                  </div>
                ) : (
                  <button
                    className="btn btn-submit"
                    disabled={!readyToSubmit}
                    onClick={submitForm}
                  >
                    <Send size={15} /> Submit to Partner Portal
                  </button>
                )}
              </>
            )}
          </section>

          {/* Right: Live Neo4j Household Knowledge Graph */}
          <section className="panel">
            <div className="panel-header">
              <div className="panel-title">
                <Network size={16} color="#059669" /> Live Household Knowledge Graph
              </div>
              <div className="legend">
                <span style={{ color: NODE_COLORS.User }}>● User</span>
                <span style={{ color: NODE_COLORS.Fact }}>● Fact</span>
                <span style={{ color: NODE_COLORS.Scheme }}>● Scheme</span>
              </div>
            </div>

            <div className="graph-canvas-wrap" ref={graphWrapRef}>
              <ForceGraph2D
                width={graphSize.w}
                height={graphSize.h}
                graphData={graphData}
                nodeColor={(n) => NODE_COLORS[n.group || n.type || n.label] || "#059669"}
                nodeLabel={(n) => {
                  const kind = n.group || n.type || n.label || "Node";
                  const text =
                    n.name ||
                    n.title ||
                    n.value ||
                    (n.label && !NODE_COLORS[n.label] ? n.label : n.id);
                  return `${kind}: ${text}`;
                }}
                linkLabel={(l) => l.label || l.type || ""}
                linkDirectionalArrowLength={4}
                linkDirectionalArrowRelPos={1}
                nodeCanvasObject={(node, ctx, globalScale) => {
                  const kind = node.group || node.type || node.label || "Fact";
                  const display =
                    node.name ||
                    node.title ||
                    node.value ||
                    (node.label && !NODE_COLORS[node.label] ? node.label : node.id);
                  const fontSize = Math.max(10 / globalScale, 3.5);
                  ctx.font = `600 ${fontSize}px Inter, sans-serif`;
                  ctx.fillStyle = NODE_COLORS[kind] || "#059669";
                  ctx.beginPath();
                  ctx.arc(node.x, node.y, 5, 0, 2 * Math.PI, false);
                  ctx.fill();
                  ctx.fillStyle = "#0f172a";
                  ctx.fillText(String(display), node.x + 7, node.y + 3);
                }}
              />
            </div>
          </section>
        </div>
      )}
    </div>
  );
}