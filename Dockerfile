FROM node:24-slim AS console
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /relay
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -c "from uvicorn import run; from fastapi import FastAPI; from sqlalchemy import create_engine" \
    && mkdir artifacts && chown 10001:10001 artifacts
COPY apps/__init__.py apps/
COPY apps/api/ apps/api/
COPY data/ data/
COPY --from=console /web/out/ apps/web/out/
USER 10001:10001
RUN python -c "from apps.api.app.main import app, DEMOS; assert app and len(DEMOS) >= 4"
EXPOSE 8000
CMD ["python","-m","uvicorn","apps.api.app.main:app","--host","0.0.0.0","--port","8000"]
