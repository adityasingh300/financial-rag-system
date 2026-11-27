# 🤖 Multi-Agent Financial RAG System

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
  <img src="https://img.shields.io/badge/Starlette-ASGI-009688?style=for-the-badge&logo=fastapi&logoColor=white"/>
  <img src="https://img.shields.io/badge/React-19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB"/>
  <img src="https://img.shields.io/badge/LangGraph-Agents-FF6F00?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Pytest-passing-6E9F18?style=for-the-badge&logo=pytest&logoColor=white"/>
  <img src="https://img.shields.io/badge/License-MIT-brightgreen?style=for-the-badge"/>
</p>

<p align="center">
  An enterprise-grade multi-agent AI system for analyzing financial filings (PDF, TXT, Markdown, CSV) via Retrieval-Augmented Generation (RAG). Combines specialized Research, Financial, and Summary agents with real SQLite query telemetry, Langfuse tracing, and zero-key offline execution.
</p>

---

## ✨ Features

- **🤖 Multi-Agent Architecture:** Specialized **Research**, **Financial**, and **Summary** agents orchestrated via LangGraph (with a built-in `StateGraph` fallback when running lightweight).
- **🔌 Offline-First RAG & Analysis:** Runs seamlessly with OpenAI (`gpt-4o-mini` + `text-embedding-3-small`) OR 100% offline using local hash embeddings, cosine + lexical reranked vector retrieval, extractive QA, margin calculations, and executive bullet synthesis.
- **📊 Real Persisted Metrics:** SQLite telemetry records actual query latency, token estimates, costs, document/chunk counts, and per-agent distribution (`/metrics/summary`).
- **📁 Document Lifecycle:** Upload `.pdf`, `.txt`, `.md`, or `.csv` files; list indexed documents; delete documents with automatic vector store chunk cleanup.
- **🔍 Langfuse Observability:** Optional trace and span instrumentation when Langfuse credentials are configured.
- **🎨 Modern Dark-Themed Frontend:** React + Vite + Tailwind CSS + TanStack Query UI with configurable `VITE_API_URL`.

---

## 📸 Screenshots

### Chat Interface
![Chat Interface](docs/screenshots/chat-interface.png)

### Multi-Agent Conversation
![Agent Response](docs/screenshots/chat-with-agent.png)

### Document Management
![Document Management](docs/screenshots/documents-page.png)

### Metrics Dashboard
![Metrics Dashboard](docs/screenshots/metrics-dashboard.png)

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   Frontend (React + Vite)                    │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │    Chat     │  │  Documents   │  │     Metrics     │   │
│  └─────────────┘  └──────────────┘  └─────────────────┘   │
└────────────────────────────┬────────────────────────────────┘
                             │ REST API (VITE_API_URL)
┌────────────────────────────┴────────────────────────────────┐
│                 Backend (Starlette ASGI)                     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │        LangGraph / Local StateGraph Orchestrator      │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │  │
│  │  │  Research   │  │  Financial  │  │   Summary   │ │  │
│  │  │   Agent     │  │   Agent     │  │    Agent    │ │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘ │  │
│  └──────────────────────────────────────────────────────┘  │
│  ┌──────────────────────┐    ┌──────────────────────────┐  │
│  │  DocumentProcessor   │───▶│  Local / OpenAI Vector   │  │
│  │  (PDF/TXT/MD/CSV)    │    │  Store + Cosine/Lexical  │  │
│  └──────────────────────┘    └──────────────────────────┘  │
│                              │  SQLite Persistence &     │  │
│                              │  Real Query Telemetry     │  │
└────────────────────────────┬────────────────────────────────┘
                             │ (Optional)
                    ┌────────┴─────────┐
                    │   Langfuse       │
                    │  Observability   │
                    └──────────────────┘
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.10+**
- **Node.js 18+** (for the React frontend)
- *(Optional)* OpenAI API key & Langfuse keys — **works offline out of the box** without any API keys.

### 1 — Clone the Repository

```bash
git clone https://github.com/adityasingh300/financial-rag-system.git
cd financial-rag-system
```

### 2 — Backend Setup & Run

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate  |  macOS/Linux: source venv/bin/activate
pip install -r requirements.txt

