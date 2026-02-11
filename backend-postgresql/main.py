"""
PostgreSQL Backend — FastAPI
Endpoints: generate, bulk-insert, search, top50, benchmark
"""

import os
import time
from typing import Optional

import asyncpg
from faker import Faker
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ── App ──────────────────────────────────────────────────────
app = FastAPI(title="PG Benchmark API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

fake = Faker()

PG_DSN = (
    f"postgresql://{os.getenv('PG_USER', 'admin')}:"
    f"{os.getenv('PG_PASSWORD', 'admin123')}@"
    f"{os.getenv('PG_HOST', 'localhost')}:"
    f"{os.getenv('PG_PORT', '5432')}/"
    f"{os.getenv('PG_DB', 'benchmark')}"
)

pool: asyncpg.Pool | None = None


# ── Lifecycle ────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    global pool
    pool = await asyncpg.create_pool(PG_DSN, min_size=5, max_size=20)
    async with pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id   SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL
            );
            """
        )


@app.on_event("shutdown")
async def shutdown():
    if pool:
        await pool.close()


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
    """Bulk-insert products into PostgreSQL. Returns elapsed time (ms)."""
    records = [(p.name, p.description) for p in req.products]

    start = time.perf_counter()
    async with pool.acquire() as conn:
        await conn.executemany(
            "INSERT INTO products (name, description) VALUES ($1, $2)",
            records,
        )
    elapsed_ms = (time.perf_counter() - start) * 1000

    return {
        "engine": "postgresql",
        "inserted": len(records),
        "time_ms": round(elapsed_ms, 2),
    }


@app.get("/search")
async def search(q: str = Query(..., min_length=1)):
    """ILIKE search on name + description."""
    pattern = f"%{q}%"

    start = time.perf_counter()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT name, description
            FROM products
            WHERE name ILIKE $1 OR description ILIKE $1
            LIMIT 50
            """,
            pattern,
        )
    elapsed_ms = (time.perf_counter() - start) * 1000

    results = [{"name": r["name"], "description": r["description"]} for r in rows]
    return {
        "engine": "postgresql",
        "query": q,
        "total": len(results),
        "results": results,
        "time_ms": round(elapsed_ms, 2),
    }


@app.get("/top50")
async def top50():
    """Return the first 50 products."""
    start = time.perf_counter()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT name, description FROM products ORDER BY id LIMIT 50"
        )
    elapsed_ms = (time.perf_counter() - start) * 1000

    results = [{"name": r["name"], "description": r["description"]} for r in rows]
    return {
        "engine": "postgresql",
        "results": results,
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
    records = [(p["name"], p["description"]) for p in products]

    # ── Write ──
    w_start = time.perf_counter()
    async with pool.acquire() as conn:
        await conn.executemany(
            "INSERT INTO products (name, description) VALUES ($1, $2)",
            records,
        )
    write_ms = (time.perf_counter() - w_start) * 1000

    # ── Read ──
    query_term = fake.word()
    pattern = f"%{query_term}%"
    r_start = time.perf_counter()
    async with pool.acquire() as conn:
        await conn.fetch(
            """
            SELECT name, description
            FROM products
            WHERE name ILIKE $1 OR description ILIKE $1
            LIMIT 50
            """,
            pattern,
        )
    read_ms = (time.perf_counter() - r_start) * 1000

    return {
        "engine": "postgresql",
        "write": {"records": 1000, "time_ms": round(write_ms, 2)},
        "read": {"query": query_term, "time_ms": round(read_ms, 2)},
    }


@app.delete("/clear")
async def clear_table():
    """Delete all rows from the products table."""
    async with pool.acquire() as conn:
        await conn.execute("TRUNCATE TABLE products RESTART IDENTITY")
    return {"status": "cleared"}
