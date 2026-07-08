from typing import Optional

from fastapi import APIRouter, Header, HTTPException, status

from app.config import Settings
from app.model_adapter import LocalModelAdapter
from app.services import (
    build_deterministic_chat_response,
    enhance_chat_answer_with_model,
    generate_ai_summary_for_ingest,
)
from app.schemas import ChatQueryRequest, ChatQueryResponse, EvidenceItem, RunIngestRequest, RunIngestResponse
from app.storage import SQLiteStorage


def create_api_router(settings: Settings, storage: SQLiteStorage, model_adapter: LocalModelAdapter) -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["v1"])

    def _authorize(authorization: Optional[str]) -> None:
        if not settings.auth_enabled:
            return
        expected = f"Bearer {settings.api_token}"
        if authorization != expected:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "ok": False,
                    "error_code": "unauthorized",
                    "message": "Invalid or missing bearer token",
                },
            )

    @router.post("/runs/ingest", response_model=RunIngestResponse)
    def ingest_run(
        payload: RunIngestRequest,
        authorization: Optional[str] = Header(default=None),
    ) -> RunIngestResponse:
        _authorize(authorization)

        if settings.ingest_require_schema_version and payload.schema_version != "1.0":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "ok": False,
                    "error_code": "validation_failed",
                    "message": "Unsupported schema_version",
                    "details": ["schema_version must be 1.0"],
                },
            )

        payload_dict = payload.model_dump()

        ai_summary = generate_ai_summary_for_ingest(model_adapter, payload_dict)
        if ai_summary is None:
            ai_summary = {
                "headline": (
                    f"{payload.summary.failed} of {payload.summary.total_iterations} iterations failed"
                ),
                "confidence": "low",
                "advisory_only": True,
                "source": "deterministic_fallback",
            }

        ingested_run_id, stored_at = storage.save_run(payload_dict, ai_summary)

        return RunIngestResponse(
            ok=True,
            ingested_run_id=ingested_run_id,
            stored_at=stored_at,
            ai_summary=ai_summary,
            warnings=None,
        )

    @router.post("/chat/query", response_model=ChatQueryResponse)
    def chat_query(
        payload: ChatQueryRequest,
        authorization: Optional[str] = Header(default=None),
    ) -> ChatQueryResponse:
        _authorize(authorization)

        question = payload.question.strip()
        if not question:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "ok": False,
                    "error_code": "validation_failed",
                    "message": "question must be non-empty",
                },
            )

        deterministic_answer, confidence, evidence, metrics, retrieval_meta = (
            build_deterministic_chat_response(question, storage)
        )

        enhanced = enhance_chat_answer_with_model(
            model_adapter=model_adapter,
            question=question,
            deterministic_answer=deterministic_answer,
            retrieval_meta=retrieval_meta,
        )
        answer = enhanced if enhanced else deterministic_answer
        if enhanced:
            confidence = "medium" if confidence == "high" else confidence

        evidence_items = [EvidenceItem(**item) for item in evidence]
        storage.save_chat_query(question, answer, confidence, evidence, metrics)

        return ChatQueryResponse(
            answer=answer,
            confidence=confidence,
            evidence=evidence_items,
            metrics=metrics,
            warnings=None if enhanced else ["Model enhancement unavailable; returned retrieval-only answer"],
        )

    return router
