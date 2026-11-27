-- WorkDesk: dar kapsamlı iş akışı fonksiyonu (PostgreSQL 16)
-- Sözleşme: backend/DB_CONTRACT.md "Atomik kaynak etkisi fonksiyonu".
-- Kurulum sırası: schema.sql -> integrity.sql -> functions.sql -> views.sql -> roles.sql
--
-- Fonksiyon COMMIT/ROLLBACK yapmaz; çağıran onay transaction'ının parçasıdır. Backend çağrı sırasında talep
-- satırını kilitlemiş ve son adıma kararı yazmıştır, talep henüz PENDING'dir (APPROVED/FULFILLED durumunu
-- backend yazar). Hata durumunda EXCEPTION fırlatılır ve bütün onay transaction'ı geri alınır.
--
-- Hata kodları (backend bunları 409'a çevirir): P0001 = iş kuralı/durum hatası, 23514 = bakiye alt sınırı,
-- 23P01 = araç zaman çakışması (exclusion constraint).

CREATE OR REPLACE FUNCTION public.workdesk_apply_request_effect(
    p_request_id  bigint,
    p_actor_id    integer,
    p_vehicle_id  integer,
    p_cancel      boolean
) RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    v_req       public.request%ROWTYPE;
    v_leave     public.leave_request%ROWTYPE;
    v_vreq      public.vehicle_request%ROWTYPE;
    v_soft      public.software_request%ROWTYPE;
    v_bal       public.leave_balance%ROWTYPE;
    v_product   public.software_product%ROWTYPE;
    v_vehicle   public.vehicle%ROWTYPE;
    v_year      smallint;
    v_end       date;
BEGIN
    IF p_request_id IS NULL OR p_actor_id IS NULL OR p_cancel IS NULL THEN
        RAISE EXCEPTION 'request_id, actor_id ve cancel zorunludur';
    END IF;

    -- Gerçek aktör: aktif çalışan + hesap sahibi
    PERFORM 1 FROM public.employee e
        JOIN public.user_account u ON u.employee_id = e.employee_id
        WHERE e.employee_id = p_actor_id AND e.is_active;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'aktör aktif bir çalışan hesabı değil (employee_id=%)', p_actor_id;
    END IF;

    SELECT * INTO v_req FROM public.request WHERE request_id = p_request_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'talep bulunamadı (request_id=%)', p_request_id;
    END IF;

    -- ------------------------------------------------------------------
    -- Onaylı iznin iptali: günler iade edilir
    -- ------------------------------------------------------------------
    IF p_cancel THEN
        IF v_req.request_type <> 'LEAVE' THEN
            RAISE EXCEPTION 'yalnızca izin talebi için iade yapılabilir';
        END IF;
        IF v_req.requester_id <> p_actor_id AND NOT EXISTS (
            SELECT 1 FROM public.employee_role er JOIN public.app_role r USING (role_id)
            WHERE er.employee_id = p_actor_id AND r.code = 'HR'
        ) THEN
            RAISE EXCEPTION 'izin iptalini yalnızca talep sahibi veya İK yapabilir';
        END IF;
        IF v_req.status <> 'APPROVED' THEN
            RAISE EXCEPTION 'yalnızca APPROVED izin iade edilebilir (durum=%)', v_req.status;
        END IF;

        SELECT * INTO v_leave FROM public.leave_request WHERE request_id = p_request_id FOR UPDATE;
        IF NOT FOUND OR NOT v_leave.balance_applied THEN
            RAISE EXCEPTION 'bu izin için bakiye düşülmemiş; iade edilecek gün yok';
        END IF;

        IF v_req.requester_id = p_actor_id AND v_leave.start_date <= CURRENT_DATE THEN
            RAISE EXCEPTION 'başlamış izin iptal edilemez; düzeltme için İK gerekli';
        END IF;

        v_year := EXTRACT(YEAR FROM v_leave.start_date)::smallint;
        SELECT * INTO v_bal FROM public.leave_balance
            WHERE employee_id = v_req.requester_id AND leave_type_id = v_leave.leave_type_id AND year = v_year
            FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'izin bakiye satırı bulunamadı';
        END IF;

        UPDATE public.leave_balance SET used_days = used_days - v_leave.day_count
            WHERE employee_id = v_bal.employee_id AND leave_type_id = v_bal.leave_type_id AND year = v_bal.year;
        UPDATE public.leave_request SET balance_applied = FALSE WHERE request_id = p_request_id;

        INSERT INTO public.audit_log (actor_id, entity_name, entity_id, action, old_value, new_value)
        VALUES (p_actor_id, 'leave_balance',
                v_bal.employee_id || '/' || v_bal.leave_type_id || '/' || v_bal.year, 'UPDATE',
                'used_days=' || v_bal.used_days,
                'used_days=' || (v_bal.used_days - v_leave.day_count));
        RETURN 'CANCELLED';
    END IF;

    -- ------------------------------------------------------------------
    -- Son onay: kaynak etkisi
    -- ------------------------------------------------------------------
    IF v_req.status <> 'PENDING' THEN
        RAISE EXCEPTION 'talep onay beklemiyor (durum=%)', v_req.status;
    END IF;
    IF v_req.requester_id = p_actor_id THEN
        RAISE EXCEPTION 'kendi talebinin kaynak etkisi uygulanamaz';
    END IF;

    -- Zincir tamamlanmış olmalı: bekleyen adım yok, red yok, en az bir onay var
    IF EXISTS (SELECT 1 FROM public.approval_step
               WHERE request_id = p_request_id AND status IN ('WAITING', 'PENDING', 'REJECTED')) THEN
        RAISE EXCEPTION 'onay zinciri tamamlanmadı (bekleyen veya reddedilen adım var)';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM public.approval_step WHERE request_id = p_request_id AND status = 'APPROVED') THEN
        RAISE EXCEPTION 'onaylanmış adım yok';
    END IF;
    -- Son kararı gerçekten bu aktör vermiş olmalı
    IF NOT EXISTS (
        SELECT 1 FROM public.approval_step s
        WHERE s.request_id = p_request_id AND s.status = 'APPROVED'
          AND s.step_no = (SELECT max(step_no) FROM public.approval_step
                            WHERE request_id = p_request_id AND status = 'APPROVED')
          AND s.decided_by_id = p_actor_id
    ) THEN
        RAISE EXCEPTION 'son onay adımının karar vereni aktör değil';
    END IF;

    IF v_req.request_type = 'LEAVE' THEN
        -- Gönderimdeki çalışan kilidini paylaşırız; farklı tür/yıl bakiyeleri de aynı tarihler için çakışabilir.
        PERFORM pg_advisory_xact_lock(1, v_req.requester_id);
        SELECT * INTO v_leave FROM public.leave_request WHERE request_id = p_request_id FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'izin alt kaydı yok';
        END IF;
        IF v_leave.balance_applied THEN
            RAISE EXCEPTION 'bu izin için bakiye zaten düşülmüş';
        END IF;

        -- Yıl aşan izin başlangıç yılının bakiyesinden düşer. Satır kilidi bakiye güncellemesini korur.
        v_year := EXTRACT(YEAR FROM v_leave.start_date)::smallint;
        SELECT * INTO v_bal FROM public.leave_balance
            WHERE employee_id = v_req.requester_id AND leave_type_id = v_leave.leave_type_id AND year = v_year
            FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'izin bakiye satırı yok (employee=%, tür=%, yıl=%)',
                v_req.requester_id, v_leave.leave_type_id, v_year;
        END IF;
        -- Backend çakışmayı gönderimde reddeder; veritabanı aynı günün iki kez düşülmesine burada da izin vermez.
        IF EXISTS (SELECT 1 FROM public.request o JOIN public.leave_request ol ON ol.request_id = o.request_id
                   WHERE o.requester_id = v_req.requester_id AND o.request_id <> p_request_id
                     AND o.status = 'APPROVED' AND ol.balance_applied
                     AND ol.start_date <= v_leave.end_date AND ol.end_date >= v_leave.start_date) THEN
            RAISE EXCEPTION 'bu tarihlerde onaylanmış başka bir izin var';
        END IF;
        IF v_bal.entitled_days - (v_bal.used_days + v_leave.day_count) < -5 THEN
            RAISE EXCEPTION 'kalan bakiye -5 günün altına inemez (hak=%, kullanılan=%, talep=%)',
                v_bal.entitled_days, v_bal.used_days, v_leave.day_count
                USING ERRCODE = 'check_violation';
        END IF;

        UPDATE public.leave_balance SET used_days = used_days + v_leave.day_count
            WHERE employee_id = v_bal.employee_id AND leave_type_id = v_bal.leave_type_id AND year = v_bal.year;
        UPDATE public.leave_request SET balance_applied = TRUE WHERE request_id = p_request_id;

        INSERT INTO public.audit_log (actor_id, entity_name, entity_id, action, old_value, new_value)
        VALUES (p_actor_id, 'leave_balance',
                v_bal.employee_id || '/' || v_bal.leave_type_id || '/' || v_bal.year, 'UPDATE',
                'used_days=' || v_bal.used_days,
                'used_days=' || (v_bal.used_days + v_leave.day_count));
        RETURN 'APPROVED';

    ELSIF v_req.request_type = 'VEHICLE' THEN
        IF p_vehicle_id IS NULL THEN
            RAISE EXCEPTION 'son araç onayında araç seçilmelidir';
        END IF;
        SELECT * INTO v_vreq FROM public.vehicle_request WHERE request_id = p_request_id FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'araç alt kaydı yok';
        END IF;
        IF NOT v_vreq.is_active THEN
            RAISE EXCEPTION 'araç talebi aktif değil';
        END IF;
        IF v_vreq.vehicle_id IS NOT NULL THEN
            RAISE EXCEPTION 'bu talebe zaten araç atanmış (vehicle_id=%)', v_vreq.vehicle_id;
        END IF;
        SELECT * INTO v_vehicle FROM public.vehicle WHERE vehicle_id = p_vehicle_id FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'araç bulunamadı (vehicle_id=%)', p_vehicle_id;
        END IF;
        IF v_vehicle.status <> 'AVAILABLE' THEN
            RAISE EXCEPTION 'araç kullanılabilir değil (durum=%)', v_vehicle.status;
        END IF;

        -- Zaman çakışması varsa EXCLUDE kısıtı 23P01 ile işlemi geri aldırır.
        UPDATE public.vehicle_request SET vehicle_id = p_vehicle_id WHERE request_id = p_request_id;

        INSERT INTO public.audit_log (actor_id, entity_name, entity_id, action, old_value, new_value)
        VALUES (p_actor_id, 'vehicle_request', p_request_id::text, 'UPDATE', 'vehicle_id=', 'vehicle_id=' || p_vehicle_id);
        RETURN 'APPROVED';

    ELSIF v_req.request_type = 'SOFTWARE' THEN
        SELECT * INTO v_soft FROM public.software_request WHERE request_id = p_request_id FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'yazılım alt kaydı yok';
        END IF;
        IF EXISTS (SELECT 1 FROM public.software_license WHERE request_id = p_request_id) THEN
            RAISE EXCEPTION 'bu talep için lisans zaten açılmış';
        END IF;
        SELECT * INTO v_product FROM public.software_product WHERE product_id = v_soft.product_id;

        -- Bitiş: başlangıca duration_months ay eklenip bir gün çıkarılır
        v_end := (CURRENT_DATE + make_interval(months => v_soft.duration_months))::date - 1;
        INSERT INTO public.software_license (product_id, employee_id, request_id, start_date, end_date, unit_monthly_cost)
        SELECT v_soft.product_id, v_req.requester_id, p_request_id, CURRENT_DATE, v_end, v_product.monthly_cost
        FROM generate_series(1, v_soft.seat_count);

        INSERT INTO public.audit_log (actor_id, entity_name, entity_id, action, old_value, new_value)
        VALUES (p_actor_id, 'software_license', p_request_id::text, 'INSERT', NULL,
                'seats=' || v_soft.seat_count || ',unit_monthly_cost=' || v_product.monthly_cost);
        RETURN 'FULFILLED';
    END IF;

    RAISE EXCEPTION 'bu talep türü için kaynak etkisi yok (tür=%)', v_req.request_type;
END;
$$;

COMMENT ON FUNCTION public.workdesk_apply_request_effect(bigint, integer, integer, boolean) IS
    'Son onayın kaynak etkisi (izin bakiyesi, araç ataması, lisans) ve onaylı izin iadesi. Atomik, tekrar çağrıda hata verir.';

-- Yalnızca workdesk_app çalıştırabilir (GRANT, roles.sql içinde)
REVOKE ALL ON FUNCTION public.workdesk_apply_request_effect(bigint, integer, integer, boolean) FROM PUBLIC;
