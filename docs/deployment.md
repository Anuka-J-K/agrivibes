# Deployment guide: AgriVibe on AWS EC2 from scratch

This is how the live system (http://32.237.97.179:7860) was set up, so it can be rebuilt from nothing.

## 1. Before you start

- An AWS account with a **budget alert** (Billing → Budgets, $10 a month, email alert).
- An OpenAI key with a spending limit, a Pinecone key, Copernicus OAuth client, Langfuse keys.
- Note: on the AWS free plan this account could only launch in **Sydney (ap-southeast-2)**. Do not click "upgrade" to unlock other regions.

## 2. Launch the server

EC2 → Launch instance:

| Setting | Value |
| --- | --- |
| Name | `agrivibe-server` |
| Image | Ubuntu Server LTS (26.04 used) |
| Type | `t3.small` (2 GB RAM) |
| Key pair | New RSA `.pem` key, saved **outside** the repo (e.g. `D:\Projects\keys\agrivibe-key.pem`) |
| Storage | 30 GiB gp3 |
| Security group | SSH (22) from **My IP** only; Custom TCP 7860 from anywhere (`0.0.0.0/0`) |

Only the frontend port is public. Backend (8000) and FieldSat (8001) are never opened.

On Windows, lock down the key file or SSH refuses it:

```powershell
icacls D:\Projects\keys\agrivibe-key.pem /inheritance:r /grant:r "$($env:USERNAME):R"
icacls D:\Projects\keys\agrivibe-key.pem /remove "NT AUTHORITY\Authenticated Users" "BUILTIN\Users" "Everyone"
```

## 3. Prepare the server

```bash
ssh -i D:\Projects\keys\agrivibe-key.pem ubuntu@<PUBLIC_IP>

# Docker
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu      # log out and back in after this

# 2 GB swap, so the image builds don't run out of memory on 2 GB RAM
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## 4. Code and secrets

```bash
git clone https://github.com/Anuka-J-K/agrivibes.git ~/agrivibes
```

From the **laptop** (not the server), copy `.env` up, then fix Windows line endings on the server:

```powershell
scp -i D:\Projects\keys\agrivibe-key.pem .env ubuntu@<PUBLIC_IP>:~/agrivibes/.env
```

```bash
cd ~/agrivibes
sed -i 's/\r$//' .env
chmod 600 .env
```

Secrets exist only in this `.env` (and as the `OPENAI_API_KEY` GitHub Actions secret for CI). They are never committed.

## 5. Build and start

```bash
docker compose build fieldsat
docker compose build backend
docker compose build frontend
docker compose up -d
docker compose ps        # all three should be healthy
```

Production settings already in `compose.yaml` and the Dockerfiles:

- No auto-reload: the backend runs `uvicorn` with 1 worker, not `fastapi dev`.
- `LANGFUSE_ENVIRONMENT=production`, so live traces are separate from laptop traces.
- `AGRIVIBE_TIMEOUT=180` on the frontend, so long multi-agent turns don't time out.
- `restart: unless-stopped`, so the services come back after a crash or reboot.

Upload the sample PDFs once (Pinecone is in the cloud, so this is shared with local runs):

```bash
docker compose cp backend/samples backend:/tmp/samples
docker compose cp backend/scripts/upload_samples.py backend:/tmp/upload_samples.py
docker compose exec backend python /tmp/upload_samples.py
```

Open `http://<PUBLIC_IP>:7860` and ask a question. Check Langfuse for a trace tagged `production`.

## 6. Redeploy after a change

```bash
ssh -i D:\Projects\keys\agrivibe-key.pem ubuntu@<PUBLIC_IP>
cd ~/agrivibes
git checkout main && git pull
docker compose build backend      # only the services that changed
docker compose up -d
```

## 7. When something goes wrong

| Problem | Fix |
| --- | --- |
| SSH times out | Your home IP changed. EC2 → Security group → edit the SSH rule → "My IP" |
| Page doesn't load after stop/start | The public IP changed (no Elastic IP). Use the new IP from the EC2 console |
| A service is unhealthy | `docker compose logs backend --since 30m` |
| OpenAI 429 `credit_balance_exhausted` | The key ran out of credit. Top up or switch key in `.env`, then `docker compose up -d` |

## 8. Cost control and teardown

- AWS budget alert at $10/month; t3.small costs about $0.02–0.03 an hour in Sydney.
- OpenAI usage limit set on the key.
- **Teardown after the viva:** EC2 → Instances → select → Instance state → **Terminate** (this also deletes the 30 GB disk). Delete the security group and key pair. Revoke the OpenAI/Pinecone/Langfuse keys that were on the server.
