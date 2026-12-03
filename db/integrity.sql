-- WorkDesk: tablolar arası bütünlük kuralları (PostgreSQL 16)
-- schema.sql'deki bildirimsel kısıtlara ek olarak, docs/proje/REVIEW.md'de "açık" kalan ve tek tabloyla ifade edilemeyen
-- kuralları veritabanında uygular. Kurulum sırası: schema.sql -> integrity.sql -> functions.sql -> views.sql -> roles.sql
-- Yeniden çalıştırılabilir (idempotent).
--
-- TOPLU YÜKLEME NOTU: Satır tetikleyicileri COPY sırasında da çalışır. 250k+ satırlık geçmiş veri yüklenirken
--   ALTER TABLE request, approval_step, reimbursement_payment, audit_log DISABLE TRIGGER USER;
-- ile kapatılıp yükleme sonrası ENABLE TRIGGER USER yapılabilir; ardından db/checks.sql ile tutarlılık doğrulanır.

SET client_min_messages = warning;   -- DROP ... IF EXISTS bildirimlerini sustur

-- ---------------------------------------------------------------------------
-- 1. Bildirimsel kısıtlar
-- ---------------------------------------------------------------------------
ALTER TABLE employee   DROP CONSTRAINT IF EXISTS ck_employee_not_own_manager;
ALTER TABLE employee   ADD  CONSTRAINT ck_employee_not_own_manager CHECK (manager_id IS DISTINCT FROM employee_id);
ALTER TABLE department DROP CONSTRAINT IF EXISTS ck_department_not_own_parent;
ALTER TABLE department ADD  CONSTRAINT ck_department_not_own_parent CHECK (parent_dept_id IS DISTINCT FROM dept_id);

-- Onay adımı yaşam döngüsü tutarlılığı (Q2 karar süresi bu alanlara dayanır)
ALTER TABLE approval_step DROP CONSTRAINT IF EXISTS ck_step_decided_at;
ALTER TABLE approval_step ADD  CONSTRAINT ck_step_decided_at
    CHECK ((status IN ('APPROVED', 'REJECTED')) = (decided_at IS NOT NULL));
ALTER TABLE approval_step DROP CONSTRAINT IF EXISTS ck_step_pending_activated;
ALTER TABLE approval_step ADD  CONSTRAINT ck_step_pending_activated
    CHECK (status NOT IN ('PENDING', 'APPROVED', 'REJECTED') OR activated_at IS NOT NULL);
ALTER TABLE approval_step DROP CONSTRAINT IF EXISTS ck_step_waiting_inactive;
ALTER TABLE approval_step ADD  CONSTRAINT ck_step_waiting_inactive
    CHECK (status <> 'WAITING' OR (activated_at IS NULL AND decided_at IS NULL));
ALTER TABLE approval_step DROP CONSTRAINT IF EXISTS ck_step_time_order;
ALTER TABLE approval_step ADD  CONSTRAINT ck_step_time_order
    CHECK (decided_at IS NULL OR activated_at IS NULL OR decided_at >= activated_at);

-- Bir talebin aynı anda en fazla bir PENDING adımı olur (zincir sıralıdır)
CREATE UNIQUE INDEX IF NOT EXISTS uq_step_one_pending ON approval_step (request_id) WHERE status = 'PENDING';

