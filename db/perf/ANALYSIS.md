# Performans ölçümünün yorumu

Ham tablo: [RESULTS.md](RESULTS.md) (üretim: `run_explain.sh`; ≈300k talep, 266k masraf kalemi, 615k onay adımı, 800k bildirim, 972k denetim kaydı).

## A. Şema indeksleri: hepsi gerekçeli

| İndeks | Sorgu | Sonuç |
|---|---|---|
| `idx_request_requester` | "Taleplerim" | Seq Scan → Index Scan, 6,2 ms → 0,011 ms (≈560x). `(requester_id, created_at DESC)` sıralamayı da indeksten verir (LIMIT 50) |
| `idx_request_status_type` | durum + tür sayımı | Seq Scan → **Index Only Scan**, 7,0 → 0,08 ms (≈85x) |
| `idx_notification_recipient` | okunmamış son 20 bildirim | 9,1 → 0,007 ms (≈1300x); 800k satırlık tabloda 24 MB |
| `idx_chat_msg_session` | konuşma geçmişi | 5,3 → 0,002 ms (≈2600x) |
| `idx_audit_created_brin` | son 7 günün denetim kaydı | Seq Scan → Bitmap Heap Scan, 24 → 1,0 ms; indeks yalnızca **24 kB** (B-tree'ye göre ≈1000x küçük, çünkü `created_at` fiziksel sıraya paralel) |
| `idx_license_employee` | "Lisanslarım" | 1,7 → 0,012 ms (≈140x) |
| `idx_daily_menu_date` | bugünün menüsü | 0,126 → 0,002 ms |
| GiST exclusion (`vehicle_request`) | araç çakışma kontrolü | 1,0 → 0,007 ms (≈150x): çakışma kısıtı aynı zamanda müsaitlik sorgusunu hızlandırır |
| `idx_chunk_embedding` (HNSW) | 20.000 parçada en yakın 5 komşu | 35 → 0,36 ms (≈100x), 78 MB; tam tarama yerine yaklaşık arama |
| `idx_expense_item_cat` | kategori toplamı | Konaklama (≈%12 satır) yalnızca 1,4x; nadir kategoride (≈%4) 2,6x: seçiciliğe bağımlı |
| `idx_employee_dept` | 1.500 satırlık küçük tablo | mutlak fark ihmal edilebilir (0,05 → 0,02 ms): küçük tablolarda indeks kazancı yoktur |
| `idx_step_pending_role` (kısmi) | role atanan bekleyen adımlar | **fark yok (1,0x)**: `integrity.sql`'deki `uq_step_one_pending (request_id) WHERE status='PENDING'` kısmi indeksi ve PK aramaları aynı sorguyu zaten karşılıyor. Bu ölçüm, kısmi indeks için ayrıca bir sorgu deseni (rol bazlı toplu sayım) gerekebileceğini gösteriyor |

## B. Analitik sorgular: ek indeks çoğunlukla gereksiz

Q1–Q8 baz sürelerinin tamamı bu hacimde **0,02–0,6 sn** aralığındadır. Aday indekslerin çoğu fayda sağlamadı çünkü bu sorgular tablonun büyük bölümünü
birleştirip topluyor (12 aylık pencere ≈ verinin %25'i, tüm lisanslar, tüm onaylı talepler); bu durumda PostgreSQL sıralı taramayı doğru olarak seçer.

| Sorgu | Baz | Aday indeks | Sonuç |
|---|---:|---|---|
| Q1 | 110 ms | `expense_item(spent_on)` | 1,2x: eklenmedi |
| Q2 | 60 ms | `approval_step(decided_at)` kısmi | 1,1x: eklenmedi |
| Q3 | 49 ms | `software_license(request_id)`, `request(project_id)` | 1,0x: eklenmedi |
| Q4 | 18 ms | `leave_request(start_date)` kısmi | 1,0x: eklenmedi |
| **Q5** | 21 ms | `meal_rating(rated_at)` | **7,2x → eklendi** (`indexes_analytics.sql`); dar zaman penceresi seçici |
| Q6 | 74 ms | `vehicle_request(start_at)` kısmi | 1,0x: eklenmedi |
| Q7 | 588 ms | `request(project_id, request_type, status)` | 0,9x: eklenmedi (en yavaş sorgu; korelasyonlu alt sorgular ve gruplama maliyeti baskın) |
| Q8 | 80 ms | `expense_item(currency_code, spent_on)` kısmi | 0,7x (**daha yavaş**): eklenmedi |

Sonuç: indeks, **seçici** erişim desenlerinde (kullanıcıya ait liste, bildirim, konuşma, zaman penceresi, vektör arama) büyük kazanç sağlar; **toplu analitik**
sorgularda ek indeks eklemek yerine mevcut indeksleri korumak ve gereksiz yazma maliyetinden kaçınmak doğrudur. Bu, raporda "indeks her zaman hızlandırmaz" örneği olarak kullanılabilir.

## Yöntem sınırları
Tek bağlantı, Docker Desktop üzerinde varsayılan `shared_buffers`; mutlak süreler üretim donanımını temsil etmez, **oranlar** ve plan değişimleri anlamlıdır.
Süre, ilk (soğuk) çalıştırma atıldıktan sonra 4 çalıştırmanın medyanıdır. Aday indekslerin yazma maliyeti (INSERT/UPDATE) ölçülmedi.
