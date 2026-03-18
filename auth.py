from __future__ import annotations

import subprocess

from config import Settings


def get_access_token(settings: Settings) -> str:
    if settings.direct_access_token:
        return settings.direct_access_token

    try:
        result = subprocess.run(
            [settings.gcloud_cmd, "auth", "application-default", "print-access-token"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "The gcloud CLI was not found in this environment. "
            "Install gcloud or set GOOGLE_OAUTH_ACCESS_TOKEN directly."
        ) from exc

    if result.returncode != 0:
        raise RuntimeError(
            "Unable to get Google access token via gcloud. "
            "Run `gcloud auth application-default login` in this environment first. "
            f"stderr: {result.stderr.strip() or 'unknown error'}"
        )

    token = result.stdout.strip()
    if not token:
        raise RuntimeError("Received empty Google access token.")
    return token
