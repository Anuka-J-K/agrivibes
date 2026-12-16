# AgriVibe

A multi-agent advisory assistant for Sri Lankan paddy farmers, extended with two cases:

- **Case 3 Safety Net**: stops prompt-injection attacks (typed by the user or hidden in uploaded PDFs) and hides NIC and phone numbers from the agents, the answer, the logs and the traces.
- **Case 7 Language Layer (Sinhala)**: a farmer can ask in Sinhala and get the answer in Sinhala. The agents still work in English; a number check makes sure no number or field ID is changed by the translation.

Live demo: http://32.237.97.179:7860 · Design: [docs/extension.md](docs/extension.md) · Architecture: [docs/architecture.md](docs/architecture.md) · Deployment: [docs/deployment.md](docs/deployment.md) · Evaluation: [docs/evaluation.md](docs/evaluation.md)

🎬 **Demo video (6:52):** https://drive.google.com/file/d/1OqbhK_igBAFezF2AIErVH8X45mvDLIc_/view?usp=sharing

_Note: Sorry for the poor audio quality in parts of the recording._

## Requirements

- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Docker with Compose v2
- OpenAI and Pinecone API keys
- Copernicus Data Space OAuth client credentials
- Optional: Langfuse keys for tracing

## Setup

```bash
cp .env.example .env      # Windows: copy .env.example .env
```

Open `.env` and fill in the keys. Never commit `.env`.

### Environment variables

| Variable | Required | Default | What it does |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | yes | | Chat model, embeddings, moderation, translation |
| `PINECONE_API_KEY` | yes | | Vector store for the PDF knowledge base |
| `COPERNICUS_CLIENT_ID`, `COPERNICUS_CLIENT_SECRET` | yes | | FieldSat satellite data |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | no | | Tracing. Without them the app runs untraced |
| `LANGFUSE_BASE_URL` | no | `https://cloud.langfuse.com` | Langfuse region |
| `MODERATION` | no | `true` | OpenAI input moderation |
| `GUARDRAILS` | no | `true` | All guardrails, including the **Safety Net**. `false` turns them off for a before/after demo |
| `LANGUAGE_LAYER` | no | `true` | **New (Case 7).** `false` stops translating; the language is still detected and returned |
| `FRONTEND_PORT` | no | `7860` | Port the Gradio frontend is published on |

The Language Layer's glossary of 10 farm terms is in `backend/src/agrivibe/service/glossary.json`. Edit it to change or add a term; restart the backend to load it.

## Run locally

```bash
cd fieldsat
uv sync
cp .env.example .env
uv run fieldsat --transport http --port 8001
```

```bash
cd backend
uv sync
cp .env.example .env
uv run fastapi dev
```

```bash
cd frontend
uv sync
cp .env.example .env
AGRIVIBE_BACKEND_MODE=lesson2 uv run python app.py
```

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
```

On a slow connection, build one service at a time: `docker compose build fieldsat`, then `backend`, then `frontend`, then `docker compose up -d`.

The app runs at http://localhost:7860.

### Load the sample PDFs

The backend port is not published, so upload from inside the container:

```bash
docker compose cp backend/samples backend:/tmp/samples
docker compose cp backend/scripts/upload_samples.py backend:/tmp/upload_samples.py
docker compose exec backend python /tmp/upload_samples.py
```

## Tests

```bash
cd backend && uv run pytest -q      # 88 tests, offline, no API keys needed
cd frontend && uv run pytest
cd fieldsat && uv run pytest
```

New test files: `backend/tests/test_safety_net.py` (Case 3) and `backend/tests/test_language_layer.py` (Case 7).

## Evaluation

```bash
cd backend
uv run python -m evals.run_evals --set smoke --runs 2 --no-langfuse --no-pinecone
uv run python -m evals.gate
```

The golden set (`backend/evals/golden.jsonl`) has 10 Safety Net items and 9 Language Layer items. Results and the manual evaluation on the deployed system are in [docs/evaluation.md](docs/evaluation.md).
