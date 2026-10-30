#!/usr/bin/env bash
# Q1-Q8 ve şema indeksleri için indeksli/indekssiz EXPLAIN (ANALYZE, BUFFERS) ölçümü -> db/perf/RESULTS.md
# Önkoşul: db/perf/gen_perf_data.sql ile yüklenmiş veritabanı (varsayılan: test container'ındaki "perf" veritabanı).
#   NAME=workdesk-dbtest DB=perf db/perf/run_explain.sh        # docker container içinde
#   LOCAL=1 PGHOST=... PGDATABASE=... db/perf/run_explain.sh   # doğrudan psql ile
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
OUT="${OUT:-$DIR/RESULTS.md}"
if [ "${LOCAL:-0}" = "1" ]; then
    ROOT="$(cd "$DIR/.." && pwd)"; PSQL=(psql -X -q -v ON_ERROR_STOP=1)
else
    NAME="${NAME:-workdesk-dbtest}"; DB="${DB:-perf}"; ROOT=/work
    PSQL=(docker exec -i "$NAME" psql -U postgres -d "$DB" -X -q -v ON_ERROR_STOP=1)
fi
sql() { sed "s#@ROOT@#$ROOT#g" | "${PSQL[@]}"; }

ver="$("${PSQL[@]}" -Atc 'select version()' | cut -d, -f1)"
counts="$("${PSQL[@]}" -Atc "select string_agg(relname || ' ' || to_char(n_live_tup, 'FM999G999G999'), ', ' order by n_live_tup desc) from pg_stat_user_tables where n_live_tup > 100000" )"
idx_before="$("${PSQL[@]}" -Atc "select count(*) from pg_indexes where schemaname='public'")"

body="$( { cat "$DIR/explain_helper.sql" "$DIR/run_case.sql" "$DIR/cases.sql"; } | sql )"

idx_after="$("${PSQL[@]}" -Atc "select count(*) from pg_indexes where schemaname='public'")"
{
    echo "# WorkDesk — İndeksli / indekssiz sorgu performansı"
    echo
    echo "- Üretim: \`db/perf/run_explain.sh\` ($(date '+%Y-%m-%d %H:%M'))"
    echo "- Ortam: $ver; Docker Desktop (macOS), varsayılan \`shared_buffers\`, tek bağlantı"
    echo "- Veri: \`db/perf/gen_perf_data.sql\` (scale=1). Büyük tablolar: $counts"
    echo "- Yöntem: her sorgu önce indeks yokken, sonra indeks varken \`EXPLAIN (ANALYZE, BUFFERS)\` ile 5 kez çalıştırıldı; ilk çalıştırma önbelleği ısıttığı için atıldı, **kalan 4'ün medyanı** (ms) alındı. Her ölçümden önce \`ANALYZE\`."
    echo "- Şemadaki indeks sayısı ölçüm öncesi/sonrası: $idx_before / $idx_after (şema indeksleri yerine konur, aday indeksler kaldırılır)."
    echo
    printf '%s\n' "$body"
} > "$OUT"
echo "Yazıldı: $OUT"
[ "$idx_before" = "$idx_after" ] || { echo "UYARI: indeks sayısı değişti ($idx_before -> $idx_after)"; exit 1; }
