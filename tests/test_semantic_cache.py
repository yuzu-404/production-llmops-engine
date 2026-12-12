import time

from src.agent import backend
from src.cache import semantic_cache as cache

QUESTION = "How do I reset my password?"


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


def test_refresh(mock_api):
    result = backend.run(QUESTION, "unit", True)
    assert result["status"] == "BYPASS" and result["answer"] == "Fresh answer" and len(mock_api)==1


def test_dynamic(mock_api):
    for _ in range(2):
        assert backend.run("What is the time now?", "unit", False)["status"] == "BYPASS"
    assert len(mock_api)==2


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


def test_public_wording_and_private_bypass():
    from src.agent.tools import public_reset_question
    assert public_reset_question("Could you explain how I can reset my password?")
    for q in ("Reset my password for jane@example.org", "Reset my password today",
              "How do I reset my password for account 429?", "What time is it?"):
        assert not public_reset_question(q)
