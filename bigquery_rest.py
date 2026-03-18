from __future__ import annotations

from typing import Any

import requests

from auth import get_access_token
from config import Settings


class BigQueryRestClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _headers(self) -> dict[str, str]:
        token = get_access_token(self.settings)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def query(self, sql: str, *, project_id: str, dry_run: bool, max_results: int | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "query": sql,
            "useLegacySql": False,
            "dryRun": dry_run,
        }
        if self.settings.location:
            payload["location"] = self.settings.location
        if max_results is not None and not dry_run:
            payload["maxResults"] = max_results

        response = requests.post(
            f"https://bigquery.googleapis.com/bigquery/v2/projects/{project_id}/queries",
            headers=self._headers(),
            json=payload,
            timeout=120,
        )
        _raise_for_status_with_detail(response)
        return response.json()

    def get_table_schema(self, *, project_id: str, dataset: str, table: str) -> dict[str, Any]:
        response = requests.get(
            f"https://bigquery.googleapis.com/bigquery/v2/projects/{project_id}/datasets/{dataset}/tables/{table}",
            headers=self._headers(),
            timeout=60,
        )
        _raise_for_status_with_detail(response)
        return response.json()


def _raise_for_status_with_detail(response: requests.Response) -> None:
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        detail = response.text.strip()
        if len(detail) > 1200:
            detail = detail[:1200] + "..."
        raise RuntimeError(
            f"BigQuery REST request failed with HTTP {response.status_code}: {detail or 'no response body'}"
        ) from exc


def parse_query_rows(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    schema_fields = payload.get("schema", {}).get("fields", [])
    rows = payload.get("rows", [])
    if not schema_fields or not rows:
        return [], schema_fields

    names = [field["name"] for field in schema_fields]
    parsed: list[dict[str, Any]] = []
    for row in rows:
        values = row.get("f", [])
        parsed.append(
            {
                names[i]: values[i].get("v")
                for i in range(min(len(names), len(values)))
            }
        )
    return parsed, schema_fields
