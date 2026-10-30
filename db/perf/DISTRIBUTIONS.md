# Sentetik veri dağılımları (Ata için şartname)

PROJE_PLANI §7.4: "Emre veri dağılımlarını ve kısıt kurallarını verir." Bu belge `gen_perf_data.sql`'in uyguladığı dağılımları ve
`data-gen/` çıktısının sağlaması gereken kuralları tanımlar. `gen_perf_data.sql` çalışan bir **referans uygulamadır**: Python/Faker ile
üretilen veri, `db/checks.sql` ve Q1–Q8 sonuçlarının anlamlı olması için aynı özellikleri taşımalıdır.

## Hacimler (scale = 1)

| Tablo | Satır | Not |
|---|---:|---|
| employee | 1.500 | 1–20 departman başkanı, 21–120 takım lideri, kalanı çalışan; %4'ü pasif |
| request (+ alt türler) | 300.000 | LEAVE %18, EXPENSE %46, VEHICLE %12, SOFTWARE %24 |
| expense_item / receipt_file | ≥ 250.000 | masraf talebi başına 1–5 kalem (ortalama ≈ 1,9); DRAFT dışındaki her kalemin fişi var |
| approval_step | ≈ 630.000 | 2 adım (+1 eşik aşılırsa); DRAFT talepte adım yok |
| notification | 800.000 | |
| audit_log | ≈ 970.000 | |
| meal_rating | ≈ 300.000 | menüde bulunan (menü, yemek) çiftleri |
| chat_message | 300.000 | |
| software_license / reimbursement_payment | ≈ 95.000 / ≈ 103.000 | FULFILLED taleplerden türetilir |
| exchange_rate | ≈ 3.100 | 3 döviz × iş günü, 2022-10-25 → bugün |
| daily_menu / menu_item | 5.840 / ≈ 29.000 | 4 yıl × 2 yemekhane × 2 öğün |

Tarih aralığı: 2022-11-01 → bugün (4 yıl).

## Zorunlu dağılım özellikleri (analitik sorguların anlamlı olması için)

| Özellik | Kural | Hangi sorgu kullanır |
|---|---|---|
| Haftalık ritim | Pazartesi 1,8×, Salı 1,2×, Çar/Per 1,0×, Cuma 0,8×, hafta sonu 0,08×; şirket büyüdükçe talep sayısı %20→%120 artar | genel |
| Departman masraf seviyesi | Çarpan: Sales 1,7 / Inside Sales 1,6 / Customer Success 1,3 / Legal 1,2 / Marketing 1,2 / HR 0,8 / Finance, Payroll 0,7 | Q1 |
| Yavaş onaylayıcılar | `id % 7 = 0` olan kişi/rol üyeleri ortalama ≈ 3,2 gün, diğerleri ≈ 0,6 gün, rol adımları ≈ 1,2 gün (üstel dağılım) | Q2 |
| Yavaş projeler | `project_id % 10 = 0` projelerinde karar süreleri 1,8× | Q7 |
| Hiç reddedilmeyen projeler | `project_id % 5 = 0` projelerinde LEAVE/VEHICLE talepleri reddedilmez | Q7 |
| Lisans fiyat artışı | `unit_monthly_cost` = katalog fiyatı × (1 + %12 × geçen yıl oranı): atama anındaki fiyat | Q3 |
| İzin kullanımı | Yıllık izin hakkı kıdemle 14→26; kullanılan gün hakkın %70–135'i (üst sınır hak + 5) | Q4 |
| Yemek puanı düşüşü | `dish_id % 9 = 0` yemeklerin puanı son 4 haftada doğrusal olarak ≈ 1,8 puan düşer | Q5 |
| Araç doluluğu | Onaylı araç talepleri araç başına hafta içi gün slotlarına dağılır; çakışma olmaz; ≈ %14 doluluk | Q6 |
| Döviz | Kalemlerin ≈ %25'i EUR/USD/GBP; TL karşılığı için harcama gününde ya da öncesinde kur olmalı | Q1, Q8 |
| Durum dağılımı | 30 günden eski: %80 başarılı, %8 red, %5 iptal, %6,5 taslak, %0,5 bekleyen. 10–30 gün: %12 bekleyen. Son 10 gün: %55 bekleyen | genel, Q7 |

## Veri bütünlüğü kuralları (yükleme sonrası `db/checks.sql` 0 ihlal vermelidir)

1. Her `request` tam bir, türüne uygun alt kayda sahip.
2. DRAFT dışındaki masraf talebinde ≥ 1 kalem ve her kalemin fişi var; `receipt_file.sha256` benzersiz.
3. Talep sahibi kendi talebinin onaylayıcısı veya karar vereni olamaz.
4. Role atanan adımda karar veren o role sahip; vekâleten kararda geçerli (tarih ve tür uyumlu) `delegation_id` var.
5. PENDING talepte tam bir PENDING adım; APPROVED/FULFILLED talepte bütün adımlar APPROVED; REJECTED talepte tam bir REJECTED adım.
6. `activated_at ≤ decided_at`; WAITING adımda ikisi de NULL; karar zamanı yalnızca APPROVED/REJECTED adımda dolu.
7. `reimbursement_payment`: yalnızca masraf talebi, ödeyen FINANCE rolünde, `amount_try` = kalemlerin TL karşılığı toplamı (kuruş).
8. FULFILLED yazılım talebinin `seat_count` kadar lisansı var; FULFILLED masraf talebinin ödemesi var.
9. `balance_applied` yalnızca APPROVED izinde TRUE; kalan izin bakiyesi ≥ −5.
10. Araç ataması yalnızca onaylı ve aktif talepte; aynı aracın aktif rezervasyonları çakışmaz.
11. Yönetici ve departman hiyerarşilerinde döngü yok.