cp ../.env.example .env
uvicorn app.main:app --reload --port 8000
```

### 3 — Run Automated Tests

```bash
cd backend
pytest -v
```

### 4 — Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Access the app:
- **Frontend UI:** `http://localhost:5173`
- **Backend API:** `http://127.0.0.1:8000`

---

## 🔧 Key Upgrades

- **Zero-Crash Configuration & Offline Mode (`config.py`, `langfuse_config.py`)**: Replaced strict required env fields with safe `.env` loading and optional Langfuse/OpenAI imports.
- **Persistent SQLite Telemetry (`models/database.py`, `routes/metrics.py`)**: Replaced simulated `random.randint(...)` metrics with real SQLite-tracked query latency, costs, token estimates, and agent usage percentages.
- **Native Document Chunking & Persistent Hybrid Retrieval (`rag/`)**: Fixed PDF/TXT/MD/CSV processing and added `LocalHashEmbeddings` + file-backed cosine/lexical `LocalVectorStore`.
- **Resilient Multi-Agent Graph (`agents/`)**: Fixed `graph.py` import and `UnboundLocalError` bugs, added `StateGraph` fallback, and built real offline QA, profit-margin math, and executive bullet summarization.
- **Document Cleanup & Frontend Env Config**: `DELETE /documents/{id}` now removes vector store chunks too; frontend `api.js` reads `VITE_API_URL`.

---

## 🗂️ My Other Projects

| Project | Description |
|---|---|
| [JobPilotAI](https://github.com/adityasingh300/JobPilotAI) | Enterprise Java 21 + JavaFX job application tracker & AI copilot |
| [LinkPilot Flutter](https://github.com/adityasingh300/LinkPilot-Flutter) | Flutter + Isar DB link collector & PDF report scheduler |
| [AI YouTube Assistant](https://github.com/adityasingh300/AI-YouTube-Assistant) | Chat with any YouTube video using hybrid RAG |
| [AI Research Assistant](https://github.com/adityasingh300/AI-Research-Assistant) | Multi-document RAG research tool |
| [DocChatAI](https://github.com/adityasingh300/DocChatAI) | Chat with PDFs, Word docs, and Markdown files |
| [ElectroRec AI](https://github.com/adityasingh300/Ecommerce-Recommender) | AI product recommendations for e-commerce |
| [ShopSense AI](https://github.com/adityasingh300/Ecommerce-product-recommendation-system) | Personalised shopping recommendation engine |
| [Chatter](https://github.com/adityasingh300/chatter) | Real-time full-stack chat application |
| [Airline Booking System](https://github.com/adityasingh300/Airline_Booking_Reservation_System) | Microservices airline reservation backend |
| [Startup Software](https://github.com/adityasingh300/Startup-Software) | Next.js 13 & Tailwind CSS startup/SaaS template |

---

## 👨‍💻 Author

<table>
  <tr>
    <td align="center" width="140">
      <strong>Aditya Kumar</strong><br/>
      <sub>Full-Stack &amp; AI/ML Engineer</sub>
    </td>
    <td>
      <ul>
        <li>🎓 B.Tech Computer Science</li>
        <li>🤖 Passionate about AI, ML, Multi-Agent RAG systems, and scalable backend architectures</li>
        <li>🛠️ Experienced with Python, FastAPI, Starlette, LangGraph, Java, TypeScript, React, Next.js</li>
        <li>☁️ Cloud-native enthusiast — Docker, Kubernetes, GCP</li>
      </ul>
      <p>
        <a href="https://www.linkedin.com/in/aditya-kumar6/">
          <img src="https://img.shields.io/badge/LinkedIn-aditya--kumar6-0A66C2?style=flat-square&logo=linkedin&logoColor=white"/>
        </a>
        &nbsp;
        <a href="https://github.com/adityasingh300">
          <img src="https://img.shields.io/badge/GitHub-adityasingh300-181717?style=flat-square&logo=github&logoColor=white"/>
        </a>
      </p>
    </td>
  </tr>
</table>

---

## 📄 License

```text
MIT License

Copyright (c) 2026 Aditya Kumar

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

<p align="center">Made with ❤️ in India &nbsp;|&nbsp; <a href="https://www.linkedin.com/in/aditya-kumar6/">Connect on LinkedIn</a></p>
