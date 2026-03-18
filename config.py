from __future__ import annotations

import os
from dataclasses import dataclass


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    project_id: str
    location: str
    gcloud_cmd: str
    direct_access_token: str
    allowed_projects: list[str]
    allowed_datasets: list[str]

    @classmethod
    def from_env(cls) -> "Settings":
        project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        if not project_id:
            raise RuntimeError("GOOGLE_CLOUD_PROJECT is required.")

        allowed_projects = _split_csv(os.getenv("BIGQUERY_ALLOWED_PROJECTS", ""))
        if not allowed_projects:
            allowed_projects = [project_id]

        return cls(
            project_id=project_id,
            location=os.getenv("GOOGLE_CLOUD_LOCATION", "").strip(),
            gcloud_cmd=os.getenv("GOOGLE_CLOUD_SDK_GCLOUD_CMD", "gcloud").strip(),
            direct_access_token=os.getenv("GOOGLE_OAUTH_ACCESS_TOKEN", "").strip(),
            allowed_projects=allowed_projects,
            allowed_datasets=_split_csv(os.getenv("BIGQUERY_ALLOWED_DATASETS", "")),
        )
