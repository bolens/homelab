# Infinity

Infinity serves the [BGE reranker](https://huggingface.co/BAAI/bge-reranker-v2-m3) on CPU. It scores candidate passages against a query so a search or RAG client can choose which passages to use.

## Deploy

1. Run `./prepare-stack.sh` to prepare the environment file and ensure the internal `ai-backend` network exists.
2. Store a random URL-safe `INFINITY_API_KEY` of at least 32 characters in the Infinity Infisical project's `prod:/`.
3. With an authenticated Infisical CLI, run `python3 stage-infisical-key.py PROJECT_ID` to fetch that key into the private restart cache.
4. Run `docker compose run --rm download-model` to stage the pinned Hugging Face revision and verify its weights.
5. Run `docker compose up -d infinity`.

The download runs on a separate bridge. Infinity serves requests offline on `http://infinity:7997` for peers on `ai-backend`. The provider has no host ports or Caddy route. The named model cache can be reconstructed with the download command.

The ignored `.secrets/infisical.env` cache lets Infinity restart while Infisical is unavailable. The staging script preserves the current cache if it encounters a different value. Coordinate any key rotation across the cache, the Infinity container, and its LiteLLM deployment. See the [Infisical delivery guidance](../../documents/INFISICAL-DELIVERY.md).

## LiteLLM

Add the model in the database-backed catalog with its API key from the Infinity Infisical project. For a file-based proxy configuration, deliver that same key to the LiteLLM proxy as `INFINITY_API_KEY` and reference it as shown below.

```yaml
model_list:
  - model_name: bge-reranker-v2-m3
    litellm_params:
      model: infinity/BAAI/bge-reranker-v2-m3
      api_base: http://infinity:7997
      api_key: os.environ/INFINITY_API_KEY
      input_cost_per_token: 0
      output_cost_per_token: 0
    model_info:
      mode: rerank
      max_input_tokens: 8192
      input_cost_per_query: 0
      supported_endpoints: [/v1/rerank]
```

Call LiteLLM's `POST /v1/rerank` with the alias, a query, and candidate documents. Use a LiteLLM virtual key scoped for the client. Verify that a relevant document ranks above distractors before enabling this route in a client.

Keep existing LiteLLM API liveness monitoring. Infinity's `/health` endpoint is available for on-demand troubleshooting from the AI network.
