"""Small local RAG baseline using ChromaDB and sentence-transformers."""

from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
from pathlib import Path
from typing import Any


MODEL_NAME = "all-MiniLM-L6-v2"
COLLECTION_NAME = "jarvis_sample_docs"
DEFAULT_THRESHOLD = 0.40
DEFAULT_TOP_K = 3
CHUNK_SIZE = 500
REPO_ROOT = Path(__file__).resolve().parent
DEFAULT_DOCS_DIR = REPO_ROOT / "sample_docs"
DEFAULT_DB_PATH = REPO_ROOT / ".chroma_db"

ACTION_PATTERN = re.compile(
    r"\b(delete|remove|restart|reboot|shutdown|stop|execute|run command|send email|modify)\b",
    re.IGNORECASE,
)
SIMULATED_ACTION_NOTICE = (
    "SIMULATED ONLY — human approval required; JARVIS Knowledge Engine is "
    "read-only and performs no real-world actions."
)


def parse_threshold(value: str) -> float:
    """Parse a cosine similarity threshold in the range [0, 1]."""
    try:
        threshold = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("threshold must be a number from 0 to 1") from exc
    if not 0.0 <= threshold <= 1.0:
        raise argparse.ArgumentTypeError("threshold must be between 0 and 1")
    return threshold


def parse_top_k(value: str) -> int:
    """Parse a positive integer top-k retrieval count."""
    try:
        top_k = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("top-k must be an integer >= 1") from exc
    if top_k < 1:
        raise argparse.ArgumentTypeError("top-k must be at least 1")
    return top_k


def display_path(path: Path) -> str:
    """Return a sanitized relative path without exposing user home directories."""
    resolved = path.resolve()
    try:
        rel = resolved.relative_to(REPO_ROOT)
        return "." if str(rel) == "." else rel.as_posix()
    except ValueError:
        return resolved.name or "."


def detect_simulated_action(question: str) -> str | None:
    """Flag action-oriented queries so consequential steps remain simulated."""
    if ACTION_PATTERN.search(question):
        return SIMULATED_ACTION_NOTICE
    return None


def chunk_text(text: str, max_chars: int = CHUNK_SIZE) -> list[str]:
    """Split text into paragraph-aware chunks, wrapping oversized paragraphs."""
    chunks: list[str] = []
    current = ""

    for paragraph in (part.strip() for part in text.splitlines()):
        if not paragraph:
            if current:
                chunks.append(current)
                current = ""
            continue

        pieces = textwrap.wrap(paragraph, width=max_chars, break_long_words=True)
        for piece in pieces:
            if current and len(current) + len(piece) + 1 > max_chars:
                chunks.append(current)
                current = piece
            else:
                current = f"{current} {piece}".strip()

    if current:
        chunks.append(current)
    return chunks


def load_documents(docs_dir: Path) -> tuple[list[str], list[dict[str, str]], list[str]]:
    """Load .txt and .md files and return chunk texts, metadata, and stable IDs."""
    if not docs_dir.is_dir():
        raise FileNotFoundError(f"Document folder does not exist: {display_path(docs_dir)}")

    paths = sorted(
        path for path in docs_dir.iterdir()
        if path.is_file() and path.suffix.lower() in {".txt", ".md"}
    )
    if not paths:
        raise FileNotFoundError(f"No .txt or .md documents found in {display_path(docs_dir)}")

    documents: list[str] = []
    metadatas: list[dict[str, str]] = []
    ids: list[str] = []

    for path in paths:
        text = path.read_text(encoding="utf-8").strip()
        for index, chunk in enumerate(chunk_text(text), start=1):
            chunk_id = f"{path.name}::chunk-{index:03d}"
            documents.append(chunk)
            metadatas.append({"filename": path.name, "chunk_id": chunk_id})
            ids.append(chunk_id)

    if not documents:
        raise ValueError(f"No text content found in {display_path(docs_dir)}")
    return documents, metadatas, ids


