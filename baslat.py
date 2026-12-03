#!/usr/bin/env python3
"""WorkDesk'i kullanıcı kabul testi (UAT) için tek komutla ayağa kaldırır.

    python3 baslat.py              veritabanı, API, Ollama modelleri, mevzuat, arayüz ve duman testi
    python3 baslat.py test         çalışan sistemde yalnız duman testi
    python3 baslat.py durum        servislerin durumu
    python3 baslat.py durdur       arayüzü ve konteynerleri durdur (veri silinmez)
    python3 baslat.py --sifirla    yedek al, veritabanını ve fişleri sil, temiz demo verisiyle başlat

Mevcut veri korunur: güncellemeden önce .uat/yedek/ altına yedek alınır; yalnız --sifirla veri siler.
Gereksinimler: Python 3.12+, Docker Desktop, Node.js 22.12+ (veya 20.19+), Ollama.
"""

import argparse
import json
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
DB_DIR = ROOT / "db"
STATE = ROOT / ".uat"
BACKUPS = STATE / "yedek"
PID_FILE = STATE / "frontend.pid"
FRONTEND_LOG = STATE / "frontend.log"

sys.path.insert(0, str(BACKEND))
import setup_local  # noqa: E402  (yalnız standart kütüphane kullanır)

DB_PORT, API_PORT, WEB_PORT = 5432, 8000, 5173
API = f"http://127.0.0.1:{API_PORT}"
WEB = f"http://localhost:{WEB_PORT}"
OLLAMA = "http://127.0.0.1:11434"
CONTAINER_OLLAMA = "http://host.docker.internal:11434"
DEMO_PASSWORD = "workdesk-demo-2026"  # db/seed_minimal.sql: yalnız yerel demo
ACCOUNTS = (
    ("mert.kaya", "Çalışan"),
    ("kerem.aydin", "Proje lideri"),
    ("ayse.demir", "Departman başkanı"),
    ("selin.ozturk", "Finans"),
    ("can.ozkan", "Sistem yöneticisi"),
    ("zeynep.koc", "İK"),
    ("hakan.polat", "Yemekhane"),
)
# Güncelleme sırası: db/README.md "Mevcut veritabanını güncelleme".
UPGRADE = ("upgrade_20261126.sql", "integrity.sql", "functions.sql", "views.sql", "indexes_analytics.sql", "roles.sql")
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Fail(Exception):
    """Kullanıcıya gösterilecek, çözümü belli hata."""


def step(title):
    print(f"\n▶ {title}", flush=True)


def info(message):
    print(f"  {message}", flush=True)


# --------------------------------------------------------------------------- yardımcılar


def run(command, *, cwd=ROOT, data=None, capture=True, timeout=None, check=True, secret=False):
    result = subprocess.run(
        command, cwd=cwd, input=data, text=True, capture_output=capture, timeout=timeout,
        env={**os.environ, "WORKDESK_OLLAMA_URL": CONTAINER_OLLAMA},
    )
    if check and result.returncode:
        # Parola taşıyan komutların çıktısı hiçbir zaman yazdırılmaz.
        detail = "" if secret or not capture else "\n" + (result.stderr or result.stdout)[-2000:]
        raise Fail(f"Komut başarısız: {' '.join(command[:6])}…{detail}")
    return result


def compose(*args, **kwargs):
    # Proje adı backend/.env (COMPOSE_PROJECT_NAME) veya klasör adından gelir; mevcut volume'lar korunur.
    return run(["docker", "compose", "--profile", "local-db", *args], cwd=BACKEND, **kwargs)


def psql(sql, *, variables=None, secret=False):
    flags = [part for key, value in (variables or {}).items() for part in ("-v", f"{key}={value}")]
    return compose(
        "exec", "-T", "db", "psql", "-U", "postgres", "-d", "workdesk", "-X", "-q", "-At",
        "-v", "ON_ERROR_STOP=1", *flags, data=sql, secret=secret,
    ).stdout.strip()


def request(url, *, method=None, data=None, headers=None, timeout=30):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    with HTTP.open(req, timeout=timeout) as response:
        return response.status, response.headers, response.read()


