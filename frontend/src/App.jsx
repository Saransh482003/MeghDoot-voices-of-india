import { useState, useRef, useEffect } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { PhoneCall, Sparkles, CheckCircle2, Network, Send, FileText } from "lucide-react";
import "./App.css";

// const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const API = "https://meghdoot-voices-of-india.onrender.com";

const NODE_COLORS = {
  User: "#2563eb",
  Fact: "#10b981",
  Scheme: "#f59e0b",
};

export default function App() {
  const [callbackPhone, setCallbackPhone] = useState("+91");
  const [calling, setCalling] = useState(false);
  const [liveCalls, setLiveCalls] = useState([]);
  const [selectedPhone, setSelectedPhone] = useState(null);
  const [schemas, setSchemas] = useState([]);
  const [graphSize, setGraphSize] = useState({ w: 420, h: 520 });
  const graphWrapRef = useRef(null);

  useEffect(() => {
    fetch(`${API}/api/schemas`)
      .then((r) => r.json())
      .then((d) => setSchemas(d.schemas || []))
      .catch(console.error);
  }, []);

  useEffect(() => {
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
  }, []);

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

  const activeCall = liveCalls.find((c) => c.phone === selectedPhone) || liveCalls[0] || null;
  const activeSchema = activeCall?.active_schema || null;
  const profile = activeCall?.profile || {};
  const familyBenefits = activeCall?.family_benefits || [];
  const readyToSubmit = activeCall?.ready_to_submit || false;
  const receipt = activeCall?.submitted_receipt || null;
  const graphData = activeCall?.graph || { nodes: [], links: [] };

  const triggerCallback = async () => {
    if (!callbackPhone.trim()) return;
    setCalling(true);
    try {
      const res = await fetch(`${API}/twilio/call-me`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone: callbackPhone }),
      });
      if (!res.ok) throw new Error("Callback failed");
      setSelectedPhone(callbackPhone);
    } catch (e) {
      alert("Could not place call. Check Twilio Geo Permissions & verified numbers.");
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
            <p>Live Telephony DPI Form Bridge & Household Knowledge Graph</p>
          </div>
        </div>

        <div className="topbar-controls">
          <span className={`status-pill ${activeCall?.status === "LIVE" ? "live" : ""}`}>
            {activeCall ? `● ${activeCall.status}: ${activeCall.phone}` : "● Waiting for Calls"}
          </span>
          <select
            className="schema-select"
            value={activeSchema?.id || ""}
            onChange={(e) => e.target.value && switchSchema(e.target.value)}
            disabled={!activeCall}
          >
            <option value="">Auto-detect scheme from voice...</option>
            {schemas.map((s) => (
              <option key={s.id} value={s.id}>{s.title}</option>
            ))}
          </select>
        </div>
      </header>

      <div className="workspace-grid">
        {/* Left: Call Me Bar + Live Incoming Calls + Transcript */}
        <section className="panel">
          <div className="panel-header">
            <div className="panel-title">
              <PhoneCall size={16} color="#2563eb" /> Live Calls ({liveCalls.length})
            </div>
          </div>

          <div className="dial-bar">
            <input
              className="phone-input"
              value={callbackPhone}
              onChange={(e) => setCallbackPhone(e.target.value)}
              placeholder="+9198XXXXXXXX"
            />
            <button className="btn btn-dial" onClick={triggerCallback} disabled={calling}>
              {calling ? "Ringing..." : "Call Me"}
            </button>
          </div>

          {liveCalls.length > 0 && (
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 12 }}>
              {liveCalls.map((c) => (
                <button
                  key={c.phone}
                  onClick={() => setSelectedPhone(c.phone)}
                  className="btn"
                  style={{
                    padding: "6px 10px",
                    fontSize: 12,
                    background: c.phone === activeCall?.phone ? "#2563eb" : "#f1f5f9",
                    color: c.phone === activeCall?.phone ? "#ffffff" : "#0f172a",
                  }}
                >
                  {c.phone} ({c.status})
                </button>
              ))}
            </div>
          )}

          <div className="transcript-box">
            {!activeCall && (
              <div className="empty-state">
                Enter your verified <b>+91</b> number and click <b>Call Me</b> (or dial the Meghdoot number) to watch the live transcript here.
              </div>
            )}
            {(activeCall?.messages || []).map((m, i) => (
              <div key={i} className={`msg ${m.isAi ? "msg-ai" : "msg-user"}`}>
                <div className="msg-sender">{m.sender}</div>
                <div>{m.text}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Middle: Live Auto-Filling Form */}
        <section className="panel">
          <div className="panel-header">
            <div className="panel-title">
              <FileText size={16} color="#2563eb" /> Partner Portal Form (Live Sync)
            </div>
          </div>

          {familyBenefits.length > 0 && (
            <div className="family-alert">
              <div className="family-alert-title">
                <Sparkles size={15} /> Family Graph Discovery!
              </div>
              {familyBenefits.map((b, idx) => (
                <div key={idx}>
                  <p>
                    Linked via <b>{b.relative_phone}</b> ({b.parent_scheme}): Eligible for{" "}
                    <b>{b.unlocked_scheme_title}</b> — {b.benefit}
                  </p>
                  <button className="btn btn-amber" onClick={() => switchSchema(b.unlocked_scheme_id)}>
                    Open & Auto-Fill Waiver Form
                  </button>
                </div>
              ))}
            </div>
          )}

          {activeSchema ? (
            <>
              <div className="form-authority">{activeSchema.authority}</div>
              <h2 className="form-heading">{activeSchema.title}</h2>

              <div className="fields-list">
                {activeSchema.fields.map((field) => {
                  const val = profile[field.key];
                  const filled = val !== undefined && val !== null && val !== "";
                  return (
                    <div key={field.key}>
                      <div className="field-label">
                        <span>{field.label}</span>
                        {filled && <span className="field-badge">✓ Synced from Graph</span>}
                      </div>
                      <input
                        readOnly
                        value={filled ? String(val) : ""}
                        placeholder="Waiting for caller..."
                        className={`field-input ${filled ? "filled" : ""}`}
                      />
                    </div>
                  );
                })}
              </div>

              {receipt ? (
                <div className="receipt-box">
                  <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 700, marginBottom: 4 }}>
                    <CheckCircle2 size={17} /> Submitted to Partner Portal
                  </div>
                  <div>Receipt ID: <b>{receipt.receipt_id}</b></div>
                </div>
              ) : (
                <button className="btn btn-submit" onClick={submitForm} disabled={!readyToSubmit}>
                  <Send size={15} /> {readyToSubmit ? "POST to Partner Portal" : "Fill Required Fields to Submit"}
                </button>
              )}
            </>
          ) : (
            <div className="empty-state">
              Once the caller states which scheme or university form they need, it loads and fills here in real time.
            </div>
          )}
        </section>

        {/* Right: Live Neo4j Knowledge Graph */}
        <section className="panel">
          <div className="panel-header">
            <div className="panel-title">
              <Network size={16} color="#2563eb" /> Live Household Knowledge Graph
            </div>
            <div className="legend">
              <span style={{ color: "#2563eb" }}>● User</span>
              <span style={{ color: "#10b981" }}>● Fact</span>
              <span style={{ color: "#f59e0b" }}>● Scheme</span>
            </div>
          </div>

          <div className="graph-canvas-wrap" ref={graphWrapRef}>
            <ForceGraph2D
              width={graphSize.w}
              height={graphSize.h}
              graphData={graphData}
              backgroundColor="#f8fafc"
              nodeLabel="name"
              linkLabel="type"
              linkColor={(l) => (l.is_current === false ? "#cbd5e1" : "#64748b")}
              linkDirectionalArrowLength={5}
              linkDirectionalArrowRelPos={1}
              nodeCanvasObject={(node, ctx, globalScale) => {
                const label = node.name;
                const fontSize = 11 / globalScale;
                ctx.beginPath();
                ctx.arc(node.x, node.y, 6, 0, 2 * Math.PI, false);
                ctx.fillStyle = NODE_COLORS[node.label] || "#64748b";
                ctx.fill();
                ctx.font = `600 ${fontSize}px Inter, Sans-Serif`;
                ctx.fillStyle = "#0f172a";
                ctx.fillText(label, node.x + 8, node.y + 3);
              }}
            />
          </div>
        </section>
      </div>
    </div>
  );
}