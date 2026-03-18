#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
PROJECT_ID="${PROJECT_ID:-sgs-ga-etl-child-prod}"
DATASET="${DATASET:-BRONZE_DS}"
BEARER_TOKEN="${BEARER_TOKEN:-${API_BEARER_TOKEN:-}}"

AUTH_ARGS=()
if [[ -n "${BEARER_TOKEN}" ]]; then
  AUTH_ARGS=(-H "Authorization: Bearer ${BEARER_TOKEN}")
fi

echo ""
echo "1. Health check"
curl -fsS "${BASE_URL}/health" | python -m json.tool

SQL="SELECT table_name FROM \`${PROJECT_ID}.${DATASET}.INFORMATION_SCHEMA.TABLES\` LIMIT 10"

echo ""
echo "2. Dry run"
curl -fsS -X POST "${BASE_URL}/dry_run" \
  -H "Content-Type: application/json" \
  "${AUTH_ARGS[@]}" \
  -d "$(cat <<JSON
{
  "sql": "${SQL}",
  "purpose": "local smoke test",
  "expected_grain": "one row per table",
  "max_rows": 10
}
JSON
)" | python -m json.tool

echo ""
echo "3. Query execution"
curl -fsS -X POST "${BASE_URL}/query" \
  -H "Content-Type: application/json" \
  "${AUTH_ARGS[@]}" \
  -d "$(cat <<JSON
{
  "sql": "${SQL}",
  "purpose": "local smoke test",
  "expected_grain": "one row per table",
  "max_rows": 10
}
JSON
)" | python -m json.tool

echo ""
echo "Smoke test completed successfully."
