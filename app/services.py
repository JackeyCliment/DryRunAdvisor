import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.model_adapter import LocalModelAdapter
from app.storage import SQLiteStorage


def _utc_day(offset_days: int = 0) -> str:
    day = datetime.now(timezone.utc).date() + timedelta(days=offset_days)
    return day.isoformat()


def _extract_manifest_from_question(question: str) -> Optional[str]:
    # Example: "why did RVDC fail yesterday"
    match = re.search(r"why\s+did\s+([A-Za-z0-9_\-]+)\s+fail", question, re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def build_deterministic_chat_response(
    question: str,
    storage: SQLiteStorage,
) -> Tuple[str, str, List[Dict[str, Any]], Optional[Dict[str, Any]], Dict[str, Any]]:
    question_lower = question.lower()
    day_filter: Optional[str] = None

    if "today" in question_lower:
        day_filter = _utc_day(0)
    elif "yesterday" in question_lower:
        day_filter = _utc_day(-1)

    if "which manifests failed" in question_lower:
        failed_counts = storage.get_failed_manifest_counts(day_filter)
        top = failed_counts[:10]
        if not top:
            answer = "No failed manifests were found for the selected period."
            return answer, "high", [], {"failed_manifests": 0}, {"mode": "failed_manifest_counts", "day_filter": day_filter}

        lines = [f"{item['manifest_name']}: {item['failed_iterations']} failures" for item in top]
        answer = "Failed manifests:\n" + "\n".join(lines)
        evidence = [
            {
                "run_id": None,
                "manifest": item.get("manifest_name"),
                "verdict": "FAIL",
            }
            for item in top
        ]
        return (
            answer,
            "high",
            evidence,
            {"failed_manifests": len(top)},
            {"mode": "failed_manifest_counts", "day_filter": day_filter},
        )

    manifest = _extract_manifest_from_question(question)
    if manifest is not None:
        failures = storage.get_manifest_failures(manifest, day_filter)
        if not failures:
            answer = f"No failure records found for manifest {manifest}."
            return answer, "medium", [], {"matches": 0}, {"mode": "manifest_failure_detail", "manifest": manifest, "day_filter": day_filter}

        top = failures[:5]
        evidence = [
            {
                "run_id": row.get("ingested_run_id"),
                "manifest": row.get("manifest_name"),
                "verdict": row.get("gate_verdict"),
            }
            for row in top
        ]
        first = top[0]
        reason = first.get("error_text") or "No explicit error text in iteration data"
        answer = (
            f"Most recent failure for {manifest} was at {first.get('timestamp')}. "
            f"Likely cause: {reason}"
        )
        return (
            answer,
            "medium",
            evidence,
            {"matches": len(failures)},
            {"mode": "manifest_failure_detail", "manifest": manifest, "day_filter": day_filter},
        )

    # Fallback retrieval for broader phrasing. This remains deterministic because
    # it is still based on indexed run facts from SQLite.
    fts_matches = storage.search_run_index(question, day_iso=day_filter, limit=8)
    if fts_matches:
        top = fts_matches[:5]
        evidence = [
            {
                "run_id": row.get("ingested_run_id"),
                "manifest": row.get("manifest_name"),
                "verdict": row.get("gate_verdict"),
            }
            for row in top
        ]
        first = top[0]
        manifest_name = first.get("manifest_name") or "unknown manifest"
        ts = first.get("timestamp")
        reason = first.get("error_text") or "no explicit error text"
        answer = (
            f"I found {len(fts_matches)} related records. Most relevant: {manifest_name} at {ts}. "
            f"Observed detail: {reason}"
        )
        return (
            answer,
            "medium",
            evidence,
            {"matched_records": len(fts_matches)},
            {"mode": "fts_fallback", "day_filter": day_filter},
        )

    runs = storage.get_runs_by_day(day_filter) if day_filter else storage.get_recent_runs(limit=50)
    if not runs:
        answer = "No dry-run data available yet."
        return answer, "high", [], {"total_runs": 0}, {"mode": "overview", "day_filter": day_filter}

    total = len(runs)
    passed = sum(1 for r in runs if str(r.get("gate_verdict", "")).upper() == "PASS")
    failed = sum(1 for r in runs if str(r.get("gate_verdict", "")).upper() == "FAIL")

    answer = f"There were {total} dry-runs: {passed} PASS and {failed} FAIL."
    evidence = [
        {
            "run_id": r.get("ingested_run_id"),
            "manifest": None,
            "verdict": r.get("gate_verdict"),
        }
        for r in runs[:10]
    ]
    return (
        answer,
        "high",
        evidence,
        {"total_runs": total, "passed": passed, "failed": failed},
        {"mode": "overview", "day_filter": day_filter},
    )


def generate_ai_summary_for_ingest(
    model_adapter: LocalModelAdapter,
    payload: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    summary = payload.get("summary", {})
    error_categories = payload.get("error_categories", [])
    changed_file_types = payload.get("changed_file_types", [])
    analysis_request = payload.get("analysis_request", {})
    
    system_prompt = (
        "You are an internal DryRunAdvisor assistant. "
        "Respond with one concise JSON object using keys headline, why, next_actions, confidence. "
        "Focus on specific error patterns and code changes, not generic recommendations. "
        "If error_categories are provided, prioritize explaining those specific error types."
    )
    
    # Build rich context for AI analysis
    context_parts = [
        f"gate_verdict={payload.get('gate_verdict')}",
        f"total_iterations={summary.get('total_iterations')}",
        f"passed={summary.get('passed')}",
        f"failed={summary.get('failed')}",
    ]
    
    if error_categories:
        context_parts.append(f"error_categories={','.join(error_categories)}")
    if changed_file_types:
        context_parts.append(f"changed_file_types={','.join(changed_file_types)}")
    if analysis_request:
        context_parts.append(f"analysis_hints={analysis_request}")
    
    user_prompt = (
        "Create advisory summary for this dry-run payload. "
        + " ".join(context_parts)
    )

    generated = model_adapter.generate_text(system_prompt, user_prompt)
    if not generated:
        return None

    # Best-effort parse JSON; if not parseable, return text wrapper.
    try:
        import json

        parsed = json.loads(generated)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    return {
        "headline": generated[:160],
        "confidence": "low",
        "advisory_only": True,
    }


def enhance_chat_answer_with_model(
    model_adapter: LocalModelAdapter,
    question: str,
    deterministic_answer: str,
    retrieval_meta: Dict[str, Any],
) -> Optional[str]:
    system_prompt = (
        "You are DryRunAdvisor. Keep answers short, factual, advisory-only, and do not invent evidence."
    )
    user_prompt = (
        f"Question: {question}\n"
        f"Retrieved mode: {retrieval_meta.get('mode')}\n"
        f"Deterministic answer: {deterministic_answer}\n"
        "Rewrite into a clearer operator-facing answer while preserving facts."
    )
    return model_adapter.generate_text(system_prompt, user_prompt)
