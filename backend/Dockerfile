FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends unixodbc odbc-postgresql \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY workdesk ./workdesk
RUN pip install --no-cache-dir . && useradd --create-home workdesk \
    && mkdir -p /app/storage && chown workdesk:workdesk /app/storage
USER workdesk
EXPOSE 8000
CMD ["uvicorn", "workdesk.main:app", "--host", "0.0.0.0", "--port", "8000"]
