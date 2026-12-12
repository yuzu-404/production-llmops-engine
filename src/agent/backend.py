import hashlib
import os
import time

from openai import OpenAI

from src.agent.tools import public_reset_question, dispatch
from src.cache import semantic_cache as cache
from src.telemetry.tracing import stage, tracer


def run(message, session_id, force_refresh):
    start = time.perf_counter()
    rows = []
    eligible = public_reset_question(message)
    vector = score = hit = None
    with tracer.start_as_current_span("agent.run") as root:
        trace_id = format(root.get_span_context().trace_id, "032x")
        # Keep user-supplied identifiers out of exported telemetry.
        root.set_attribute("openinference.span.kind", "CHAIN")
        root.set_attribute("session.id", hashlib.sha256(session_id.encode()).hexdigest())
        root.set_attribute("input.value", message if eligible else "[private]")
        with stage("Semantic Cache Lookup", rows, start) as span:
            if eligible:
                with stage("Embedding Generation", rows, start):
                    vector = cache.embed(message)
                if not force_refresh:
                    hit, score = cache.lookup(vector)
            if score is not None:
                span.set_attribute("cache.similarity", score)
            status = "HIT" if hit else "BYPASS" if force_refresh or not eligible else "MISS"
            span.set_attribute("cache.status", status)
        root.set_attribute("cache.status", status)
        cost = saved = 0.0
        tokens = tokens_saved = 0
        if hit:
            answer = hit.answer
            saved = float(hit.cost)
            tokens_saved = int(hit.tokens)
        else:
            with stage("Tool Execution", rows, start) as span:
                name, result = dispatch(message)
                span.set_attribute("tool.name", name)
                span.set_attribute("tool.arguments", message if eligible else "[private]")
                span.set_attribute("tool.result", result)
            with stage("LLM Generation", rows, start) as span:
                model = os.getenv("MODEL", "gpt-4o-mini")
                rates = [float(os.environ[k]) for k in
                         ("INPUT_USD_PER_MILLION", "OUTPUT_USD_PER_MILLION")]
                reply = OpenAI(timeout=30, max_retries=1).chat.completions.create(
                    model=model, messages=[{"role": "system", "content": result},
                                           {"role": "user", "content": message}], max_tokens=180)
                answer = reply.choices[0].message.content or ""
                usage = reply.usage
                if usage is None:
                    raise RuntimeError("OpenAI response omitted token usage")
                tokens = usage.total_tokens
                cost = (rates[0]*usage.prompt_tokens + rates[1]*usage.completion_tokens)/1e6
                for key, value in {"openinference.span.kind": "LLM", "llm.provider": "openai", "llm.token_count.total": tokens, "llm.cost.total": cost, "llm.model_name": model, "llm.token_count.prompt": usage.prompt_tokens,
                                   "llm.token_count.completion": usage.completion_tokens,
                                   "cost.usd": cost}.items():
                    span.set_attribute(key, value)
            if eligible:
                cache.save(message, vector, answer, tokens, cost, (time.perf_counter()-start)*1000)
        ms = (time.perf_counter()-start)*1000
        with cache.db.pipeline() as p:
            p.hincrby(cache.STATS, "queries", 1)
            p.hincrby(cache.STATS, "hits", int(bool(hit)))
            p.hincrbyfloat(cache.STATS, "saved_usd", saved)
            p.hincrbyfloat(cache.STATS, "saved_seconds", max(0, float(hit.elapsed)-ms)/1000 if hit else 0)
            p.execute()
        return dict(answer=answer, status=status, similarity=score, tokens=tokens,
                    tokens_saved=tokens_saved, cost=cost, latency_ms=round((time.perf_counter()-start)*1000, 2),
                    trace_id=trace_id, spans=rows)
