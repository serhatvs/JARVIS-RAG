"""Small local RAG demo using ChromaDB and sentence-transformers."""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path
from typing import Any


MODEL_NAME = "all-MiniLM-L6-v2"
COLLECTION_NAME = "jarvis_sample_docs"
DEFAULT_THRESHOLD = 0.40
CHUNK_SIZE = 500
DEFAULT_DOCS_DIR = Path(__file__).resolve().parent / "sample_docs"
DEFAULT_DB_PATH = Path(__file__).resolve().parent / ".chroma_db"


def parse_threshold(value: str) -> float:
    """Parse a cosine similarity threshold in the range [0, 1]."""
    try:
        threshold = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("threshold must be a number from 0 to 1") from exc
    if not 0.0 <= threshold <= 1.0:
        raise argparse.ArgumentTypeError("threshold must be between 0 and 1")
    return threshold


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
        raise FileNotFoundError(f"Document folder does not exist: {docs_dir}")

    paths = sorted(
        path for path in docs_dir.iterdir()
        if path.is_file() and path.suffix.lower() in {".txt", ".md"}
    )
    if not paths:
        raise FileNotFoundError(f"No .txt or .md documents found in {docs_dir}")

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
        raise ValueError(f"No text content found in {docs_dir}")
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
    question: str, collection: Any, model: Any, threshold: float
) -> dict[str, Any]:
    """Return the closest passage, or abstain when it misses the threshold."""
    if not question.strip():
        raise ValueError("Question cannot be empty or whitespace-only.")

    try:
        query_embedding = model.encode(
            [question],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0].tolist()
        result = collection.query(
            query_embeddings=[query_embedding],
            n_results=1,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as exc:
        return {
            "status": "STORE_ERROR",
            "error": f"{type(exc).__name__}: {exc}",
            "score": None,
        }

    result_ids = result.get("ids") or [[]]
    if not result_ids or not result_ids[0]:
        return {"status": "NOT_FOUND", "score": None}

    document = (result.get("documents") or [[]])[0][0]
    metadata = (result.get("metadatas") or [[]])[0][0] or {}
    distance = (result.get("distances") or [[]])[0][0]
    score = 1.0 - float(distance)
    source = {
        "filename": metadata.get("filename", "unknown"),
        "chunk_id": metadata.get("chunk_id", result_ids[0][0]),
    }

    if score < threshold:
        return {
            "status": "ABSTAIN",
            "score": score,
            "candidate": source,
        }

    return {
        "status": "FOUND",
        "score": score,
        "answer": document,
        "source": source,
        "excerpt": document,
    }


def print_result(
    question: str, result: dict[str, Any], threshold: float, test_label: str | None = None
) -> None:
    """Print a consistent, screenshot-friendly result."""
    print(f"\n{test_label}" if test_label else "\n--- Result ---")
    print(f"Input: {question}")

    score = result.get("score")
    score_text = f"{score:.3f}" if score is not None else "N/A"
    print(f"Similarity Score: {score_text} (threshold: {threshold:.2f})")

    status = result["status"]
    if test_label:
        status = f"{status} [{result['test_outcome']}]"
    print(f"Status: {status}")

    if result["status"] == "FOUND":
        print(f"Answer: {result['answer']}")
        source = result["source"]
        print(f"Source: {source['filename']}")
        print(f"Chunk ID: {source['chunk_id']}")
        print(f"Supporting excerpt: \"{result['excerpt']}\"")
    elif result["status"] == "ABSTAIN":
        print("Answer: Not found / insufficient supporting evidence.")
        candidate = result.get("candidate")
        if candidate:
            print(
                "Source: none accepted; closest candidate was "
                f"{candidate['filename']} ({candidate['chunk_id']})."
            )
        else:
            print("Source: none met the similarity threshold.")
    elif result["status"] == "NOT_FOUND":
        print("Answer: Not found / insufficient supporting evidence.")
        print("Source: none (the vector store returned no matching chunks).")
    else:
        print(f"Answer: Retrieval failed; no answer was generated. {result['error']}")
        print("Source: none (retrieval error).")
        if "validation_check" in result:
            print(f"AC5 empty-input validation: {result['validation_check']}")


class FailingCollection:
    """Test double that simulates an unavailable vector store."""

    def query(self, **_: Any) -> dict[str, Any]:
        raise RuntimeError("simulated vector-store unavailability")


def run_tests(collection: Any, model: Any, threshold: float) -> int:
    """Run three retrieval checks, an abstention check, and a store-failure check."""
    cases = [
        (
            "T1 - Direct retrieval",
            "Which local database does the application use?",
            "architecture.md",
        ),
        (
            "T2 - Source retrieval",
            "When are the final slides due?",
            "schedule.txt",
        ),
        (
            "T3 - Semantic retrieval",
            "Is the device energy efficient?",
            "hardware_notes.txt",
        ),
    ]
    passed = 0
    total = 5

    for label, question, expected_filename in cases:
        result = retrieve(question, collection, model, threshold)
        success = (
            result["status"] == "FOUND"
            and result["source"]["filename"] == expected_filename
        )
        result["test_outcome"] = "PASS" if success else f"FAIL (expected {expected_filename})"
        print_result(question, result, threshold, label)
        passed += int(success)

    unsupported_question = "What is the application's monthly operating cost?"
    unsupported = retrieve(unsupported_question, collection, model, threshold)
    success = unsupported["status"] == "ABSTAIN"
    unsupported["test_outcome"] = (
        "PASS" if success else "FAIL (expected abstention; lower threshold accepted a result)"
    )
    print_result(unsupported_question, unsupported, threshold, "T4 - Insufficient evidence")
    passed += int(success)

    failure_question = "Test retrieval against an unavailable store."
    failure = retrieve(failure_question, FailingCollection(), model, threshold)
    try:
        retrieve("   ", FailingCollection(), model, threshold)
        validation_passed = False
    except ValueError:
        validation_passed = True
    success = (
        failure["status"] == "STORE_ERROR"
        and "simulated vector-store unavailability" in failure.get("error", "")
        and validation_passed
    )
    failure["test_outcome"] = "PASS" if success else "FAIL (expected a reported store error)"
    failure["validation_check"] = "PASS" if validation_passed else "FAIL"
    print_result(failure_question, failure, threshold, "T5 - Store failure")
    passed += int(success)

    print(f"\nTest summary: {passed}/{total} passed at threshold {threshold:.2f}.")
    return 0 if passed == total else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Local, extractive RAG over the synthetic sample_docs corpus."
    )
    parser.add_argument(
        "--threshold",
        type=parse_threshold,
        default=DEFAULT_THRESHOLD,
        help=f"minimum cosine similarity in [0, 1] (default: {DEFAULT_THRESHOLD})",
    )
    parser.add_argument(
        "--question",
        help="answer one question instead of starting interactive mode",
    )
    parser.add_argument(
        "--run-tests",
        action="store_true",
        help="run five retrieval, abstention, validation, and store-failure checks",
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

    print(f"Indexed {document_count} chunks from {args.docs}.")
    if args.run_tests:
        return run_tests(collection, model, args.threshold)

    if args.question is not None:
        result = retrieve(args.question, collection, model, args.threshold)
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
            result = retrieve(question, collection, model, args.threshold)
        except ValueError as exc:
            print(f"Validation error: {exc}")
            continue
        print_result(question, result, args.threshold)


if __name__ == "__main__":
    raise SystemExit(main())
