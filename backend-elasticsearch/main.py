"""
Elasticsearch Backend — FastAPI
Endpoints: generate, bulk-insert, search, top50, benchmark
"""

import os
import time
import uuid
from typing import Optional

from elasticsearch import Elasticsearch, helpers
from faker import Faker
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ── App ──────────────────────────────────────────────────────
app = FastAPI(title="ES Benchmark API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

fake = Faker()

ES_HOST = os.getenv("ES_HOST", "http://localhost:9200")
INDEX = "products"

es: Elasticsearch | None = None


# ── Lifecycle ────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    global es
    es = Elasticsearch(ES_HOST)
    # Create index with mapping if not exists
    if not es.indices.exists(index=INDEX):
        es.indices.create(
            index=INDEX,
            body={
                "settings": {"number_of_shards": 1, "number_of_replicas": 0},
                "mappings": {
                    "properties": {
                        "name": {"type": "text"},
                        "description": {"type": "text"},
                    }
                },
            },
        )


# ── Models ───────────────────────────────────────────────────
class Product(BaseModel):
    name: str
    description: str


class GenerateRequest(BaseModel):
    count: int = 100


class BulkInsertRequest(BaseModel):
    products: list[Product]


# ── Helpers ──────────────────────────────────────────────────
def generate_products(count: int) -> list[dict]:
    return [
        {"name": fake.catch_phrase(), "description": fake.paragraph(nb_sentences=3)}
        for _ in range(count)
    ]


# ── Endpoints ────────────────────────────────────────────────
@app.post("/generate")
async def generate_data(req: GenerateRequest):
    """Generate fake product data (does NOT insert)."""
    products = generate_products(req.count)
    return {"count": len(products), "products": products}


@app.post("/bulk-insert")
async def bulk_insert(req: BulkInsertRequest):
    """Bulk-index products into Elasticsearch. Returns elapsed time (ms)."""
    actions = [
        {
            "_index": INDEX,
            "_id": str(uuid.uuid4()),
            "_source": p.model_dump(),
        }
        for p in req.products
    ]

    start = time.perf_counter()
    helpers.bulk(es, actions, refresh="wait_for")
    elapsed_ms = (time.perf_counter() - start) * 1000

    return {
        "engine": "elasticsearch",
        "inserted": len(actions),
        "time_ms": round(elapsed_ms, 2),
    }


@app.get("/search")
async def search(q: str = Query(..., min_length=1)):
    """Full-text search on name + description."""
    start = time.perf_counter()
    resp = es.search(
        index=INDEX,
        body={
            "query": {
                "multi_match": {
                    "query": q,
                    "fields": ["name", "description"],
                }
            },
            "size": 50,
        },
    )
    elapsed_ms = (time.perf_counter() - start) * 1000

    hits = [h["_source"] for h in resp["hits"]["hits"]]
    return {
        "engine": "elasticsearch",
        "query": q,
        "total": resp["hits"]["total"]["value"],
        "results": hits,
        "time_ms": round(elapsed_ms, 2),
    }


@app.get("/top50")
async def top50():
    """Return the first 50 products."""
    start = time.perf_counter()
    resp = es.search(index=INDEX, body={"query": {"match_all": {}}, "size": 50})
    elapsed_ms = (time.perf_counter() - start) * 1000

    hits = [h["_source"] for h in resp["hits"]["hits"]]
    return {
        "engine": "elasticsearch",
        "results": hits,
        "time_ms": round(elapsed_ms, 2),
    }


@app.get("/benchmark")
async def benchmark():
    """
    Run a self-contained benchmark:
      1. Generate 1 000 products
      2. Bulk-insert → measure write time
      3. Search a random term → measure read time
    """
    products = generate_products(1000)

    # ── Write ──
    actions = [
        {"_index": INDEX, "_id": str(uuid.uuid4()), "_source": p} for p in products
    ]
    w_start = time.perf_counter()
    helpers.bulk(es, actions, refresh="wait_for")
    write_ms = (time.perf_counter() - w_start) * 1000

    # ── Read ──
    query_term = fake.word()
    r_start = time.perf_counter()
    es.search(
        index=INDEX,
        body={"query": {"multi_match": {"query": query_term, "fields": ["name", "description"]}}, "size": 50},
    )
    read_ms = (time.perf_counter() - r_start) * 1000

    return {
        "engine": "elasticsearch",
        "write": {"records": 1000, "time_ms": round(write_ms, 2)},
        "read": {"query": query_term, "time_ms": round(read_ms, 2)},
    }


@app.delete("/clear")
async def clear_index():
    """Delete all documents in the products index."""
    if es.indices.exists(index=INDEX):
        es.delete_by_query(
            index=INDEX,
            body={"query": {"match_all": {}}},
            refresh=True,
        )
    return {"status": "cleared"}
