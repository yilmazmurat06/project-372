-- WorkDesk: ilk DDL taslağı (PostgreSQL 16 + pgvector)
-- Kaynak: ARA_RAPOR.md §4 ve PROJE_PLANI.md §5. Rol/GRANT ve view dosyaları ayrıdır (roles.sql, views.sql).
-- Not: Bu taslak henüz bir PostgreSQL örneğinde çalıştırılıp doğrulanmamıştır.

CREATE EXTENSION IF NOT EXISTS btree_gist;  -- EXCLUDE kısıtlarında '=' operatörü için
CREATE EXTENSION IF NOT EXISTS vector;      -- pgvector (policy_chunk.embedding)

-- ---------------------------------------------------------------------------
-- 1. Organizasyon
-- ---------------------------------------------------------------------------

CREATE TABLE department (
    dept_id           SERIAL PRIMARY KEY,
    name              VARCHAR(100) NOT NULL UNIQUE,
    parent_dept_id    INT REFERENCES department(dept_id) ON DELETE SET NULL,
    head_employee_id  INT UNIQUE           -- FK employee tablosu oluşturulunca eklenir
);

CREATE TABLE job_title (
    job_title_id  SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL UNIQUE,
    level         SMALLINT CHECK (level BETWEEN 1 AND 10)
);

CREATE TABLE employee (
    employee_id      SERIAL PRIMARY KEY,
    first_name       VARCHAR(50)  NOT NULL,
    last_name        VARCHAR(50)  NOT NULL,
    email            VARCHAR(120) NOT NULL UNIQUE,
    phone            VARCHAR(20),
    hire_date        DATE NOT NULL,
    dept_id          INT  NOT NULL REFERENCES department(dept_id) ON DELETE RESTRICT,
    manager_id       INT  REFERENCES employee(employee_id) ON DELETE SET NULL,
    job_title_id     INT  NOT NULL REFERENCES job_title(job_title_id),
    employment_type  VARCHAR(20) NOT NULL
                     CHECK (employment_type IN ('FULL_TIME','PART_TIME','INTERN','CONTRACTOR')),
    is_active        BOOLEAN NOT NULL DEFAULT TRUE
);

ALTER TABLE department
    ADD CONSTRAINT fk_department_head
    FOREIGN KEY (head_employee_id) REFERENCES employee(employee_id) ON DELETE SET NULL;

CREATE TABLE user_account (
    employee_id    INT PRIMARY KEY REFERENCES employee(employee_id) ON DELETE CASCADE,
    username       VARCHAR(50)  NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,
    last_login_at  TIMESTAMPTZ
);

CREATE TABLE app_role (
    role_id  SERIAL PRIMARY KEY,
    code     VARCHAR(20) NOT NULL UNIQUE   -- EMPLOYEE, PROJECT_LEAD, DEPT_HEAD, HR, FINANCE, IT, CAFETERIA, ADMIN
);

CREATE TABLE employee_role (
    employee_id  INT NOT NULL REFERENCES employee(employee_id) ON DELETE CASCADE,
    role_id      INT NOT NULL REFERENCES app_role(role_id),
    PRIMARY KEY (employee_id, role_id)
);