-- ---------------------------------------------------------------------------
-- 2. Superclass/subclass: her talebin tam olarak bir (türüne uygun) alt kaydı olmalı  [REVIEW #1]
--    Yanlış tür ve çift alt kayıt zaten bileşik FK ile imkânsızdır; "hiç alt kaydı yok" durumu burada kapanır.
--    Kontrol COMMIT anında yapılır (DEFERRABLE), böylece talep + alt kayıt aynı transaction'da eklenebilir.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.trg_request_has_subtype() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    ok boolean;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM public.request WHERE request_id = NEW.request_id) THEN
        RETURN NULL;   -- aynı transaction'da silinmiş
    END IF;
    ok := CASE NEW.request_type
        WHEN 'LEAVE'    THEN EXISTS (SELECT 1 FROM public.leave_request    WHERE request_id = NEW.request_id)
        WHEN 'EXPENSE'  THEN EXISTS (SELECT 1 FROM public.expense_request WHERE request_id = NEW.request_id)
        WHEN 'VEHICLE'  THEN EXISTS (SELECT 1 FROM public.vehicle_request  WHERE request_id = NEW.request_id)
        WHEN 'SOFTWARE' THEN EXISTS (SELECT 1 FROM public.software_request WHERE request_id = NEW.request_id)
    END;
    IF NOT ok THEN
        RAISE EXCEPTION 'talep % (%) için alt tür kaydı yok; talep ve alt kayıt aynı transaction''da eklenmelidir',
            NEW.request_id, NEW.request_type USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS ctrg_request_has_subtype ON request;
CREATE CONSTRAINT TRIGGER ctrg_request_has_subtype
    AFTER INSERT ON request
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION public.trg_request_has_subtype();

-- ---------------------------------------------------------------------------
-- 3. Talep durum makinesi
--    DRAFT -> PENDING | CANCELLED ; PENDING -> APPROVED | REJECTED | CANCELLED | FULFILLED(yalnızca SOFTWARE)
--    APPROVED -> FULFILLED(yalnızca ödenmiş EXPENSE) | CANCELLED ; REJECTED/CANCELLED/FULFILLED son durumdur.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.trg_request_status_flow() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NEW.status = OLD.status THEN
        RETURN NEW;
    END IF;
    IF NEW.request_type <> OLD.request_type OR NEW.requester_id <> OLD.requester_id THEN
        RAISE EXCEPTION 'talebin türü ve sahibi değiştirilemez' USING ERRCODE = 'check_violation';
    END IF;
    IF NOT ((OLD.status, NEW.status) IN (
            ('DRAFT', 'PENDING'), ('DRAFT', 'CANCELLED'),
            ('PENDING', 'APPROVED'), ('PENDING', 'REJECTED'), ('PENDING', 'CANCELLED'), ('PENDING', 'FULFILLED'),
            ('APPROVED', 'FULFILLED'), ('APPROVED', 'CANCELLED'))) THEN
        RAISE EXCEPTION 'geçersiz durum geçişi: % -> %', OLD.status, NEW.status USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.status = 'FULFILLED' THEN
        IF NEW.request_type = 'SOFTWARE' AND OLD.status <> 'PENDING' THEN
            RAISE EXCEPTION 'yazılım talebi yalnızca onay zincirinden sonra FULFILLED olur' USING ERRCODE = 'check_violation';
        ELSIF NEW.request_type = 'EXPENSE' THEN
            IF OLD.status <> 'APPROVED' OR NOT EXISTS (
                    SELECT 1 FROM public.reimbursement_payment WHERE request_id = NEW.request_id) THEN
                RAISE EXCEPTION 'masraf talebi yalnızca onaylı ve ödemesi kayıtlı ise FULFILLED olur'
                    USING ERRCODE = 'check_violation';
            END IF;
        ELSIF NEW.request_type IN ('LEAVE', 'VEHICLE') THEN
            RAISE EXCEPTION '% talebi FULFILLED olamaz', NEW.request_type USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_request_status_flow ON request;
CREATE TRIGGER trg_request_status_flow
    BEFORE UPDATE OF status, request_type, requester_id ON request
    FOR EACH ROW EXECUTE FUNCTION public.trg_request_status_flow();

-- ---------------------------------------------------------------------------
-- 4. Onay adımı: kendi talebini onaylama yasağı, role üyelik, vekâlet geçerliliği
--    (schema.sql'de "tablolar arası kurallar onay transaction'ında doğrulanır" denen kurallar; ikinci güvence)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.trg_approval_step_rules() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    v_requester  integer;
    v_type       varchar;
    v_ok         boolean;
BEGIN
    SELECT requester_id, request_type INTO v_requester, v_type FROM public.request WHERE request_id = NEW.request_id;

    IF NEW.approver_id IS NOT NULL AND NEW.approver_id = v_requester THEN
        RAISE EXCEPTION 'talep sahibi kendi talebinin onaylayıcısı olamaz' USING ERRCODE = 'check_violation';
    END IF;

    IF TG_OP = 'UPDATE' AND OLD.status IN ('APPROVED', 'REJECTED', 'SKIPPED') AND NEW.status <> OLD.status THEN
        RAISE EXCEPTION 'tamamlanmış onay adımı yeniden açılamaz (% -> %)', OLD.status, NEW.status
            USING ERRCODE = 'check_violation';
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status IN ('APPROVED', 'REJECTED')
       AND (NEW.decided_by_id IS DISTINCT FROM OLD.decided_by_id OR NEW.decided_at IS DISTINCT FROM OLD.decided_at) THEN
        RAISE EXCEPTION 'verilmiş karar değiştirilemez' USING ERRCODE = 'check_violation';
    END IF;

    IF NEW.status IN ('APPROVED', 'REJECTED') AND NEW.decided_by_id IS NOT NULL THEN
        IF NEW.decided_by_id = v_requester THEN
            RAISE EXCEPTION 'talep sahibi kendi talebine karar veremez' USING ERRCODE = 'check_violation';
        END IF;
        IF NEW.approver_role_id IS NOT NULL THEN
            -- role atanan adım: karar veren o role sahip olmalı
            IF NOT EXISTS (SELECT 1 FROM public.employee_role
                           WHERE employee_id = NEW.decided_by_id AND role_id = NEW.approver_role_id) THEN
                RAISE EXCEPTION 'karar veren çalışan (%) adımın rolüne sahip değil', NEW.decided_by_id
                    USING ERRCODE = 'check_violation';
            END IF;
        ELSIF NEW.decided_by_id <> NEW.approver_id THEN
            -- kişiye atanan adımı başkası karara bağlıyorsa geçerli bir vekâlet gerekir
            SELECT EXISTS (
                SELECT 1 FROM public.approval_delegation d
                WHERE d.delegation_id = NEW.delegation_id
                  AND d.delegator_id = NEW.approver_id
                  AND d.delegate_id  = NEW.decided_by_id
                  AND NEW.decided_at::date BETWEEN d.start_date AND d.end_date
                  AND (d.request_type IS NULL OR d.request_type = v_type)
            ) INTO v_ok;
            IF NOT v_ok THEN
                RAISE EXCEPTION 'karar veren (%) atanan onaylayıcı (%) adına geçerli bir vekâlete sahip değil',
                    NEW.decided_by_id, NEW.approver_id USING ERRCODE = 'check_violation';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_approval_step_rules ON approval_step;
CREATE TRIGGER trg_approval_step_rules
    BEFORE INSERT OR UPDATE ON approval_step
    FOR EACH ROW EXECUTE FUNCTION public.trg_approval_step_rules();

-- ---------------------------------------------------------------------------
-- 5. Masraf ödemesi: yalnızca ONAYLI masraf talebi, yalnızca FINANCE rolündeki ödeyen
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.trg_payment_rules() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    v_type    varchar;
    v_status  varchar;
BEGIN
    SELECT request_type, status INTO v_type, v_status FROM public.request WHERE request_id = NEW.request_id;
    IF v_type IS DISTINCT FROM 'EXPENSE' OR v_status IS DISTINCT FROM 'APPROVED' THEN
        RAISE EXCEPTION 'ödeme yalnızca APPROVED masraf talebi için kaydedilebilir (tür=%, durum=%)', v_type, v_status
            USING ERRCODE = 'check_violation';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM public.employee_role er JOIN public.app_role r ON r.role_id = er.role_id
                   WHERE er.employee_id = NEW.paid_by AND r.code = 'FINANCE') THEN
        RAISE EXCEPTION 'ödemeyi yapan çalışan (%) FINANCE rolüne sahip değil', NEW.paid_by
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_payment_rules ON reimbursement_payment;
CREATE TRIGGER trg_payment_rules
    BEFORE INSERT ON reimbursement_payment
    FOR EACH ROW EXECUTE FUNCTION public.trg_payment_rules();

-- ---------------------------------------------------------------------------
-- 6. Denetim kaydı değiştirilemez (tek istisna: çalışan silinince actor_id SET NULL referans eylemi)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.trg_audit_immutable() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF TG_OP = 'UPDATE'
       AND NEW.actor_id IS NULL AND OLD.actor_id IS NOT NULL
       AND (NEW.log_id, NEW.entity_name, NEW.entity_id, NEW.action, NEW.old_value, NEW.new_value, NEW.created_at)
           IS NOT DISTINCT FROM
           (OLD.log_id, OLD.entity_name, OLD.entity_id, OLD.action, OLD.old_value, OLD.new_value, OLD.created_at) THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'audit_log kayıtları değiştirilemez ve silinemez' USING ERRCODE = 'insufficient_privilege';
END $$;

DROP TRIGGER IF EXISTS trg_audit_immutable ON audit_log;
CREATE TRIGGER trg_audit_immutable
    BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION public.trg_audit_immutable();

DROP TRIGGER IF EXISTS trg_audit_no_truncate ON audit_log;
CREATE TRIGGER trg_audit_no_truncate
    BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION public.trg_audit_immutable();

-- ---------------------------------------------------------------------------
-- 7. Hiyerarşi döngüleri: yönetici zinciri ve departman ağacı
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.trg_employee_manager_cycle() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NEW.manager_id IS NULL THEN RETURN NEW; END IF;
    IF EXISTS (
        WITH RECURSIVE up(employee_id, manager_id, depth) AS (
            SELECT employee_id, manager_id, 1 FROM public.employee WHERE employee_id = NEW.manager_id
            UNION ALL
            SELECT e.employee_id, e.manager_id, up.depth + 1 FROM public.employee e
            JOIN up ON e.employee_id = up.manager_id WHERE up.depth < 100 AND e.employee_id <> NEW.employee_id
        )
        SELECT 1 FROM up WHERE manager_id = NEW.employee_id
    ) THEN
        RAISE EXCEPTION 'yönetici zincirinde döngü oluşur (employee=%, manager=%)', NEW.employee_id, NEW.manager_id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_employee_manager_cycle ON employee;
CREATE TRIGGER trg_employee_manager_cycle
    BEFORE INSERT OR UPDATE OF manager_id ON employee
    FOR EACH ROW EXECUTE FUNCTION public.trg_employee_manager_cycle();

CREATE OR REPLACE FUNCTION public.trg_department_cycle() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NEW.parent_dept_id IS NULL THEN RETURN NEW; END IF;
    IF EXISTS (
        WITH RECURSIVE up(dept_id, parent_dept_id, depth) AS (
            SELECT dept_id, parent_dept_id, 1 FROM public.department WHERE dept_id = NEW.parent_dept_id
            UNION ALL
            SELECT d.dept_id, d.parent_dept_id, up.depth + 1 FROM public.department d
            JOIN up ON d.dept_id = up.parent_dept_id WHERE up.depth < 100 AND d.dept_id <> NEW.dept_id
        )
        SELECT 1 FROM up WHERE parent_dept_id = NEW.dept_id
    ) THEN
        RAISE EXCEPTION 'departman hiyerarşisinde döngü oluşur (dept=%, parent=%)', NEW.dept_id, NEW.parent_dept_id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_department_cycle ON department;
CREATE TRIGGER trg_department_cycle
    BEFORE INSERT OR UPDATE OF parent_dept_id ON department
    FOR EACH ROW EXECUTE FUNCTION public.trg_department_cycle();

-- ---------------------------------------------------------------------------
-- 8. Reddedilen veya iptal edilen masrafın fişi serbest kalır (kayıt ve dosya geçmişte korunur).
--    Araç rezervasyonundaki is_active kalıbıyla aynıdır; ödenmiş/onaylı/bekleyen fiş tekrar kullanılamaz.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.trg_request_release_receipts() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    UPDATE public.receipt_file SET is_active = FALSE WHERE request_id = NEW.request_id AND is_active;
    RETURN NULL;
END $$;

DROP TRIGGER IF EXISTS trg_request_release_receipts ON request;
CREATE TRIGGER trg_request_release_receipts
    AFTER UPDATE OF status ON request
    FOR EACH ROW WHEN (NEW.request_type = 'EXPENSE' AND NEW.status IN ('REJECTED', 'CANCELLED'))
    EXECUTE FUNCTION public.trg_request_release_receipts();