def api(path, token=None, *, body=None, data=None, content_type=None, timeout=30):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        data, content_type = json.dumps(body).encode(), "application/json"
    if content_type:
        headers["Content-Type"] = content_type
    try:
        return json.loads(request(API + path, data=data, headers=headers, timeout=timeout)[2])
    except urllib.error.HTTPError as error:
        raise Fail(f"{path} → HTTP {error.code}: {error.read().decode(errors='replace')[:300]}") from None
    except OSError as error:
        raise Fail(f"{path} → bağlantı hatası: {error}") from None


def login(username):
    form = urllib.parse.urlencode({"username": username, "password": DEMO_PASSWORD}).encode()
    return api("/auth/token", data=form, content_type="application/x-www-form-urlencoded")["access_token"]


def reachable(url, timeout=3):
    try:
        return request(url, timeout=timeout)[0] == 200
    except OSError:
        return False


def port_open(port):
    try:
        with socket.create_connection(("localhost", port), timeout=1):
            return True
    except OSError:
        return False


def wait_for(check, seconds, what):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(2)
    raise Fail(f"{what} {seconds} saniyede hazır olmadı.")


def env_values():
    path = BACKEND / ".env"
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line and not line.startswith("#"))
    return {key.strip(): value.strip() for key, value in pairs}


def state_dir():
    BACKUPS.mkdir(parents=True, exist_ok=True)
    (STATE / ".gitignore").write_text("*\n")


# --------------------------------------------------------------------------- ön koşullar


def docker_ready():
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def ensure_docker():
    if not shutil.which("docker"):
        raise Fail("Docker bulunamadı. Docker Desktop kurun: https://www.docker.com/products/docker-desktop/")
    if not docker_ready():
        if platform.system() != "Darwin":
            raise Fail("Docker çalışmıyor; Docker servisini başlatın.")
        info("Docker Desktop açılıyor…")
        subprocess.run(["open", "-a", "Docker"], check=False)
        wait_for(docker_ready, 180, "Docker")
    run(["docker", "compose", "version"])
    info("Docker hazır.")


def check_node():
    if not shutil.which("node") or not shutil.which("npm"):
        raise Fail("Node.js/npm bulunamadı. Node.js 22.12+ kurun: https://nodejs.org")
    version = run(["node", "-p", "process.versions.node"]).stdout.strip()
    major, minor = (int(part) for part in version.split(".")[:2])
    if not ((major == 20 and minor >= 19) or (major == 22 and minor >= 12) or major > 22):
        raise Fail(f"Node.js {version} eski; 22.12+ (veya 20.19+) gerekli.")
    info(f"Node.js {version}")


def ensure_ollama():
    if not shutil.which("ollama"):
        raise Fail("Ollama bulunamadı. https://ollama.com adresinden kurup komutu tekrarlayın.")
    url = OLLAMA + "/api/version"
    if not reachable(url):
        info("Ollama başlatılıyor…")
        opened = platform.system() == "Darwin" and subprocess.run(
            ["open", "-a", "Ollama"], capture_output=True).returncode == 0
        if not opened:
            with (STATE / "ollama.log").open("a") as log:
                subprocess.Popen(["ollama", "serve"], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                 start_new_session=True)
        wait_for(lambda: reachable(url), 90, "Ollama")
    info("Ollama hazır.")


# --------------------------------------------------------------------------- yapılandırma ve veritabanı


def ensure_config():
    env = BACKEND / ".env"
    if not env.exists():
        volumes = run(["docker", "volume", "ls", "--filter",
                       f"label=com.docker.compose.project={setup_local.PROJECT}", "-q"]).stdout.strip()
        if volumes:
            raise Fail(f"'{setup_local.PROJECT}' volume'u var ama backend/.env yok. Özgün .env dosyasını geri yükleyin.")
        try:
            setup_local.prepare_config(BACKEND)
        except RuntimeError as error:
            raise Fail(str(error)) from None
        info("backend/.env ve rastgele parolalar üretildi.")
    else:
        info("Mevcut backend/.env kullanılıyor.")
    if not (BACKEND / ".db-password").is_file():
        raise Fail("backend/.db-password yok; backend/README.md 'Manuel kurulum' adımlarını izleyin.")
    values = env_values()
    if len(values.get("WORKDESK_JWT_SECRET", "").encode()) < 32:
        raise Fail("backend/.env içinde WORKDESK_JWT_SECRET en az 32 bayt olmalı.")
    return values


