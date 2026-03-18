# BigQuery MCP Fresh Start

This is a clean, Codespaces-friendly BigQuery server you can stand up fast and test locally before connecting GPT.

It uses:

- `FastAPI`
- `uvicorn`
- BigQuery REST API
- optional bearer auth
- hand-authored `openapi.yaml`

This is the simplest working pattern for your immediate goal:

1. Start the server
2. Test health locally
3. Dry-run a query
4. Execute a simple query
5. Only after that, wire GPT to it

## What This Server Exposes

- `GET /health`
- `GET /openapi.yaml`
- `POST /schema`
- `POST /dry_run`
- `POST /query`

## Folder Contents

- `app.py`: FastAPI server
- `auth.py`: gets Google access token
- `bigquery_rest.py`: BigQuery REST wrapper
- `config.py`: environment-driven settings
- `validators.py`: read-only SQL guardrails
- `openapi.yaml`: GPT Action spec
- `smoke_test.sh`: local bash smoke test

## Step-By-Step Bring-Up In Codespaces

### 1. Open this folder

```bash
cd bigquery_mcp_fresh
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Authenticate to Google in Codespaces

If `gcloud` is already installed in your Codespace:

```bash
gcloud auth application-default login
```

If you are not using `gcloud`, you can temporarily pass a token directly:

```bash
export GOOGLE_OAUTH_ACCESS_TOKEN="YOUR_TEMP_TOKEN"
```

The `gcloud` route is better for a functioning demo.

### 4. Set environment variables

At minimum:

```bash
export GOOGLE_CLOUD_PROJECT="sgs-ga-etl-child-prod"
```

Recommended:

```bash
export GOOGLE_CLOUD_PROJECT="sgs-ga-etl-child-prod"
export GOOGLE_CLOUD_LOCATION="US"
export BIGQUERY_ALLOWED_PROJECTS="sgs-ga-etl-child-prod"
export BIGQUERY_ALLOWED_DATASETS="BRONZE_DS"
```

Optional bearer auth:

```bash
export API_BEARER_TOKEN="YOUR_LONG_RANDOM_TOKEN"
```

If you want the easiest local test, leave `API_BEARER_TOKEN` unset.

### 5. Start the server

```bash
uvicorn app:app --host 0.0.0.0 --port 8000
```

Your local server should now be available at:

```text
http://localhost:8000
```

## Step-By-Step Local Testing

Open a second terminal.

### 6. Health check

```bash
curl http://localhost:8000/health
```

You should see a JSON object with `status: ok`.

### 7. Run the included smoke test

Make it executable if needed:

```bash
chmod +x smoke_test.sh
```

Then run:

```bash
./smoke_test.sh
```

This will:

- call `/health`
- dry-run a simple `INFORMATION_SCHEMA.TABLES` query
- execute the same query

### 8. Optional manual dry run

```bash
curl -X POST http://localhost:8000/dry_run \
  -H "Content-Type: application/json" \
  -d '{
    "sql": "SELECT table_name FROM `sgs-ga-etl-child-prod.BRONZE_DS.INFORMATION_SCHEMA.TABLES` LIMIT 10",
    "purpose": "manual smoke test",
    "expected_grain": "one row per table",
    "max_rows": 10
  }'
```

### 9. Optional manual query

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "sql": "SELECT table_name FROM `sgs-ga-etl-child-prod.BRONZE_DS.INFORMATION_SCHEMA.TABLES` LIMIT 10",
    "purpose": "manual smoke test",
    "expected_grain": "one row per table",
    "max_rows": 10
  }'
```

## GPT Integration After Local Testing

Only after the local smoke test works:

1. expose port `8000`
2. make it public in Codespaces
3. update the `servers.url` in `openapi.yaml`
4. import that OpenAPI file into your GPT Action
5. configure bearer auth if you enabled `API_BEARER_TOKEN`

## Guardrails In This Demo

- read-only SQL only
- SQL must begin with `SELECT` or `WITH`
- allowlist enforcement for projects/datasets
- capped row count

## Most Likely Failure Modes

If it does not work, the first likely issues are:

- `gcloud` not installed in Codespaces
- `gcloud auth application-default login` not completed
- `GOOGLE_CLOUD_PROJECT` not set
- query hitting a blocked project or dataset
- bearer token mismatch if auth is enabled

## The Fastest Path

If you want the absolute fastest route:

1. install dependencies
2. run `gcloud auth application-default login`
3. export `GOOGLE_CLOUD_PROJECT`
4. start `uvicorn`
5. run `./smoke_test.sh`

If those 5 steps work, your BigQuery piece is up and ready for GPT integration.
