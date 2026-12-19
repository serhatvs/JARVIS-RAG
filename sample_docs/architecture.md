The application uses SQLite as its local database and FastAPI as its backend service.

JARVIS Knowledge Engine follows a five-stage modular Retrieval-Augmented Generation (RAG) architecture: (1) knowledge ingestion and paragraph-aware chunking, (2) local embedding generation using all-MiniLM-L6-v2, (3) persistent cosine vector indexing in ChromaDB, (4) Top-3 context construction with filename and chunk ID provenance, and (5) planned Round 2 grounded LLM generation.

All Round 1 retrieval operations are strictly read-only. Any consequential action requested by a user is simulated behind an explicit human approval gate and never executes real-world side effects.
