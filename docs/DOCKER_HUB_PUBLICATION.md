# Docker Hub Publication Guide

## Prerequisites

Complete container E2E, configure production secrets, and obtain authorization before publishing.

## Recommended image names

- `your-docker-hub-user/campusconnect-backend:<version>`
- `your-docker-hub-user/campusconnect-frontend:<version>`

Use an immutable version tag such as `1.0.0`, plus `latest` only after a release is approved.

## Build and push

PowerShell examples:

```powershell
cd "D:\CAMPUSCONNECT AI"
docker build -t your-docker-hub-user/campusconnect-backend:1.0.0 ./backend
docker build -t your-docker-hub-user/campusconnect-frontend:1.0.0 ./frontend

docker login
docker push your-docker-hub-user/campusconnect-backend:1.0.0
docker push your-docker-hub-user/campusconnect-frontend:1.0.0
```

Do not place Docker Hub credentials or application secrets in Compose files, Dockerfiles, images, Git, or reports.

## Production environment

Required backend settings include:

- `ENVIRONMENT=production`
- PostgreSQL `DATABASE_URL`
- Unique `SECRET_KEY`
- Unique `INITIAL_ADMIN_BOOTSTRAP_SECRET`
- Production CORS origins
- Approved source names
- Meta WhatsApp credentials if that adapter is enabled

The backend Dockerfile runs Alembic before Uvicorn. PostgreSQL schema migrations must succeed before the service becomes ready.

## Suggested verification

Before pushing, verify:

1. `docker compose config --quiet`
2. PostgreSQL persistent volume and restart recovery
3. `/ready` and `/api/v1/health`
4. Authentication and logout
5. Public/student expired and pending visibility
6. Approved ingestion and review workflows
