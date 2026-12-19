# JARVIS Knowledge Engine — Synthetic Module Specifications

Ingestion Module: Imports UTF-8 .txt and .md documents, splits text into paragraph-aware chunks up to 500 characters, and assigns deterministic chunk identifiers for reproducible indexing.

Vector Index Module: Stores normalized 384-dimensional sentence embeddings in a local persistent ChromaDB cosine collection and returns Top-3 ranked candidate passages with similarity scores.

Abstention and Threshold Gate: Evaluates the Top-1 cosine similarity against a configurable threshold (default 0.40). Queries below the threshold trigger safe refusal ("Not found / insufficient supporting evidence") rather than unsupported answers.

Planned Grounded Generator (Round 2): Will pass Top-3 verified excerpts to a local language model (e.g., via Ollama) to synthesize concise answers with inline source citations.

Simulated Action Approval Gate: Queries requesting operational actions (such as restarting services, deleting files, or executing commands) are flagged as simulated only and require explicit human approval before any state change could occur.
