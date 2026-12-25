"""FastAPI application entry point.

Run from the backend directory:
    uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import init_db
from app.routes.notes import router as notes_router
from app.routes.tasks import router as tasks_router
from app.routes.today import router as today_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="ProjectOS", version="0.1.0", lifespan=lifespan)

# The Vite dev server runs on a different localhost port, so the browser
# needs CORS when it talks to the API directly. The Vite proxy is the
# usual path in development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(today_router)
app.include_router(tasks_router)
app.include_router(notes_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
