from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from bigquery_rest import BigQueryRestClient, parse_query_rows
from config import Settings
from validators import (
    enforce_dataset_allowlist,
    enforce_project_allowlist,
    validate_read_only_sql,
)


app = FastAPI(
    title="BigQuery Query API",
    description="Runs read-only BigQuery SQL through the BigQuery REST API.",
    version="1.0.0",
)
OPENAPI_YAML_PATH = Path(__file__).with_name("openapi.yaml")
bearer_scheme = HTTPBearer(auto_error=False)


class SchemaRequest(BaseModel):
    dataset: str = Field(..., min_length=1)
    table: str = Field(..., min_length=1)
    project_id: Optional[str] = None


class QueryRequest(BaseModel):
    sql: str = Field(..., min_length=1)
    purpose: str = Field(default="", max_length=500)
    expected_grain: str = Field(default="", max_length=200)
    project_id: Optional[str] = None
    max_rows: int = Field(default=100, ge=1, le=500)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()


@lru_cache(maxsize=1)
def get_client() -> BigQueryRestClient:
    return BigQueryRestClient(get_settings())


def require_bearer_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> None:
    expected_token = os.getenv("API_BEARER_TOKEN", "").strip()
    if not expected_token:
        return

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header.",
        )

    if credentials.scheme.lower() != "bearer" or credentials.credentials.strip() != expected_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token.",
        )


def resolve_project_id(project_id: Optional[str]) -> str:
    return (project_id or get_settings().project_id).strip()


def validate_scope(sql: str, project_id: str) -> None:
    settings = get_settings()
    validate_read_only_sql(sql)

    allowed_projects = settings.allowed_projects or [project_id]
    if project_id not in allowed_projects:
        raise ValueError(f"Requested project_id is not allowed: {project_id}")

    enforce_project_allowlist(sql, allowed_projects)
    enforce_dataset_allowlist(sql, settings.allowed_datasets)


def rethrow_http_error(exc: Exception) -> None:
    if isinstance(exc, HTTPException):
        raise exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "project_id": settings.project_id,
        "location": settings.location,
        "allowed_projects": settings.allowed_projects,
        "allowed_datasets": settings.allowed_datasets,
    }


@app.get("/openapi.yaml", include_in_schema=False)
def openapi_yaml() -> FileResponse:
    if not OPENAPI_YAML_PATH.exists():
        raise HTTPException(status_code=404, detail="openapi.yaml not found.")
    return FileResponse(str(OPENAPI_YAML_PATH), media_type="application/yaml")


@app.post("/schema")
def get_bigquery_schema(req: SchemaRequest, _: None = Depends(require_bearer_token)) -> dict[str, Any]:
    try:
        settings = get_settings()
        project_id = resolve_project_id(req.project_id)
        if project_id not in settings.allowed_projects:
            raise ValueError(f"Requested project_id is not allowed: {project_id}")
        if settings.allowed_datasets and req.dataset not in settings.allowed_datasets:
            raise ValueError(f"Requested dataset is not allowed: {req.dataset}")

        payload = get_client().get_table_schema(
            project_id=project_id,
            dataset=req.dataset,
            table=req.table,
        )
        fields = payload.get("schema", {}).get("fields", [])
        return {
            "project_id": project_id,
            "dataset": req.dataset,
            "table": req.table,
            "schema_fields": [
                {
                    "name": field.get("name", ""),
                    "type": field.get("type", ""),
                    "mode": field.get("mode"),
                    "description": field.get("description"),
                }
                for field in fields
            ],
        }
    except Exception as exc:
        rethrow_http_error(exc)


@app.post("/dry_run")
def dry_run_bigquery_sql(req: QueryRequest, _: None = Depends(require_bearer_token)) -> dict[str, Any]:
    try:
        project_id = resolve_project_id(req.project_id)
        validate_scope(req.sql, project_id)
        payload = get_client().query(
            req.sql,
            project_id=project_id,
            dry_run=True,
        )
        stats = payload.get("statistics", {}) or {}
        query_stats = stats.get("query", {}) or {}
        return {
            "valid": True,
            "project_id": project_id,
            "purpose": req.purpose,
            "expected_grain": req.expected_grain,
            "sql": req.sql,
            "total_bytes_processed": int(query_stats.get("totalBytesProcessed", 0) or 0),
            "total_bytes_billed": (
                int(query_stats.get("totalBytesBilled", 0))
                if query_stats.get("totalBytesBilled") is not None
                else None
            ),
            "cache_hit": query_stats.get("cacheHit"),
        }
    except Exception as exc:
        rethrow_http_error(exc)


@app.post("/query")
def run_bigquery_sql(req: QueryRequest, _: None = Depends(require_bearer_token)) -> dict[str, Any]:
    try:
        project_id = resolve_project_id(req.project_id)
        validate_scope(req.sql, project_id)
        payload = get_client().query(
            req.sql,
            project_id=project_id,
            dry_run=False,
            max_results=req.max_rows,
        )
        rows, schema_fields = parse_query_rows(payload)
        total_bytes_processed = payload.get("totalBytesProcessed")
        total_bytes_billed = payload.get("totalBytesBilled")
        return {
            "project_id": project_id,
            "purpose": req.purpose,
            "expected_grain": req.expected_grain,
            "sql": req.sql,
            "row_count": len(rows),
            "rows": rows,
            "schema_fields": schema_fields,
            "total_bytes_processed": int(total_bytes_processed) if total_bytes_processed is not None else None,
            "total_bytes_billed": int(total_bytes_billed) if total_bytes_billed is not None else None,
            "job_complete": payload.get("jobComplete"),
            "cache_hit": payload.get("cacheHit"),
        }
    except Exception as exc:
        rethrow_http_error(exc)