def role_passwords(values):
    """API'nin kullandığı DSN'lerdeki parolaları DB rollerine uygulayacak SQL'i üretir."""
    statements = []
    for pool in setup_local.POOLS:
        dsn = values.get(f"WORKDESK_ODBC_{pool.upper()}", "")
        parts = dict(item.split("=", 1) for item in dsn.split(";") if "=" in item)
        if parts.get("SERVER") != "db" or parts.get("UID") != f"workdesk_{pool}" or not parts.get("PWD"):
            raise Fail(f"WORKDESK_ODBC_{pool.upper()} yerel Docker veritabanını (SERVER=db, UID=workdesk_{pool}) "
                       "göstermeli ve parola içermeli.")
        statements.append((f"workdesk_{pool}", parts["PWD"]))
    admin = BACKEND / ".db-admin-role-password"
    if admin.is_file() and admin.read_text().strip():
        statements.append(("workdesk_admin", admin.read_text().strip()))
    return "BEGIN;\n" + "".join(
        "ALTER ROLE {} PASSWORD '{}';\n".format(role, password.replace("'", "''")) for role, password in statements
    ) + "COMMIT;\n"


def check_port(port, service):
    running = compose("ps", "-q", "--status", "running", service).stdout.strip()
    if not running and port_open(port):
        raise Fail(f"{port} portu başka bir uygulamada. Kim kullanıyor: lsof -nP -iTCP:{port} -sTCP:LISTEN")


def backup():
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = BACKUPS / f"workdesk-{stamp}.dump"
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        result = subprocess.run(
            ["docker", "compose", "--profile", "local-db", "exec", "-T", "db",
             "pg_dump", "-U", "postgres", "-Fc", "workdesk"],
            cwd=BACKEND, stdout=stream, stderr=subprocess.PIPE,
        )
    if result.returncode:
        target.unlink()
        raise Fail("Veritabanı yedeği alınamadı; hiçbir şey değiştirilmedi.")
    info(f"Yedek: {target.relative_to(ROOT)}")
    return stamp


def start_db():
    check_port(DB_PORT, "db")
    compose("up", "-d", "--wait", "--wait-timeout", "180", "db", capture=False)
    # İlk açılışta geçici init sunucusu yalnız soketten yanıt verir; TCP yanıtı kurulumun bittiğini gösterir.
    wait_for(lambda: compose("exec", "-T", "db", "pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "workdesk",
                             check=False).returncode == 0, 180, "PostgreSQL")
    if psql("SELECT to_regclass('public.request') IS NOT NULL;") != "t":
        raise Fail("Veritabanı şeması kurulmamış. Günlükler: cd backend && docker compose logs db")


def is_populated():
    answer = psql("SELECT EXISTS(SELECT 1 FROM employee UNION ALL SELECT 1 FROM department "
                  "UNION ALL SELECT 1 FROM app_role UNION ALL SELECT 1 FROM request);")
    if answer not in ("t", "f"):
        raise Fail("Veritabanının boş olup olmadığı doğrulanamadı.")
    return answer == "t"


def reset_data(assume_yes):
    step("Sıfırlama: yedek al, veritabanı ve fiş volume'larını sil")
    if not assume_yes:
        if not sys.stdin.isatty():
            raise Fail("--sifirla veri siler; onay için terminalden çalıştırın veya --evet ekleyin.")
        if input("  Veritabanı ve yüklenen fişler SİLİNECEK. Onaylamak için SIL yazın: ").strip() != "SIL":
            raise Fail("Sıfırlama iptal edildi; hiçbir şey silinmedi.")
    config = json.loads(compose("config", "--format", "json", secret=True).stdout)
    volumes = [config["volumes"][name]["name"] for name in ("database", "receipts")]
    existing = run(["docker", "volume", "ls", "-q"]).stdout.split()
    if volumes[0] in existing:
        start_db()
        stamp = backup()
        if compose("ps", "-a", "-q", "api").stdout.strip():
            files = BACKUPS / f"fisler-{stamp}"
            compose("cp", "api:/app/storage", str(files))
            info(f"Fiş yedeği: {files.relative_to(ROOT)}")
    compose("rm", "-s", "-f", "api", "db")
    for volume in volumes:
        if volume in existing:
            run(["docker", "volume", "rm", volume])
            info(f"Silindi: {volume}")


