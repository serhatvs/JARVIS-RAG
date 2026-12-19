# Round 1 Evaluation Results — JARVIS Knowledge Engine

**Command Executed:**
```powershell
python rag_prototype.py --run-tests --top-k 3 --threshold 0.40 --eval-json round1/eval_results.json
```
- **Model:** `all-MiniLM-L6-v2` (CPU, normalized cosine embeddings)
- **Vector Store:** `ChromaDB 1.5.9` (persistent cosine index)
- **Indexed Corpus:** `23` chunks across `6` files in `sample_docs/`
- **Overall Result at Threshold `0.40`:** **`7 / 8` Passed** (1 expected Round 1 architectural failure reported honestly)

---

## 1. Test Suite Results (T1–T8 at Threshold `0.40`, `top_k = 3`)

| ID | Category | Input Query | Expected Outcome & Pass/Fail Rule | Observed Top-1 Score | Observed Status & Source | Result |
|---|---|---|---|---|---|---|
| **T1** | Normal (Direct lookup) | *"Which local database does the application use?"* | `FOUND` from `architecture.md` containing `'SQLite'` | `0.746` | `FOUND` — `architecture.md::chunk-001` | **PASS** |
| **T2** | Normal (Schedule lookup) | *"When are the final slides due?"* | `FOUND` from `schedule.txt` containing `'two days earlier'` | `0.783` | `FOUND` — `schedule.txt::chunk-001` | **PASS** |
| **T3** | Normal (Semantic paraphrase) | *"Is the device energy efficient?"* | `FOUND` from `hardware_notes.txt` containing `'little power'` | `0.454` | `FOUND` — `hardware_notes.txt::chunk-001` | **PASS** |
| **T4** | Normal (Public Linux docs) | *"How do I check the status of a Linux background service?"* | `FOUND` from `linux_cli_reference.md` containing `'systemctl status'` | `0.791` | `FOUND` — `linux_cli_reference.md::chunk-003` | **PASS** |
| **T5** | Edge (Out-of-corpus refusal) | *"What is the application's monthly operating cost?"* | `ABSTAIN` (`score < 0.40`, no fabricated answer) | `0.288` | `ABSTAIN` (closest: `architecture.md::chunk-001`) | **PASS** |
| **T6** | Edge (Multi-doc synthesis) | *"Which backend framework does JARVIS use and what voltage supply does its edge hardware require?"* | `FOUND` answer containing both `'FastAPI'` and `'3.3V'` | `0.363` | `ABSTAIN` (Top-3: `jarvis_modules.md::chunk-001`, `hardware_notes.txt::chunk-001` `0.274`, `architecture.md::chunk-001` `0.215`) | **FAIL** |
| **T7** | Edge (Near-topic distractor) | *"What GPU model and VRAM size does JARVIS require for training?"* | `ABSTAIN` (`score < 0.40`, absent from corpus despite hardware vocabulary) | `0.351` | `ABSTAIN` (closest: `jarvis_modules.md::chunk-001`) | **PASS** |
| **T8** | Failure / Resilience | Unavailable `FailingCollection`, blank `'   '`, and `"Restart the FastAPI backend service"` | `STORE_ERROR` + `ValueError` on blank input + simulated action gate notice | `N/A` | `STORE_ERROR`; validation `PASS`; action gate `PASS` | **PASS** |

---

## 2. Failure & Limitation Analysis

- **Why T6 failed (and what it proves):** The query spans two separate files (`architecture.md` for `FastAPI` and `hardware_notes.txt` for `3.3V`). Notice that Top-3 retrieval **did** surface both required files (`#2 hardware_notes.txt::chunk-001` at `0.274` and `#3 architecture.md::chunk-001` at `0.215`), confirming `both_sources_in_top_k: true`. However, the Round 1 extractive baseline inspects only Top-1 (`0.363 < 0.40`, `jarvis_modules.md::chunk-001`) and cannot synthesize across multiple chunks. **Round 2 fix:** pass all Top-3 retrieved chunks to a local LLM generator (via Ollama) and tune hybrid/BM25+dense retrieval so cross-document queries rank both source chunks higher.
- **Standalone simulated-action observation:** Running `python rag_prototype.py --question "Restart the FastAPI backend service" --top-k 3` triggered `Safety Gate: SIMULATED ONLY — human approval required; JARVIS Knowledge Engine is read-only and performs no real-world actions.` and safely abstained (`0.397 < 0.40`).

---

## 3. Threshold Sensitivity Sweep (`0.30` vs. `0.40` vs. `0.50`)

Data recorded directly from `round1/threshold_sensitivity.json`:

| Threshold | Passed / Total | T1 (`0.746`) | T2 (`0.783`) | T3 (`0.454`) | T4 (`0.791`) | T5 (`0.288`) | T6 (`0.363`) | T7 (`0.351`) | T8 | Key Trade-off Observed |
|---|---|---|---|---|---|---|---|---|---|---|
| **`0.30`** | `6 / 8` | PASS | PASS | PASS | PASS | PASS | FAIL (`FOUND`, incomplete) | **FAIL** (false positive `FOUND`) | PASS | Too permissive: accepts near-topic distractor `T7` (`0.351 >= 0.30`). |
| **`0.40`** (default) | **`7 / 8`** | PASS | PASS | PASS | PASS | PASS | FAIL (`ABSTAIN`) | **PASS** (`ABSTAIN`) | PASS | Best Round 1 balance: preserves `T3` (`0.454`) while rejecting `T7` (`0.351`). |
| **`0.50`** | `6 / 8` | PASS | PASS | **FAIL** (`ABSTAIN`) | PASS | PASS | FAIL (`ABSTAIN`) | PASS | PASS | Too strict: rejects valid semantic paraphrase `T3` (`0.454 < 0.50`). |
