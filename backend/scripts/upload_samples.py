"""Uploads the 3 sample PDFs to the running backend (POST /documents), so FieldOracle can search them.

Run it INSIDE the backend container (the backend port is not public):
    docker compose cp backend/samples backend:/tmp/samples
    docker compose cp backend/scripts/upload_samples.py backend:/tmp/upload_samples.py
    docker compose exec backend python /tmp/upload_samples.py

Pinecone is in the cloud, so you only need to do this once: local and EC2 share the same index.
"""

from pathlib import Path

import httpx

SAMPLES = {
    "paddy_cultivation_guide.pdf": "cultivation_guide",
    "fertiliser_subsidy_circular_2026.pdf": "policy",
    "minneriya_field_records_2026.pdf": "farm_record",
}

folder = Path("/tmp/samples")
for name, category in SAMPLES.items():
    with open(folder / name, "rb") as pdf:
        reply = httpx.post(
            "http://127.0.0.1:8000/documents",
            files={"file": (name, pdf, "application/pdf")},
            data={"category": category},
            timeout=180,
        )
    print(name, reply.status_code, reply.text[:200])
