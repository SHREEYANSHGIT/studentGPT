# 🎓 StudentGPT – AI-Powered University Student Information & Retrieval System

StudentGPT is a Retrieval-Augmented Generation (RAG) application built for university and college departments. Authorized faculty members can upload student documents (biodata, marksheets, resumes, certificates, CSV/XLSX rosters) and query them through a conversational AI assistant grounded strictly in uploaded records.

---

## ✨ Features (Version 1)

- **Session-Based Faculty & Admin Login:** Protected access with password masking and logout.
- **Admin Panel / System Settings:** Configure Groq API Key, LLM model selection (`qwen/qwen3.8-27b`, `openai/gpt-oss-120b`, custom IDs), Qdrant Cloud URL/API key, and chunk parameters directly from the UI, with automatic fallback to `.env` or Streamlit Secrets.
- **Multi-Format Document Ingestion:** Supports `PDF`, `DOCX`, `TXT`, `CSV`, and `XLSX` with automatic student metadata extraction, SHA-256 duplicate prevention, prompt-injection sanitization, and configurable text chunking.
- **Local Embeddings + Qdrant Cloud:** Generates 384-dimensional embeddings locally using `sentence-transformers/all-MiniLM-L6-v2` and stores vectors + indexed payloads in Qdrant Cloud (`studentGPT`).
- **Hybrid RAG Retrieval & Groq LLM:** Combines semantic similarity search, metadata filtering, multi-student comparison retrieval, and exact numerical filtering (e.g., `CGPA > 8.0`, backlogs, highest CGPA) with strict source citations.
- **Dashboard & Analytics:** Live overview metrics, searchable student directory, detailed student profile inspector, and Plotly charts generated strictly from actual uploaded data.

---

## 🗂️ Project Structure

```text
studentgpt/
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── .gitignore
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
├── components/
│   ├── authentication.py
│   ├── admin_settings.py
│   ├── dashboard.py
│   ├── chatbot.py
│   ├── uploader.py
│   └── analytics.py
├── ingestion/
│   ├── document_loader.py
│   ├── text_cleaner.py
│   ├── metadata_extractor.py
│   ├── chunking.py
│   └── ingestion_pipeline.py
├── retrieval/
│   ├── vector_store.py
│   ├── retriever.py
│   ├── query_processor.py
│   └── rag_chain.py
└── utils/
    ├── helpers.py
    ├── prompts.py
    └── validators.py
```

---

## 🚀 Local Setup (using `uv`)

```powershell
# 1. Create and activate virtual environment
uv venv .venv --python 3.11
.venv\Scripts\Activate.ps1

# 2. Install dependencies
uv pip install -r requirements.txt

# 3. Run the application
streamlit run app.py
```

---

## 🔑 Configuration (`.env`, Streamlit Secrets, or Admin Panel)

You can provide credentials in **any** of three ways:
1. **Admin Settings Panel (In-App):** Log in and open **⚙️ Admin Settings** in the sidebar to enter or test your Groq API Key, Model, Qdrant URL, and Qdrant API Key directly from the UI.
2. **Local `.env` file:**
   ```env
   QDRANT_URL=https://your-cluster.cloud.qdrant.io
   QDRANT_API_KEY=your-qdrant-api-key
   GROQ_API_KEY=gsk_your_groq_api_key
   GROQ_MODEL=qwen/qwen3.8-27b
   ADMIN_USERNAME=itdepartment_db
   ADMIN_PASSWORD=itdept123456
   ```
3. **Streamlit Community Cloud Secrets:** Copy `.streamlit/secrets.toml.example` into your Streamlit Cloud app's **Secrets** settings.

---

## 🔒 Security Scope (Version 1)

- Treats uploaded documents as untrusted input with prompt-injection neutralization and strict system prompt boundaries.
- Uses a single department-level faculty/admin credential set for Version 1. Role-based multi-faculty authorization and audit logging are planned as future improvements.
