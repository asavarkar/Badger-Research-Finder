from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from brf.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Fail here, before serving any request, if a setting is missing.
    get_settings()
    yield


app = FastAPI(title="Badger Research Finder", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
