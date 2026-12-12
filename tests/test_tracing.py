from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from src.agent import backend
from src.telemetry.tracing import provider

QUESTION = "How do I reset my password?"


def test_spans(mock_api):
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    response = backend.run(QUESTION, "unit", True)
    assert all(row["start_ms"] >= 0 and row["ms"] >= 0 for row in response["spans"])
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
    assert spans["LLM Generation"].attributes["llm.cost.total"] == response["cost"]
    assert spans["LLM Generation"].attributes["llm.token_count.prompt"] == 8
    assert spans["LLM Generation"].attributes["llm.token_count.completion"] == 4