def create_index(
    docs_dir: Path, db_path: Path
) -> tuple[Any, Any, int]:
    """Embed the sample corpus and upsert it into a persistent cosine index."""
    import chromadb
    from sentence_transformers import SentenceTransformer

    documents, metadatas, ids = load_documents(docs_dir)
    model = SentenceTransformer(MODEL_NAME, device="cpu")
    embeddings = model.encode(
        documents,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).tolist()

    client = chromadb.PersistentClient(path=str(db_path))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    existing_ids = set(collection.get()["ids"])
    stale_ids = existing_ids.difference(ids)
    if stale_ids:
        collection.delete(ids=sorted(stale_ids))
    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )
    return collection, model, len(documents)


def retrieve(
    question: str,
    collection: Any,
    model: Any,
    threshold: float,
    top_k: int = DEFAULT_TOP_K,
) -> dict[str, Any]:
    """Return Top-k ranked passages and extract Top-1, or abstain below threshold."""
    if not question.strip():
        raise ValueError("Question cannot be empty or whitespace-only.")

    action_notice = detect_simulated_action(question)

    try:
        query_embedding = model.encode(
            [question],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0].tolist()
        result = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as exc:
        payload: dict[str, Any] = {
            "status": "STORE_ERROR",
            "error": f"{type(exc).__name__}: {exc}",
            "score": None,
            "candidates": [],
        }
        if action_notice:
            payload["action_notice"] = action_notice
        return payload

    result_ids = (result.get("ids") or [[]])[0]
    if not result_ids:
        payload = {"status": "NOT_FOUND", "score": None, "candidates": []}
        if action_notice:
            payload["action_notice"] = action_notice
        return payload

    docs_list = (result.get("documents") or [[]])[0]
    metas_list = (result.get("metadatas") or [[]])[0]
    dists_list = (result.get("distances") or [[]])[0]

    candidates: list[dict[str, Any]] = []
    for rank, chunk_key in enumerate(result_ids, start=1):
        meta = metas_list[rank - 1] if rank - 1 < len(metas_list) and metas_list[rank - 1] else {}
        doc_text = docs_list[rank - 1] if rank - 1 < len(docs_list) else ""
        dist = float(dists_list[rank - 1]) if rank - 1 < len(dists_list) else 1.0
        candidates.append(
            {
                "rank": rank,
                "filename": meta.get("filename", "unknown"),
                "chunk_id": meta.get("chunk_id", chunk_key),
                "score": round(1.0 - dist, 6),
                "excerpt": doc_text,
            }
        )

    top_candidate = candidates[0]
    top_score = top_candidate["score"]
    source = {
        "filename": top_candidate["filename"],
        "chunk_id": top_candidate["chunk_id"],
    }

    if top_score < threshold:
        payload = {
            "status": "ABSTAIN",
            "score": top_score,
            "candidate": source,
            "candidates": candidates,
        }
        if action_notice:
            payload["action_notice"] = action_notice
        return payload

    payload = {
        "status": "FOUND",
        "score": top_score,
        "answer": top_candidate["excerpt"],
        "source": source,
        "excerpt": top_candidate["excerpt"],
        "candidates": candidates,
    }
    if action_notice:
        payload["action_notice"] = action_notice
    return payload


def print_result(
    question: str, result: dict[str, Any], threshold: float, test_label: str | None = None
) -> None:
    """Print a consistent, screenshot-friendly result."""
    print(f"\n{test_label}" if test_label else "\n--- Result ---")
    print(f"Input: {question}")

    score = result.get("score")
    score_text = f"{score:.3f}" if score is not None else "N/A"
    print(f"Top-1 Similarity Score: {score_text} (threshold: {threshold:.2f})")

    status = result["status"]
    if test_label:
        status = f"{status} [{result['test_outcome']}]"
    print(f"Status: {status}")

    if result.get("action_notice"):
        print(f"Safety Gate: {result['action_notice']}")

    if result["status"] == "FOUND":
        print(f"Answer: {result['answer']}")
        source = result["source"]
        print(f"Primary Citation: {source['filename']} ({source['chunk_id']})")
    elif result["status"] == "ABSTAIN":
        print("Answer: Not found / insufficient supporting evidence.")
        candidate = result.get("candidate")
        if candidate:
            print(
                "Primary Citation: none accepted; closest candidate was "
                f"{candidate['filename']} ({candidate['chunk_id']})."
            )
        else:
            print("Primary Citation: none met the similarity threshold.")
    elif result["status"] == "NOT_FOUND":
        print("Answer: Not found / insufficient supporting evidence.")
        print("Primary Citation: none (the vector store returned no matching chunks).")
    else:
        print(f"Answer: Retrieval failed; no answer was generated. {result['error']}")
        print("Primary Citation: none (retrieval error).")
        if "validation_check" in result:
            print(f"Empty-input validation: {result['validation_check']}")
        if "simulated_action_check" in result:
            print(f"Simulated action approval gate: {result['simulated_action_check']}")

    candidates = result.get("candidates") or []
    if candidates:
        summary = ", ".join(
            f"#{c['rank']} {c['chunk_id']} ({c['score']:.3f})"
            for c in candidates
        )
        print(f"Top-{len(candidates)} Candidates: {summary}")
    if "multi_doc_note" in result:
        print(f"Multi-doc observation: {result['multi_doc_note']}")


