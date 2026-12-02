#!/usr/bin/env python3
"""Yük testi yığınını kurar ve yönetir (yalnızca standart kütüphane). Geliştirme yığınına dokunmaz.

  python3 loadtest/stack.py up        # gizli değerler, DB, rol parolaları, API (güncel kodla yeni imaj)
  python3 loadtest/stack.py data      # data-gen ile toplu veri (~4,76 M satır) + mevzuat belgeleri
  python3 loadtest/stack.py psql ...  # DB sahibi olarak psql (argümanlar psql'e gider; SQL stdin'den)
  python3 loadtest/stack.py status | down [--volumes]

Ortam: API http://127.0.0.1:18000, DB 127.0.0.1:15432. Model: bu bilgisayardaki Ollama (qwen3.5:4b, nomic-embed-text).
"""
import os, re, secrets, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATE = HERE / ".stack"
POOLS = ("app", "hr", "finance", "assets", "cafeteria", "management", "reporting", "chatbot")
COMPOSE = ["docker", "compose", "-f", str(HERE / "compose.yaml")]


def sh(*cmd, input=None, check=True, capture=False, env=None):
    return subprocess.run(cmd, input=input, text=True, check=check, capture_output=capture, env=env)


def compose(*args, **kw):
    return sh(*COMPOSE, *args, **kw)


def psql(*args, input=None, capture=True):
    return compose("exec", "-T", "db", "psql", "-U", "postgres", "-d", "workdesk", "-X", "-q", "-v", "ON_ERROR_STOP=1", *args,
                   input=input, capture=capture)


def secrets_ready():
    if (STATE / "env").exists():
        vals = dict(l.split("=", 1) for l in (STATE / "env").read_text().splitlines() if "=" in l)
        pw = {p: re.search(r"PWD=([\w-]+)", vals[f"WORKDESK_ODBC_{p.upper()}"])[1] for p in POOLS}
        pw["admin"] = (STATE / "admin_pw").read_text().strip()
        return pw
    STATE.mkdir(exist_ok=True)
    pw = {p: secrets.token_urlsafe(24) for p in (*POOLS, "admin")}
    lines = [
        f"WORKDESK_JWT_SECRET={secrets.token_urlsafe(48)}",
        # Yük testi: tüm sanal kullanıcılar tek IP'den gelir; giriş sınırı (üretimde 20/dk) test için yükseltilir ve ayrıca sınanır.
        "WORKDESK_LOGIN_MAX_ATTEMPTS=1000", "WORKDESK_LOGIN_WINDOW_SECONDS=60", "WORKDESK_TOKEN_MINUTES=120",
        "WORKDESK_STORAGE_DIR=storage", "WORKDESK_OLLAMA_URL=http://host.docker.internal:11434", "WORKDESK_AI_TIMEOUT=120",
        "WORKDESK_CHAT_MODEL=qwen3.5:4b", "WORKDESK_EMBEDDING_MODEL=nomic-embed-text",
    ]
    for p in POOLS:
        lines.append(f"WORKDESK_ODBC_{p.upper()}=DRIVER={{PostgreSQL Unicode}};SERVER=db;PORT=5432;DATABASE=workdesk;UID=workdesk_{p};PWD={pw[p]}")
    for name, content in (("env", "\n".join(lines) + "\n"), ("db_password", secrets.token_urlsafe(24) + "\n"), ("admin_pw", pw["admin"] + "\n")):
        fd = os.open(STATE / name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(content)
    return pw


def wait_db():
    for _ in range(90):
        try:
            r = psql("-At", "-c", "SELECT count(*) FROM pg_roles WHERE rolname LIKE 'workdesk_%'")
            if r.stdout.strip() == "9" and psql("-At", "-c", "SELECT to_regclass('public.audit_log') IS NOT NULL").stdout.strip() == "t":
                return
        except subprocess.CalledProcessError:
            pass
        time.sleep(2)
    sys.exit("DB hazır olmadı")


def up():
    pw = secrets_ready()
    compose("up", "-d", "--wait", "--wait-timeout", "180", "db")
    wait_db()
    sql = "BEGIN;\n" + "".join(f"ALTER ROLE workdesk_{r} PASSWORD '{p}';\n" for r, p in pw.items()) + "COMMIT;\n"
    psql(input=sql)
    compose("up", "-d", "--build", "--wait", "--wait-timeout", "300", "api")
    print("API hazır: http://127.0.0.1:18000/docs")


def data():
    venv = HERE / ".venv"
    if not (venv / "bin" / "python").exists():
        sh(sys.executable, "-m", "venv", str(venv))
        sh(str(venv / "bin" / "pip"), "install", "-q", "-r", str(ROOT / "data-gen" / "requirements.txt"))
    env = dict(os.environ, PGHOST="127.0.0.1", PGPORT="15432", PGUSER="postgres", PGDATABASE="workdesk",
               PGPASSWORD=(STATE / "db_password").read_text().strip())
    t = time.time()
    subprocess.run([str(venv / "bin" / "python"), "-m", "datagen", "--reset"], cwd=ROOT / "data-gen", env=env, check=True)
    print(f"data-gen {time.time() - t:.0f} sn")
    # data-gen'in rastgele vektörlü demo mevzuatı pasife alınır; gerçek embedding'li belgeler load testinde API'den yüklenir.
    psql(input="UPDATE policy_document SET is_active = FALSE;\n")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "up": up()
    elif cmd == "data": data()
    elif cmd == "psql":
        sh(*COMPOSE, "exec", "-T", "db", "psql", "-U", "postgres", "-d", "workdesk", "-X", *sys.argv[2:])
    elif cmd == "down":
        compose("down", *(["-v"] if "--volumes" in sys.argv else []))
    elif cmd == "status":
        compose("ps")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