def prepare_database(values):
    passwords = role_passwords(values)  # yapılandırma hatalıysa DB'ye dokunmadan dur
    start_db()
    if is_populated():
        info("Mevcut veri bulundu; yedek alınıp şema nesneleri güncelleniyor (veri silinmez).")
        backup()
        psql("".join((DB_DIR / name).read_text(encoding="utf-8") + "\n" for name in UPGRADE))
        psql(passwords, secret=True)
    else:
        psql(passwords, secret=True)
        psql((DB_DIR / "seed_minimal.sql").read_text(encoding="utf-8"))
        info("Küçük demo verisi yüklendi.")
    psql((DB_DIR / "demo_refresh.sql").read_text(encoding="utf-8"))
    info("Döviz kurları ve 7 günlük menü bugüne göre güncel.")


def start_api():
    check_port(API_PORT, "api")
    try:
        compose("up", "--build", "-d", "--wait", "--wait-timeout", "240", capture=False)
    except Fail:
        compose("logs", "--tail", "40", "api", capture=False, check=False)
        raise
    wait_for(lambda: reachable(API + "/health/ready", timeout=15), 90, "API (/health/ready)")
    info(f"API hazır: {API}/docs")


# --------------------------------------------------------------------------- modeller ve mevzuat


def models(values):
    return (values.get("WORKDESK_CHAT_MODEL") or setup_local.MODELS[0],
            values.get("WORKDESK_EMBEDDING_MODEL") or setup_local.MODELS[1])


