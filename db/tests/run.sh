#!/usr/bin/env bash
# WorkDesk DB test paketi. İzole, geçici bir PostgreSQL 16 + pgvector container'ında sıfırdan kurulum yapar,
# bütünlük/iş akışı/yetki testlerini çalıştırır ve container'ı siler. Test sırasında dışarıdan hiçbir şey indirilmez
# (pgvector/pgvector:pg16 imajı yerelde bulunmalı: backend/compose.yaml aynı imajı kullanır).
#
#   db/tests/run.sh            # tümünü çalıştır
#   KEEP=1 db/tests/run.sh     # bitince container'ı silme (incelemek için)
set -euo pipefail

DB_DIR="$(cd "$(dirname "$0")/.." && pwd)"
NAME="${NAME:-workdesk-dbtest-run}"
IMAGE="${IMAGE:-pgvector/pgvector:pg16}"
PSQL=(docker exec -i "$NAME" psql -U postgres -d workdesk -v ON_ERROR_STOP=1 -X -q)

cleanup() { [ "${KEEP:-0}" = "1" ] || docker rm -f "$NAME" >/dev/null 2>&1 || true; }
trap cleanup EXIT

docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" -e POSTGRES_PASSWORD=testonly -e POSTGRES_DB=workdesk \
    -v "$DB_DIR:/work:ro" "$IMAGE" postgres -c timezone=Europe/Istanbul >/dev/null
for _ in $(seq 1 60); do
    docker exec "$NAME" pg_isready -U postgres -d workdesk >/dev/null 2>&1 && \
        docker exec "$NAME" psql -U postgres -d workdesk -Atc 'select 1' >/dev/null 2>&1 && break
    sleep 1
done

echo "== Kurulum: schema -> integrity -> functions -> views -> indexes_analytics -> roles -> seed"
for f in schema integrity functions views indexes_analytics roles seed_minimal; do
    "${PSQL[@]}" -f "/work/$f.sql" >/dev/null
    echo "   $f.sql"
done

fail=0
total=0
for t in "$DB_DIR"/tests/0*.sql; do
    name="$(basename "$t")"
    if out="$("${PSQL[@]}" -f "/work/tests/$name" 2>&1)"; then
        passed=$(printf '%s\n' "$out" | grep -c 'PASS' || true)
        total=$((total + passed))
        echo "== $name: $passed kontrol geçti"
        [ "${VERBOSE:-0}" = "1" ] && printf '%s\n' "$out" | sed 's/^psql:[^ ]* NOTICE:  //'
    else
        printf '%s\n' "$out" | sed 's/^psql:[^ ]* NOTICE:  //' | grep -v '^PASS' | tail -15
        echo "!! $name BAŞARISIZ"
        fail=1
    fi
done
echo "   toplam SQL kontrolü: $total"

if [ -x "$DB_DIR/tests/concurrency.sh" ]; then
    echo "== concurrency.sh"
    NAME="$NAME" "$DB_DIR/tests/concurrency.sh" || fail=1
fi

[ "$fail" = "0" ] && echo "TÜM TESTLER GEÇTİ" || { echo "BAŞARISIZ TEST VAR"; exit 1; }
