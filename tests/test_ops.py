import os
import time
from types import SimpleNamespace as Obj

import httpx
import pytest
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from src.agent import backend
from src.cache import semantic_cache as cache
from src.telemetry.tracing import provider

QUESTION = "How do I reset my password?"


@pytest.fixture(scope="module", autouse=True)
def qa_index():
    # Only a unique test namespace is indexed or cleaned up.
    import uuid
    old = cache.INDEX, cache.PREFIX, cache.STATS
    suffix = uuid.uuid4().hex
    cache.INDEX, cache.PREFIX = "qa_"+suffix, "qa:"+suffix+":"
    cache.STATS = "qa:stats:"+suffix
    cache.initialize()
    cache.save(QUESTION, cache.embed(QUESTION), "Saved answer", 12, 0.001, 100)
    for _ in range(100):
        if cache.lookup(cache.embed(QUESTION))[0]:
            break
        time.sleep(.05)
    yield
    cache.db.ft(cache.INDEX).dropindex(delete_documents=True)
    cache.db.delete(cache.STATS)
    cache.INDEX, cache.PREFIX, cache.STATS = old


def test_exact():
    hit, score = cache.lookup(cache.embed(QUESTION))
    assert score is not None
    assert hit and score > .99


def test_paraphrase():
    hit, score = cache.lookup(cache.embed("How can I reset my password?"))
    assert score is not None
    assert hit and score >= cache.threshold, f"Measured paraphrase similarity {score}"


def test_unrelated():
    hit, score = cache.lookup(cache.embed("How tall is Mount Everest?"))
    assert score is not None
    assert hit is None and score < .80


@pytest.fixture
def mock_api(monkeypatch):
    calls = []
    def create(**kwargs):
        calls.append(kwargs)
        return Obj(choices=[Obj(message=Obj(content="Fresh answer"))],
                   usage=Obj(prompt_tokens=8, completion_tokens=4, total_tokens=12))
    monkeypatch.setattr(backend, "OpenAI", lambda **kw: Obj(chat=Obj(completions=Obj(create=create))))
    for key in ("INPUT_USD_PER_MILLION", "OUTPUT_USD_PER_MILLION"):
        monkeypatch.setenv(key, "1")
    return calls


def test_refresh(mock_api):
    result = backend.run(QUESTION, "unit", True)
    assert result["status"] == "BYPASS" and result["answer"] == "Fresh answer" and len(mock_api)==1


def test_spans(mock_api):
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    backend.run(QUESTION, "unit", True)
    spans = {s.name: s for s in exporter.get_finished_spans()}
    root = spans["agent.run"]
    for name in ("Semantic Cache Lookup", "LLM Generation", "Tool Execution"):
        s = spans[name]
        assert s.parent is not None and root.context is not None
        assert s.end_time is not None and s.start_time is not None
        assert s.parent.span_id == root.context.span_id and s.end_time > s.start_time
    embedding_parent = spans["Embedding Generation"].parent
    lookup_context = spans["Semantic Cache Lookup"].context
    assert embedding_parent is not None and lookup_context is not None
    assert embedding_parent.span_id == lookup_context.span_id
    assert spans["LLM Generation"].attributes["llm.token_count.prompt"] == 8
    assert spans["LLM Generation"].attributes["llm.token_count.completion"] == 4


def test_dynamic(mock_api):
    for _ in range(2):
        assert backend.run("What is the time now?", "unit", False)["status"] == "BYPASS"
    assert len(mock_api)==2


def test_health():
    r = httpx.get("http://api:8000/health")
    assert r.status_code == 200 and r.json()["redis"] is True


def test_warm_hit_latency():
    import statistics
    durations = []
    for _ in range(10):
        start = time.perf_counter()
        result = backend.run(QUESTION, "qa-latency", False)
        durations.append((time.perf_counter() - start) * 1000)
        assert result["status"] == "HIT"
    median = statistics.median(durations)
    print(f"Warm server workflow median: {median:.2f} ms")
    assert median < 25, f"Warm workflow median {median:.2f} ms exceeds target"
