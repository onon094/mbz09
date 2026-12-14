FROM python:3.11-slim AS backend
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml .
RUN pip install --no-cache-dir ".[vector]"
COPY api api
COPY contexts contexts
COPY shared shared
COPY scripts scripts
COPY migrations migrations
COPY run.py alembic.ini ./
CMD ["sh", "-ec", "python -m shared.infrastructure.db.init_db && exec python run.py --host 0.0.0.0 --port 8000"]

FROM node:22-alpine AS build
WORKDIR /web
COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ .
ARG ADMIN_URL
RUN VITE_ADMIN_PORTAL_URL="$ADMIN_URL" VITE_API_MODE=real npm run build

FROM nginx:stable-alpine AS web
RUN apk add --no-cache ca-certificates
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY deploy/cloud-admin.conf /etc/nginx/conf.d/portal.conf
COPY --from=build /web/dist/ /usr/share/nginx/html/
