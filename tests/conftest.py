import time
from types import SimpleNamespace as Obj

import pytest
from src.agent import backend
from src.cache import semantic_cache as cache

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
