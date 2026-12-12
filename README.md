# Production LLMOps Engine
A FastAPI operations assistant with a local embedding model, Redis semantic cache, and Phoenix tracing.

```mermaid
flowchart TD
  Client --> Proxy[Caddy HTTPS proxy]
  Proxy --> API[FastAPI]
  API --> Lookup[Public FAQ vector lookup]
  Lookup -->|Hit| Response
  Lookup -->|Miss| Tool
  API -->|Dynamic or personal| Tool
  Tool --> LLM[OpenAI]
  LLM -->|Eligible answer| Redis
  LLM --> Response
  Lookup <--> Redis
  API --> Export[Batch OTLP exporter]
  Export --> Phoenix
```

## Run
Use Python 3.11, uv, and Docker Compose v2. Run the numbered scripts in the companion kit in order. In the generated project, copy .env.example to .env if needed. Set OPENAI_API_KEY and both USD prices per million tokens for the selected MODEL. CACHE_THRESHOLD defaults to 0.95. POLICY_VERSION defaults to 1; increment it for a changed runbook. REDIS_URL defaults to redis://redis:6379/0. OTLP_ENDPOINT defaults to http://phoenix:6006/v1/traces. PHOENIX_PUBLIC_URL controls browser links. Keep secrets outside Git.
```sh
docker compose up --build -d --wait
curl -f http://localhost:8000/health
docker compose exec api python -m pytest -v tests
```
Open http://localhost:8000 and use http://localhost:6006 for traces. The builder installs locked dependencies with uv. The runtime copies the environment, sources, and tests and bakes in the embedding model as appuser. Redis and Phoenix persist data in separate volumes. Redis has no host port. Step 6 adds a Caddy HTTPS proxy on a cloud VM with separate app and Phoenix domains and demo credentials. Privately provide the instructor demo access. Stop the cloud VM or remove its resources when finished according to your hosting plan.

## Cache and tracing
FastEmbed runs MiniLM-L6-v2 locally. Each vector has 384 float32 components. Redis HNSW uses M=16 links and efConstruction=200 for building the graph. The nearest candidate is accepted when 1 minus cosine distance is at least CACHE_THRESHOLD. A similarity of 0.95 corresponds to a maximum distance of 0.05. Entries expire after 24 hours. The cache covers only approved public password-reset question variants. Arbitrary user text and time queries skip both reads and writes. Force refresh skips reads and replaces eligible answers. Expand the allowlist only for audited public content.
The UI reports server-side latency, model tokens, estimated model charges, and estimated savings against the original cached miss. Network round-trip time is separate. Phoenix receives the root and nested stages through batched OTLP. Open the trace after the batch arrives.

## Demo and QA
Use “How do I reset my password?” followed by “How can I reset my password?” and then force refresh. Record actual similarity and timing. The QA suite uses Redis and the real local embedding model, mocks the paid generator and calls the running API health endpoint. Test failures and timing above target require investigation. A previously warmed cache can make the first request a hit.
See ai_prompt_log.md for baseline review, model/policy index scoping, session identifier handling, and code diffs.
