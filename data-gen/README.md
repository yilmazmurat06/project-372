# WorkDesk sentetik veri (data-gen)

Python + Faker ile sentetik veri üretir ve PostgreSQL `COPY ... FROM STDIN` ile toplu yükler.
Dağılımlar ve kurallar: [`db/perf/DISTRIBUTIONS.md`](../db/perf/DISTRIBUTIONS.md). Doğrulama: [`db/checks.sql`](../db/checks.sql).

## Kurulum (Windows PowerShell)

```powershell
cd data-gen
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Çalıştırma

Veritabanı: `backend/compose.yaml` içindeki `db` servisi (seed **yüklenmemiş**, boş). Bağlantı varsayılanları:
`127.0.0.1:15432`, `workdesk`, `postgres`, parola `backend/.db-password`. Değiştirmek için `PGHOST`, `PGPORT`,
`PGDATABASE`, `PGUSER`, `PGPASSWORD` ortam değişkenleri kullanılır.

```powershell
python -m datagen --reset --dry   # deneme: üret, yükle, sonra ROLLBACK
python -m datagen --reset         # bütün tabloları boşalt, üret, yükle, COMMIT
```

Sonra tutarlılık denetimi (0 ihlal beklenir):

```powershell
cd ..\backend
docker compose cp ..\db\checks.sql db:/tmp/checks.sql
docker compose exec db psql -U postgres -d workdesk -X -q -P pager=off -f /tmp/checks.sql
```

(Dosya önce konteynere kopyalanır: PowerShell'de boru `|` ile göndermek Türkçe karakterleri bozabilir.)

Tam yükleme 1,5 dakika civarı (≈ 4,75 milyon satır), `checks.sql` birkaç dakika sürer.

## Demo hesapları

Hepsinin parolası `workdesk-demo-2026` (yalnızca yerel geliştirme; `db/seed_minimal.sql` ile aynı).

| Kullanıcı | Rol | Yer |
|---|---|---|
| `ayse.demir` | DEPT_HEAD | Engineering başkanı |
| `kerem.aydin` | PROJECT_LEAD | Backend Platform takım lideri |
| `mert.kaya`, `aylin.celik` | EMPLOYEE | Kerem'in ekibi ve projesi |
| `deniz.arslan` | EMPLOYEE | Mobile |
| `selin.ozturk`, `burak.yildiz` | FINANCE | Finance |
| `can.ozkan`, `elif.sahin` | ADMIN | Information Technology |
| `zeynep.koc` | HR | Human Resources |
| `hakan.polat` | CAFETERIA | Operations |

Diğer çalışanların kullanıcı adı `ad.soyad` biçimindedir; parola aynıdır.

## Nasıl çalışır

- Bütün yükleme **tek transaction**: bir hata olursa hiçbir satır kalmaz.
- `integrity.sql` satır tetikleyicileri yükleme boyunca kapatılır (`DISABLE TRIGGER USER`), sonda açılır.
  FK, CHECK, UNIQUE ve EXCLUDE kısıtları açık kalır.
- Kimlikler üretici tarafından verilir; yüklemeden sonra SERIAL sayaçları en büyük kimliğin ötesine taşınır.
- Aynı `seed` her çalıştırmada aynı veriyi üretir (talep tarihleri bugüne göre hesaplandığı için gün değişince sonuç da değişir).
- Talepler zaman sırasıyla simüle edilir, yan etkiler son onay anı sırasıyla uygulanır:
  - izin bakiyesi onaylı izinlerin toplamıdır; −5 sınırını aşacak son onay `functions.sql`'deki gibi reddedilir,
  - araçlar çakışmasız atanır ve gezi onaydan sonradır,
  - onaylayıcıların izin dönemlerinde (`approval_delegation`) kişisel adımlara vekil karar verir (≈ %5),
  - talepler yalnızca o gün üyesi olunan, kapanmamış projelere bağlanır.
- Yemekhane: menüler bugünden 7 gün sonrasına kadar vardır (haftalık menü ekranı); `dish_id % 9 = 0` yemeklerin
  puanı son 4 haftada ≈ 1,8 puan düşer (Q5).
- Asistan: mevzuat metinleri projedeki kurallarla tutarlıdır; Masraf Politikası 1.0 pasif, 1.1 aktiftir ve eski sohbetler
  o tarihte yürürlükteki sürümü kaynak gösterir. Embedding'ler 768 boyutlu, seed'li rastgele birim vektörlerdir
  (gerçek embedding'i doküman yüklenirken BEM Asistan üretir).
- `notification` ve `audit_log` uydurulmaz, talep simülasyonundaki olaylardan türetilir; `audit_log` `created_at`
  sırasıyla yüklenir (BRIN indeksi için).
- Yükleme sonunda `ANALYZE` çalışır (planlayıcı istatistikleri).

| Katman | Modül | Tablolar |
|---|---|---|
| 1. Kataloglar | `catalog.py` | app_role, job_title, department, leave_type, expense_category, currency, exchange_rate, vehicle, software_product, approval_rule, cafeteria, allergen, dish, dish_allergen |
| 2. Organizasyon | `org.py` | employee, user_account, employee_role, project, project_member |
| 3–4. Talepler, onaylar, yan etkiler | `requests.py` | approval_delegation, request + 4 alt tür, expense_item, receipt_file, approval_step, leave_balance, software_license, reimbursement_payment |
| 5a. Yemekhane | `cafeteria.py` | daily_menu, menu_item, meal_rating |
| 5b. BEM Asistan | `assistant.py` | policy_document, policy_chunk, chat_session, chat_message, chat_message_source |
| 5c. İzleme | `events.py` | notification, audit_log |

## Üretilen hacimler (DISTRIBUTIONS.md hedefiyle)

| Tablo | Satır | Hedef |
|---|---:|---:|
| request (+ alt türler) | 300.000 | 300.000 |
| approval_step | ≈ 611.000 | ≈ 630.000 |
| expense_item / receipt_file | ≈ 266.000 / ≈ 260.000 | ≥ 250.000 |
| meal_rating | ≈ 293.000 | ≈ 300.000 |
| chat_message | ≈ 298.000 | 300.000 |
| notification | ≈ 954.000 | 800.000 |
| audit_log | ≈ 1.070.000 | ≈ 970.000 |
| software_license / reimbursement_payment | ≈ 97.000 / ≈ 106.000 | ≈ 95.000 / ≈ 103.000 |
| daily_menu / menu_item | 5.892 / 29.460 | 5.840 / ≈ 29.000 |

Bildirim ve denetim sayıları hedefin biraz üstündedir: olaylardan türetildikleri için sayıyı tutturmak üzere keyfi kırpılmadı.
Talep tarihleri bugüne göre hesaplandığı için sayılar gün gün küçük farklar gösterir.
