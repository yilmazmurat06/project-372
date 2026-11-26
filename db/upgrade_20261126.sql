-- 26 Kasım 2026 öncesi kurulmuş veritabanları için bir kez çalıştırılır (yeniden çalıştırmak zararsızdır).
-- Ardından integrity.sql, functions.sql, views.sql, indexes_analytics.sql ve roles.sql de uygulanmalıdır:
--   db/README.md "Mevcut veritabanını güncelleme".
ALTER TABLE receipt_file ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE receipt_file DROP CONSTRAINT IF EXISTS receipt_file_sha256_key;
UPDATE receipt_file f SET is_active = FALSE
    FROM request r
    WHERE r.request_id = f.request_id AND r.status IN ('REJECTED', 'CANCELLED') AND f.is_active;
CREATE UNIQUE INDEX IF NOT EXISTS uq_receipt_sha256_active ON receipt_file (sha256) WHERE is_active;
