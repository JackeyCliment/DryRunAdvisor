import json
import sqlite3
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4


class SQLiteStorage:
    def __init__(self, db_url: str, enable_fts: bool = True):
        self.db_path = self._resolve_db_path(db_url)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.enable_fts = enable_fts
        self.fts_ready = False

    @staticmethod
    def _resolve_db_path(db_url: str) -> Path:
        prefix = "sqlite:///"
        if not db_url.startswith(prefix):
            raise ValueError("Only sqlite:/// URLs are supported")
        raw_path = db_url[len(prefix):]
        if raw_path.startswith("/") and not raw_path.startswith("//"):
            return Path(raw_path).resolve()
        return Path(raw_path).resolve()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ingested_run_id TEXT NOT NULL UNIQUE,
                    source TEXT NOT NULL,
                    schema_version TEXT NOT NULL,
                    gate_verdict TEXT NOT NULL,
                    exit_code INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    duration_seconds REAL NOT NULL,
                    changed_files_count INTEGER NOT NULL,
                    selected_manifests_count INTEGER NOT NULL,
                    total_iterations INTEGER NOT NULL,
                    passed_iterations INTEGER NOT NULL,
                    failed_iterations INTEGER NOT NULL,
                    raw_payload_json TEXT NOT NULL,
                    ai_summary_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS run_iterations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ingested_run_id TEXT NOT NULL,
                    manifest_name TEXT,
                    resource_file TEXT,
                    build_status TEXT,
                    config_validation_status TEXT,
                    dry_run_status TEXT,
                    error_text TEXT,
                    raw_iteration_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (ingested_run_id) REFERENCES runs(ingested_run_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_queries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    confidence TEXT NOT NULL,
                    evidence_json TEXT,
                    metrics_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_runs_timestamp ON runs(timestamp)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_iter_manifest ON run_iterations(manifest_name)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_iter_run_id ON run_iterations(ingested_run_id)"
            )

            if self.enable_fts:
                try:
                    conn.execute(
                        """
                        CREATE VIRTUAL TABLE IF NOT EXISTS run_search USING fts5(
                            ingested_run_id UNINDEXED,
                            timestamp UNINDEXED,
                            manifest_name,
                            resource_file,
                            gate_verdict,
                            error_text,
                            status_text
                        )
                        """
                    )
                    self.fts_ready = True
                except sqlite3.OperationalError:
                    # SQLite might be compiled without FTS5. Keep service usable.
                    self.fts_ready = False

    def save_run(self, payload: Dict[str, Any], ai_summary: Optional[Any]) -> Tuple[str, str]:
        now = datetime.now(timezone.utc).isoformat()
        ingested_run_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:6]}"

        summary = payload.get("summary", {})
        manifests = payload.get("manifest_selection", {}).get("selected_manifests", [])
        iterations = payload.get("iterations", [])

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO runs (
                    ingested_run_id, source, schema_version, gate_verdict, exit_code,
                    timestamp, duration_seconds, changed_files_count, selected_manifests_count,
                    total_iterations, passed_iterations, failed_iterations,
                    raw_payload_json, ai_summary_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ingested_run_id,
                    str(payload.get("source", "unknown")),
                    str(payload.get("schema_version", "unknown")),
                    str(payload.get("gate_verdict", "UNKNOWN")),
                    int(payload.get("exit_code", 1)),
                    str(payload.get("timestamp", now)),
                    float(payload.get("duration_seconds", 0.0)),
                    len(payload.get("changed_files", [])),
                    len(manifests),
                    int(summary.get("total_iterations", 0)),
                    int(summary.get("passed", 0)),
                    int(summary.get("failed", 0)),
                    json.dumps(payload),
                    json.dumps(ai_summary) if ai_summary is not None else None,
                    now,
                ),
            )

            for iteration in iterations:
                build = iteration.get("build", {})
                config_validation = iteration.get("config_validation", {})
                dry_run = iteration.get("dry_run", {})
                error_text = (
                    build.get("error")
                    or config_validation.get("error")
                    or dry_run.get("error")
                )

                conn.execute(
                    """
                    INSERT INTO run_iterations (
                        ingested_run_id, manifest_name, resource_file,
                        build_status, config_validation_status, dry_run_status,
                        error_text, raw_iteration_json, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ingested_run_id,
                        iteration.get("manifest_name"),
                        iteration.get("resource_file"),
                        build.get("status"),
                        config_validation.get("status"),
                        dry_run.get("status"),
                        error_text,
                        json.dumps(iteration),
                        now,
                    ),
                )

                if self.fts_ready:
                    status_text = " ".join(
                        str(x)
                        for x in [
                            build.get("status", ""),
                            config_validation.get("status", ""),
                            dry_run.get("status", ""),
                        ]
                        if x is not None
                    )
                    conn.execute(
                        """
                        INSERT INTO run_search (
                            ingested_run_id, timestamp, manifest_name, resource_file,
                            gate_verdict, error_text, status_text
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ingested_run_id,
                            str(payload.get("timestamp", now)),
                            str(iteration.get("manifest_name") or ""),
                            str(iteration.get("resource_file") or ""),
                            str(payload.get("gate_verdict", "UNKNOWN")),
                            str(error_text or ""),
                            status_text,
                        ),
                    )

        return ingested_run_id, now

    def save_chat_query(
        self,
        question: str,
        answer: str,
        confidence: str,
        evidence: Optional[List[Dict[str, Any]]],
        metrics: Optional[Dict[str, Any]],
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_queries (
                    question, answer, confidence, evidence_json, metrics_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    question,
                    answer,
                    confidence,
                    json.dumps(evidence) if evidence is not None else None,
                    json.dumps(metrics) if metrics is not None else None,
                    now,
                ),
            )

    def get_runs_by_day(self, day_iso: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM runs
                WHERE substr(timestamp, 1, 10) = ?
                ORDER BY timestamp DESC
                """,
                (day_iso,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_recent_runs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM runs
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_failed_manifest_counts(self, day_iso: Optional[str] = None) -> List[Dict[str, Any]]:
        query = """
            SELECT i.manifest_name, COUNT(*) AS failed_iterations
            FROM run_iterations i
            JOIN runs r ON r.ingested_run_id = i.ingested_run_id
            WHERE (
                i.build_status = 'FAILURE'
                OR i.config_validation_status = 'FAILURE'
                OR i.dry_run_status = 'FAILURE'
            )
        """
        params: List[Any] = []
        if day_iso:
            query += " AND substr(r.timestamp, 1, 10) = ?"
            params.append(day_iso)
        query += " GROUP BY i.manifest_name ORDER BY failed_iterations DESC"

        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(r) for r in rows]

    def get_manifest_failures(self, manifest_name: str, day_iso: Optional[str] = None) -> List[Dict[str, Any]]:
        query = """
            SELECT
                r.ingested_run_id,
                r.timestamp,
                r.gate_verdict,
                i.manifest_name,
                i.resource_file,
                i.build_status,
                i.config_validation_status,
                i.dry_run_status,
                i.error_text
            FROM run_iterations i
            JOIN runs r ON r.ingested_run_id = i.ingested_run_id
            WHERE lower(i.manifest_name) = lower(?)
              AND (
                i.build_status = 'FAILURE'
                OR i.config_validation_status = 'FAILURE'
                OR i.dry_run_status = 'FAILURE'
              )
        """
        params: List[Any] = [manifest_name]
        if day_iso:
            query += " AND substr(r.timestamp, 1, 10) = ?"
            params.append(day_iso)
        query += " ORDER BY r.timestamp DESC"

        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def _tokenize_query(query: str) -> List[str]:
        tokens = [t for t in re.findall(r"[A-Za-z0-9_\-]+", query.lower()) if len(t) >= 2]
        stop_words = {
            "what", "happened", "today", "yesterday", "why", "did", "the", "and", "for", "with",
            "from", "this", "that", "which", "show", "give", "tell", "about", "dry", "run", "runs",
        }
        filtered = [t for t in tokens if t not in stop_words]
        return filtered[:6]

    def search_run_index(self, question: str, day_iso: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        if not self.fts_ready:
            return []

        tokens = self._tokenize_query(question)
        if not tokens:
            return []

        match_expr = " OR ".join(tokens)
        query = """
            SELECT
                ingested_run_id,
                timestamp,
                manifest_name,
                resource_file,
                gate_verdict,
                error_text,
                bm25(run_search) AS rank
            FROM run_search
            WHERE run_search MATCH ?
        """
        params: List[Any] = [match_expr]
        if day_iso:
            query += " AND substr(timestamp, 1, 10) = ?"
            params.append(day_iso)
        query += " ORDER BY rank LIMIT ?"
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
        return [dict(r) for r in rows]
