import { useState, useRef, useEffect } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { Phone, PhoneOff, Mic, Square, Sparkles, CheckCircle2, Network, Send, FileText } from "lucide-react";
import "./App.css";

const API = "http://localhost:8000";

const NODE_COLORS = {
  User: "#2563eb",
  Fact: "#10b981",
  Scheme: "#f59e0b",
};

export default function App() {
  const [phone, setPhone] = useState("+918888888888");
  const [inCall, setInCall] = useState(false);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);

  const [messages, setMessages] = useState([]);
  const [schemas, setSchemas] = useState([]);
  const [activeSchema, setActiveSchema] = useState(null);
  const [profile, setProfile] = useState({});
  const [familyBenefits, setFamilyBenefits] = useState([]);
  const [readyToSubmit, setReadyToSubmit] = useState(false);
  const [receipt, setReceipt] = useState(null);
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [graphSize, setGraphSize] = useState({ w: 420, h: 520 });

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const audioRef = useRef(null);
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

  const playBase64Wav = (b64) => {
    if (!b64) return;
    if (audioRef.current) audioRef.current.pause();
    const audio = new Audio(`data:audio/wav;base64,${b64}`);
    audioRef.current = audio;
    audio.play().catch(console.error);
  };

  const applyServerState = (data) => {
    if (data.active_schema !== undefined) setActiveSchema(data.active_schema);
    if (data.profile) setProfile(data.profile);
    if (data.family_benefits) setFamilyBenefits(data.family_benefits);
    if (data.ready_to_submit !== undefined) setReadyToSubmit(data.ready_to_submit);
    if (data.submitted_receipt) setReceipt(data.submitted_receipt);
    if (data.graph) setGraphData(data.graph);
  };

  const startCall = async () => {
    setBusy(true);
    setReceipt(null);
    setMessages([]);
    try {
      const res = await fetch(`${API}/api/session/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone }),
      });
      const data = await res.json();
      setInCall(true);
      applyServerState(data);
      setMessages([{ sender: "Kavya • Meghdoot AI", text: data.greeting, isAi: true }]);
      playBase64Wav(data.audio_base64);
    } finally {
      setBusy(false);
    }
  };

  const endCall = () => {
    if (audioRef.current) audioRef.current.pause();
    setInCall(false);
    setRecording(false);
  };

  const startRecording = async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mr = new MediaRecorder(stream);
    chunksRef.current = [];
    mr.ondataavailable = (e) => e.data.size > 0 && chunksRef.current.push(e.data);
    mr.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      const blob = new Blob(chunksRef.current, { type: "audio/webm" });
      await sendAudioTurn(blob);
    };
    mediaRecorderRef.current = mr;
    mr.start();
    setRecording(true);
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  };

  const sendAudioTurn = async (blob) => {
    setBusy(true);
    try {
      const form = new FormData();
      form.append("phone", phone);
      form.append("audio", blob, "speech.webm");

      const res = await fetch(`${API}/api/session/turn`, { method: "POST", body: form });
      const data = await res.json();

      if (data.transcript) {
        setMessages((prev) => [
          ...prev,
          { sender: `Caller (${data.language_code})`, text: data.transcript, isAi: false },
          ...(data.reply_to_user ? [{ sender: "Kavya • Meghdoot AI", text: data.reply_to_user, isAi: true }] : []),
        ]);
      }
      applyServerState(data);
      playBase64Wav(data.audio_base64);
      if (data.should_end_session || data.submitted_receipt) {
        setInCall(false);
        setRecording(false);
      }
    } finally {
      setBusy(false);
    }
  };

  const switchSchema = async (schemaId) => {
    setReceipt(null);
    const res = await fetch(`${API}/api/session/switch-schema`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone, schema_id: schemaId }),
    });
    const data = await res.json();
    applyServerState(data);
  };

  const submitForm = async () => {
    if (!activeSchema) return;
    const res = await fetch(
      `${API}/api/partner-portal/submit/${activeSchema.id}?phone=${encodeURIComponent(phone)}`,
      { method: "POST" }
    );
    const data = await res.json();
    setReceipt(data.receipt);
    if (data.graph) setGraphData(data.graph);
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-badge">M</div>
          <div>
            <h1>Meghdoot AI</h1>
            <p>Voice-First DPI Form Bridge & Household Knowledge Graph</p>
          </div>
        </div>

        <div className="topbar-controls">
          <span className={`status-pill ${inCall ? "live" : ""}`}>
            {inCall ? "● Call Connected" : "● Standby"}
          </span>
          <select
            className="schema-select"
            value={activeSchema?.id || ""}
            onChange={(e) => e.target.value && switchSchema(e.target.value)}
          >
            <option value="">Auto-detect scheme from voice...</option>
            {schemas.map((s) => (
              <option key={s.id} value={s.id}>{s.title}</option>
            ))}
          </select>
        </div>
      </header>

      <div className="workspace-grid">
        {/* Left: Phone Call Simulator */}
        <section className="panel">
          <div className="panel-header">
            <div className="panel-title"><Phone size={16} color="#2563eb" /> Incoming Voice Line</div>
          </div>

          <div className="dial-bar">
            <input
              className="phone-input"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              disabled={inCall}
              placeholder="+919999999999"
            />
            {!inCall ? (
              <button className="btn btn-dial" onClick={startCall} disabled={busy}>
                <Phone size={15} /> Dial
              </button>
            ) : (
              <button className="btn btn-hangup" onClick={endCall}>
                <PhoneOff size={15} /> End
              </button>
            )}
          </div>

          <div className="transcript-box">
            {messages.length === 0 && (
              <div className="empty-state">
                Enter a caller phone number and click <b>Dial</b> to start a live Hindi / regional voice session.
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.isAi ? "msg-ai" : "msg-user"}`}>
                <div className="msg-sender">{m.sender}</div>
                <div>{m.text}</div>
              </div>
            ))}
          </div>

          {inCall && (
            <div className="mic-footer">
              {!recording ? (
                <button className="btn btn-mic" onClick={startRecording} disabled={busy}>
                  <Mic size={17} /> {busy ? "Kavya is thinking..." : "Tap to Speak"}
                </button>
              ) : (
                <button className="btn btn-recording" onClick={stopRecording}>
                  <Square size={17} /> Stop & Send Speech
                </button>
              )}
            </div>
          )}
        </section>

        {/* Middle: Live Auto-Filling Form */}
        <section className="panel">
          <div className="panel-header">
            <div className="panel-title"><FileText size={16} color="#2563eb" /> Partner Portal Form (Live Sync)</div>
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
                        placeholder="Waiting for voice input..."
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
              Dial Meghdoot AI and speak in Hindi—the matching scheme or university form will load and auto-fill here in real time.
            </div>
          )}
        </section>

        {/* Right: Live Neo4j Knowledge Graph */}
        <section className="panel">
          <div className="panel-header">
            <div className="panel-title"><Network size={16} color="#2563eb" /> Live Household Knowledge Graph</div>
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