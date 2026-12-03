#!/usr/bin/env bash
# Eşzamanlılık: aynı çalışanın izin onayları sıralanır. Sonraki işlem güncel bakiyeyi ve onaylı izinleri görür.
# docs/proje/YETKILENDIRME_MODELI.md §9: "İki ayrı izin onayı kalan bakiyeyi -5'in altına indirdiğinde işlemlerden biri reddedilir."
#
# Fixture KALICI yazılır (iki ayrı oturum gerekir); bu yüzden yalnızca db/tests/run.sh'ın tek kullanımlık container'ında çalışır.
set -euo pipefail
NAME="${NAME:?NAME (test container adı) gerekli; db/tests/run.sh üzerinden çalıştırın}"
psql_() { docker exec -i "$NAME" psql -U postgres -d workdesk -X -q -A -t -v ON_ERROR_STOP=1 "$@"; }

if [ "$(psql_ -c "select count(*) from audit_log")" != "0" ]; then
    echo "audit_log boş değil: bu test yalnızca temiz test container'ında çalışır"; exit 1
fi

# Deniz (233): 14 hak, 12 kullanılan -> kalan 2. İki izin x 4 gün: ilk onay kalan -2, ikinci onay -6 olurdu.
psql_ <<'SQL'
BEGIN;
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status) VALUES
    (930001, 233, 12, 'LEAVE', 'eşzamanlı A', 'PENDING'), (930002, 233, 12, 'LEAVE', 'eşzamanlı B', 'PENDING');
INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) VALUES
    (930001, 1, date_trunc('year', CURRENT_DATE)::date + 200, date_trunc('year', CURRENT_DATE)::date + 203, 4),
    (930002, 1, date_trunc('year', CURRENT_DATE)::date + 210, date_trunc('year', CURRENT_DATE)::date + 213, 4);
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
SELECT r, 1, 101, 101, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour' FROM unnest(ARRAY[930001, 930002]) r;
COMMIT;
SQL

# A: işlemi açık tutar (kilidi 4 sn elinde tutar). B: 1 sn sonra başlar ve kilidi bekler.
( psql_ -c "BEGIN; SET LOCAL ROLE workdesk_app; SELECT public.workdesk_apply_request_effect(930001, 101, NULL, FALSE); SELECT pg_sleep(4); COMMIT;" >/tmp/wd_conc_a.$$ 2>&1; echo $? >/tmp/wd_conc_a.rc.$$ ) &
sleep 1
start=$(date +%s)
set +e
psql_ -c "BEGIN; SET LOCAL ROLE workdesk_app; SELECT public.workdesk_apply_request_effect(930002, 101, NULL, FALSE); COMMIT;" >/tmp/wd_conc_b.$$ 2>&1
rc_b=$?
set -e
waited=$(( $(date +%s) - start ))
wait
rc_a=$(cat /tmp/wd_conc_a.rc.$$)

fail=0
check() { if [ "$2" = "$3" ]; then echo "   PASS: $1 = $3"; else echo "   FAIL: $1 (beklenen $3, gelen $2)"; fail=1; fi; }

check "A oturumu başarılı (rc)" "$rc_a" "0"
check "B oturumu reddedildi (rc != 0)" "$([ "$rc_b" != "0" ] && echo yes || echo no)" "yes"
if grep -q "kalan bakiye -5" /tmp/wd_conc_b.$$; then check "B hatası -5 sınırından" "bakiye" "bakiye"; else echo "   FAIL: B hatası beklenen mesajı içermiyor:"; cat /tmp/wd_conc_b.$$; fail=1; fi
check "B kilidi bekledi (>= 2 sn)" "$([ "$waited" -ge 2 ] && echo yes || echo no)" "yes"
check "used_days yalnızca A kadar arttı (12 -> 16)" "$(psql_ -c "select used_days from leave_balance where employee_id=233 and leave_type_id=1 and year=EXTRACT(YEAR FROM CURRENT_DATE)::int")" "16"
check "A izni balance_applied" "$(psql_ -c "select balance_applied from leave_request where request_id=930001")" "t"
check "B izni balance_applied FALSE (geri alındı)" "$(psql_ -c "select balance_applied from leave_request where request_id=930002")" "f"

