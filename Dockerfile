FROM python:3.12-slim
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-postgres.txt && useradd -r -u 10001 scanner && mkdir /data && chown scanner /data
COPY backend/ backend/
COPY dist/ dist/
ENV PYTHONDONTWRITEBYTECODE=1 POLICY_DB=/data/policy.sqlite3
USER scanner
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
