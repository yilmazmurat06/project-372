-- WorkDesk: toplu yükleme sonrası tutarlılık denetimi (salt okunur). Her satır bir kural; `violations` 0 olmalıdır.
-- Satır tetikleyicileri toplu yükleme sırasında kapatıldıysa (integrity.sql başlığındaki not) yükleme sonrası bu dosya çalıştırılır:
--   psql -f db/checks.sql          -> herhangi bir ihlal varsa son satırda FAILED yazar.
\pset format aligned
\set ON_ERROR_STOP on

CREATE TEMP TABLE _checks (rule text, violations bigint);

INSERT INTO _checks SELECT 'her talebin türüne uygun tam bir alt kaydı var', count(*) FROM request r
 WHERE NOT CASE r.request_type
        WHEN 'LEAVE'    THEN EXISTS (SELECT 1 FROM leave_request    WHERE request_id = r.request_id)
        WHEN 'EXPENSE'  THEN EXISTS (SELECT 1 FROM expense_request  WHERE request_id = r.request_id)
        WHEN 'VEHICLE'  THEN EXISTS (SELECT 1 FROM vehicle_request  WHERE request_id = r.request_id)
        WHEN 'SOFTWARE' THEN EXISTS (SELECT 1 FROM software_request WHERE request_id = r.request_id) END;

-- Hiç onaya gönderilmemiş (onay adımı açılmamış) iptal edilen taslak kapsam dışıdır: durum makinesi DRAFT -> CANCELLED'a
-- izin verir ve taslakta kalem/fiş tamamlığı aranmaz.
INSERT INTO _checks SELECT 'GÖNDERİLMİŞ masraf talebinde en az bir kalem ve her kalemin fişi var', count(*) FROM request r
 JOIN expense_request e USING (request_id)
 WHERE r.status <> 'DRAFT'
   AND NOT (r.status = 'CANCELLED' AND NOT EXISTS (SELECT 1 FROM approval_step s WHERE s.request_id = r.request_id))
   AND (NOT EXISTS (SELECT 1 FROM expense_item i WHERE i.request_id = r.request_id)
    OR EXISTS (SELECT 1 FROM expense_item i LEFT JOIN receipt_file f USING (request_id, item_no)
               WHERE i.request_id = r.request_id AND f.file_id IS NULL));

INSERT INTO _checks SELECT 'fişin etkinliği masraf talebinin durumuyla uyumlu', count(*) FROM receipt_file f
 JOIN request r USING (request_id) WHERE f.is_active <> (r.status NOT IN ('REJECTED', 'CANCELLED'));

INSERT INTO _checks SELECT 'talep sahibi kendi talebinin onaylayıcısı/karar vereni değil', count(*) FROM approval_step s
 JOIN request r USING (request_id) WHERE s.approver_id = r.requester_id OR s.decided_by_id = r.requester_id;

INSERT INTO _checks SELECT 'role atanan adımda karar veren o role sahip', count(*) FROM approval_step s
 WHERE s.approver_role_id IS NOT NULL AND s.decided_by_id IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM employee_role er WHERE er.employee_id = s.decided_by_id AND er.role_id = s.approver_role_id);

INSERT INTO _checks SELECT 'vekâleten verilen kararda geçerli vekâlet var', count(*) FROM approval_step s
 JOIN request r USING (request_id)
 WHERE s.approver_id IS NOT NULL AND s.decided_by_id IS NOT NULL AND s.decided_by_id <> s.approver_id
   AND NOT EXISTS (SELECT 1 FROM approval_delegation d WHERE d.delegation_id = s.delegation_id
        AND d.delegator_id = s.approver_id AND d.delegate_id = s.decided_by_id
        AND s.decided_at::date BETWEEN d.start_date AND d.end_date
        AND (d.request_type IS NULL OR d.request_type = r.request_type));

INSERT INTO _checks SELECT 'PENDING talebin tam bir PENDING adımı var', count(*) FROM request r
 WHERE r.status = 'PENDING' AND (SELECT count(*) FROM approval_step s WHERE s.request_id = r.request_id AND s.status = 'PENDING') <> 1;