def prepare_models(values):
    chat, embedding = models(values)
    for model in (chat, embedding):
        if run(["ollama", "show", model], check=False).returncode:
            info(f"{model} indiriliyor…")
            run(["ollama", "pull", model], capture=False)
        else:
            info(f"{model} mevcut.")
    info("Modeller belleğe yükleniyor…")
    for route, body in (
        ("/api/embed", {"model": embedding, "input": ["hazırlık"], "keep_alive": "30m"}),
        # num_ctx backend ile aynı olmalı, yoksa ilk soruda model yeniden yüklenir.
        ("/api/generate", {"model": chat, "prompt": "Merhaba", "stream": False, "think": False,
                           "keep_alive": "30m", "options": {"num_ctx": 8192, "num_predict": 1}}),
    ):
        try:
            request(OLLAMA + route, data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json"}, timeout=300)
        except OSError as error:
            raise Fail(f"Model yüklenemedi ({body['model']}): {error}. Ollama'yı güncelleyip tekrar deneyin.") from None
    probe = f"import urllib.request; urllib.request.urlopen('{CONTAINER_OLLAMA}/api/tags', timeout=10)"
    if compose("exec", "-T", "api", "python", "-c", probe, check=False).returncode:
        raise Fail("API konteyneri bilgisayardaki Ollama'ya ulaşamıyor (host.docker.internal:11434). "
                   "Linux'ta OLLAMA_HOST=0.0.0.0 ile başlatın.")
    info("Modeller hazır; API konteyneri Ollama'ya ulaşıyor.")


def multipart(fields, filename, content):
    boundary = uuid.uuid4().hex
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
             for name, value in fields.items()]
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                 "Content-Type: text/plain\r\n\r\n".encode() + content + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def policy_metadata(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    header = dict((key.strip(), value.strip()) for key, value in
                  (item.split(":", 1) for item in lines[1].split("|")))
    return {"title": lines[0].split("—", 1)[1].strip(), "version": header["Sürüm"],
            "category": header["Kategori"], "effective_date": header["Yürürlük"]}


def version_key(version):
    return tuple(int(part) if part.isdigit() else 0 for part in version.split("."))


def load_policies():
    token = None
    for path in sorted((BACKEND / "examples").glob("*.txt")):
        meta = policy_metadata(path)
        rows = psql("SELECT doc_id || '|' || version FROM policy_document WHERE title = :'title';",
                    variables={"title": meta["title"]})
        existing = [row.split("|", 1) for row in rows.splitlines()]
        if any(version == meta["version"] for _, version in existing):
            continue
        token = token or login("zeynep.koc")
        data, content_type = multipart(meta, path.name, path.read_bytes())
        api("/policies", token, data=data, content_type=content_type, timeout=320)
        info(f"Yüklendi: {meta['title']} {meta['version']}")
        # Asistan eski sürümden yanıt vermesin: kayıt silinmez, pasife alınır.
        for doc_id, version in existing:
            if version_key(version) < version_key(meta["version"]):
                psql(f"UPDATE policy_document SET is_active = FALSE WHERE doc_id = {int(doc_id)};")
    info("Beş demo mevzuatı güncel sürümüyle yüklü.")


# --------------------------------------------------------------------------- arayüz


def process_command(pid):
    return subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()


def own_frontend_pid():
    try:
        pid = int(PID_FILE.read_text())
    except (OSError, ValueError):
        return None
    command = process_command(pid)
    return pid if "npm" in command or "vite" in command else None


def listener_is_this_repo(port):
    if not shutil.which("lsof"):
        return False
    pids = subprocess.run(["lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"],
                          capture_output=True, text=True).stdout.split()
    for pid in pids:
        out = subprocess.run(["lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
        if f"n{FRONTEND}" in out.splitlines():
            return True
    return False


def stop_frontend():
    pid = own_frontend_pid()
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        wait_for(lambda: not port_open(WEB_PORT), 20, "Arayüzün kapanması")
        info("Arayüz durduruldu.")
    PID_FILE.unlink(missing_ok=True)
    return bool(pid)


def start_frontend():
    stamp = FRONTEND / "node_modules" / ".package-lock.json"
    outdated = not stamp.exists() or (FRONTEND / "package-lock.json").stat().st_mtime > stamp.stat().st_mtime
    if port_open(WEB_PORT):
        if not (own_frontend_pid() or listener_is_this_repo(WEB_PORT)):
            raise Fail(f"{WEB_PORT} portu başka bir uygulamada. Kim kullanıyor: lsof -nP -iTCP:{WEB_PORT} -sTCP:LISTEN")
        if not outdated:
            info(f"Arayüz zaten çalışıyor: {WEB}")
            return
        if not stop_frontend():
            raise Fail("Bağımlılıklar değişmiş; elle başlattığınız 'npm run dev' sürecini kapatıp tekrar deneyin.")
    if outdated:
        info("npm ci…")
        run(["npm", "ci", "--no-audit", "--no-fund"], cwd=FRONTEND, capture=False)
    with FRONTEND_LOG.open("w") as log:
        process = subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND, stdout=log, stderr=log,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
    PID_FILE.write_text(str(process.pid))
    wait_for(lambda: process.poll() is not None or reachable(WEB + "/giris"), 90, "Arayüz")
    if process.poll() is not None:
        raise Fail(f"Arayüz başlamadı; günlük: {FRONTEND_LOG.relative_to(ROOT)}")
    info(f"Arayüz hazır: {WEB}/giris")


# --------------------------------------------------------------------------- duman testi


def smoke():
    failures = []
    tokens = {}

    def check(name, action):
        started = time.monotonic()
        try:
            detail = action() or ""
            print(f"  ✔ {name} {detail}".rstrip() + f"  ({time.monotonic() - started:.1f} sn)", flush=True)
        except Exception as error:  # her kontrol ayrı raporlanır
            failures.append(name)
            print(f"  ✘ {name}: {error}", flush=True)

    def expect(condition, message):
        if not condition:
            raise Fail(message)

    def token(user):
        if user not in tokens:
            tokens[user] = login(user)
        return tokens[user]

    def web():
        expect(b"WorkDesk" in request(WEB + "/giris")[2], "giriş sayfası beklenen içeriği döndürmedi")

    def cors():
        _, headers, _ = request(API + "/me", method="OPTIONS", headers={
            "Origin": WEB, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"})
        expect(headers.get("access-control-allow-origin") == WEB, "WORKDESK_CORS_ORIGINS arayüz adresini içermiyor")

    def accounts():
        for user, _ in ACCOUNTS:
            api("/me", token(user))
        return f"({len(ACCOUNTS)} hesap)"

    def dashboard():
        data = api("/dashboard", token("mert.kaya"))
        expect(data["today_menu"], "bugünün menüsü boş")
        expect(data["leave_balances"], "izin bakiyesi yok")

    def reports():
        for path in ("department-spend", "approval-duration", "license-cost"):
            api(f"/reports/{path}", token("ayse.demir"))

    def role_screens():
        api("/approvals", token("kerem.aydin"))
        api("/payments/pending", token("selin.ozturk"))

    def ask(question):
        # burak.yildiz UAT senaryolarında kullanılmaz; deneme sohbetleri test hesaplarının geçmişine karışmaz.
        user = token("burak.yildiz")
        session = api("/chat/sessions", user, body={})["session_id"]
        return api(f"/chat/sessions/{session}/messages", user, body={"message": question}, timeout=320)

    def menu_question():
        reply = ask("Bugün yemekte ne var?")
        expect(reply["intent"] == "MENU" and "menüsü:" in reply["content"], reply["content"][:200])

    def policy_question():
        reply = ask("Yurt dışı yemek masrafında üst limit ne?")
        expect(reply["sources"], f"kaynak yok: {reply['content'][:200]}")
        expect("60" in reply["content"], f"beklenen '60 EUR' yok: {reply['content'][:200]}")
        return f"→ {' '.join(reply['content'].split())[:90]}"

    check("API ve veritabanı havuzları", lambda: expect(api("/health/ready")["status"] == "ready", "hazır değil"))
    check("Arayüz", web)
    check("Arayüz → API erişimi (CORS)", cors)
    check("Demo hesaplarıyla giriş", accounts)
    check("Ana sayfa: menü ve izin bakiyesi", dashboard)
    check("Onay kutusu ve ödemeler", role_screens)
    check("Raporlar", reports)
    check("Asistan: menü sorusu", menu_question)
    check("Asistan: kaynaklı mevzuat yanıtı (model)", policy_question)
    return failures


# --------------------------------------------------------------------------- komutlar


def start(args):
    step("Ön koşullar")
    check_node()
    ensure_docker()
    ensure_ollama()
    step("Yapılandırma")
    values = ensure_config()
    if args.sifirla:
        role_passwords(values)  # hatalı yapılandırmayla veri silinmesin
        reset_data(args.evet)
    step("Veritabanı")
    prepare_database(values)
    step("API (Docker imajı güncel koddan derlenir)")
    start_api()
    step("Yapay zekâ modelleri")
    prepare_models(values)
    step("Mevzuat belgeleri")
    load_policies()
    step("Arayüz")
    start_frontend()
    step("Duman testi")
    failures = smoke()
    if failures:
        raise Fail(f"{len(failures)} kontrol başarısız; sistem UAT için hazır değil.")
    print(f"\n✅ WorkDesk UAT için hazır\n\n  Arayüz : {WEB}/giris\n  API    : {API}/docs\n"
          f"  Parola : {DEMO_PASSWORD} (bütün demo hesapları)")
    for user, role in ACCOUNTS:
        print(f"    {user:<14} {role}")
    print("\n  Test senaryoları : docs/proje/UAT_REHBERI.md\n  Durdurma         : python3 baslat.py durdur")
    if not args.tarayicisiz:
        webbrowser.open(WEB + "/giris")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("komut", nargs="?", default="baslat", choices=("baslat", "test", "durum", "durdur"))
    parser.add_argument("--sifirla", action="store_true", help="yedek alıp veritabanını ve fişleri silerek temiz başla")
    parser.add_argument("--evet", action="store_true", help="--sifirla onayını sorma")
    parser.add_argument("--tarayicisiz", action="store_true", help="sonunda tarayıcıyı açma")
    args = parser.parse_args()
    if args.sifirla and args.komut != "baslat":
        parser.error("--sifirla yalnız başlatırken kullanılır")
    if sys.version_info < (3, 12):
        parser.error("Python 3.12+ gerekli")
    sys.stdout.reconfigure(line_buffering=True)
    state_dir()
    try:
        if args.komut == "baslat":
            start(args)
        elif args.komut == "test":
            step("Duman testi")
            if smoke():
                raise SystemExit(1)
        elif args.komut == "durum":
            compose("ps", "-a", capture=False)
            for name, url in (("API", API + "/health/ready"), ("Arayüz", WEB + "/giris"),
                              ("Ollama", OLLAMA + "/api/version")):
                print(f"{name:<7} {'çalışıyor' if reachable(url, timeout=15) else 'yanıt yok'}  {url}")
        else:
            step("Durduruluyor (veri silinmez; Ollama açık kalır)")
            if not stop_frontend() and port_open(WEB_PORT):
                info(f"{WEB_PORT} portundaki süreç bu script'le başlatılmadı; açık bırakıldı.")
            compose("stop", capture=False)
    except Fail as error:
        print(f"\n❌ {error}", file=sys.stderr)
        raise SystemExit(1) from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None


if __name__ == "__main__":
    main()
