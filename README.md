# Production LLMOps Engine
A FastAPI chat console with a Redis semantic cache and Phoenix tracing.
[Live console](https://api-production-a4eee7f1.up.railway.app/) · [Trace evidence](docs/phoenix-bypass.png)

```mermaid
flowchart TD
  Browser --> Edge[Railway HTTPS routing]
  Edge --> API[FastAPI container]
  API --> Guard{Public reset policy?}
  Guard -->|Yes| Vector[MiniLM embedding]
  Vector --> Lookup{Redis HNSW match?}
  Lookup -->|Hit| Answer[Return answer]
  Lookup -->|Miss| Tool[Tool dispatcher]
  Guard -->|Bypass| Tool
  Tool --> LLM[OpenAI generation]
  LLM --> Save{Cache eligible?}
  Save -->|Yes| Redis[Redis update with TTL]
  Redis --> Answer
  Save -->|No| Answer
  API --> Batch[Batch OTLP exporter]
  Batch --> Phoenix[Phoenix dashboard]
```

## Run locally
Install Docker Compose v2 and start Docker. Copy the template with
`cp -n .env.example .env`. Fill in the OpenAI key and input/output prices.
The API streams spans to the separate Phoenix service. On first setup,
sign in at localhost:6006, create a Phoenix API key, put it in .env and
run docker compose up -d api again. Keep local and Railway keys separate.

```bash
docker compose up --build -d --wait
url="http://$(docker compose port api 8000)"
curl -fsS "$url/health"
open "$url"     # macOS
docker compose exec -T api python -m pytest -p no:cacheprovider -v tests
```

The build stage installs uv.lock dependencies; the runtime runs as appuser
and warms the embedding model. API startup waits for healthy Redis and
Phoenix container startup. Redis has no published host port. Local API and
Phoenix ports bind to loopback. Redis and Phoenix have separate volumes.

## Settings
| Variable | Purpose |
|---|---|
| OPENAI_API_KEY / MODEL | Provider secret and chat model (gpt-4o-mini in the demo). |
| INPUT_USD_PER_MILLION / OUTPUT_USD_PER_MILLION | Per-million prompt/completion prices. The recorded demo used 0.15 and 0.60. Set current model prices in your environment. |
| REDIS_URL | Redis connection string, private inside Compose or Railway. |
| CACHE_THRESHOLD | Minimum similarity, default 0.95. |
| POLICY_VERSION | Cache namespace component. Change when the public policy changes; use a fresh value before recording a cold demo. |
| OTLP_ENDPOINT | Full Phoenix OTLP HTTP endpoint ending in /v1/traces. |
| PHOENIX_API_KEY | Key created on the destination Phoenix instance for export and project lookup. |
| PHOENIX_PUBLIC_URL | Browser-accessible Phoenix origin for exact trace links. |

## Railway deployment
1. From the repository root run `railway login`, then `railway init` for a new project or `railway link` for an existing one.
2. Add a service named redis using redis/redis-stack-server:latest with a volume at /data. Keep Redis private.
3. Add phoenix using arizephoenix/phoenix:version-23.0.0 with a volume at /var/lib/phoenix. Before initializing its database set PHOENIX_WORKING_DIR=/var/lib/phoenix/week10, PHOENIX_ENABLE_AUTH=true, a random PHOENIX_SECRET and a separate PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD. Expose port 6006, sign in and create a cloud API key.
4. Add an empty api service. Set the variables above in Railway. Use redis://redis.railway.internal:6379/0 and http://phoenix.railway.internal:6006/v1/traces. Set PHOENIX_PUBLIC_URL to the public Phoenix HTTPS origin and PORT to 8000.
5. Run `railway up --service api`, generate a domain targeting port 8000, and check /health. On an existing project use the same upload command for updates. Send a cold query, a paraphrase, then a force refresh; open each request's trace.

## Cache and QA
FastEmbed runs all-MiniLM-L6-v2 with 384 float32 components. HNSW uses M=16
for graph connectivity and efConstruction=200 for index-build search breadth.
Redis returns cosine distance. Similarity = 1 - distance. Accept scores at
or above 0.95. Entries expire after 24 hours. Cache eligibility uses generic
public password-reset vocabulary and intent; names, addresses, digits, temporal
and out-of-policy terms bypass shared storage. A qualifying question still
has to pass the independent vector threshold for a hit. Forced refresh skips
reads and updates eligible answers. The restricted domain is intentional.

The API reports server processing time. The inline waterfall shows offsets and
durations on a common time axis; nested times overlap. The Phoenix span records
model, prompt/completion counts and estimated USD. Counters in Redis accumulate
queries, hits and estimated savings compared with the original miss.

Earlier production run: MISS 4120.40 ms / 167 tokens; paraphrase HIT 24.14 ms /
0 tokens / similarity 0.9917; BYPASS 2234.63 ms / 137 tokens. The hit's lookup
span took about 14 ms. These are individual observations. The QA suite checks
the median warm workflow against 25 ms and uses isolated Redis data plus mocked
generation. See ai_prompt_log.md for the model/policy cache isolation and
session identifier fixes with before/after diffs.