CREATE TABLE project (
    project_id        SERIAL PRIMARY KEY,
    code              VARCHAR(20) NOT NULL UNIQUE,
    name              VARCHAR(120) NOT NULL,
    dept_id           INT NOT NULL REFERENCES department(dept_id),
    lead_employee_id  INT NOT NULL REFERENCES employee(employee_id),
    start_date        DATE NOT NULL,
    end_date          DATE,
    status            VARCHAR(20) NOT NULL CHECK (status IN ('ACTIVE','ON_HOLD','CLOSED')),
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE TABLE project_member (
    project_id       INT  NOT NULL REFERENCES project(project_id),
    employee_id      INT  NOT NULL REFERENCES employee(employee_id),
    joined_at        DATE NOT NULL,
    left_at          DATE,
    role_in_project  VARCHAR(50),
    PRIMARY KEY (project_id, employee_id, joined_at),
    CHECK (left_at IS NULL OR left_at >= joined_at),
    -- aynı kişinin aynı projedeki üyelik dönemleri çakışamaz
    EXCLUDE USING gist (project_id WITH =, employee_id WITH =, daterange(joined_at, left_at) WITH &&)
);

-- ---------------------------------------------------------------------------
-- 2. Kaynaklar (talep tablolarından önce gerekenler)
-- ---------------------------------------------------------------------------

CREATE TABLE leave_type (
    leave_type_id  SERIAL PRIMARY KEY,
    name           VARCHAR(50) NOT NULL UNIQUE,
    annual_quota   SMALLINT NOT NULL CHECK (annual_quota >= 0),
    is_paid        BOOLEAN NOT NULL
);

CREATE TABLE leave_balance (
    employee_id    INT      NOT NULL REFERENCES employee(employee_id),
    leave_type_id  INT      NOT NULL REFERENCES leave_type(leave_type_id),
    year           SMALLINT NOT NULL,
    entitled_days  NUMERIC(4,1) NOT NULL,
    used_days      NUMERIC(4,1) NOT NULL DEFAULT 0,
    PRIMARY KEY (employee_id, leave_type_id, year),
    CHECK (used_days >= 0 AND used_days <= entitled_days)
);

CREATE TABLE expense_category (
    category_id   SERIAL PRIMARY KEY,
    name          VARCHAR(50) NOT NULL UNIQUE,
    max_per_item  NUMERIC(12,2)
);

CREATE TABLE currency (
    currency_code  CHAR(3) PRIMARY KEY,
    name           VARCHAR(50) NOT NULL,
    symbol         VARCHAR(5)
);

CREATE TABLE exchange_rate (
    currency_code  CHAR(3) NOT NULL REFERENCES currency(currency_code) ON DELETE RESTRICT ON UPDATE CASCADE,
    rate_date      DATE    NOT NULL,
    rate_to_try    NUMERIC(18,6) NOT NULL CHECK (rate_to_try > 0),
    PRIMARY KEY (currency_code, rate_date)
);

CREATE TABLE vehicle (
    vehicle_id  SERIAL PRIMARY KEY,
    plate       VARCHAR(15) NOT NULL UNIQUE,
    brand       VARCHAR(40),
    model       VARCHAR(40),
    seats       SMALLINT,
    status      VARCHAR(15) NOT NULL DEFAULT 'AVAILABLE'
);

CREATE TABLE software_product (
    product_id     SERIAL PRIMARY KEY,
    vendor         VARCHAR(80)  NOT NULL,
    name           VARCHAR(120) NOT NULL,
    license_model  VARCHAR(20),
    monthly_cost   NUMERIC(10,2) NOT NULL CHECK (monthly_cost >= 0),
    UNIQUE (vendor, name)
);

-- ---------------------------------------------------------------------------
-- 3. Talepler (superclass + her tür için tek alt tablo)
-- ---------------------------------------------------------------------------

CREATE TABLE request (
    request_id    BIGSERIAL PRIMARY KEY,
    requester_id  INT NOT NULL REFERENCES employee(employee_id) ON DELETE RESTRICT,
    project_id    INT REFERENCES project(project_id) ON DELETE SET NULL,
    request_type  VARCHAR(10) NOT NULL CHECK (request_type IN ('LEAVE','EXPENSE','VEHICLE','SOFTWARE')),
    title         VARCHAR(150) NOT NULL,
    description   TEXT,
    priority      VARCHAR(10) NOT NULL DEFAULT 'NORMAL' CHECK (priority IN ('LOW','NORMAL','HIGH')),
    status        VARCHAR(12) NOT NULL DEFAULT 'DRAFT'
                  CHECK (status IN ('DRAFT','AI_REVIEW','PENDING','APPROVED','REJECTED','CANCELLED','FULFILLED')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at     TIMESTAMPTZ,
    UNIQUE (request_id, request_type)   -- alt tabloların bileşik FK hedefi
);

-- Her alt tablo sabit bir request_type taşır ve (request_id, request_type) ile request'e bağlanır:
-- yanlış türde alt kayıt eklenemez, bir talep iki alt tabloda bulunamaz.
-- "Her talebin bir alt kaydı vardır" kuralı talep oluşturma transaction'ında uygulanır.

CREATE TABLE leave_request (
    request_id       BIGINT PRIMARY KEY,
    request_type     VARCHAR(10) NOT NULL DEFAULT 'LEAVE' CHECK (request_type = 'LEAVE'),
    leave_type_id    INT  NOT NULL REFERENCES leave_type(leave_type_id),
    start_date       DATE NOT NULL,
    end_date         DATE NOT NULL,
    day_count        SMALLINT NOT NULL CHECK (day_count > 0),
    balance_applied  BOOLEAN NOT NULL DEFAULT FALSE,   -- aynı onayın bakiyeyi iki kez düşmesini engeller
    CHECK (end_date >= start_date),
    FOREIGN KEY (request_id, request_type) REFERENCES request(request_id, request_type) ON DELETE CASCADE
);

CREATE TABLE expense_request (
    request_id        BIGINT PRIMARY KEY,
    request_type      VARCHAR(10) NOT NULL DEFAULT 'EXPENSE' CHECK (request_type = 'EXPENSE'),
    business_purpose  VARCHAR(255) NOT NULL,
    trip_start        DATE,
    trip_end          DATE,
    CHECK (trip_end IS NULL OR trip_start IS NULL OR trip_end >= trip_start),
    FOREIGN KEY (request_id, request_type) REFERENCES request(request_id, request_type) ON DELETE CASCADE
);

CREATE TABLE expense_item (
    request_id     BIGINT   NOT NULL REFERENCES expense_request(request_id) ON DELETE CASCADE,
    item_no        SMALLINT NOT NULL,
    category_id    INT      NOT NULL REFERENCES expense_category(category_id),
    spent_on       DATE     NOT NULL,
    merchant       VARCHAR(120),
    amount         NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    currency_code  CHAR(3)  NOT NULL DEFAULT 'TRY' REFERENCES currency(currency_code) ON DELETE RESTRICT ON UPDATE CASCADE,
    description    VARCHAR(255),
    PRIMARY KEY (request_id, item_no)
);

CREATE TABLE vehicle_request (
    request_id    BIGINT PRIMARY KEY,
    request_type  VARCHAR(10) NOT NULL DEFAULT 'VEHICLE' CHECK (request_type = 'VEHICLE'),
    vehicle_id    INT REFERENCES vehicle(vehicle_id) ON DELETE SET NULL,
    start_at      TIMESTAMPTZ NOT NULL,
    end_at        TIMESTAMPTZ NOT NULL,
    destination   VARCHAR(150) NOT NULL,
    purpose       VARCHAR(255),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,   -- red/iptalde FALSE: araç serbest kalır, geçmiş atama korunur
    CHECK (end_at > start_at),
    FOREIGN KEY (request_id, request_type) REFERENCES request(request_id, request_type) ON DELETE CASCADE,
    -- aynı araç, çakışan zaman aralığında yalnızca bir aktif rezervasyona atanabilir
    EXCLUDE USING gist (vehicle_id WITH =, tstzrange(start_at, end_at) WITH &&)
        WHERE (is_active AND vehicle_id IS NOT NULL)
);

CREATE TABLE software_request (
    request_id       BIGINT PRIMARY KEY,
    request_type     VARCHAR(10) NOT NULL DEFAULT 'SOFTWARE' CHECK (request_type = 'SOFTWARE'),
    product_id       INT NOT NULL REFERENCES software_product(product_id),
    seat_count       SMALLINT NOT NULL CHECK (seat_count > 0),
    duration_months  SMALLINT NOT NULL CHECK (duration_months > 0),
    justification    TEXT,
    FOREIGN KEY (request_id, request_type) REFERENCES request(request_id, request_type) ON DELETE CASCADE
);

CREATE TABLE software_license (
    license_id         SERIAL PRIMARY KEY,
    product_id         INT NOT NULL REFERENCES software_product(product_id),
    employee_id        INT NOT NULL REFERENCES employee(employee_id),
    request_id         BIGINT REFERENCES software_request(request_id) ON DELETE SET NULL,
    start_date         DATE NOT NULL,
    end_date           DATE,
    unit_monthly_cost  NUMERIC(10,2) NOT NULL CHECK (unit_monthly_cost >= 0),  -- atama anındaki fiyat
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE TABLE reimbursement_payment (
    payment_id  BIGSERIAL PRIMARY KEY,
    request_id  BIGINT NOT NULL UNIQUE REFERENCES expense_request(request_id) ON DELETE RESTRICT,
    amount_try  NUMERIC(12,2) NOT NULL CHECK (amount_try > 0),
    paid_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    paid_by     INT NOT NULL REFERENCES employee(employee_id),
    bank_ref    VARCHAR(60)
);

-- ---------------------------------------------------------------------------
-- 4. Onay akışı
-- ---------------------------------------------------------------------------

CREATE TABLE approval_rule (
    rule_id        SERIAL PRIMARY KEY,
    request_type   VARCHAR(10) NOT NULL CHECK (request_type IN ('LEAVE','EXPENSE','VEHICLE','SOFTWARE')),
    step_no        SMALLINT    NOT NULL CHECK (step_no > 0),
    approver_kind  VARCHAR(15) NOT NULL CHECK (approver_kind IN ('PROJECT_LEAD','DEPT_HEAD','HR','FINANCE','IT')),
    min_amount     NUMERIC(12,2),   -- NULL: adım her zaman eklenir; dolu: tutar eşiği aşılırsa eklenir
    UNIQUE (request_type, step_no)
);

CREATE TABLE approval_delegation (
    delegation_id  SERIAL PRIMARY KEY,
    delegator_id   INT  NOT NULL REFERENCES employee(employee_id) ON DELETE CASCADE,
    delegate_id    INT  NOT NULL REFERENCES employee(employee_id) ON DELETE CASCADE,
    start_date     DATE NOT NULL,
    end_date       DATE NOT NULL,
    request_type   VARCHAR(10) CHECK (request_type IN ('LEAVE','EXPENSE','VEHICLE','SOFTWARE')),  -- NULL: tüm türler
    reason         VARCHAR(255),
    CHECK (delegator_id <> delegate_id),
    CHECK (end_date >= start_date),
    -- aynı kişinin tarihleri çakışan iki vekâleti olamaz
    EXCLUDE USING gist (delegator_id WITH =, daterange(start_date, end_date, '[]') WITH &&)
);

CREATE TABLE approval_step (
    request_id        BIGINT   NOT NULL REFERENCES request(request_id) ON DELETE CASCADE,
    step_no           SMALLINT NOT NULL,
    approver_id       INT REFERENCES employee(employee_id),   -- kişiye atanan adım (PROJECT_LEAD, DEPT_HEAD)
    approver_role_id  INT REFERENCES app_role(role_id),       -- role atanan adım (HR, FINANCE, IT, ADMIN)
    decided_by_id     INT REFERENCES employee(employee_id) ON DELETE SET NULL,
    delegation_id     INT REFERENCES approval_delegation(delegation_id) ON DELETE SET NULL,
    status            VARCHAR(10) NOT NULL DEFAULT 'WAITING'
                      CHECK (status IN ('WAITING','PENDING','APPROVED','REJECTED','SKIPPED')),
    activated_at      TIMESTAMPTZ,   -- adımın PENDING olduğu an (karar süresi buradan ölçülür)
    decided_at        TIMESTAMPTZ,
    comment           VARCHAR(500),
    PRIMARY KEY (request_id, step_no),
    CHECK ((approver_id IS NULL) <> (approver_role_id IS NULL))   -- tam biri dolu
    -- Karar verenin talep sahibi olamaması ve role atanan adımda role sahip olması (tablolar arası kurallar)
    -- onay transaction'ında doğrulanır.
);

-- ---------------------------------------------------------------------------
-- 5. Yemekhane
-- ---------------------------------------------------------------------------

CREATE TABLE cafeteria (
    cafeteria_id  SERIAL PRIMARY KEY,
    name          VARCHAR(80) NOT NULL,
    location      VARCHAR(120)
);

CREATE TABLE dish (
    dish_id        SERIAL PRIMARY KEY,
    name           VARCHAR(100) NOT NULL UNIQUE,
    category       VARCHAR(30),
    calories       SMALLINT CHECK (calories >= 0),
    is_vegetarian  BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE allergen (
    allergen_id  SERIAL PRIMARY KEY,
    name         VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE dish_allergen (
    dish_id      INT NOT NULL REFERENCES dish(dish_id) ON DELETE CASCADE,
    allergen_id  INT NOT NULL REFERENCES allergen(allergen_id),
    PRIMARY KEY (dish_id, allergen_id)
);

CREATE TABLE daily_menu (
    menu_id       SERIAL PRIMARY KEY,
    cafeteria_id  INT  NOT NULL REFERENCES cafeteria(cafeteria_id),
    menu_date     DATE NOT NULL,
    meal_period   VARCHAR(10) NOT NULL CHECK (meal_period IN ('LUNCH','DINNER')),
    UNIQUE (cafeteria_id, menu_date, meal_period)
);

CREATE TABLE menu_item (
    menu_id  INT NOT NULL REFERENCES daily_menu(menu_id) ON DELETE CASCADE,
    dish_id  INT NOT NULL REFERENCES dish(dish_id),
    PRIMARY KEY (menu_id, dish_id)
);

CREATE TABLE meal_rating (
    employee_id  INT NOT NULL REFERENCES employee(employee_id),
    menu_id      INT NOT NULL,
    dish_id      INT NOT NULL,
    rating       SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment      VARCHAR(255),
    rated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (employee_id, menu_id, dish_id),
    FOREIGN KEY (menu_id, dish_id) REFERENCES menu_item(menu_id, dish_id)   -- menüde olmayan yemek puanlanamaz
);

-- ---------------------------------------------------------------------------
-- 6. AI: fiş kontrolü ve BEM Asistan
-- ---------------------------------------------------------------------------

CREATE TABLE receipt_file (
    file_id       BIGSERIAL PRIMARY KEY,
    request_id    BIGINT   NOT NULL,
    item_no       SMALLINT NOT NULL,
    storage_path  VARCHAR(255) NOT NULL,
    mime_type     VARCHAR(50)  NOT NULL CHECK (mime_type IN ('image/jpeg','image/png','application/pdf')),
    size_bytes    INT NOT NULL CHECK (size_bytes <= 10 * 1024 * 1024),
    sha256        CHAR(64) NOT NULL UNIQUE,   -- aynı fiş iki kez yüklenemez
    uploaded_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (request_id, item_no),             -- her kalemin en fazla bir fişi
    FOREIGN KEY (request_id, item_no) REFERENCES expense_item(request_id, item_no) ON DELETE CASCADE
);

CREATE TABLE receipt_ai_check (
    check_id            BIGSERIAL PRIMARY KEY,
    file_id             BIGINT NOT NULL REFERENCES receipt_file(file_id) ON DELETE CASCADE,
    model_name          VARCHAR(80) NOT NULL,
    extracted_amount    NUMERIC(12,2),
    extracted_currency  CHAR(3),
    extracted_date      DATE,
    extracted_merchant  VARCHAR(120),
    decision            VARCHAR(12) NOT NULL CHECK (decision IN ('PASS','SUSPICIOUS','UNREADABLE')),
    confidence          NUMERIC(4,3) CHECK (confidence BETWEEN 0 AND 1),
    reason              TEXT,
    checked_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE policy_document (
    doc_id          SERIAL PRIMARY KEY,
    title           VARCHAR(200) NOT NULL,
    category        VARCHAR(50),
    version         VARCHAR(10) NOT NULL,
    effective_date  DATE,
    storage_path    VARCHAR(255),
    uploaded_by     INT REFERENCES employee(employee_id),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (title, version)
);

CREATE TABLE policy_chunk (
    doc_id     INT NOT NULL REFERENCES policy_document(doc_id) ON DELETE CASCADE,
    chunk_no   SMALLINT NOT NULL,
    content    TEXT NOT NULL,
    embedding  VECTOR(768),   -- boyut, seçilecek embedding modeline göre kesinleşecek
    PRIMARY KEY (doc_id, chunk_no)
);

CREATE TABLE chat_session (
    session_id       BIGSERIAL PRIMARY KEY,
    employee_id      INT NOT NULL REFERENCES employee(employee_id) ON DELETE CASCADE,
    started_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_message_at  TIMESTAMPTZ
);

CREATE TABLE chat_message (
    message_id  BIGSERIAL PRIMARY KEY,
    session_id  BIGINT NOT NULL REFERENCES chat_session(session_id) ON DELETE CASCADE,
    sender      VARCHAR(10) NOT NULL CHECK (sender IN ('USER','ASSISTANT')),
    content     TEXT NOT NULL,
    intent      VARCHAR(20),   -- MENU, POLICY, LEAVE_BALANCE, OTHER
    latency_ms  INT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE chat_message_source (
    message_id  BIGINT   NOT NULL REFERENCES chat_message(message_id) ON DELETE CASCADE,
    doc_id      INT      NOT NULL,
    chunk_no    SMALLINT NOT NULL,
    PRIMARY KEY (message_id, doc_id, chunk_no),
    FOREIGN KEY (doc_id, chunk_no) REFERENCES policy_chunk(doc_id, chunk_no) ON DELETE CASCADE
);

-- ---------------------------------------------------------------------------
-- 7. İzlenebilirlik
-- ---------------------------------------------------------------------------

CREATE TABLE notification (
    notification_id  BIGSERIAL PRIMARY KEY,
    recipient_id     INT NOT NULL REFERENCES employee(employee_id) ON DELETE CASCADE,
    request_id       BIGINT REFERENCES request(request_id) ON DELETE CASCADE,
    message          VARCHAR(255) NOT NULL,
    is_read          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
    log_id       BIGSERIAL PRIMARY KEY,
    actor_id     INT REFERENCES employee(employee_id) ON DELETE SET NULL,
    entity_name  VARCHAR(50) NOT NULL,
    entity_id    VARCHAR(50) NOT NULL,
    action       VARCHAR(10) NOT NULL,
    old_value    TEXT,
    new_value    TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- 8. İndeksler (PK/UNIQUE indeksleri hariç)
-- ---------------------------------------------------------------------------

CREATE INDEX idx_request_requester   ON request (requester_id, created_at DESC);
CREATE INDEX idx_request_status_type ON request (status, request_type);
CREATE INDEX idx_step_pending_person ON approval_step (approver_id)      WHERE status = 'PENDING';
CREATE INDEX idx_step_pending_role   ON approval_step (approver_role_id) WHERE status = 'PENDING';
CREATE INDEX idx_expense_item_cat    ON expense_item (category_id);
CREATE INDEX idx_audit_created_brin  ON audit_log USING BRIN (created_at);
CREATE INDEX idx_daily_menu_date     ON daily_menu (menu_date);
CREATE INDEX idx_employee_dept       ON employee (dept_id);
CREATE INDEX idx_project_member_emp  ON project_member (employee_id);
CREATE INDEX idx_delegation_period   ON approval_delegation (delegator_id, start_date, end_date);
CREATE INDEX idx_ai_check_file       ON receipt_ai_check (file_id, checked_at DESC);
CREATE INDEX idx_chunk_embedding     ON policy_chunk USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_chat_msg_session    ON chat_message (session_id, created_at);
