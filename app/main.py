import os
import time
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool
from pydantic import BaseModel
import tracing

pool = ConnectionPool(
    os.environ["DATABASE_URL"],
    min_size=int(os.getenv("DB_POOL_MIN", "1")),
    max_size=int(os.getenv("DB_POOL_SIZE", "5")),
    open=False,
    timeout=0.5,
    check=ConnectionPool.check_connection,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open(wait=True, timeout=30)
    with pool.connection() as conn:
        # lock so that replicas do not create the table at the same time
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS orders ("
            "id SERIAL PRIMARY KEY, customer_id INT NOT NULL, "
            "amount NUMERIC(10,2) NOT NULL, created_at TIMESTAMPTZ DEFAULT now())"
        )
    yield
    pool.close()


app = FastAPI(title="orders-api", lifespan=lifespan)


@app.exception_handler(psycopg.OperationalError)
def database_down(request, exc):
    return JSONResponse(status_code=503, content={"detail": "database unavailable"})


class Order(BaseModel):
    customer_id: int
    amount: float


@app.get("/healthz")
def healthz():
    return {"status": "alive"}


@app.get("/readyz")
def readyz():
    # READY_CHECK_DB=true reproduces incident 3
    if os.getenv("READY_CHECK_DB") == "true":
        try:
            with pool.connection(timeout=1) as conn:
                conn.execute("SELECT 1")
        except Exception:
            raise HTTPException(503, "database unavailable")
    return {"status": "ready"}


@app.post("/orders", status_code=201)
def create_order(order: Order):
    with pool.connection() as conn:
        row = conn.execute(
            "INSERT INTO orders (customer_id, amount) VALUES (%s, %s) RETURNING id",
            (order.customer_id, order.amount),
        ).fetchone()
    return {"id": row[0]}


@app.get("/orders")
def list_orders(customer_id: int):
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT id, amount FROM orders WHERE customer_id = %s ORDER BY id DESC LIMIT 20",
            (customer_id,),
        ).fetchall()
    return [{"id": r[0], "amount": float(r[1])} for r in rows]


@app.get("/reports")
def report():
    # stands in for a slow export or payment call
    time.sleep(3)
    return {"status": "done"}


tracing.setup(app)
