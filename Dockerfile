FROM node:24-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web .
RUN NEXT_TELEMETRY_DISABLED=1 npx next build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY sample ./sample
COPY --from=web /web/out ./web/out
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
RUN useradd --system app
USER app
EXPOSE 8000
CMD ["uvicorn", "saathi.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
