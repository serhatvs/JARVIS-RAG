# 3-Minute Walkthrough Recording Script — JARVIS Knowledge Engine (Round 1)

**Target length:** 2:45 – 3:00  
**Format:** Screen recording (terminal + repository browser/PDF) with voiceover, uploaded as an unlisted video (YouTube or Google Drive with "Anyone with the link can view").

---

## Segment 1 (0:00 – 0:45) — Problem, Architecture, and Repo Baseline
- **On screen:** Show the GitHub repository (`https://github.com/serhatvs/JARVIS-RAG`) and `README.md`, briefly pointing out `Cinnamon/kotaemon` as the open-source baseline and your Round 1 files (`rag_prototype.py`, `sample_docs/`, `round1/`).
- **What to say:**
  > "Hi, I'm Serhat Yavuz (2411011053), and this is Round 1 of JARVIS Knowledge Engine, my solo-approved Computer Engineering RAG project. Pure LLMs cannot reliably answer questions over external project documents without hallucinating or losing source citations. To address this, I'm building a five-stage RAG pipeline on top of the open-source Kotaemon baseline. For Round 1, I implemented a local, free, CPU-only extractive baseline using `all-MiniLM-L6-v2`, ChromaDB cosine indexing, Top-3 retrieval, a cosine similarity abstention gate, and a read-only simulated action check."

## Segment 2 (0:45 – 1:45) — Live Prototype Running on Real Examples
- **On screen:** Terminal inside the repo root (`JARVIS-RAG`). Run these two commands live:
  ```powershell
  .\.venv\Scripts\python.exe rag_prototype.py --question "Which local database does the application use?" --top-k 3
  .\.venv\Scripts\python.exe rag_prototype.py --question "What is the application's monthly operating cost?" --top-k 3
  ```
- **What to say:**
  > "Here I query the 23-chunk local index over 6 synthetic and public-reference documents. On the database question, the prototype returns SQLite and FastAPI with a 0.746 similarity score, the exact chunk citation `architecture.md::chunk-001`, and the Top-3 ranked candidates. On an unanswerable question like monthly operating cost, similarity drops to 0.288—below the 0.40 threshold—so the system safely abstains instead of inventing an answer."

## Segment 3 (1:45 – 2:40) — Running the 8-Case Evaluation Suite (Including Refusal & Failure)
- **On screen:** Run the full evaluation suite live:
  ```powershell
  .\.venv\Scripts\python.exe rag_prototype.py --run-tests --top-k 3 --threshold 0.40
  ```
- **What to say:**
  > "Now I run the 8-case test suite. T1 through T4 verify direct, schedule, paraphrase, and Linux documentation retrieval. T5 and T7 verify safe abstention on out-of-corpus and near-topic distractor queries. Notice T6: a multi-document question asking for both the backend framework and hardware voltage. Top-3 retrieval surfaced both `hardware_notes.txt` and `architecture.md`, but because Round 1 is single-chunk extractive, T6 honestly fails synthesis—scoring 7 out of 8. Finally, T8 verifies graceful `STORE_ERROR` handling, blank-input validation, and the simulated human-approval safety gate."

## Segment 4 (2:40 – 3:00) — Round 2 Next Steps
- **On screen:** Briefly show `round1/EVALUATION_RESULTS.md` or the Round 2 section of the PDF.
- **What to say:**
  > "For Round 2, I will connect a local Ollama LLM to synthesize across Top-3 chunks to fix T6, add hybrid retrieval, expand to the full 15-question benchmark, and integrate with the JARVIS interface. Thank you."

---

## After Recording: Embed Your Video Link Into the PDF
Once uploaded, run this command to regenerate the PDF with your real unlisted URL and push to GitHub:

```powershell
.\.venv\Scripts\python.exe round1/build_pdf.py --video-url "https://YOUR_UNLISTED_VIDEO_LINK"
git add round1/SGN210_Round1_JARVIS_Knowledge_Engine.pdf
git commit -m "docs(round1): add 3-minute walkthrough video link to submission PDF"
git push origin main
```
