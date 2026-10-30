#!/usr/bin/env bash
# Runtime rollerine parola atar. Parolalar KAYNAK KODDA TUTULMAZ: ortam değişkenlerinden okunur ve psql'e
# komut satırı argümanı olarak değil, \getenv ile (süreç listesinde görünmeden) verilir.
#
#   export WORKDESK_PW_APP=... WORKDESK_PW_HR=... WORKDESK_PW_FINANCE=... WORKDESK_PW_ASSETS=...
#   export WORKDESK_PW_CAFETERIA=... WORKDESK_PW_MANAGEMENT=... WORKDESK_PW_REPORTING=... WORKDESK_PW_CHATBOT=...
#   export WORKDESK_PW_ADMIN=...        # migration hesabı; backend havuzlarına VERİLMEZ
#   PGHOST=... PGUSER=postgres PGDATABASE=workdesk db/set-role-passwords.sh
#
# İsteğe bağlı: her rol için güçlü rastgele parola üretmek ve .env'e yazılacak bağlantı satırlarını görmek için
#   GENERATE=1 db/set-role-passwords.sh      (parolalar yalnızca stdout'a yazılır; dosyaya kaydedilmez)
set -euo pipefail

roles=(app hr finance assets cafeteria management reporting chatbot admin)
for r in "${roles[@]}"; do
    var="WORKDESK_PW_$(echo "$r" | tr '[:lower:]' '[:upper:]')"
    if [ -z "${!var:-}" ]; then
        if [ "${GENERATE:-0}" = "1" ]; then
            export "$var=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
            echo "$var=${!var}"
        else
            echo "Eksik ortam değişkeni: $var (ya da GENERATE=1 kullanın)" >&2; exit 1
        fi
    fi
done

{
    for r in "${roles[@]}"; do
        echo "\\getenv pw WORKDESK_PW_$(echo "$r" | tr '[:lower:]' '[:upper:]')"
        echo "ALTER ROLE workdesk_$r PASSWORD :'pw';"
    done
} | psql -X -q -v ON_ERROR_STOP=1 >/dev/null
echo "9 rolün parolası atandı." >&2
