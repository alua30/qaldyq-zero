# Build context — жобаның түбірі (docker-compose.yml-де context: .)
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY backend/requirements.txt ./requirements-backend.txt
COPY ai/requirements.txt ./requirements-ai.txt
RUN pip install --no-cache-dir -r requirements-backend.txt -r requirements-ai.txt
COPY backend/app ./app
COPY ai ./ai
RUN mkdir -p /app/uploads
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
