from __future__ import annotations

import re


FORBIDDEN_SQL_PATTERNS = [
    r"\bINSERT\b",
    r"\bUPDATE\b",
    r"\bDELETE\b",
    r"\bMERGE\b",
    r"\bDROP\b",
    r"\bALTER\b",
    r"\bCREATE\b",
    r"\bTRUNCATE\b",
    r"\bGRANT\b",
    r"\bREVOKE\b",
    r"\bCALL\b",
    r"\bEXECUTE\b",
]


def validate_read_only_sql(sql: str) -> None:
    normalized = (sql or "").strip()
    if not normalized:
        raise ValueError("SQL must not be empty.")

    upper = normalized.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        raise ValueError("Only SELECT or WITH queries are allowed.")

    for pattern in FORBIDDEN_SQL_PATTERNS:
        if re.search(pattern, upper):
            raise ValueError(f"Forbidden SQL pattern detected: {pattern}")


def _extract_table_refs(sql: str) -> set[tuple[str, str, str]]:
    return set(re.findall(r"`([A-Za-z0-9_\-]+)\.([A-Za-z0-9_]+)\.([A-Za-z0-9_]+)`", sql))


def enforce_project_allowlist(sql: str, allowed_projects: list[str]) -> None:
    if not allowed_projects:
        return

    refs = _extract_table_refs(sql)
    invalid = sorted({project for project, _, _ in refs if project not in allowed_projects})
    if invalid:
        raise ValueError(f"SQL references disallowed projects: {invalid}")


def enforce_dataset_allowlist(sql: str, allowed_datasets: list[str]) -> None:
    if not allowed_datasets:
        return

    refs = _extract_table_refs(sql)
    invalid = sorted({dataset for _, dataset, _ in refs if dataset not in allowed_datasets})
    if invalid:
        raise ValueError(f"SQL references disallowed datasets: {invalid}")
