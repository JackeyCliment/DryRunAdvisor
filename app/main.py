import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse

from app.api import create_api_router
from app.config import Settings
from app.model_adapter import LocalModelAdapter
from app.storage import SQLiteStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

settings = Settings.from_env()
app = FastAPI(title="DryRunAdvisor", version="0.1.0")
storage = SQLiteStorage(settings.db_url, enable_fts=settings.retrieval_enable_fts)
storage.initialize()
model_adapter = LocalModelAdapter(settings)
app.include_router(create_api_router(settings, storage, model_adapter))
ui_index = Path(__file__).resolve().parent / "ui" / "index.html"


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse(url="/ui")


@app.get("/ui")
def ui() -> FileResponse:
    return FileResponse(ui_index)


@app.get("/health")
def health() -> dict:
    return {
        "ok": True,
        "service": "DryRunAdvisor",
        "model_provider": settings.model_provider,
        "model_name": settings.model_name,
    }
