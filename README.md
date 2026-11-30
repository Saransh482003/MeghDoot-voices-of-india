# Meghdoot AI

Voice-first form-filling bridge and household knowledge graph for Indian public welfare schemes and university admissions.

**Links**
- **Live App (Frontend):** [Meghdoot AI Dashboard](https://meghdoot-ai.vercel.app/) *(replace with your Vercel link)*
- **Live Backend API:** [meghdoot-voices-of-india.onrender.com](https://meghdoot-voices-of-india.onrender.com/docs)
- **GitHub Repository:** [https://github.com/Saransh482003/MeghDoot-voices-of-india](https://github.com/Saransh482003/MeghDoot-voices-of-india)
- **Portfolio:** [saranshsaini.in](https://saranshsaini.in)

Citizens often struggle with English-only portals, long repetitive forms, and disconnected welfare schemes. Meghdoot AI lets anyone complete structured applications over a normal phone call in Hindi, Bengali, and other Indian languages—no smartphone app, no English literacy, and no ISD charges (via outbound AI callbacks).

## What It Does

1. **Multilingual Voice Intake over Real Telephony**
   - Uses **Twilio Programmable Voice** for outbound callbacks (`Call Me`) so citizens receive a normal cellular call at zero cost.
   - Uses **Sarvam AI** (`saaras:v4` for speech-to-text across 22 Indian languages and `bulbul:v4-flash` for natural conversational speech).
   - Converts spoken Indian units automatically (e.g., *1.5 bigha → 0.375 hectares*, *₹30,000 every 4 months → ₹90,000/year*) and stores canonical English Latin values for backend portals while replying in the caller's native script.

2. **Schema-Driven DPI Form Bridge**
   - Partner portals expose standard JSON schemas (`backend/schemas/`) with field constraints and eligibility rules instead of brittle browser scraping.
   - The React dashboard displays the live call transcript, auto-filling partner form, validation status, and submission receipt in real time.

3. **Dual-Layer Neo4j Household Knowledge Graph**
   - Stores versioned citizen facts (`HAS_FACT`), scheme enrollments (`RECEIVES`), and family relationships (`CHILD_OF`).
   - **Multi-hop benefit discovery:** When a farmer enrolls in `PM-KISAN` and their child later calls to apply for `State University Undergraduate Admission` with their father's phone number, a 2-hop Cypher traversal automatically discovers and pre-fills the **Farmer's Ward Education Fee Waiver & Stipend**.

## Tech Stack

- **Backend:** FastAPI (Python 3.12), Pydantic, httpx
- **Frontend:** React, Vite, `react-force-graph-2d`, Lucide Icons
- **Voice AI:** Sarvam AI (`saaras:v4` STT, `bulbul:v4-flash` TTS)
- **LLM Extraction & Routing:** OpenRouter (`google/gemini-2.5-flash`) with structured Pydantic outputs
- **Graph Database:** Neo4j 5 (AuraDB in production, local Neo4j Community container in Docker)
- **Telephony:** Twilio Programmable Voice

## Quick Start (One Command — No API Keys Required)

The app starts and renders the full dashboard + local Neo4j database without a `.env` file or secret keys.

```bash
docker compose up --build
```

Once running:
- **Frontend Dashboard:** [http://localhost:3000](http://localhost:3000)
- **Backend API & Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Neo4j Browser:** [http://localhost:7474](http://localhost:7474) (`neo4j` / `password123`)

> Note: Clicking **Call Me** without Twilio credentials displays a clean `"Twilio keys not set"` notice. To place live phone calls, copy `.env.example` to `.env`, add your Sarvam, OpenRouter, and Twilio keys, and restart `docker compose up`.

## Project Structure

```text
├── docker-compose.yml        # Spins up Neo4j, FastAPI backend, and React frontend
├── .env.example              # Placeholder environment variables
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── schemas/              # Partner portal JSON form schemas
│   └── app/
│       ├── main.py           # FastAPI routes + Twilio webhooks
│       ├── graph_store.py    # Neo4j temporal facts & 2-hop family traversal
│       ├── router.py         # Voice intent-to-schema router
│       ├── extractor.py      # Multilingual extraction & unit normalization
│       ├── transcriber.py    # Sarvam saaras:v4 STT
│       ├── speaker.py        # Sarvam bulbul:v4-flash TTS
│       └── models.py         # Pydantic structured output schemas
└── frontend/
    ├── Dockerfile
    └── src/
        ├── App.jsx           # Live calls, partner portal form, Neo4j graph
        ├── AboutDeveloper.jsx
        └── App.css
```

## Author & Other Work

Built by **Saransh Saini**
- **Portfolio:** [saranshsaini.in](https://saranshsaini.in)
- **GitHub (RAGner, IITM VivaDesk & more):** [github.com/Saransh482003](https://github.com/Saransh482003)
- **LinkedIn:** [linkedin.com/in/saranshsaini48](https://www.linkedin.com/in/saranshsaini48)