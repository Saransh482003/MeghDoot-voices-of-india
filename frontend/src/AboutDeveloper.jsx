import { ArrowLeft, Code2, ExternalLink, Globe, Mail, Cpu, Sparkles, PhoneCall, Network } from "lucide-react";

const REPO_URL = "https://github.com/Saransh482003/meghdoot-ai";

export default function AboutDeveloper({ onBack }) {
  return (
    <div className="about-wrap">
      <button className="btn-jade-ghost about-back" onClick={onBack}>
        <ArrowLeft size={16} /> Back to Live Dashboard
      </button>

      {/* Hero Card */}
      <section className="about-hero">
        <div className="about-avatar">SS</div>
        <div className="about-hero-text">
          <span className="jade-chip">
            <Sparkles size={13} /> Builder • Meghdoot AI
          </span>
          <h2>Saransh Saini</h2>
          <p className="about-role">
            AI Systems Architect & Machine Learning Engineer • Delhi, India
          </p>
          <p className="about-bio">
            Hey! I'm Saransh, and I love to Build AI systems and experiment with the new technology. I am a BS in DataSense on applications graduate from IIT Madras And I'm going to pursue my master's in artificial intelligence at Nanyang Technological University, Singapore, starting January 2027. I'm delighted to present this application to you. I hope you liked it.    
          </p>

          <div className="about-links">
            <a className="btn-jade" href={REPO_URL} target="_blank" rel="noreferrer">
              <Code2 size={16} /> Meghdoot AI Repo
            </a>
            <a className="btn-jade-outline" href="https://saranshsaini.in" target="_blank" rel="noreferrer">
              <Globe size={16} /> saranshsaini.in
            </a>
            <a className="btn-jade-outline" href="https://github.com/Saransh482003" target="_blank" rel="noreferrer">
              <Code2 size={16} /> GitHub
            </a>
            <a className="btn-jade-outline" href="https://www.linkedin.com/in/saranshsaini48" target="_blank" rel="noreferrer">
              <ExternalLink size={16} /> LinkedIn
            </a>
            <a className="btn-jade-outline" href="mailto:saransh.saini.ai@gmail.com">
              <Mail size={16} /> Email
            </a>
          </div>
        </div>
      </section>

      {/* Architecture & Highlights */}
      <section className="about-grid">
        <div className="about-card">
          <div className="about-card-icon"><PhoneCall size={18} /></div>
          <h3>Zero-ISD Voice Telephony</h3>
          <p>
            Built with Twilio Programmable Voice and Sarvam AI (Saaras v4 + Bulbul v4 Flash)
            for multilingual Hindi, Bengali, and regional voice form-filling over standard cellular calls.
          </p>
        </div>

        <div className="about-card">
          <div className="about-card-icon"><Network size={18} /></div>
          <h3>Dual-Layer Neo4j Graph</h3>
          <p>
            Stores versioned citizen facts and household relationships in Neo4j AuraDB to run
            2-hop Cypher traversals that proactively unlock dependent scholarships and subsidies.
          </p>
        </div>

        <div className="about-card">
          <div className="about-card-icon"><Cpu size={18} /></div>
          <h3>Other Notable Systems</h3>
          <p>
            Creator of <b>RAGner</b> (multi-tenant retrieval &amp; knowledge-graph platform) and
            the <b>IITM VivaDesk</b> machine learning viva management platform.
          </p>
        </div>
      </section>
    </div>
  );
}