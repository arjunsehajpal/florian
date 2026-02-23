from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from florian.db.models import Mode, Phase, Status, TaskRecord, utc_now_iso


APPEND_ONLY_TABLES = [
    "task_events",
    "task_questions",
    "task_answers",
    "task_plans",
    "task_specs",
    "task_spec_approvals",
    "task_run_diffs",
    "task_policy_results",
    "task_integrations",
    "task_logs",
]


class SQLiteRepository:
    def __init__(self, db_path: Path, runtime_dir: Path) -> None:
        self.db_path = db_path
        self.runtime_dir = runtime_dir

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                  id TEXT PRIMARY KEY,
                  short_id TEXT UNIQUE NOT NULL,
                  intent TEXT NOT NULL,
                  mode TEXT NOT NULL,
                  phase TEXT NOT NULL,
                  status TEXT NOT NULL,
                  selected_executor TEXT NOT NULL,
                  selected_model TEXT,
                  target_branch TEXT NOT NULL,
                  worktree_path TEXT,
                  retry_count_current_phase INTEGER NOT NULL DEFAULT 0,
                  retry_count_total INTEGER NOT NULL DEFAULT 0,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS task_events (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  seq INTEGER NOT NULL,
                  type TEXT NOT NULL,
                  payload_json TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS task_questions (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  question TEXT NOT NULL,
                  asked_by TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS task_answers (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  question_id INTEGER NOT NULL,
                  answer TEXT NOT NULL,
                  answered_by TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id),
                  FOREIGN KEY(question_id) REFERENCES task_questions(id)
                );

                CREATE TABLE IF NOT EXISTS task_plans (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  version INTEGER NOT NULL,
                  path TEXT NOT NULL,
                  hash TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS task_specs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  version INTEGER NOT NULL,
                  path TEXT NOT NULL,
                  hash TEXT NOT NULL,
                  created_by_executor TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS task_spec_approvals (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  spec_version INTEGER NOT NULL,
                  actor TEXT NOT NULL,
                  approved INTEGER NOT NULL,
                  comment TEXT,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS task_runs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  phase TEXT NOT NULL,
                  attempt INTEGER NOT NULL,
                  executor TEXT NOT NULL,
                  executor_version TEXT,
                  provider TEXT,
                  model TEXT,
                  session_id TEXT,
                  command_json TEXT NOT NULL,
                  prompt_hash TEXT,
                  context_snapshot_id INTEGER,
                  status TEXT NOT NULL,
                  exit_code INTEGER,
                  started_at TEXT NOT NULL,
                  finished_at TEXT,
                  FOREIGN KEY(task_id) REFERENCES tasks(id)
                );

                CREATE TABLE IF NOT EXISTS task_run_diffs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_run_id INTEGER NOT NULL,
                  path TEXT NOT NULL,
                  hash TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_run_id) REFERENCES task_runs(id)
                );

                CREATE TABLE IF NOT EXISTS task_policy_results (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  task_run_id INTEGER NOT NULL,
                  version INTEGER NOT NULL,
                  blocked INTEGER NOT NULL,
                  report_json TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id),
                  FOREIGN KEY(task_run_id) REFERENCES task_runs(id)
                );

                CREATE TABLE IF NOT EXISTS task_integrations (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  task_run_id INTEGER NOT NULL,
                  task_branch TEXT NOT NULL,
                  target_branch TEXT NOT NULL,
                  squash_commit_sha TEXT NOT NULL,
                  message TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id),
                  FOREIGN KEY(task_run_id) REFERENCES task_runs(id)
                );

                CREATE TABLE IF NOT EXISTS task_logs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  task_id TEXT NOT NULL,
                  task_run_id INTEGER NOT NULL,
                  stream TEXT NOT NULL,
                  file_path TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(task_id) REFERENCES tasks(id),
                  FOREIGN KEY(task_run_id) REFERENCES task_runs(id)
                );
                """
            )

            for table in APPEND_ONLY_TABLES:
                conn.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_update BEFORE UPDATE ON {table} BEGIN SELECT RAISE(ABORT, 'append-only: update forbidden on {table}'); END;"
                )
                conn.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_delete BEFORE DELETE ON {table} BEGIN SELECT RAISE(ABORT, 'append-only: delete forbidden on {table}'); END;"
                )

    def _next_short_id(self, conn: sqlite3.Connection) -> str:
        row = conn.execute("SELECT MAX(CAST(short_id AS INTEGER)) AS max_id FROM tasks").fetchone()
        next_id = int(row["max_id"] or 0) + 1
        return f"{next_id:04d}"

    def _next_seq(self, conn: sqlite3.Connection, task_id: str) -> int:
        row = conn.execute("SELECT MAX(seq) AS max_seq FROM task_events WHERE task_id = ?", (task_id,)).fetchone()
        return int(row["max_seq"] or 0) + 1

    def append_event(self, task_id: str, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            seq = self._next_seq(conn, task_id)
            conn.execute(
                "INSERT INTO task_events(task_id, seq, type, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (task_id, seq, event_type, json.dumps(payload, sort_keys=True), now),
            )
        return {"task_id": task_id, "seq": seq, "type": event_type, "payload": payload, "created_at": now}

    def create_task(
        self,
        intent: str,
        mode: str,
        selected_executor: str,
        selected_model: str | None,
        target_branch: str,
    ) -> TaskRecord:
        now = utc_now_iso()
        with self._connect() as conn:
            short_id = self._next_short_id(conn)
            task_id = f"TASK-{short_id}"
            conn.execute(
                """
                INSERT INTO tasks(
                  id, short_id, intent, mode, phase, status,
                  selected_executor, selected_model, target_branch, worktree_path,
                  retry_count_current_phase, retry_count_total, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)
                """,
                (
                    task_id,
                    short_id,
                    intent,
                    mode,
                    Phase.SPECIFY,
                    Status.RUNNING,
                    selected_executor,
                    selected_model,
                    target_branch,
                    str(self.runtime_dir / "worktrees" / task_id),
                    now,
                    now,
                ),
            )
        self.append_event(task_id, "TASK_CREATED", {"phase": Phase.SPECIFY})
        return self.get_task(task_id)

    def get_task(self, task_id: str) -> TaskRecord:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(f"task not found: {task_id}")
        return TaskRecord(**dict(row))

    def list_tasks(self) -> list[TaskRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM tasks ORDER BY created_at DESC").fetchall()
        return [TaskRecord(**dict(row)) for row in rows]

    def update_task_mode(self, task_id: str, mode: str) -> TaskRecord:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute("UPDATE tasks SET mode = ?, updated_at = ? WHERE id = ?", (mode, now, task_id))
        self.append_event(task_id, "TASK_MODE_CHANGED", {"mode": mode})
        return self.get_task(task_id)

    def update_task_phase(self, task_id: str, phase: Phase, status: Status | None = None) -> TaskRecord:
        now = utc_now_iso()
        task = self.get_task(task_id)
        next_status = status or Status(task.status)
        with self._connect() as conn:
            conn.execute(
                "UPDATE tasks SET phase = ?, status = ?, updated_at = ? WHERE id = ?",
                (phase, next_status, now, task_id),
            )
        self.append_event(task_id, "TASK_PHASE_CHANGED", {"from": task.phase, "to": phase})
        return self.get_task(task_id)

    def add_question(self, task_id: str, question: str, asked_by: str = "agent") -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO task_questions(task_id, question, asked_by, created_at) VALUES (?, ?, ?, ?)",
                (task_id, question, asked_by, now),
            )
            qid = int(cursor.lastrowid)
        self.append_event(task_id, "TASK_QUESTION_ASKED", {"question_id": qid})
        return {"id": qid, "task_id": task_id, "question": question, "asked_by": asked_by, "created_at": now}

    def add_answer(self, task_id: str, question_id: int, answer: str, answered_by: str = "user") -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO task_answers(task_id, question_id, answer, answered_by, created_at) VALUES (?, ?, ?, ?, ?)",
                (task_id, question_id, answer, answered_by, now),
            )
            aid = int(cursor.lastrowid)
        self.append_event(task_id, "TASK_ANSWER_RECORDED", {"question_id": question_id, "answer_id": aid})
        return {
            "id": aid,
            "task_id": task_id,
            "question_id": question_id,
            "answer": answer,
            "answered_by": answered_by,
            "created_at": now,
        }

    def list_questions(self, task_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, task_id, question, asked_by, created_at FROM task_questions WHERE task_id = ? ORDER BY id ASC",
                (task_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_answers(self, task_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, task_id, question_id, answer, answered_by, created_at
                FROM task_answers
                WHERE task_id = ?
                ORDER BY id ASC
                """,
                (task_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def _write_versioned_markdown(self, task_id: str, kind: str, content: str) -> tuple[int, Path, str]:
        with self._connect() as conn:
            row = conn.execute(f"SELECT MAX(version) AS max_v FROM task_{kind}s WHERE task_id = ?", (task_id,)).fetchone()
            version = int(row["max_v"] or 0) + 1
        path = self.runtime_dir / "artifacts" / task_id / kind / f"v{version}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            raise FileExistsError(f"artifact already exists: {path}")
        path.write_text(content, encoding="utf-8")
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        return version, path, digest

    def create_plan_version(self, task_id: str, markdown: str) -> dict[str, Any]:
        version, path, digest = self._write_versioned_markdown(task_id, "plan", markdown)
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO task_plans(task_id, version, path, hash, created_at) VALUES (?, ?, ?, ?, ?)",
                (task_id, version, str(path), digest, now),
            )
            conn.execute(
                "UPDATE tasks SET retry_count_current_phase = 0, updated_at = ? WHERE id = ?",
                (now, task_id),
            )
        self.append_event(task_id, "TASK_PLAN_VERSION_CREATED", {"version": version, "path": str(path)})
        return {"task_id": task_id, "version": version, "path": str(path), "hash": digest, "created_at": now}

    def create_spec_version(self, task_id: str, markdown: str, created_by_executor: str) -> dict[str, Any]:
        version, path, digest = self._write_versioned_markdown(task_id, "spec", markdown)
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO task_specs(task_id, version, path, hash, created_by_executor, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (task_id, version, str(path), digest, created_by_executor, now),
            )
        self.append_event(task_id, "TASK_SPEC_VERSION_CREATED", {"version": version, "path": str(path)})
        return {
            "task_id": task_id,
            "version": version,
            "path": str(path),
            "hash": digest,
            "created_by_executor": created_by_executor,
            "created_at": now,
        }

    def approve_spec(self, task_id: str, spec_version: int, actor: str, approved: bool, comment: str | None = None) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO task_spec_approvals(task_id, spec_version, actor, approved, comment, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (task_id, spec_version, actor, int(approved), comment, now),
            )
            approval_id = int(cursor.lastrowid)
        self.append_event(task_id, "TASK_SPEC_APPROVED", {"spec_version": spec_version, "approved": approved, "approval_id": approval_id})
        return {
            "id": approval_id,
            "task_id": task_id,
            "spec_version": spec_version,
            "actor": actor,
            "approved": approved,
            "comment": comment,
            "created_at": now,
        }

    def latest_spec_version(self, task_id: str) -> int | None:
        with self._connect() as conn:
            row = conn.execute("SELECT MAX(version) AS max_v FROM task_specs WHERE task_id = ?", (task_id,)).fetchone()
        if row is None or row["max_v"] is None:
            return None
        return int(row["max_v"])

    def latest_plan(self, task_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, task_id, version, path, hash, created_at FROM task_plans WHERE task_id = ? ORDER BY version DESC LIMIT 1",
                (task_id,),
            ).fetchone()
        if row is None:
            return None
        return dict(row)

    def increment_retry(self, task_id: str) -> TaskRecord:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE tasks
                SET retry_count_current_phase = retry_count_current_phase + 1,
                    retry_count_total = retry_count_total + 1,
                    updated_at = ?
                WHERE id = ?
                """,
                (now, task_id),
            )
        task = self.get_task(task_id)
        self.append_event(
            task_id,
            "TASK_RETRY_INCREMENTED",
            {
                "retry_count_current_phase": task.retry_count_current_phase,
                "retry_count_total": task.retry_count_total,
            },
        )
        return task

    def list_events(self, task_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT task_id, seq, type, payload_json, created_at FROM task_events WHERE task_id = ? ORDER BY seq ASC",
                (task_id,),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            out.append(
                {
                    "task_id": row["task_id"],
                    "seq": row["seq"],
                    "type": row["type"],
                    "payload": json.loads(row["payload_json"]),
                    "created_at": row["created_at"],
                }
            )
        return out

    def start_task_run(
        self,
        task_id: str,
        phase: str,
        executor: str,
        model: str | None,
        command: list[str],
        prompt_hash: str | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        command_json = json.dumps(command)
        with self._connect() as conn:
            row = conn.execute("SELECT MAX(attempt) AS max_attempt FROM task_runs WHERE task_id = ? AND phase = ?", (task_id, phase)).fetchone()
            attempt = int(row["max_attempt"] or 0) + 1
            cursor = conn.execute(
                """
                INSERT INTO task_runs(
                  task_id, phase, attempt, executor, executor_version, provider, model, session_id,
                  command_json, prompt_hash, context_snapshot_id, status, exit_code, started_at, finished_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    phase,
                    attempt,
                    executor,
                    "unknown",
                    executor,
                    model,
                    None,
                    command_json,
                    prompt_hash,
                    None,
                    "running",
                    None,
                    now,
                    None,
                ),
            )
            run_id = int(cursor.lastrowid)
        self.append_event(task_id, "TASK_RUN_STARTED", {"run_id": run_id, "phase": phase, "attempt": attempt, "executor": executor})
        return {"id": run_id, "task_id": task_id, "phase": phase, "attempt": attempt, "started_at": now}

    def complete_task_run(self, task_id: str, run_id: int, status: str, exit_code: int | None, summary: str) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE task_runs SET status = ?, exit_code = ?, finished_at = ? WHERE id = ?",
                (status, exit_code, now, run_id),
            )
        self.append_event(
            task_id,
            "TASK_RUN_COMPLETED",
            {"run_id": run_id, "status": status, "exit_code": exit_code, "summary": summary},
        )
        return {"id": run_id, "status": status, "exit_code": exit_code, "finished_at": now}

    def append_task_log(self, task_id: str, run_id: int, stream: str, line: str) -> dict[str, Any]:
        log_path = self.runtime_dir / "logs" / task_id / f"run-{run_id}.{stream}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line)
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO task_logs(task_id, task_run_id, stream, file_path, created_at) VALUES (?, ?, ?, ?, ?)",
                (task_id, run_id, stream, str(log_path), now),
            )
        self.append_event(task_id, "TASK_RUN_LOG", {"run_id": run_id, "stream": stream, "line": line.rstrip("\n")})
        return {"task_id": task_id, "task_run_id": run_id, "stream": stream, "file_path": str(log_path), "created_at": now}

    def create_run_diff(self, task_id: str, run_id: int, diff_text: str) -> dict[str, Any]:
        path = self.runtime_dir / "artifacts" / task_id / "diff" / f"run-{run_id}.patch"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            raise FileExistsError(f"diff already exists for run {run_id}")
        path.write_text(diff_text, encoding="utf-8")
        digest = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO task_run_diffs(task_run_id, path, hash, created_at) VALUES (?, ?, ?, ?)",
                (run_id, str(path), digest, now),
            )
        self.append_event(task_id, "TASK_DIFF_CREATED", {"run_id": run_id, "path": str(path)})
        return {"task_run_id": run_id, "path": str(path), "hash": digest, "created_at": now}

    def create_policy_result(self, task_id: str, run_id: int, blocked: bool, report: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        report_json = json.dumps(report, sort_keys=True)
        with self._connect() as conn:
            row = conn.execute("SELECT MAX(version) AS max_v FROM task_policy_results WHERE task_id = ?", (task_id,)).fetchone()
            version = int(row["max_v"] or 0) + 1
            conn.execute(
                "INSERT INTO task_policy_results(task_id, task_run_id, version, blocked, report_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (task_id, run_id, version, int(blocked), report_json, now),
            )
        self.append_event(task_id, "TASK_POLICY_RESULT_CREATED", {"run_id": run_id, "version": version, "blocked": blocked})
        return {"task_id": task_id, "task_run_id": run_id, "version": version, "blocked": blocked, "report": report, "created_at": now}

    def list_policy_results(self, task_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, task_id, task_run_id, version, blocked, report_json, created_at
                FROM task_policy_results
                WHERE task_id = ?
                ORDER BY version ASC
                """,
                (task_id,),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            obj = dict(row)
            obj["report"] = json.loads(obj.pop("report_json"))
            obj["blocked"] = bool(obj["blocked"])
            out.append(obj)
        return out

    def latest_run_id(self, task_id: str) -> int | None:
        with self._connect() as conn:
            row = conn.execute("SELECT MAX(id) AS max_id FROM task_runs WHERE task_id = ?", (task_id,)).fetchone()
        if row is None or row["max_id"] is None:
            return None
        return int(row["max_id"])

    def create_integration_record(
        self,
        task_id: str,
        task_run_id: int,
        task_branch: str,
        target_branch: str,
        squash_commit_sha: str,
        message: str,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO task_integrations(
                  task_id, task_run_id, task_branch, target_branch, squash_commit_sha, message, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (task_id, task_run_id, task_branch, target_branch, squash_commit_sha, message, now),
            )
            integration_id = int(cursor.lastrowid)
        self.append_event(
            task_id,
            "TASK_INTEGRATION_COMPLETED",
            {
                "integration_id": integration_id,
                "task_run_id": task_run_id,
                "task_branch": task_branch,
                "target_branch": target_branch,
                "squash_commit_sha": squash_commit_sha,
            },
        )
        return {
            "id": integration_id,
            "task_id": task_id,
            "task_run_id": task_run_id,
            "task_branch": task_branch,
            "target_branch": target_branch,
            "squash_commit_sha": squash_commit_sha,
            "message": message,
            "created_at": now,
        }
