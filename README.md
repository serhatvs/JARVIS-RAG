# JARVIS Knowledge Engine (SGN210 Term Project — Round 1)

**Student:** Serhat Yavuz (Student ID: `2411011053`) — Computer Engineering  
**Execution Mode:** Individual project (proposal "go" and solo execution approved by course instructor)  
**Repository:** [https://github.com/serhatvs/JARVIS-RAG](https://github.com/serhatvs/JARVIS-RAG)

---

## Open-Source Baseline Notice

This repository builds on [`Cinnamon/kotaemon`](https://github.com/Cinnamon/kotaemon) as an open-source RAG reference baseline (`upstream/main`, original documentation preserved in [`KOTAEMON_UPSTREAM_README.md`](KOTAEMON_UPSTREAM_README.md)) for planned Round 2 UI and pipeline integration.

**All Round 1 student-authored deliverables** reside in:
- [`rag_prototype.py`](rag_prototype.py) — Local CPU extractive RAG prototype (Top-3 retrieval, abstention threshold gate, simulated action safety notice, and 8-case evaluation suite)
- [`requirements.txt`](requirements.txt) — Minimal Python dependencies (`chromadb`, `sentence-transformers`)
- [`sample_docs/`](sample_docs/) — 6 synthetic and public-reference test documents (zero personal or confidential data)
- [`round1/`](round1/) — Team log, evaluation results, authentic screenshots, walkthrough script, and the Round 1 submission PDF

---

## Round 1 Scope & Current Prototype

Round 1 delivers an **extractive retrieval baseline** with:
1. Paragraph-aware UTF-8 document ingestion (`<= 500` chars/chunk) with deterministic chunk IDs (`filename::chunk-NNN`).
2. Local `all-MiniLM-L6-v2` embeddings (CPU-only, no paid APIs or keys required).
3. Persistent cosine vector indexing in `ChromaDB` (`.chroma_db/`, gitignored).
4. **Top-3 ranked retrieval** (`--top-k 3`) with cosine similarity thresholding (`--threshold 0.40`).
5. **Safe abstention** when Top-1 similarity falls below threshold (`ABSTAIN`) and graceful `STORE_ERROR` handling on vector-store failures.
6. **Read-only simulated action gate**: action-oriented queries trigger a human-approval notice and perform no real-world actions.

Round 2 will add local LLM grounded answer synthesis (e.g., via Ollama), multi-chunk reasoning, the full 15-question benchmark, and integration with the JARVIS assistant interface.

---

## Quick Start (Local CPU, Free & Reproducible)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run the 8-case evaluation suite (T1-T8)
python rag_prototype.py --run-tests --top-k 3 --threshold 0.40 --eval-json round1/eval_results.json

# Ask a single question with Top-3 citations
python rag_prototype.py --question "Which local database does the application use?" --top-k 3

# Test out-of-corpus refusal
python rag_prototype.py --question "What is the application's monthly operating cost?" --top-k 3
```

---

## Round 1 Documentation & Evidence

- **Team Charter & Dated Log:** [`round1/TEAM_LOG.md`](round1/TEAM_LOG.md)
- **Evaluation Report & Threshold Sweep:** [`round1/EVALUATION_RESULTS.md`](round1/EVALUATION_RESULTS.md)
- **Structured Run Output (JSON):** [`round1/eval_results.json`](round1/eval_results.json)
- **3-Minute Walkthrough Video (Public MP4 / Release):** [Release Page](https://github.com/serhatvs/JARVIS-RAG/releases/tag/round1-walkthrough) | [Direct MP4](https://github.com/serhatvs/JARVIS-RAG/releases/download/round1-walkthrough/JARVIS_RAG_Round1_Walkthrough.mp4)
- **3-Minute Walkthrough Script & Builder:** [`round1/WALKTHROUGH_SCRIPT.md`](round1/WALKTHROUGH_SCRIPT.md) | [`round1/build_walkthrough_video.py`](round1/build_walkthrough_video.py)
- **Submission PDF:** [`round1/SGN210_Round1_JARVIS_Knowledge_Engine.pdf`](round1/SGN210_Round1_JARVIS_Knowledge_Engine.pdf)