# Aynı onayın iki oturumdan aynı anda işlenmesi: bakiye bir kez düşer
psql_ <<'SQL'
BEGIN;
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status) VALUES (930003, 1043, 11, 'LEAVE', 'çift çağrı', 'PENDING');
INSERT INTO leave_balance (employee_id, leave_type_id, year, entitled_days, used_days)
    VALUES (1043, 1, EXTRACT(YEAR FROM CURRENT_DATE)::int + 1, 14, 0) ON CONFLICT DO NOTHING;
INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count)
    VALUES (930003, 1, (date_trunc('year', CURRENT_DATE) + interval '1 year 20 days')::date, (date_trunc('year', CURRENT_DATE) + interval '1 year 22 days')::date, 3);
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
    VALUES (930003, 1, 205, 205, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour');
COMMIT;
SQL
( psql_ -c "BEGIN; SET LOCAL ROLE workdesk_app; SELECT public.workdesk_apply_request_effect(930003, 205, NULL, FALSE); SELECT pg_sleep(3); COMMIT;" >/tmp/wd_conc_c.$$ 2>&1; echo $? >/tmp/wd_conc_c.rc.$$ ) &
sleep 1
set +e
psql_ -c "BEGIN; SET LOCAL ROLE workdesk_app; SELECT public.workdesk_apply_request_effect(930003, 205, NULL, FALSE); COMMIT;" >/tmp/wd_conc_d.$$ 2>&1
rc_d=$?
set -e
wait
check "çift çağrı: ilk oturum başarılı" "$(cat /tmp/wd_conc_c.rc.$$)" "0"
check "çift çağrı: ikinci oturum reddedildi" "$([ "$rc_d" != "0" ] && echo yes || echo no)" "yes"
check "çift çağrı: bakiye yalnızca bir kez düştü (3 gün)" "$(psql_ -c "select used_days from leave_balance where employee_id=1043 and leave_type_id=1 and year=EXTRACT(YEAR FROM CURRENT_DATE)::int + 1")" "3"

# Önceki sürümden kalan çakışan talepler farklı izin türü bakiyelerini kullanır.
psql_ <<'SQL'
BEGIN;
INSERT INTO request (request_id, requester_id, project_id, request_type, title, status) VALUES
    (930004, 1042, 11, 'LEAVE', 'çakışan yıllık izin', 'PENDING'),
    (930005, 1042, 11, 'LEAVE', 'çakışan mazeret izni', 'PENDING');
INSERT INTO leave_request (request_id, leave_type_id, start_date, end_date, day_count) VALUES
    (930004, 1, date_trunc('year', CURRENT_DATE)::date + 300, date_trunc('year', CURRENT_DATE)::date + 301, 2),
    (930005, 2, date_trunc('year', CURRENT_DATE)::date + 301, date_trunc('year', CURRENT_DATE)::date + 301, 1);
INSERT INTO approval_step (request_id, step_no, approver_id, decided_by_id, status, activated_at, decided_at)
SELECT r, 1, 101, 101, 'APPROVED', now() - interval '2 hours', now() - interval '1 hour' FROM unnest(ARRAY[930004, 930005]) r;
COMMIT;
SQL
(
    psql_ -c "BEGIN; SET LOCAL ROLE workdesk_app; SELECT public.workdesk_apply_request_effect(930004, 101, NULL, FALSE);
        UPDATE request SET status='APPROVED' WHERE request_id=930004; SELECT pg_sleep(3); COMMIT;" >/tmp/wd_conc_e.$$ 2>&1
) &
pid_e=$!
sleep 1
set +e
psql_ -c "BEGIN; SET LOCAL ROLE workdesk_app; SELECT public.workdesk_apply_request_effect(930005, 101, NULL, FALSE);
    UPDATE request SET status='APPROVED' WHERE request_id=930005; COMMIT;" >/tmp/wd_conc_f.$$ 2>&1
rc_f=$?
wait "$pid_e"
rc_e=$?
set -e
check "çakışan izinler: ilk onay başarılı" "$rc_e" "0"
check "çakışan izinler: ikinci onay reddedildi" "$([ "$rc_f" != "0" ] && echo yes || echo no)" "yes"
check "çakışan izinler: ret nedeni tarih çakışması" "$(grep -c 'bu tarihlerde onaylanmış başka bir izin var' /tmp/wd_conc_f.$$ || true)" "1"
check "çakışan izinler: ikinci izin bakiyesi düşmedi" "$(psql_ -c "select balance_applied from leave_request where request_id=930005")" "f"

rm -f /tmp/wd_conc_*."$$"
[ "$fail" = "0" ] && echo "   OK: concurrency.sh" || exit 1
