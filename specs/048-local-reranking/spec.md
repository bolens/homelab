# Local reranking

Provide an Infinity Docker deployment on CPU and register BAAI/bge-reranker-v2-m3 in LiteLLM with zero pricing.

- Infinity serves only on the internal AI network with a pinned image and model revision.
- Infinity authenticates rerank requests using a key stored in its Infisical project.
- A LiteLLM request ranks a relevant passage above distractors.
- Existing monitoring remains at the LiteLLM API liveness endpoint.
