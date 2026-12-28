---
name: run-local
description: Build and/or start the roommate app locally (Docker images, k3d cluster). Use whenever asked to build, compile, run, start, launch or deploy the app locally.
---

# Build and run the app locally

## 1. Make sure Docker is running (always first)

Before any build or start step:

```bash
docker info >/dev/null 2>&1 || {
  open -a Docker
  for i in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 2; done
}
docker info >/dev/null 2>&1 && echo "docker ready" || echo "docker failed to start"
```

- If Docker still isn't up after ~2 minutes, stop and tell the user. Don't continue.

## 2a. Build only

From the repo root, build both images locally without pushing:

```bash
docker build -t grae888/roommate-frontend:latest src/app/frontend
docker build -t grae888/roommate-backend:latest src/app/backend
```

## 2b. Build and start

From the repo root, run `.local/k3d/deploy-local.sh`. It:

- builds **and pushes** both images to Docker Hub as `latest`
- recreates an empty local Postgres container and runs migrations from the host (needs the repo's `.venv` with backend requirements)
- seeds it with 10,000 made-up users and 1,000 houses (`manage.py seed_local`); anyone with no houses gets 10 of them when they open the app: 3 as invites, 7 as a member (3 of those as admin) (dev does the same)
- creates or starts the `roommate-cluster-local` k3d cluster and Helm-installs `infra/helm/app` with `values.local.yaml`
- deploys the `roommate-cognito-local` CloudFormation stack in `ap-southeast-2` and gives its details to the frontend

Needs: `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` (from `.local/k3d/.secrets.local`), AWS credentials, `k3d`, `kubectl`, `helm` and the `aws` CLI.

When it finishes, the app is at http://localhost:30080.

## Destroying

1. Run `.local/k3d/destroy-local.sh`. It deletes the k3d cluster, the Postgres container and the local Cognito stack (including its users).
2. Then terminate the process the app was running on. Locally that's **Docker Desktop**: it's what listens on ports 30080 and 5432.
   - First check `docker ps`. If any containers not belonging to the app are still running, ask before quitting Docker.
   - Otherwise quit it and confirm it stopped:

```bash
osascript -e 'quit app "Docker"'
for i in $(seq 1 30); do pgrep -f "Docker.app" >/dev/null || break; sleep 2; done
lsof -nP -iTCP:30080 -iTCP:5432 -sTCP:LISTEN || echo "ports free"
```
