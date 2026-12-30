"""Read-only SQL guard and self-learning validated-query memory.

Synthesizes patterns from:
- Apache-2.0 `agno-agi/dash` (`dash/tools/save_query.py`, sha `6d86fca8e85b`):
  validated SELECT/WITH query knowledge persistence with data-quality notes.
- MIT `motherduckdb/mcp-server-motherduck` (`database.py`, sha `181ad176d099`):
  safe SQL escaping, row/char bounds, read-only enforcement.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

_COMMENT_LINE_RE = re.compile(r"--[^\n]*")
_COMMENT_BLOCK_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_FORBIDDEN_KEYWORDS_RE = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|detach|copy|export|import|pragma|install|load|call|truncate|grant|revoke)\b",
    re.IGNORECASE,
)


def quote_sql_string(value: str) -> str:
    """Escape a string literal safely for SQL/DuckDB."""
    return "'" + value.replace("'", "''") + "'"


def quote_sql_identifier(value: str) -> str:
    """Escape a column/table identifier safely for SQL/DuckDB."""
    return '"' + value.replace('"', '""') + '"'


def validate_read_only_sql(
    sql: str,
    *,
    max_rows: int = 1024,
    max_chars: int = 50000,
) -> dict[str, Any]:
    """Validate that SQL is a single read-only SELECT/WITH statement within bounds."""
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("Non-empty SQL string required.")
    if len(sql) > max_chars:
        raise ValueError(f"SQL exceeds max_chars bound ({max_chars}).")
    clean = sql.strip()
    if clean.endswith(";"):
        clean = clean[:-1].strip()
    stripped = _COMMENT_BLOCK_RE.sub(" ", _COMMENT_LINE_RE.sub(" ", clean))
    if ";" in stripped:
        raise ValueError("Multi-statement SQL is not allowed.")
    lower = stripped.lstrip().lower()
    if not (lower.startswith("select") or lower.startswith("with")):
        raise ValueError("Only read-only SELECT/WITH queries are allowed.")
    # Remove single-quoted string literals before keyword scanning.
    no_strings = re.sub(r"'(?:''|[^'])*'", "''", stripped)
    hit = _FORBIDDEN_KEYWORDS_RE.search(no_strings)
    if hit:
        raise ValueError(f"Forbidden SQL keyword in read-only mode: {hit.group(1).upper()}")
    return {
        "sql": clean,
        "sha256": hashlib.sha256(clean.encode("utf-8")).hexdigest(),
        "max_rows": max_rows,
        "max_chars": max_chars,
        "read_only": True,
    }


class ValidatedQueryMemory:
    """SHA-256 deduplicated persistent store of execution-verified read-only queries."""

    def __init__(self, path: Path | str):
        self.path = Path(path)

    def load_all(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return list(data) if isinstance(data, list) else []

    def save(
        self,
        *,
        name: str,
        question: str,
        sql: str,
        verified_by_execution: bool,
        summary: str | None = None,
        tables_used: list[str] | None = None,
        data_quality_notes: str | None = None,
    ) -> dict[str, Any]:
        """Persist a query only after successful execution and read-only validation."""
        if not verified_by_execution:
            raise ValueError("Query must be execution-verified before saving to memory.")
        if not name.strip() or not question.strip():
            raise ValueError("Query name and original question are required.")
        checked = validate_read_only_sql(sql)
        records = self.load_all()
        for existing in records:
            if existing.get("sql_sha256") == checked["sha256"]:
                return {"status": "ALREADY_EXISTS", "record": existing}
        record = {
            "type": "validated_query",
            "name": name.strip(),
            "question": question.strip(),
            "sql": checked["sql"],
            "sql_sha256": checked["sha256"],
            "summary": summary.strip() if summary else None,
            "tables_used": list(tables_used or []),
            "data_quality_notes": data_quality_notes.strip() if data_quality_notes else None,
            "verified_by_execution": True,
        }
        records.append(record)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
        return {"status": "SAVED", "record": record}

    def search(self, query_text: str, *, limit: int = 5) -> list[dict[str, Any]]:
        """Retrieve relevant previously validated queries by keyword overlap."""
        tokens = set(re.findall(r"[a-z0-9]+", query_text.lower()))
        if not tokens:
            return []
        scored = []
        for rec in self.load_all():
            blob = f"{rec.get('name','')} {rec.get('question','')} {rec.get('summary','')}".lower()
            rec_tokens = set(re.findall(r"[a-z0-9]+", blob))
            overlap = len(tokens & rec_tokens)
            if overlap > 0:
                scored.append((overlap, rec))
        scored.sort(key=lambda kv: (-kv[0], kv[1].get("name", "")))
        return [r for _, r in scored[:limit]]
