# 3-Minute Walkthrough Script — JARVIS Knowledge Engine (Round 1)

**Recorded Video (`2m45s`, `1280×720` MP4):** [Release Page](https://github.com/serhatvs/JARVIS-RAG/releases/tag/round1-walkthrough) | [Direct MP4](https://github.com/serhatvs/JARVIS-RAG/releases/download/round1-walkthrough/JARVIS_RAG_Round1_Walkthrough.mp4)

---

## Scene 1 — Problem Framing & Grounded Retrieval Goal
> "This is the Round 1 walkthrough for the JARVIS Knowledge Engine, a RAG subsystem for the SGN210 term project. Standalone language models cannot read local project files, go out of date, and often guess without sources. Our goal is to retrieve grounded passages with exact chunk citations and refuse when evidence is missing."

## Scene 2 — Architecture & Why Round 1 Is CLI-Only (No UI Yet)
> "For Round 1, there is no graphical UI or in-app view yet. We kept Round 1 as a command-line prototype in `rag_prototype.py` to verify retrieval, citations, and refusal logic first. The repo retains `Cinnamon/kotaemon` as a reference baseline for building the visual UI and JARVIS integration in Round 2. Everything runs locally on CPU with zero paid APIs: 6 documents split into 23 chunks, embedded with `all-MiniLM-L6-v2`, indexed in ChromaDB, and gated at 0.40."

## Scene 3 — Live CLI Demo #1: Grounded Factual Lookup
> "Here is the CLI running live: *Which local database does the application use?* It indexes 23 chunks and returns SQLite and FastAPI from `architecture.md` chunk 1 at cosine similarity 0.746, alongside the Top 3 ranked candidates."

## Scene 4 — Live CLI Demo #2: Safe Refusal & Human-Approval Gate
> "Next, two safety checks in the terminal. When asked for monthly operating cost, absent from the docs, similarity is only 0.288, so it returns `ABSTAIN`. When given an action request like *Restart the FastAPI backend service*, the Safety Gate flags it as simulated only behind human approval, executing nothing."

## Scene 5 — Evaluation Suite (Part 1: T1–T4)
> "Running the 8-case suite at threshold 0.40: T1 verifies direct lookup, T2 checks schedule dates, T3 checks the paraphrase *Is the device energy efficient* at 0.454, and T4 retrieves `systemctl status` from public Linux notes at 0.791. All four pass."

## Scene 6 — Evaluation Suite (Part 2: Honest T6 Failure, T7–T8, & Threshold Sweep)
> "In the second half, out-of-corpus T5 and GPU distractor T7 abstain correctly. T6 asks a multi-document question spanning FastAPI and 3.3 volts. Top 3 found both files, but single-chunk extraction cannot merge them, so T6 honestly fails, giving 7 out of 8. T8 verifies store error recovery, blank validation, and the action gate. Our threshold sweep confirms 0.40 beats 0.30, which fails T7, and 0.50, which drops T3."

## Scene 7 — Round 2 Roadmap
> "In Round 2, we will add a local Ollama LLM to synthesize across Top 3 chunks and fix T6, add hybrid BM25 retrieval, expand to the 15-question benchmark, and add the visual UI and FastAPI endpoint for JARVIS. All code, logs, and results are public on GitHub."
