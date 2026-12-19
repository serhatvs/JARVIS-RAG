# RAG and Grounded Generation Reference Notes

Parametric vs. Non-Parametric Memory: Lewis et al. (2020) combine a pre-trained language model's parametric memory with a dense non-parametric vector index, improving factual accuracy and source provenance on knowledge-intensive tasks.

Sentence-BERT Cosine Embeddings: Reimers and Gurevych (2019) use siamese BERT networks to produce fixed-size sentence embeddings so semantic similarity can be computed in milliseconds using cosine similarity instead of costly cross-encoder pairs.

Hallucination Taxonomy: Ji et al. (2023) distinguish intrinsic hallucinations (contradicting retrieved source text) from extrinsic hallucinations (unverifiable claims not supported by the source). Grounded citations and abstention thresholds reduce both failure modes.
