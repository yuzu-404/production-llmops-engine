import httpx

QUESTION = "How do I reset my password?"


def test_health():
    r = httpx.get("http://api:8000/health")
    assert r.status_code == 200 and r.json()["redis"] is True