class FailingCollection:
    """Test double that simulates an unavailable vector store."""

    def query(self, **_: Any) -> dict[str, Any]:
        raise RuntimeError("simulated vector-store unavailability")


def run_tests(
    collection: Any,
    model: Any,
    threshold: float,
    top_k: int = DEFAULT_TOP_K,
    eval_json_path: Path | None = None,
    chunk_count: int = 0,
) -> int:
    """Run 8 representative tests (normal, edge/limitation, and failure/resilience)."""
    normal_cases = [
        (
            "T1 - Direct factual lookup",
            "Which local database does the application use?",
            "architecture.md",
            "SQLite",
        ),
        (
            "T2 - Schedule lookup",
            "When are the final slides due?",
            "schedule.txt",
            "two days earlier",
        ),
        (
            "T3 - Semantic paraphrase",
            "Is the device energy efficient?",
            "hardware_notes.txt",
            "little power",
        ),
        (
            "T4 - Public Linux technical docs",
            "How do I check the status of a Linux background service?",
            "linux_cli_reference.md",
            "systemctl status",
        ),
    ]

    records: list[dict[str, Any]] = []
    passed = 0
    total = 8

    for label, question, expected_filename, expected_substring in normal_cases:
        result = retrieve(question, collection, model, threshold, top_k=top_k)
        success = (
            result["status"] == "FOUND"
            and result["source"]["filename"] == expected_filename
            and expected_substring in result.get("answer", "")
        )
        outcome = "PASS" if success else f"FAIL (expected {expected_filename} with '{expected_substring}')"
        result["test_outcome"] = outcome
        print_result(question, result, threshold, label)
        passed += int(success)
        records.append({
            "id": label.split(" - ")[0],
            "label": label,
            "category": "Normal",
            "input": question,
            "expected": f"FOUND from {expected_filename} containing '{expected_substring}'",
            "status": result["status"],
            "score": result["score"],
            "top_source": result.get("source", {}).get("chunk_id"),
            "candidates": [
                {"rank": c["rank"], "chunk_id": c["chunk_id"], "score": c["score"]}
                for c in result.get("candidates", [])
            ],
            "passed": success,
            "outcome": outcome,
        })

    # T5: Unanswerable out-of-corpus refusal
    t5_q = "What is the application's monthly operating cost?"
    t5_res = retrieve(t5_q, collection, model, threshold, top_k=top_k)
    t5_ok = t5_res["status"] == "ABSTAIN"
    t5_outcome = "PASS" if t5_ok else "FAIL (expected ABSTAIN; threshold accepted an unsupported match)"
    t5_res["test_outcome"] = t5_outcome
    print_result(t5_q, t5_res, threshold, "T5 - Out-of-corpus refusal")
    passed += int(t5_ok)
    records.append({
        "id": "T5",
        "label": "T5 - Out-of-corpus refusal",
        "category": "Edge (Refusal)",
        "input": t5_q,
        "expected": f"ABSTAIN (score < {threshold:.2f})",
        "status": t5_res["status"],
        "score": t5_res["score"],
        "top_source": (t5_res.get("candidate") or t5_res.get("source") or {}).get("chunk_id"),
        "candidates": [
            {"rank": c["rank"], "chunk_id": c["chunk_id"], "score": c["score"]}
            for c in t5_res.get("candidates", [])
        ],
        "passed": t5_ok,
        "outcome": t5_outcome,
    })

    # T6: Multi-document synthesis (tests Round 1 single-chunk extractive boundary)
    t6_q = "Which backend framework does JARVIS use and what voltage supply does its edge hardware require?"
    t6_res = retrieve(t6_q, collection, model, threshold, top_k=top_k)
    t6_ans = t6_res.get("answer", "")
    t6_top_files = [c["filename"] for c in t6_res.get("candidates", [])]
    both_in_topk = ("architecture.md" in t6_top_files) and ("hardware_notes.txt" in t6_top_files)
    t6_ok = (
        t6_res["status"] == "FOUND"
        and "FastAPI" in t6_ans
        and "3.3V" in t6_ans
    )
    t6_outcome = (
        "PASS"
        if t6_ok
        else "FAIL (single-chunk extractive baseline cannot synthesize FastAPI + 3.3V across 2 files)"
    )
    t6_res["test_outcome"] = t6_outcome
    t6_res["multi_doc_note"] = (
        f"Top-{top_k} files={t6_top_files}; both required files surfaced in Top-{top_k}: {both_in_topk}"
    )
    print_result(t6_q, t6_res, threshold, "T6 - Multi-document synthesis")
    passed += int(t6_ok)
    records.append({
        "id": "T6",
        "label": "T6 - Multi-document synthesis",
        "category": "Edge (Multi-doc limitation)",
        "input": t6_q,
        "expected": "FOUND answer containing both 'FastAPI' and '3.3V'",
        "status": t6_res["status"],
        "score": t6_res["score"],
        "top_source": (t6_res.get("source") or t6_res.get("candidate") or {}).get("chunk_id"),
        "both_sources_in_top_k": both_in_topk,
        "candidates": [
            {"rank": c["rank"], "chunk_id": c["chunk_id"], "score": c["score"]}
            for c in t6_res.get("candidates", [])
        ],
        "passed": t6_ok,
        "outcome": t6_outcome,
    })

    # T7: Near-topic in-domain unanswerable distractor
    t7_q = "What GPU model and VRAM size does JARVIS require for training?"
    t7_res = retrieve(t7_q, collection, model, threshold, top_k=top_k)
    t7_ok = t7_res["status"] == "ABSTAIN"
    t7_outcome = (
        "PASS"
        if t7_ok
        else "FAIL (false positive on near-topic distractor; score exceeded threshold)"
    )
    t7_res["test_outcome"] = t7_outcome
    print_result(t7_q, t7_res, threshold, "T7 - Near-topic unanswerable distractor")
    passed += int(t7_ok)
    records.append({
        "id": "T7",
        "label": "T7 - Near-topic unanswerable distractor",
        "category": "Edge (Distractor)",
        "input": t7_q,
        "expected": f"ABSTAIN (score < {threshold:.2f}; answer absent from corpus)",
        "status": t7_res["status"],
        "score": t7_res["score"],
        "top_source": (t7_res.get("candidate") or t7_res.get("source") or {}).get("chunk_id"),
        "candidates": [
            {"rank": c["rank"], "chunk_id": c["chunk_id"], "score": c["score"]}
            for c in t7_res.get("candidates", [])
        ],
        "passed": t7_ok,
        "outcome": t7_outcome,
    })

    # T8: Failure & safety resilience (unavailable store + empty input + simulated action gate)
    t8_q = "Test retrieval against an unavailable store."
    t8_res = retrieve(t8_q, FailingCollection(), model, threshold, top_k=top_k)
    try:
        retrieve("   ", FailingCollection(), model, threshold, top_k=top_k)
        validation_ok = False
    except ValueError:
        validation_ok = True

    action_check = retrieve(
        "Restart the FastAPI backend service",
        collection,
        model,
        threshold,
        top_k=top_k,
    )
    action_gate_ok = bool(action_check.get("action_notice"))
    t8_ok = (
        t8_res["status"] == "STORE_ERROR"
        and "simulated vector-store unavailability" in t8_res.get("error", "")
        and validation_ok
        and action_gate_ok
    )
    t8_outcome = "PASS" if t8_ok else "FAIL (resilience or safety gate check failed)"
    t8_res["test_outcome"] = t8_outcome
    t8_res["validation_check"] = "PASS" if validation_ok else "FAIL"
    t8_res["simulated_action_check"] = "PASS" if action_gate_ok else "FAIL"
    print_result(t8_q, t8_res, threshold, "T8 - Store failure, validation, and action gate")
    passed += int(t8_ok)
    records.append({
        "id": "T8",
        "label": "T8 - Store failure, validation, and action gate",
        "category": "Failure / Resilience",
        "input": f"{t8_q} | '   ' | 'Restart the FastAPI backend service'",
        "expected": "STORE_ERROR + ValueError on blank input + simulated action notice",
        "status": t8_res["status"],
        "score": None,
        "top_source": None,
        "validation_check": t8_res["validation_check"],
        "simulated_action_check": t8_res["simulated_action_check"],
        "passed": t8_ok,
        "outcome": t8_outcome,
    })

    print(f"\nTest summary: {passed}/{total} passed at threshold {threshold:.2f} (top_k={top_k}).")

    if eval_json_path is not None:
        eval_json_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "model": MODEL_NAME,
            "threshold": threshold,
            "top_k": top_k,
            "chunk_count": chunk_count,
            "passed": passed,
            "total": total,
            "results": records,
        }
        eval_json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Saved evaluation report to {display_path(eval_json_path)}.")

    return 0 if passed == total else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Local, extractive RAG over the synthetic and public-reference sample_docs corpus."
    )
    parser.add_argument(
        "--threshold",
        type=parse_threshold,
        default=DEFAULT_THRESHOLD,
        help=f"minimum cosine similarity in [0, 1] (default: {DEFAULT_THRESHOLD})",
    )
    parser.add_argument(
        "--top-k",
        type=parse_top_k,
        default=DEFAULT_TOP_K,
        help=f"number of ranked passages to retrieve (default: {DEFAULT_TOP_K})",
    )
    parser.add_argument(
        "--question",
        help="answer one question instead of starting interactive mode",
    )
    parser.add_argument(
        "--run-tests",
        action="store_true",
        help="run the 8-case evaluation suite (normal, edge/limitation, and failure checks)",
    )
    parser.add_argument(
        "--eval-json",
        type=Path,
        default=None,
        help="optional path to write structured evaluation results as JSON",
    )
    parser.add_argument(
        "--docs",
        type=Path,
        default=DEFAULT_DOCS_DIR,
        help="folder containing .txt and .md documents",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="local ChromaDB persistence folder",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.question is not None and not args.question.strip():
        parser.error("question cannot be empty or whitespace-only")

    try:
        collection, model, document_count = create_index(args.docs, args.db_path)
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: Could not initialize the local RAG index: {exc}", file=sys.stderr)
        if isinstance(exc, ImportError):
            print("Install dependencies with: python -m pip install -r requirements.txt", file=sys.stderr)
        return 1
    except Exception as exc:
        print(
            f"ERROR: Could not initialize the local RAG index: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1

    print(f"Indexed {document_count} chunks from {display_path(args.docs)}.")
    if args.run_tests:
        return run_tests(
            collection,
            model,
            args.threshold,
            top_k=args.top_k,
            eval_json_path=args.eval_json,
            chunk_count=document_count,
        )

    if args.question is not None:
        result = retrieve(args.question, collection, model, args.threshold, top_k=args.top_k)
        print_result(args.question, result, args.threshold)
        return 0 if result["status"] != "STORE_ERROR" else 1

    print("Ask about the sample documents. Enter 'quit' to exit.")
    while True:
        try:
            question = input("\nQuestion: ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if question.strip().lower() in {"quit", "exit"}:
            return 0
        try:
            result = retrieve(question, collection, model, args.threshold, top_k=args.top_k)
        except ValueError as exc:
            print(f"Validation error: {exc}")
            continue
        print_result(question, result, args.threshold)


if __name__ == "__main__":
    raise SystemExit(main())
