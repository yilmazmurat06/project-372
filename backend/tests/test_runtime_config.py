"""Static configuration checks only; no Docker, drivers or models are installed."""

from pathlib import Path

import yaml

BACKEND = Path(__file__).parents[1]


def test_optional_database_profile_uses_existing_schema_without_runtime_admin_secret():
    config = yaml.safe_load((BACKEND / "compose.yaml").read_text())
    services = config["services"]
    assert set(services) == {"api", "db", "ollama"}
    db = services["db"]
    assert db["profiles"] == ["local-db"]
    assert db["image"] == "pgvector/pgvector:pg16"
    assert "../db/schema.sql:/docker-entrypoint-initdb.d/10-schema.sql:ro" in db["volumes"]
    assert (BACKEND / "../db/schema.sql").is_file()
    assert db["environment"]["POSTGRES_PASSWORD_FILE"] == "/run/secrets/db_password"
    assert db["secrets"] == ["db_password"]
    assert "secrets" not in services["api"]
    assert not any(key.startswith("POSTGRES_") for key in services["api"]["environment"])
    assert ".db-password" in (BACKEND / ".gitignore").read_text().splitlines()
    assert ".db-password" in (BACKEND / ".dockerignore").read_text().splitlines()
