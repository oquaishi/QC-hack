FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/requirements.lock ./requirements.lock
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/ ./
COPY docs/triage/runbooks /app/docs/triage/runbooks
RUN useradd --create-home app && mkdir /data && chown app:app /data
USER app
ENV SQLITE_PATH=/data/demo.sqlite3
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
