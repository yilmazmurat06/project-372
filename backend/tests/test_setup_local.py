import importlib.util
from pathlib import Path
from subprocess import CompletedProcess

import pytest

spec = importlib.util.spec_from_file_location("setup_local", Path(__file__).parents[1] / "setup_local.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


def test_local_credentials_are_private_distinct_and_reused(tmp_path):
    first = setup.prepare_config(tmp_path)
    snapshots = {path: path.read_bytes() for path in tmp_path.iterdir()}
    assert len(set(first.values())) == 9
    assert all(path.stat().st_mode & 0o777 == 0o600 for path in snapshots)
    assert setup.prepare_config(tmp_path) == first
    assert all(path.read_bytes() == content for path, content in snapshots.items())
    env = (tmp_path / ".env").read_text()
    assert first["admin"] not in env
    assert (tmp_path / ".db-password").read_text().strip() not in env


@pytest.mark.parametrize("name", [".env", ".db-password", ".db-admin-role-password"])
def test_local_setup_never_overwrites_existing_or_partial_credentials(tmp_path, name):
    path = tmp_path / name
    path.write_text("existing settings")
    with pytest.raises(RuntimeError):
        setup.prepare_config(tmp_path)
    assert path.read_text() == "existing settings"
    assert len(list(tmp_path.iterdir())) == 1


@pytest.mark.parametrize("populated", ["t", "f"])
def test_setup_seeds_only_empty_database_and_sends_passwords_on_stdin(tmp_path, monkeypatch, populated):
    root = tmp_path / "backend"
    root.mkdir()
    (tmp_path / "db").mkdir()
    (tmp_path / "db/seed_minimal.sql").write_text("-- seed fixture")
    passwords = setup.prepare_config(root)
    calls = []

    def compose(*args, **kwargs):
        calls.append((args, kwargs))
        return CompletedProcess(args, 0, stdout=populated + "\n")

    monkeypatch.setattr(setup, "ROOT", root)
    monkeypatch.setattr(setup, "compose", compose)
    monkeypatch.setattr(setup.subprocess, "run", lambda *a, **kw: CompletedProcess(a, 0))
    monkeypatch.setattr("sys.argv", ["setup_local.py"])
    setup.main()
    assert sum(kw.get("input") == "-- seed fixture" for _, kw in calls) == (populated == "f")
    sql_calls = [(args, kw) for args, kw in calls if "ALTER ROLE" in kw.get("input", "")]
    assert len(sql_calls) == 1 and sql_calls[0][1]["capture"]
    assert all(password not in str(args) for args, _ in calls for password in passwords.values())


def test_orphaned_volume_is_preserved_without_generating_new_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "ROOT", tmp_path)
    monkeypatch.setattr(setup.subprocess, "run", lambda *a, **kw: CompletedProcess(a, 0, stdout="volume\n"))
    monkeypatch.setattr("sys.argv", ["setup_local.py"])
    with pytest.raises(SystemExit):
        setup.main()
    assert not list(tmp_path.iterdir())


def test_setup_with_models_downloads_only_missing_models(tmp_path, monkeypatch):
    (tmp_path / ".env").touch()
    monkeypatch.setattr(setup, "ROOT", tmp_path)
    monkeypatch.setattr(setup, "prepare_config", lambda _root: {"admin": "fixture"})
    monkeypatch.setattr(setup, "compose", lambda *a, **kw: CompletedProcess(a, 0, stdout="t\n"))
    monkeypatch.setattr("sys.argv", ["setup_local.py", "--with-models"])
    ollama_calls = []

    def run(command, **_options):
        if command[0] == "ollama":
            ollama_calls.append(command)
        missing = command == ["ollama", "show", "nomic-embed-text"]
        return CompletedProcess(command, int(missing))

    monkeypatch.setattr(setup.subprocess, "run", run)
    setup.main()
    assert ollama_calls == [
        ["ollama", "show", "qwen3.5:4b"],
        ["ollama", "show", "nomic-embed-text"],
        ["ollama", "pull", "nomic-embed-text"],
    ]
