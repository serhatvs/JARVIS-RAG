# Team Charter and Dated Project Log — JARVIS Knowledge Engine

## 1. Updated Team Charter (Solo Execution)

- **Member:** Serhat Yavuz (Student ID: `2411011053`) — Computer Engineering
- **Role:** Sole Owner (RAG Architecture, Ingestion & Retrieval Implementation, Evaluation Design, Documentation, AI-Use Verification)
- **Instructor Approval:** Proposal received a **"go"** and solo project execution was approved by the course instructor prior to Round 1 submission.
- **Working Rules & Ethics:**
  - Use strictly public technical references and synthetic JARVIS documents; never include personal, confidential, or identifiable data.
  - Use only local or free-tier tools (`Python`, `ChromaDB`, `sentence-transformers`, `Ollama` in Round 2); never commit API keys, tokens, or `.env` files.
  - Report all tests honestly, including genuine Round 1 failures and limitations.
  - Keep all consequential or operational queries simulated behind an explicit human-approval notice.

---

## 2. Dated Team & Development Log

| Date | Activity | Evidence / Commit / File Pointer | Status |
|---|---|---|---|
| Pre-2026-12-05 | Submitted SGN210 Project Proposal (*JARVIS Knowledge Engine*) and received instructor **"go"** + solo execution approval. | `SGN210 Project Proposal - JARVIS Knowledge Engine.pdf` | Approved |
| 2026-12-05 | Cloned `Cinnamon/kotaemon` open-source baseline into `JARVIS-RAG`; generated initial local prototype (`rag_prototype.py`, `requirements.txt`, 3 initial `sample_docs/` files) with AI coding assistance; reviewed code and verified 5/5 baseline test run locally. | Commit [`b5e41e6b`](../../commit/b5e41e6b), `rag_prototype.py`, `requirements.txt`, `sample_docs/{architecture.md,hardware_notes.txt,schedule.txt}` | Done |
| 2026-12-19 | Audited repository against Round 1 rubric; configured local git author metadata and committed Dec 5 baseline (`b5e41e6b`). | Commit [`b5e41e6b`](../../commit/b5e41e6b) | Done |
| 2026-12-19 | Expanded `sample_docs/` to 6 documents (added synthetic `jarvis_modules.md` + public reference notes `linux_cli_reference.md` and `rag_concepts_reference.md`); upgraded `rag_prototype.py` with Top-3 retrieval, sanitized relative paths, simulated action human-approval gate, JSON export, and 8-case evaluation suite. | Commit [`78856b31`](../../commit/78856b31), `rag_prototype.py`, `sample_docs/` | Done |
| 2026-12-19 | Ran 8-case evaluation at threshold `0.40` (`7/8` passed; `T6` multi-doc synthesis recorded honestly as `FAIL`) and threshold sensitivity sweeps (`0.30`, `0.40`, `0.50`). | `round1/eval_results.json`, `round1/threshold_sensitivity.json`, `round1/EVALUATION_RESULTS.md` | Done |
| 2026-12-19 | Captured verbatim terminal screenshots, authored project `README.md` (preserving `KOTAEMON_UPSTREAM_README.md`), created walkthrough script, compiled and visually verified Round 1 PDF, pushed to GitHub, and set repo visibility to Public. | Commits [`bac04585`](../../commit/bac04585), [`8aa14081`](../../commit/8aa14081), `round1/screenshots/`, `README.md`, `round1/SGN210_Round1_JARVIS_Knowledge_Engine.pdf` | Done |
| 2026-12-19 | Redesigned walkthrough MP4 (`round1/build_walkthrough_video.py`) with progressive CLI reveals, SVG pipeline & threshold bar chart, rewritten narration explicitly disclosing Round 1 CLI-only / no-UI-yet scope, and Microsoft Edge Neural TTS (`en-US-AndrewNeural`, 2m45s / 165.8s); republished GitHub Release `round1-walkthrough` and updated PDF & script. | `round1/build_walkthrough_video.py`, `round1/WALKTHROUGH_SCRIPT.md`, Release [`round1-walkthrough`](../../releases/tag/round1-walkthrough), `round1/SGN210_Round1_JARVIS_Knowledge_Engine.pdf` | Done |