INSERT INTO _checks SELECT 'APPROVED/FULFILLED talebin bütün adımları APPROVED (SKIPPED hariç)', count(*) FROM request r
 WHERE r.status IN ('APPROVED', 'FULFILLED') AND EXISTS (SELECT 1 FROM approval_step s WHERE s.request_id = r.request_id AND s.status IN ('WAITING', 'PENDING', 'REJECTED'));

INSERT INTO _checks SELECT 'REJECTED talepte tam bir REJECTED adım var', count(*) FROM request r
 WHERE r.status = 'REJECTED' AND (SELECT count(*) FROM approval_step s WHERE s.request_id = r.request_id AND s.status = 'REJECTED') <> 1;

INSERT INTO _checks SELECT 'ödeme yalnızca masraf talebine, ödeyen FINANCE rolünde', count(*) FROM reimbursement_payment p
 JOIN request r USING (request_id)
 WHERE r.request_type <> 'EXPENSE' OR r.status NOT IN ('APPROVED', 'FULFILLED')
    OR NOT EXISTS (SELECT 1 FROM employee_role er JOIN app_role a USING (role_id) WHERE er.employee_id = p.paid_by AND a.code = 'FINANCE');

INSERT INTO _checks SELECT 'FULFILLED masraf talebinin ödemesi var', count(*) FROM request r
 WHERE r.request_type = 'EXPENSE' AND r.status = 'FULFILLED' AND NOT EXISTS (SELECT 1 FROM reimbursement_payment p WHERE p.request_id = r.request_id);

INSERT INTO _checks SELECT 'ödeme tutarı kalemlerin TL toplamına eşit (kuruş)', count(*) FROM reimbursement_payment p
 JOIN v_expense_request_total t USING (request_id) WHERE abs(p.amount_try - t.total_try) > 0.005;

INSERT INTO _checks SELECT 'FULFILLED yazılım talebinin koltuk sayısı kadar lisansı var', count(*) FROM request r
 JOIN software_request s USING (request_id)
 WHERE r.status = 'FULFILLED' AND (SELECT count(*) FROM software_license l WHERE l.request_id = r.request_id) <> s.seat_count;

INSERT INTO _checks SELECT 'balance_applied yalnızca APPROVED izinde TRUE', count(*) FROM leave_request l
 JOIN request r USING (request_id) WHERE l.balance_applied AND r.status <> 'APPROVED';

INSERT INTO _checks SELECT 'kalan izin bakiyesi en az -5', count(*) FROM leave_balance WHERE entitled_days - used_days < -5;

INSERT INTO _checks SELECT 'atanmış araç yalnızca onaylı (aktif) araç talebinde', count(*) FROM vehicle_request v
 JOIN request r USING (request_id) WHERE v.vehicle_id IS NOT NULL AND v.is_active AND r.status NOT IN ('APPROVED');

INSERT INTO _checks SELECT 'adım zamanları tutarlı (karar >= aktivasyon)', count(*) FROM approval_step
 WHERE decided_at < activated_at;

INSERT INTO _checks SELECT 'yönetici zincirinde kendi kendinin yöneticisi yok', count(*) FROM employee WHERE manager_id = employee_id;

-- Taslakta (ve hiç gönderilmeden iptal edilen taslakta) kuru olmayan kalem olabilir; gönderim bunu reddeder.
INSERT INTO _checks SELECT 'gönderilmiş talepte döviz kalemlerinin harcama tarihinde/öncesinde kuru var', count(*) FROM v_expense_item_try t
 JOIN request r USING (request_id)
 WHERE t.rate_to_try IS NULL AND r.status <> 'DRAFT'
   AND NOT (r.status = 'CANCELLED' AND NOT EXISTS (SELECT 1 FROM approval_step s WHERE s.request_id = r.request_id));

SELECT rule AS "kural", violations AS "ihlal" FROM _checks ORDER BY 2 DESC, 1;
SELECT CASE WHEN sum(violations) = 0 THEN 'OK: tüm tutarlılık kuralları sağlanıyor' ELSE 'FAILED: ' || sum(violations) || ' ihlal' END AS "sonuç" FROM _checks;
