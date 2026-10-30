#!/usr/bin/env bash
# WorkDesk veritabanı kurulumu (süper kullanıcı/kurulum hesabıyla). Sırasıyla:
#   schema -> integrity -> functions -> views -> indexes_analytics -> roles [-> seed_minimal]
# Bağlantı standart libpq ortam değişkenleriyle verilir (PGHOST, PGPORT, PGUSER, PGDATABASE, PGPASSWORD).
# Veritabanı önceden oluşturulmuş olmalıdır (pgvector ve btree_gist eklentileri kullanılabilir olmalı).
#
#   PGHOST=localhost PGUSER=postgres PGDATABASE=workdesk db/install.sh            # yalnızca şema, rol, view
#   SEED=1 PGHOST=... db/install.sh                                              # + demo/test seed'i
#
# Rol parolaları ayrı atanır: db/set-role-passwords.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
FILES=(schema integrity functions views indexes_analytics roles)
[ "${SEED:-0}" = "1" ] && FILES+=(seed_minimal)
for f in "${FILES[@]}"; do
    echo "-> $f.sql"
    psql -X -q -v ON_ERROR_STOP=1 -f "$DIR/$f.sql" >/dev/null
done
echo "Kurulum tamam. Sonraki adım: db/set-role-passwords.sh (rol parolaları), ardından backend .env içindeki 8 ODBC bağlantısı."
