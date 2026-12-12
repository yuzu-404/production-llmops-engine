import hashlib
import os
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding
from redis import Redis
from redis.commands.search.field import VectorField
from redis.commands.search.index_definition import IndexDefinition, IndexType
from redis.commands.search.result import Result
from redis.commands.search.query import Query
from redis.exceptions import ResponseError

STATS = "ops:stats"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
# Isolate answers when the chat model or policy version changes.
namespace = hashlib.sha256((os.getenv("MODEL", "gpt-4o-mini") + ":" +
                            os.getenv("POLICY_VERSION", "1")).encode()).hexdigest()[:16]
INDEX = f"faq_idx_{namespace}"
PREFIX = f"faq:{namespace}:"
db = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"))
threshold = float(os.getenv("CACHE_THRESHOLD", "0.95"))


@lru_cache(maxsize=1)
def encoder():
    return TextEmbedding(model_name=MODEL, threads=2)


def embed(message):
    return np.asarray(next(iter(encoder().embed([message]))), dtype=np.float32).tobytes()


def initialize():
    field = VectorField("v", "HNSW", {"TYPE": "FLOAT32", "DIM": 384,
                        "DISTANCE_METRIC": "COSINE", "M": 16, "EF_CONSTRUCTION": 200})
    try:
        db.ft(INDEX).create_index([field], definition=IndexDefinition(
            prefix=[PREFIX], index_type=IndexType.HASH))
    except ResponseError as error:
        if "index already exists" not in str(error).lower():
            raise
    embed("warm up")


def lookup(vector):
    query = Query("*=>[KNN 1 @v $vec AS distance]").sort_by("distance").return_fields(
        "distance", "answer", "tokens", "cost", "elapsed").dialect(2)
    result = db.ft(INDEX).search(query, query_params={"vec": vector})
    if not isinstance(result, Result):
        raise TypeError("Expected Redis search results")
    docs = result.docs
    if not docs:
        return None, None
    doc = docs[0]
    score = 1 - float(doc.distance)
    return (doc if score >= threshold else None), score


def save(message, vector, answer, tokens, cost, elapsed):
    key = PREFIX + hashlib.sha256(message.encode()).hexdigest()
    with db.pipeline() as transaction:
        transaction.hset(key, mapping=dict(v=vector, answer=answer, tokens=tokens,
                                           cost=cost, elapsed=elapsed))
        transaction.expire(key, 86400)
        transaction.execute()
