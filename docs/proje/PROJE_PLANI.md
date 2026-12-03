# BIL372 Veritabanı Projesi: Şirket İçi Talep ve Onay Paneli

> Çalışma adı: **WorkDesk**. İsim sonra değişebilir.
> Tasarım başlangıcı: 14 Ekim 2026. 18 Kasım 2026 kontrolünde açık işler [ekip görev durumuna](EKIP_GOREV_DURUMU.md) işlendi.
> Güncel Murat kapsamı ve doğrulama sınırları: [Teknik katkı raporu](../../backend/REPORT.md). İşaretli uygulama maddeleri kodun mevcut olduğunu gösterir; teslim veya bu oturumda canlı doğrulama anlamına gelmez.

**Grup üyeleri ve sorumluluk alanları**

| Ad Soyad | Öğrenci No | Sorumlu olduğu alan |
|----------|------------|---------------------|
| Emre İnci | 231101068 | Veritabanı (EER/şema, normalizasyon, DDL, kısıtlar, indeksler, roller, view'lar, analitik sorgular ve performans ölçümü) |
| Murat Yılmaz | 241101063 | Backend (FastAPI, ODBC erişimi, transaction'lar), AI servisleri (BEM Asistan), Docker ortamı, rapor derleme |
| Bekir Ata Yıldırım | 241101057 | Frontend (React), sentetik veri üretimi / toplu yükleme |

> Yönerge gereği her üye tüm aşamalarda görev alır. Tablodaki alanlar, o kısmın **sorumlusunu** gösterir. Tasarım, rapor ve demo üçünün ortak işidir.

---

## 1. Ders Yönergesinden Çıkan Zorunlu Maddeler

Aşağıdaki liste, hocanın PDF'indeki zorunlu maddelerin özetidir. Plandaki her faz bu maddelerden en az birini karşılar.

| # | Gereksinim | Projede nerede karşılanıyor |
|---|------------|-----------------------------|
| 1 | Gereksinim analizi: miniworld, mevcut sistem, ihtiyaç | §2, §3 |
| 2 | Kavramsal tasarım: varlıklar, ilişkiler, yapısal kısıtlar, **EER** | §4 |
| 3 | Mantıksal tasarım: EER'den tablolara geçiş, **1NF / 2NF / 3NF / BCNF** | §5, §6 |
| 4 | Kısıtlar: PK, FK, UNIQUE, CHECK ve **ON DELETE / ON UPDATE kuralları** | §5.3 |
| 5 | İndeksler | §7.1 |
| 6 | Veritabanı seviyesinde rol bazlı güvenlik (**GRANT / REVOKE**) | §7.3 |
| 7 | Toplu veri yükleme (Bulk/Batch Insert). Ana işlem tablolarında **en az 250.000 satır** | §7.4 |
| 8 | Uygulama programı (web, mobil veya masaüstü). 2 ya da 3 katmanlı, **ODBC/JDBC** ile erişim | §8 |
| 9 | Birden fazla tabloyu güncelleyen işlemlerde **Transaction (BEGIN / COMMIT / ROLLBACK)** | §8.3 |
| 10 | View'lar | §7.2 |
| 11 | **En az 5 karmaşık analitik sorgu**: 3+ tablo JOIN, subquery, GROUP BY/HAVING veya window function | §9 |
| 12 | Demoda indeks etkisinin **Execution Plan (EXPLAIN ANALYZE)** ile gösterilmesi | §9.2 |
| 13 | **Ara rapor: 20 Ekim 2026, 23:59** | §10, Faz 1 |
| 14 | **Son rapor: 3 Aralık 2026, 23:59** ve dönem sonu demo | §10, Faz 6 |

2 Aralık uygulama ve rapor kontrolü, yukarıdaki özet üzerinden yapıldı. Resmî yönerge O2'de teyit edilecek.

| # | Teslim kanıtı |
|---:|---|
| 1 | ✓ Miniworld, ihtiyaç ve roller [son rapor §1](../rapor/SON_RAPOR.md) |
| 2 | ✓ [EER ve yapısal ilişkiler](../eer.png), rapor §2 |
| 3 | ✓ [41 tablonun normalizasyonu](../rapor/EMRE_NORMALIZASYON.md), rapor §3 |
| 4 | ✓ [DDL](../../db/schema.sql), [bütünlük kuralları](../../db/integrity.sql), rapor §4.1 |
| 5 | ✓ 18 açık indeks ve ölçümler, rapor §4.2 ve §4.6 |
| 6 | ✓ [9 DB rolü ve sütun izinleri](../../db/roles.sql), rapor §4.3 |
| 7 | ✓ [COPY ve ölçülen hacimler](../rapor/ATA_BOLUMLER.md), rapor §6. Eşiğin hangi tablolara uygulandığı K6'da açık. |
| 8 | ✓ Üç katmanlı uygulama ve ODBC, rapor §5.1 |
| 9 | ✓ Commit ve rollback örnekleri, rapor §5.2 |
| 10 | ✓ [12 view](../../db/views.sql), rapor §4.4 |
| 11 | ✓ [Q1–Q8](../../db/queries), rapor §4.5 |
| 12 | ✓ [EXPLAIN ölçümleri](../../db/perf/RESULTS.md) ve [demo betiği](../../db/demo_db.sql), rapor §4.6. Sunum provası O4'te açık. |
| 13 | Açık. Ara rapor PDF'i hazır. Ders sistemi yükleme kaydı M7'de bekleniyor. |
| 14 | Açık. [Son rapor PDF'i](../../output/pdf/SON_RAPOR.pdf) hazır. Ders teslimi ve dönem sonu demo henüz teyit edilmedi. |

> ⚠️ **Miniworld notu:** Yönerge B2C ürün/hizmet üreten bir domain ya da "kendi startup fikrimiz" olmasını istiyor. Bizim sistem şirket içi kullanılıyor (B2E). Raporda bunu bir **startup ürünü** olarak sunacağız (bkz. §2.1): ürünü şirketlere ve KOBİ'lere satıyoruz, son kullanıcı ise o şirketlerin çalışanları. Konuyu hocayla kısaca teyit etmekte fayda var.

---

## 2. Proje Tanımı (Miniworld)

Orta-büyük ölçekli bir yazılım şirketinin iç operasyonlarını tek bir panelde toplayan web uygulaması. Çalışanlar talep oluşturur. Talepler, şirketin organizasyon yapısına göre ilgili yetkililerin ekranına düşer ve **çok adımlı onay zincirinden** geçer.

### 2.1 İş Modeli: Müşteriye Özel Kurulum

- Proje kapsamında **tek bir örnek şirket** üzerinden geliştirme yapılır ve demo bu şirketle gösterilir: **BEM Software Technology**, **~1.500 çalışanlı** bir yazılım şirketi.
- Ürün daha sonra başka şirketlere ve KOBİ'lere satılabilir. **Her müşteri kendi kurulumunu ve kendi veritabanını alır** (single-tenant). Bu yüzden tablolarda `company_id` yoktur ve şema sade kalır.
- **Çekirdek şema ve faz planı sabit kalır.** Müşteriye özel istekler mümkün olduğunca **kod değiştirmeden, yapılandırma tablolarıyla** karşılanır:
  - `department`, `project`, `job_title`: organizasyon yapısı
  - `approval_rule`: hangi talep kaç adımda ve kime gider, tutar eşikleri
  - `leave_type`, `expense_category`, `software_product`, `vehicle`: müşteriye özel kataloglar
  - `cafeteria`: yemekhanesi olmayan müşteride bu modül kapatılabilir
- Yapılandırmayla karşılanamayan istekler (ör. yeni bir talep türü) için yöntem bellidir: `request` superclass'ına yeni bir alt tür tablosu eklenir. Mevcut tablolara dokunulmaz.
- **Başlangıç kapsamı bilinçli olarak dar tutulur:** yalnızca dört talep türü (izin, masraf, araç, yazılım) vardır ve her tür tek bir tabloyla eşleşir. Yeni tür, ancak bu dördü sağlamlaştıktan sonra eklenir.

### 2.2 Örnek Senaryolar

- **Yazılım/abonelik talebi:** Backend ekibindeki bir mühendis IntelliJ IDEA Ultimate ya da bir AI aboneliği ister. Talep önce proje liderine, sonra sistem yöneticisine (IT/Admin) gider. Onaylanırsa çalışana bir lisans kaydı açılır.
- **Şirket aracı talebi:** Müşteri ziyareti için belirli tarih ve saat aralığında araç istenir. Onay sonrası boşta olan bir araç atanır. Aynı araç çakışan saatlere iki kez atanamaz.
- **Masraf iadesi:** Şirket dışı görevde yenen yemek cepten ödenir. Çalışan fişleri kalem kalem girer ve **her fişin görselini yükler**. Varsayılan para birimi TL'dir, yurt dışı harcamalarda döviz seçilebilir. Talep, fiş görselleriyle birlikte ilgili onaylayıcının önüne düşer ve fişleri inceleyip karar veren insandır. Onay zincirinden sonra geri ödeme kaydı oluşur.
- **İzin talebi:** Önce proje lideri onaylar, sonra Head of Engineering (2. onay). Onaylanınca çalışanın izin bakiyesi düşer.
- **Vekâlet:** İzne çıkan bir onaylayıcı, belirli bir tarih aralığı için onay yetkisini başka bir çalışana devreder. Atanan onaylayıcı değişmez; vekil onun adına karar verebilir. Kararı fiilen kimin verdiği ve hangi vekâletin kullanıldığı ayrıca kaydedilir.
- **Yemekhane:** Çalışanlar şirket yemekhanesinin günlük menüsünü görür, yemekleri puanlayabilir.
- **BEM Asistan (chatbot):** Şirketin **kendi sunucusunda çalışan** bir yapay zekâ asistanı. Çalışanlar "Bugün yemekte ne var?" ya da "Yıllık izin kaç gün, nasıl devredilir?" gibi sorular sorar. Asistan yemek gibi canlı bilgileri veritabanındaki view'lardan okur. Şirket mevzuatı sorularını ise yüklenmiş yönetmelik dokümanlarından, kaynak göstererek yanıtlar.
- **Durum takibi (dashboard):** Herkes kendi taleplerinin durumunu, yöneticiler bekleyen onaylarını, yönetim ise departman bazlı harcama ve onay sürelerini görür.

### 2.3 Mevcut Durum ve İhtiyaç

Bu süreçler çoğu şirkette e-posta, Excel ve kâğıt fişlerle yürür. Talebin kimde beklediği belli olmaz, izin bakiyeleri elle tutulur, masraf iadeleri gecikir ve yönetim harcamaları toplu göremez. İhtiyaç; **tek kaynaktan, organizasyon yapısına göre otomatik yönlenen, izlenebilir (audit log) ve raporlanabilir** bir sistem.

---

## 3. Kullanıcı Rolleri

| Rol | Ne yapabilir |
|-----|--------------|
| **Çalışan (Employee)** | Talep oluşturur, kendi taleplerini izler, menüyü görür, yemek puanlar |
| **Proje Lideri (Project Lead)** | Projesindeki kişilerin taleplerinde 1. onaylayıcıdır |
| **Departman Başkanı (ör. Head of Engineering)** | 2. onay. Departman raporlarını görür |
| **İK (HR)** | İzin türlerini ve bakiyeleri yönetir, çalışan kaydı açar |
| **Finans (Finance)** | Masraf iadelerinde son onay ve ödeme kaydı |
| **Yemekhane Sorumlusu** | Yemek ve günlük menü girer |
| **Sistem Yöneticisi (Admin / IT)** | Şirketin IT ekibidir. Departman, proje, rol ve onay kurallarını; yazılım lisanslarını ve araç filosunu yönetir |

Bir çalışan birden fazla role sahip olabilir. Roller `app_role` ve `employee_role` ile M:N tutulur. Aktif hesabı olan aktif çalışanlar temel çalışan işlemlerini yapabilir; özel izinler rol atamalarından gelir. Uygulama rolü DB rolüne bire bir çevrilmez; eşleme işleme göre yapılır. ADMIN, DB yöneticisi değildir. Ayrıntılar: [Yetkilendirme Modeli](YETKILENDIRME_MODELI.md).

---

## 4. Kavramsal Tasarım (EER Taslağı)

### 4.1 Varlıklar

**Organizasyon**
- `Department`: Engineering, HR, Finance, IT, Operations… **Recursive** ilişki: alt departman ya da birim (`parent_dept`).
- `Project`: bir departmana bağlı proje veya ekip (ör. Engineering → Mobile App projesi).
- `Employee`: çalışan. **Recursive** ilişki: `reports_to` (yönetici).
- `JobTitle`: unvan ve seviye.
- `Role` / `EmployeeRole`: uygulama rolleri (M:N).

**Talepler (EER özelleştirmesinin merkezi)**
- `Request` **(superclass)**: ortak alanlar (talep eden, başlık, durum, öncelik, tarih, ilgili proje).
  - `LeaveRequest`: izin türü, başlangıç ve bitiş tarihi, gün sayısı
  - `ExpenseRequest`: iş amacı, seyahat başlangıç ve bitiş tarihi (tutar ve para birimi kalem düzeyinde, `ExpenseItem`'da)
  - `VehicleRequest`: başlangıç ve bitiş zamanı, varış yeri, atanan araç
  - `SoftwareRequest`: ürün, koltuk sayısı, süre, gerekçe
  - Özelleştirme: **disjoint (d), total**. Her talep tam olarak bir alt türdendir ve her talep türü **tek bir alt tür tablosuyla** eşleşir. Başlangıçta yalnızca bu dört tür vardır.
- `ExpenseItem` **(weak entity)**: masraf talebinin fiş kalemleri. Kısmi anahtar: `item_no`.
- `ApprovalStep` **(weak entity)**: talebin onay adımları. Kısmi anahtar: `step_no`.
- `ApprovalRule`: hangi talep türünün hangi adımda kime gideceğini tanımlar (ör. masraf toplamı > 5.000 TL ise departman başkanı adımı eklenir).

**Kaynaklar**
- `LeaveType`, `LeaveBalance` (çalışan × izin türü × yıl)
- `Vehicle`: şirket filosu
- `SoftwareProduct`: lisans kataloğu (IntelliJ Ultimate, Copilot, Claude, Figma…)
- `SoftwareLicense`: onay sonrası çalışana atanmış lisans
- `ExpenseCategory`: yemek, ulaşım, konaklama… Kalem başına üst limit içerir.
- `ReimbursementPayment`: onaylı masraf için yapılan ödeme (her zaman TL)
- `Currency`, `ExchangeRate`: para birimleri ve günlük kurlar (TL karşılığı hesabı için)
- `ApprovalDelegation`: vekâlet (kim, kime, hangi tarihler arasında, hangi talep türleri için)

**Fiş dosyaları ve AI (BEM Asistan) özellikleri**
- `ReceiptFile`: fiş görselinin meta verisi (dosya yolu, tür, boyut, **SHA-256 özeti**). Dosyanın kendisi diskte tutulur, veritabanında yalnızca bilgileri durur. Özet UNIQUE olduğu için aynı fişin ikinci kez yüklenmesi engellenir.
- `PolicyDocument`: şirket mevzuatı dokümanları (başlık, kategori, sürüm, yürürlük tarihi)
- `PolicyChunk`: dokümanın parçaları ve **embedding vektörleri** (anlamsal arama için)
- `ChatSession`, `ChatMessage`: asistan konuşmaları
- `ChatMessageSource`: asistanın cevabında kaynak gösterdiği doküman parçaları (M:N)

**Yemekhane**
- `Cafeteria`: birden fazla ofis ya da yemekhane olabilir
- `Dish`, `Allergen`, `DishAllergen` (M:N)
- `DailyMenu`: yemekhane × tarih × öğün
- `MenuItem`: menü × yemek (M:N)
- `MealRating`: çalışanın menüdeki bir yemeğe verdiği puan

**İzlenebilirlik**
- `Notification`: kullanıcıya düşen bildirim
- `AuditLog`: kim, neyi, ne zaman değiştirdi

### 4.2 Önemli İlişkiler ve Kısıtlar

| İlişki | Kardinalite | Katılım / not |
|--------|-------------|---------------|
| Employee **works_in** Department | N:1 | Employee tarafı total |
| Employee **reports_to** Employee | N:1 (recursive) | partial (CEO'nun yöneticisi yok) |
| Department **parent_of** Department | 1:N (recursive) | partial |
| Department **headed_by** Employee | 1:1 | partial |
| Project **belongs_to** Department | N:1 | total |
| Project **led_by** Employee | N:1 | total |
| Employee **member_of** Project | M:N (attr: rol, başlangıç, bitiş) | partial |
| Employee **submits** Request | 1:N | Request tarafı total |
| Request **has** ApprovalStep | 1:N (identifying) | weak |
| Employee **approves** ApprovalStep | 1:N | |
| ExpenseRequest **contains** ExpenseItem | 1:N (identifying) | weak, en az 1 kalem |
| VehicleRequest **assigned** Vehicle | N:1 | onaydan önce NULL |
| SoftwareRequest **for** SoftwareProduct | N:1 | total |
| Employee **holds** SoftwareLicense **of** SoftwareProduct | ilişki tablosu | lisans, kaynağı olan talebe de bağlı |
| DailyMenu **includes** Dish | M:N | |
| Employee **rates** Dish **in** DailyMenu | ternary (MealRating) | |
| ExpenseItem **in** Currency | N:1 | total (varsayılan TRY) |
| Employee **delegates_to** Employee | M:N (recursive, attr: tarih aralığı, talep türü) | ApprovalDelegation |
| ApprovalStep **decided_by** Employee | N:1 | atanan onaylayıcıdan farklı olabilir (vekil) |
| ExpenseItem **has** ReceiptFile | 1:1 | ReceiptFile: total (FK NOT NULL + UQ). Kalem tarafı gönderimde total (DRAFT'ta fişsiz kalem olabilir) |
| Employee **opens** ChatSession **contains** ChatMessage | 1:N / 1:N | |
| PolicyDocument **split_into** PolicyChunk | 1:N (identifying) | weak |
| ChatMessage **cites** PolicyChunk | M:N | |

> EER diyagramı draw.io veya dbdiagram.io ile çizilecek (Faz 1). Rapora PNG ve kaynak dosya birlikte konacak.

---

## 5. Mantıksal Tasarım (Tablo Taslağı)

PK **kalın**, FK `→ tablo` olarak gösterildi.

### 5.1 Organizasyon

```
department(**dept_id**, name UNIQUE, parent_dept_id → department NULL, head_employee_id → employee NULL UNIQUE)
job_title(**job_title_id**, name, level CHECK(level BETWEEN 1 AND 10))
employee(**employee_id**, first_name, last_name, email UNIQUE, phone, hire_date,
         dept_id → department, manager_id → employee NULL, job_title_id → job_title,
         employment_type CHECK IN ('FULL_TIME','PART_TIME','INTERN','CONTRACTOR'),
         is_active BOOLEAN)
user_account(**employee_id** → employee, username UNIQUE, password_hash, last_login_at)
app_role(**role_id**, code UNIQUE)            -- EMPLOYEE, PROJECT_LEAD, DEPT_HEAD, HR, FINANCE, CAFETERIA, ADMIN
employee_role(**employee_id** → employee, **role_id** → app_role)
project(**project_id**, code UNIQUE, name, dept_id → department, lead_employee_id → employee,
        start_date, end_date NULL, status, CHECK(end_date IS NULL OR end_date >= start_date))
project_member(**project_id** → project, **employee_id** → employee, **joined_at**, left_at NULL, role_in_project,
               EXCLUDE USING gist (project_id WITH =, employee_id WITH =, daterange(joined_at, left_at) WITH &&))   -- üyelik dönemleri çakışamaz
```

### 5.2 Talepler (superclass/subclass → "her sınıf için ayrı tablo, ortak PK" eşlemesi)

```
request(**request_id**, requester_id → employee, project_id → project NULL,
        request_type NOT NULL CHECK IN ('LEAVE','EXPENSE','VEHICLE','SOFTWARE'),
        title, description, priority, status, created_at, updated_at, closed_at NULL,
        UNIQUE(request_id, request_type))
  Her alt tür tablosu sabit bir request_type değeri taşır ve (request_id, request_type) ile request'e bağlanır:
  yanlış türde alt kayıt eklenemez, bir talep iki farklı alt tür tablosunda bulunamaz.
  status NOT NULL DEFAULT 'DRAFT' ∈ {DRAFT, PENDING, APPROVED, REJECTED, CANCELLED, FULFILLED}
  Tamlık kontrolleri (en az 1 masraf kalemi, her kalemin fişi) DRAFT'ta aranmaz, gönderim anında yapılır.

leave_request(**request_id**, request_type = 'LEAVE' → request(request_id, request_type), leave_type_id → leave_type, start_date, end_date, day_count,
              balance_applied BOOLEAN NOT NULL DEFAULT FALSE,   -- aynı onayın bakiyeyi iki kez düşmesini engeller
              CHECK(end_date >= start_date), CHECK(day_count > 0))
expense_request(**request_id**, request_type = 'EXPENSE' → request(request_id, request_type), business_purpose, trip_start NULL, trip_end NULL)
expense_item(**request_id** → expense_request, **item_no**, category_id → expense_category,
             spent_on DATE, merchant, amount NUMERIC(12,2) NOT NULL CHECK(amount > 0),
             currency_code → currency DEFAULT 'TRY', description)
vehicle_request(**request_id**, request_type = 'VEHICLE' → request(request_id, request_type), vehicle_id → vehicle NULL, start_at, end_at, destination, purpose,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,   -- red/iptalde FALSE: araç serbest kalır, geçmiş atama korunur
                CHECK(end_at > start_at),
                EXCLUDE USING gist (vehicle_id WITH =, tstzrange(start_at, end_at) WITH &&) WHERE (is_active AND vehicle_id IS NOT NULL))
software_request(**request_id**, request_type = 'SOFTWARE' → request(request_id, request_type), product_id → software_product, seat_count, duration_months, justification)

approval_rule(**rule_id**, request_type, step_no, approver_kind, min_amount NULL, UNIQUE(request_type, step_no))
  approver_kind ∈ {PROJECT_LEAD, DEPT_HEAD, HR, FINANCE, ADMIN}
  PROJECT_LEAD ve DEPT_HEAD kişiye atanır; HR, FINANCE, ADMIN ise app_role.code ile eşleşen bir role atanır.
approval_step(**request_id** → request, **step_no**,
              approver_id → employee NULL,        -- kişiye atanan adım (PROJECT_LEAD, DEPT_HEAD)
              approver_role_id → app_role NULL,   -- role atanan adım (HR, FINANCE, ADMIN); CHECK tam biri dolu
              decided_by_id → employee NULL,   -- fiilen karar veren (vekil olabilir)
              delegation_id → approval_delegation NULL,   -- karar vekâleten verildiyse kullanılan vekâlet
              activated_at NULL,               -- adımın PENDING olduğu an (karar süresi buradan ölçülür)
              status CHECK IN ('WAITING','PENDING','APPROVED','REJECTED','SKIPPED'),
              decided_at NULL, comment)
approval_delegation(**delegation_id**, delegator_id → employee, delegate_id → employee,
                    start_date, end_date, request_type NULL,   -- NULL = tüm türler
                    reason, CHECK(delegator_id <> delegate_id), CHECK(end_date >= start_date),
                    EXCLUDE USING gist (delegator_id WITH =, daterange(start_date, end_date, '[]') WITH &&))
  Aynı kişinin tarihleri çakışan iki vekâleti olamaz. Vekil, karar anında geçerli bir vekâlete sahipse karar verebilir;
  onay kutusu hem kişiye atanan adımları hem de aktif vekâletlerden gelen adımları listeler.
```

**Onaylayıcı belirleme kuralları** (talep oluşturulurken, aynı transaction içinde uygulanır)

1. **PROJECT_LEAD adımı:** talepte `project_id` doluysa projenin lideri; boşsa talep edenin yöneticisi (`employee.manager_id`).
2. **Kendi talebini onaylama yasaktır.** Atanacak kişi talebi açan kişiyse adım, onun yöneticisine (bir üst seviyeye) atanır. Karar veren de talep sahibi olamaz.
3. **HR, FINANCE, ADMIN adımları** kişiye değil role atanır (`approval_step.approver_role_id`). O role sahip (`employee_role`) ve talep sahibi olmayan herhangi bir çalışan karar verebilir; ilk karar adımı kapatır.
4. **DEPT_HEAD adımı:** talep edenin departmanından başlayıp `parent_dept_id` zincirinde yukarı çıkılır; talep sahibi ve önceki adımların onaylayıcıları dışında kalan ilk departman başkanı (`head_employee_id`) atanır.
5. **Uygun onaylayıcı bulunamazsa** (yönetici zinciri bitti, role sahip kimse yok) adım ADMIN rolüne atanır (`approver_role_id` = ADMIN), PENDING olur ve admin'e bildirim gider. Adım hiçbir zaman sahipsiz kalmaz, talep sessizce takılı kalmaz.

### 5.2.1 Döviz

```
currency(**currency_code** CHAR(3), name, symbol)                 -- TRY, USD, EUR, GBP…
exchange_rate(**currency_code** → currency, **rate_date**, rate_to_try NUMERIC(18,6) CHECK(> 0))
```

Masraf kaleminin TL karşılığı saklanmaz. `expense_item.spent_on` tarihindeki kurla view içinde hesaplanır. O gün için kur yoksa en yakın önceki iş günü kuru kullanılır (`LATERAL` subquery ile). Kurlar TCMB'den günlük olarak çekilebilir. Demo için sentetik kur verisi üretilecek.

### 5.2.2 Fiş Dosyaları ve BEM Asistan

```
receipt_file(**file_id**, (request_id, item_no) → expense_item UNIQUE, storage_path, mime_type,
             size_bytes CHECK(size_bytes <= 10 MB), sha256 CHAR(64), is_active, uploaded_at)
             -- UNIQUE(sha256) WHERE is_active: reddedilen/iptal edilen talebin fişi yeniden kullanılabilir

policy_document(**doc_id**, title, category, version, effective_date, storage_path,
                uploaded_by → employee, is_active, UNIQUE(title, version))
policy_chunk(**doc_id** → policy_document, **chunk_no**, content TEXT, embedding VECTOR(n))   -- pgvector
chat_session(**session_id**, employee_id → employee, started_at, last_message_at)
chat_message(**message_id**, session_id → chat_session, sender CHECK IN ('USER','ASSISTANT'),
             content TEXT, intent NULL CHECK IN ('MENU','POLICY','LEAVE_BALANCE','OTHER'),
             latency_ms NULL, created_at)
chat_message_source(**message_id** → chat_message, **doc_id**, **chunk_no**)   FK (doc_id, chunk_no) → policy_chunk
```

### 5.3 Kaynaklar, Yemekhane, Log

```
leave_type(**leave_type_id**, name UNIQUE, annual_quota, is_paid)
leave_balance(**employee_id** → employee, **leave_type_id** → leave_type, **year**,
              entitled_days, used_days, CHECK(used_days >= 0 AND used_days <= entitled_days + 5))
  Kalan bakiye en az −5 gün olabilir (avans izin; sınır örnek değerdir). Yıl aşan izin başlangıç yılının bakiyesinden düşer. İptalde iade edilir. Güncelleme sırasında bakiye satırı SELECT … FOR UPDATE ile kilitlenir.
expense_category(**category_id**, name UNIQUE, max_per_item NUMERIC NULL)
reimbursement_payment(**payment_id**, request_id → expense_request UNIQUE, amount_try, paid_at, paid_by → employee, bank_ref)
vehicle(**vehicle_id**, plate UNIQUE, brand, model, seats, status CHECK IN ('AVAILABLE','MAINTENANCE','RETIRED'))
software_product(**product_id**, vendor, name, license_model, monthly_cost, UNIQUE(vendor, name))
software_license(**license_id**, product_id → software_product, employee_id → employee,
                 request_id → software_request NULL, start_date, end_date,
                 unit_monthly_cost NUMERIC(10,2) NOT NULL)   -- atama anındaki fiyat (Q3 tarihsel maliyet)

cafeteria(**cafeteria_id**, name, location)
dish(**dish_id**, name UNIQUE, category, calories, is_vegetarian)
allergen(**allergen_id**, name UNIQUE)
dish_allergen(**dish_id** → dish, **allergen_id** → allergen)
daily_menu(**menu_id**, cafeteria_id → cafeteria, menu_date, meal_period, UNIQUE(cafeteria_id, menu_date, meal_period))
menu_item(**menu_id** → daily_menu, **dish_id** → dish)
meal_rating(**employee_id** → employee, **menu_id**, **dish_id**, rating CHECK(rating BETWEEN 1 AND 5), comment, rated_at)
  FK (menu_id, dish_id) → menu_item

notification(**notification_id**, recipient_id → employee, request_id → request NULL, message, is_read, created_at)
audit_log(**log_id**, actor_id → employee NULL, entity_name, entity_id, action CHECK IN ('INSERT','UPDATE','DELETE'), old_value TEXT, new_value TEXT, created_at)
```

### 5.4 Silme ve Güncelleme Kuralları (iş mantığına göre)

| FK | Kural | Gerekçe |
|----|-------|---------|
| alt tür talepler → `request` | `ON DELETE CASCADE` | Alt tür, üst kayıt olmadan anlamsız |
| `expense_item`, `approval_step` → üst talep | `ON DELETE CASCADE` | Weak entity |
| `request.requester_id` → `employee` | `ON DELETE RESTRICT` | Çalışan silinmez, `is_active = false` yapılır (soft delete) |
| `employee.manager_id` | `ON DELETE SET NULL` | Yönetici ayrılırsa ilişki boşa düşer |
| `department.head_employee_id` | `ON DELETE SET NULL` | Başkan ayrılırsa departman kalır |
| `vehicle_request.vehicle_id` | `ON DELETE SET NULL` | Araç filodan çıkarsa geçmiş talep korunur |
| `audit_log.actor_id` | `ON DELETE SET NULL` | Log asla silinmemeli |
| `notification.recipient_id` | `ON DELETE CASCADE` | Kişiye özel, onsuz değersiz |
| `menu_item` → `daily_menu` | `ON DELETE CASCADE` | Menü silinirse kalemleri de silinir |
| `reimbursement_payment` → `expense_request` | `ON DELETE RESTRICT` | Ödenmiş masraf silinemez |
| `receipt_file` → `expense_item` | `ON DELETE CASCADE` | Fiş, kalemle birlikte yaşar |
| `expense_item.currency_code`, `exchange_rate` → `currency` | `ON DELETE RESTRICT`, `ON UPDATE CASCADE` | Kullanımdaki para birimi silinemez |
| `approval_delegation` → `employee` | `ON DELETE CASCADE` | Çalışan yoksa vekâlet anlamsız |
| `approval_step.decided_by_id` | `ON DELETE SET NULL` | Karar geçmişi korunur |
| `policy_chunk` → `policy_document` | `ON DELETE CASCADE` | Weak entity |
| `chat_message_source` → `policy_chunk` | `ON DELETE CASCADE` | Doküman kalkarsa atıf da kalkar |
| `chat_session` → `employee`, `chat_message` → `chat_session` | `ON DELETE CASCADE` | Kişisel konuşma verisi |

Ek gelişmiş kısıt: Aynı araca çakışan zaman aralığında iki rezervasyon girilemez. Bu, PostgreSQL `EXCLUDE USING gist (vehicle_id WITH =, tstzrange(start_at, end_at) WITH &&)` ile sağlanacak. Demoda iyi bir gösterim olur.

---

## 6. Normalizasyon Notları (raporda anlatılacak örnekler)

- **1NF:** Masraf fişleri tek bir kolonda liste olarak tutulmaz, `expense_item` tablosuna ayrılır. Alerjenler de virgüllü metin yerine `dish_allergen` tablosunda tutulur.
- **2NF:** `project_member(project_id, employee_id, joined_at, …)` içinde çalışanın adı tutulmaz. Ad yalnızca `employee_id`'ye bağlıdır, yani kısmi bağımlılık olurdu.
- **3NF:** `employee` tablosunda `dept_name` tutulmaz. `employee_id → dept_id → dept_name` geçişli bağımlılıktır.
- **Türetilmiş veri:** Masraf talebinin toplam tutarı `expense_request` içinde saklanmaz, `expense_item` toplamından view ile hesaplanır. Böylece güncelleme anomalisi oluşmaz. Kalemlerin TL karşılığı da aynı şekilde `exchange_rate` ile view'da hesaplanır.
- **Para birimi kalem düzeyinde:** Bir seyahatte hem EUR hem TL harcama olabilir. Bu yüzden para birimi `expense_request`'te değil `expense_item`'da tutulur.
- **Vekâlet ve karar veren:** `approval_step.approver_id` (atanan) ile `decided_by_id` (fiilen karar veren) ayrı tutulur; vekâletle karar verildiyse `delegation_id` kullanılan vekâleti gösterir. İkisi aynı bilgi değildir, dolayısıyla tekrar oluşmaz.
- **BCNF:** Her tablonun determinant'larının aday anahtar olduğu fonksiyonel bağımlılık listesiyle gösterilecek. Örneğin `software_product`'ta hem `product_id` hem de `(vendor, name)` aday anahtardır.
- `leave_balance.used_days` bilinçli bir denormalizasyon adayıdır (onaylı izinlerden hesaplanabilir). Raporda tartışılacak: ya view ile hesaplanacak ya da transaction ile tutarlı tutulacak.

---

## 7. Veritabanı Uyarlaması

### 7.1 İndeks Planı

| İndeks | Hizmet ettiği sorgu |
|--------|---------------------|
| `request(requester_id, created_at DESC)` | "Taleplerim" ekranı |
| `request(status, request_type)` | Durum filtreleri, raporlar |
| `approval_step(approver_id) WHERE status = 'PENDING'` ve `approval_step(approver_role_id) WHERE status = 'PENDING'` (**partial index**) | "Onayımı bekleyenler" ekranı (kişiye ve role atanan adımlar) |
| `expense_item(category_id)` | Kategori bazlı harcama raporları |
| `audit_log USING BRIN(created_at)` | Büyük log tablosunda tarih aralığı |
| `daily_menu(menu_date)` | "Bugünün menüsü" |
| `employee(dept_id)`, `project_member(employee_id)` | Organizasyon sorguları |
| GiST: `vehicle_request` çakışma kısıtı | Araç müsaitliği |
| `approval_delegation(delegator_id, start_date, end_date)` | Onay adımı açılırken "bu kişinin bugün vekili var mı?" kontrolü |
| `exchange_rate(currency_code, rate_date DESC)` (PK) | Kalemin tarihindeki kuru bulma |
| HNSW: `policy_chunk.embedding` (pgvector) | Asistanın mevzuat araması |
| `chat_message(session_id, created_at)` | Konuşma geçmişi |
| `notification(recipient_id, is_read, created_at DESC)` | Ana sayfada okunmamış/son bildirimler |
| `software_license(employee_id)` | "Lisanslarım" ekranı |

Her indeks, demoda **indeksli ve indekssiz** `EXPLAIN ANALYZE` çıktılarıyla karşılaştırılacak.

### 7.2 View'lar

- `v_request_overview`: talep, talep eden, departman, proje, mevcut onay adımı
- `v_my_pending_approvals`: onaylayıcıya göre bekleyen adımlar (kişiye atananlar, sahip olunan role atananlar ve aktif vekâletten gelenler)
- `v_expense_request_total`: masraf talebi başına toplam tutar
- `v_leave_balance_remaining`: kalan izin günleri
- `v_today_menu`: bugünün menüsü, alerjenler ve ortalama puan
- `v_department_monthly_spend`, `v_department_approval_duration`, `v_project_license_cost`: raporlama rolü yalnızca bu üç view'a erişir
- `v_expense_item_try`: masraf kalemlerinin TL karşılığı (kur ile)
- `v_active_delegations`: bugün geçerli vekâletler
- `v_chatbot_menu`, `v_chatbot_policy`: asistanın erişebildiği tek veri kaynakları

### 7.3 Veritabanı Rolleri (GRANT / REVOKE)

Yetkilendirme için esas kaynak [YETKILENDIRME_MODELI.md](YETKILENDIRME_MODELI.md) belgesidir. **9 DB rolü** servis işlemlerine göre ayrı bağlantı havuzlarında kullanılır; kullanıcılar doğrudan DB hesabı almaz.

| DB rolü | Planlanan yetki |
|--------|----------------|
| `workdesk_admin` | Kurulum, migration ve GRANT yönetimi; runtime bağlantısı değil |
| `workdesk_app` | Kimlik sorguları, temel çalışan işlemleri, talep/onay akışı; bütün tablolarda genel yazma yetkisi yok |
| `workdesk_hr` | Çalışan, izin ve mevzuat yönetimi; rol atama yok |
| `workdesk_finance` | Onaylı masraf ödeme ve aynı transaction içindeki gerekli yan etkiler |
| `workdesk_assets` | Araç/yazılım katalogları ve atamalar |
| `workdesk_cafeteria` | Yemek, alerjen ve menü yönetimi |
| `workdesk_management` | Organizasyon, proje, uygulama rolü, onay kuralı, ortak yapılandırma ve mevzuat yönetimi |
| `workdesk_reporting` | Açıkça izin verilen rapor view'larında SELECT |
| `workdesk_chatbot` | Asistan menü/mevzuat view'larını okuma ve gerekli sohbet kayıtlarını ekleme |

Backend her istekte kimliği, güncel işlem iznini ve kayıt kapsamını denetler. Havuz sunucuda seçilir; örneğin FINANCE kullanıcısının onayı app, ödemesi finance havuzuyla yürür. İlk sürümde satır kapsamı backend filtreleriyle uygulanır; RLS henüz uygulanmış değildir. ADMIN rolü DDL veya bütün iş izinlerini otomatik kazanmaz.

Her iş işlemi tek bağlantı ve transaction kullanır. İzin son onayı gibi alanlar arası yan etkiler için dar kapsamlı DB fonksiyonları planlanır; app rolüne genel bakiye/lisans yönetimi açılmaz. Runtime rollerine audit UPDATE/DELETE verilmez. Ayrıntılı tablo/kolon/fonksiyon izinleri `db/roles.sql` içinde tanımlanacaktır.

Demoda reporting/chatbot ile yetkisiz ham tablo erişimi ve app ile rol atama/ödeme denemeleri reddedilmelidir. Kayıt sahipliği, departman kapsamı ve vekâlet kontrolleri backend entegrasyon testleriyle gösterilecektir.

---

### 7.4 Sentetik Veri ve Toplu Yükleme

Python (Faker) ile CSV üretilecek ve PostgreSQL `COPY` ile toplu yüklenecek. Gerekirse `executemany` ile batch insert yapılacak. Hedef hacimler:

| Tablo | Hedef satır |
|-------|-------------|
| `employee` | ~1.500 |
| `request` (+ alt türler) | **~300.000** (4 yıllık geçmiş, kişi başı yılda ~50 talep) |
| `approval_step` | **~650.000** |
| `expense_item` / `receipt_file` | **~250.000+** |
| `exchange_rate` | ~4 yıl × iş günü × 5 para birimi ≈ 5.000 |
| `notification` | ~800.000 |
| `audit_log` | **~1.000.000** |
| `meal_rating` | **~300.000** |
| `chat_message` | **~300.000** |
| `daily_menu` / `menu_item` | 4 yıl × 2 yemekhane × 2 öğün |

Not: Sentetik fişler için gerçek görsel üretilmez. `receipt_file` satırları sahte yol ve özet içerir.

Üretilen veri gerçekçi dağılımlar içermeli: Pazartesi daha fazla talep, departmana göre farklı masraf seviyeleri, bazı onaylayıcıların daha yavaş karar vermesi gibi. Böylece analitik sorgular anlamlı sonuç verir.

---

## 8. Uygulama Mimarisi (3 Katman)

```
[ Web Client (React) ]  ⇄  HTTP/JSON  ⇄  [ Web Server (Python REST API) ]  ⇄  ODBC  ⇄  [ PostgreSQL + pgvector ]
                                                    ⇅
                                     [ Yerel AI servisi (şirket sunucusunda) ]
                                       • Dil modeli: BEM Asistan
                                                                       • Embedding modeli: mevzuat araması
```

**Yerel AI neden önemli:** Şirket mevzuatı ve çalışan soruları hassas veridir. Modeller şirketin kendi sunucusunda çalıştığı için veri dışarı çıkmaz. Bu, ürünün müşteri şirketlere satışında da güçlü bir argümandır.

### 8.1 Teknoloji Seçimi

| Katman | Seçim | Neden |
|--------|-------|-------|
| Veritabanı | **PostgreSQL 16+** | Partial/BRIN/GiST indeks, exclusion constraint, window function, güçlü `EXPLAIN ANALYZE`, GRANT/REVOKE |
| Backend | **Python 3.12 + FastAPI**, veritabanı erişimi **pyodbc + PostgreSQL ODBC sürücüsü (psqlODBC)** ile, **ham SQL** (ORM yok) | Yönergedeki "ODBC/JDBC ile erişim" şartını birebir karşılar. SQL'i elle yazmak ders açısından doğru ve raporda gösterilebilir. Veri üretim betikleri de Python olduğu için ekip tek dil kullanır |
| Frontend | **React + Vite + TypeScript** | Dashboard tipi arayüz için hızlı geliştirme |
| AI | **Ollama** üzerinde açık ağırlıklı modeller (dil ve embedding). Model seçimi Faz 4'te yapılacak | Şirket içinde çalışır, internet veya ücretli API gerektirmez. Backend, AI'ya tek bir `ai` modülü üzerinden erişir; böylece model veya sağlayıcı sonradan değiştirilebilir |
| Vektör arama | **pgvector** (PostgreSQL eklentisi) | Mevzuat parçaları ayrı bir veritabanında değil, aynı PostgreSQL'de tutulur. Ders kapsamında indeks konusuna da örnek olur |
| Yerel ortam | **Docker Compose** (PostgreSQL, API, Ollama) ve host üzerinde Vite | ODBC sürücüsü API imajında bulunur. React arayüzü yerel Vite sunucusundan API'ye bağlanır. |

> **ODBC notu:** Veritabanı erişimi tek bir `db` modülünün arkasında tutulacak (bağlantı havuzu, `transaction()` yardımcısı, parametreli sorgu). `pyodbc` varsayılan olarak autocommit kapalı çalışır. Bu sayede BEGIN / COMMIT / ROLLBACK açıkça kodda görünür ve rapora örnek olarak konabilir. Toplu veri yükleme ise (§7.4) performans için ODBC yerine doğrudan `COPY` ile yapılır.

### 8.2 Menüler ve Ekranlar (ara raporda istenen)

1. **Giriş**
2. **Ana Sayfa / Dashboard:** açık taleplerim, bekleyen onaylarım, bugünün menüsü, izin bakiyem
3. **Yeni Talep:** tür seçimi ve türe özel form (izin / masraf + fiş kalemleri / araç / yazılım)
4. **Taleplerim:** liste, filtreler, detay ve onay zinciri zaman çizelgesi
5. **Onay Kutusu:** onayla veya reddet, yorum ekle (atanmış kişiler, atanmış role sahip çalışanlar ve geçerli kişisel vekiller; kayıt bazlı kontrol)
6. **İzinlerim:** bakiye ve geçmiş
7. **Araç Filosu ve Takvim:** müsaitlik görünümü
8. **Lisanslarım / Yazılım Kataloğu**
9. **Yemekhane:** günlük ve haftalık menü, puanlama
10. **BEM Asistan:** sohbet ekranı, konuşma geçmişi, cevaplarda kaynak doküman bağlantıları
11. **Vekâlet:** vekil atama, aktif ve geçmiş vekâletler
12. **Raporlar:** departman harcamaları, onay süreleri, lisans maliyetleri (yönetici, finans)
13. **Yönetim:** Admin için organizasyon/proje/rol/onay kuralı/ortak yapılandırma, araç ve lisans; İK için çalışan/izin yönetimi; ikisi için mevzuat yükleme. Menü içindeki her işlem ayrı izinle korunur.

### 8.3 Transaction Gerektiren İşlemler

| İşlem | Tek transaction içinde |
|-------|------------------------|
| **Talep oluşturma** | `request` + alt tür tablosu + (masrafsa) N adet `expense_item` ve `receipt_file` + kurala göre `approval_step`'ler (atanan onaylayıcı kalır; vekâlet karar anında `delegation_id` ile kaydedilir) + ilk onaylayıcıya `notification` + `audit_log`. Aynı fiş daha önce yüklendiyse (SHA-256 çakışması) tamamı **ROLLBACK** |
| **Mevzuat dokümanı yükleme** | `policy_document` + tüm `policy_chunk`'lar (embedding'leriyle). Embedding üretimi yarıda kalırsa doküman hiç eklenmez |
| **Onay adımı karar** | `approval_step` güncelle → sonraki adımı PENDING yap **veya** `request.status` = APPROVED/REJECTED → bildirim → log |
| **İzin son onayı** | `request` APPROVED + bakiye satırı kilitlenir + `leave_balance.used_days` artırılır + `balance_applied` = TRUE. Onay sonrası kalan bakiye −5'in altına inecekse **ROLLBACK**. Onaylı izin iptalinde gün iade edilir |
| **Araç talebi onayı** | Araç atanır. Exclusion constraint çakışma bulursa **ROLLBACK** ve kullanıcıya hata gösterilir |
| **Yazılım talebi onayı** | `request` FULFILLED + `software_license` kaydı |
| **Masraf ödemesi** | `reimbursement_payment` + `request` FULFILLED + log |

Onay transaction içinde talep ve adım kilitlenir; atama/vekâlet, kendi talebi olmaması ve PENDING durumu tekrar kontrol edilir. İzin son onayında ortak bakiye satırı da korunur. Kimlik, havuz ve kayıt kapsamı kuralları [Yetkilendirme Modeli](YETKILENDIRME_MODELI.md) içinde tanımlıdır.

---

## 9. Analitik Sorgular (en az 5 tane)

### 9.1 Sorgu Listesi

| # | Soru | Kullanılan teknikler |
|---|------|----------------------|
| Q1 | Son 12 ayda, departman başına aylık masraf iadesi toplamı. Şirket ortalamasının üstündeki departmanlar | 4+ tablo JOIN, GROUP BY/HAVING, subquery |
| Q2 | Onay darboğazları: her onaylayıcının ortalama karar süresi (`decided_at − activated_at`) ve departman içi sıralaması | JOIN, AVG(interval), `RANK() OVER (PARTITION BY dept)` |
| Q3 | Her departmanda en çok lisans maliyeti üreten ilk 3 proje | JOIN, `ROW_NUMBER() OVER (PARTITION BY …)`, subquery |
| Q4 | Yıllık izin hakkının %80'inden fazlasını kullanmış çalışanlar ve izinlerinin aylara göre kümülatif dağılımı | JOIN, `SUM() OVER (ORDER BY …)`, HAVING |
| Q5 | Yemekhanede puanı son 4 haftada en çok düşen yemekler | JOIN, `LAG()` / haftalık AVG, GROUP BY |
| Q6 | Araç filosu doluluk oranı: araç başına aylık kullanılan saat / toplam saat | JOIN, GROUP BY, `generate_series` |
| Q7 | Hiç reddedilmemiş ama ortalamadan uzun bekleyen talep türleri ve projeleri | NOT EXISTS (korelasyonlu subquery), GROUP BY |
| Q8 | Döviz cinsinden masrafların TL karşılığıyla, para birimi ve çeyrek bazında toplamı | JOIN, `LATERAL` subquery (en yakın kur), GROUP BY ROLLUP |

### 9.2 Performans Gösterimi

Her sorgu için şu adımlar izlenecek:
1. İndeks olmadan `EXPLAIN (ANALYZE, BUFFERS)` çalıştırılıp maliyet ve süre kaydedilir.
2. İndeks eklenir, aynı ölçüm tekrarlanır.
3. Sonuçlar raporda bir tablo ile verilir: Seq Scan → Index Scan / Bitmap Heap Scan dönüşümü, süre ve maliyet farkı.

---

## 10. Faz Planı

Faz tarihleri proje takvimini, işaretli kutular repodaki çıktıları gösterir.

### Faz 0: Kapsam ve Kararlar (14–15 Ekim)
- [x] Grup üyeleri: Emre İnci, Bekir Ata Yıldırım, Murat Yılmaz
- [x] Görev dağılımı: Emre → veritabanı, Murat → backend, Ata → frontend ve veri üretimi
- [x] Teknoloji kararı: PostgreSQL + Python (FastAPI, pyodbc) + React (§8.1)
- [x] İş modeli: BEM Software Technology (~1.500 çalışan), müşteri başına ayrı kurulum (§2.1)
- [x] Ek özellikler: döviz, vekâlet, BEM Asistan
- [x] Kapsam: v1'de dört talep türü (izin, masraf, araç, yazılım), her biri tek bir alt tür tablosuyla
- [ ] Hocaya sorulacak: miniworld çerçevesi (B2E ürün)
- [x] Repo yapısı: `/docs`, `/db`, `/backend`, `/frontend`, `/data-gen`

### Faz 1: Kavramsal ve Mantıksal Tasarım → **ARA RAPOR** (15–20 Ekim) · Ortak (madde başına sorumlu belirtilmiştir)
- [x] Gereksinim analizi metni (§2, §3) · **Murat** (yazım), Ata (ekran/menü gereksinimleri), Emre (gözden geçirme)
- [x] EER diyagramı (`docs/eer.png`, `docs/diagram/build_eer.py`): superclass/subclass, weak entity, recursive ve ternary ilişkiler · **Emre**
- [x] EER'den ilişkisel şemaya geçiş ve şema diyagramı (`docs/proje/ARA_RAPOR.md` §4 ve `docs/sema.png`) · **Emre**
- [x] Fonksiyonel bağımlılıklar ve normalizasyon (1NF → BCNF) · **Emre**, [tablo bazında analiz](../rapor/EMRE_NORMALIZASYON.md), **Murat**, 2 Aralık incelemesi
- [x] Tablo, anahtar ve kısıt listesi (§5, `docs/proje/TABLOLAR.md`, `db/schema.sql`) · **Emre**
- [x] Menü ve fonksiyon listesi · **Ata** (menü/ekranlar), **Murat** (API). [Güncel karşılaştırma](../MENU_KARSILASTIRMA.md) ve son rapor §5.5.
- [x] İlk DDL taslağı (`db/schema.sql`) yazıldı (30 Ekim'de PostgreSQL 16 + pgvector üzerinde çalıştırılıp doğrulandı), ara raporla birlikte "o ana kadarki uyarlama" olarak teslim edilir · **Emre**
- [x] Ara rapor PDF derlemesi: `output/pdf/ARA_RAPOR.pdf` (teslim teyidi değildir)
- [ ] **Ara rapor PDF teslimi: 20 Ekim 23:59** · derleme ve teslim: **Murat**, son okuma: hepsi

### Faz 2: Veritabanı Uyarlaması (21 Ekim – 2 Kasım) · Sorumlu: Emre (veri üretimi: Ata, Docker ortamı: Murat)
- [x] `schema.sql`: tablolar, PK/FK, CHECK, UNIQUE, ON DELETE kuralları, exclusion constraint · `integrity.sql` ile tablolar arası kurallar (`db/README.md`)
- [x] `roles.sql`: 9 DB rolü, hedefli GRANT/REVOKE ve dar kapsamlı iş akışı fonksiyonları (`functions.sql`); `db/tests/run.sh` ile 271 SQL + 10 eşzamanlılık kontrolü (19 Kasım: vekâlet/yönetim okuma uçlarının sütun izinleri ve İK verisinin yönetim rolüne kapalılığı dahil; ayrıntı [yetkilendirme modelinde](YETKILENDIRME_MODELI.md))
- [x] `views.sql` (12 view)
- [x] `data-gen/`: Python ile sentetik veri üretimi ve `COPY` ile toplu yükleme (250k+ satır tabloları) · **Ata** (Emre veri dağılımlarını ve kısıt kurallarını verir) — ≈4,75M satır, `db/checks.sql` 0 ihlal
- [x] Docker Compose ile Postgres ortamı, tek komutla sıfırdan kurulum · **Murat**

### Faz 3: Backend (REST API) (27 Ekim – 14 Kasım) · Sorumlu: Murat
- [x] FastAPI iskeleti, `db` modülü (pyodbc bağlantı havuzu ve transaction yardımcısı), kimlik doğrulama (JWT)
- [x] Talep oluşturma ve onay akışı servisleri (transaction'lar, §8.3)
- [x] İzin, araç, lisans, masraf, yemekhane ve rapor endpoint'leri
- [x] Merkezi izin/policy katmanı ve servis bazlı bağlantı havuzları
- [x] Transaction/rollback, sahiplik, vekâlet, rol iptali ve DB erişim sınırları için entegrasyon testleri
- [x] Ata'nın 17 Kasım talepleri (11–15). Çalışan araması, profil ve proje seçimi, yönetim okumaları ve kişisel yemek puanı. Alanlar ve yetkiler [backend kılavuzunda](../../backend/README.md#arayüz-için-okuma-uçları).

> 11 Kasım canlı kontrolü: Docker başlatıldı; 126 backend testi (9 canlı ODBC dahil), 254 SQL, 10 eşzamanlılık ve 37 canlı HTTP kontrolü geçti. Ruff temiz. Yeni izin/İK kuralı, gerçek aktör denetim kaydı ve bakiye iadesi doğrulandı. Tam Compose kurulum betiği ve gerçek Ollama çağrısı bu takip çalışmasında yeniden sınanmadı.

### Faz 4: Frontend (5 – 24 Kasım) · Sorumlu: Ata
- [x] Giriş ve rol bazlı menü
- [x] Dashboard, Yeni Talep (fiş yükleme dahil), Taleplerim, Onay Kutusu
- [x] İzin, Araç takvimi, Lisans, Yemekhane (puanlama dahil), Bildirimler ekranları
- [x] Vekâlet ekranı · **Ata**. İsimle vekil arama, verilen ve alınan vekâletler (`/vekalet`).
- [x] BEM Asistan sohbet ekranı
- [x] Raporlar ekranı (grafiklerle) · **Ata** (Emre sorgu/view çıktılarını sağlar)
- [x] Finans ödeme ekranı
- [x] Yönetim (CRUD) ekranları · **Ata**. Çalışanlar (hesap, roller, izin hakları), gerekçeli izin düzeltmesi, projeler ve üyeler, kataloglar, döviz kurları, mevzuat yükleme (`/yonetim`).
- [x] Menüde ad soyad, Yeni Talep'te proje listesi, yemek takviminde kişisel puan (`/me`, `/me/projects`, `my_rating`)

### Faz 4b: AI Özellikleri (10 – 26 Kasım) · Sorumlu: Murat
- [x] Ollama kurulumu (Docker Compose'a eklenir) ve model seçimi (dil, embedding)
- [x] Mevzuat dokümanı yükleme: parçalara ayırma, embedding üretme, `policy_chunk`'a yazma
- [x] BEM Asistan: soru türünü belirleme (yemek / mevzuat / diğer), view'lardan veya mevzuattan cevap, kaynak gösterme
- [x] Örnek şirket için 5–10 sayfalık sahte mevzuat dokümanları (izin, masraf, araç, yazılım politikaları): `output/pdf/DEMO_MEVZUAT.pdf`, 5 sayfa

> AI kısmı en riskli faz. Zaman yetmezse öncelik sırası: **mevzuat soruları > yemek soruları**. Yemek soruları basit bir view sorgusuyla da cevaplanabilir.

### Faz 5: Analitik Sorgular ve Performans (17 – 27 Kasım) · Sorumlu: Emre
- [x] Q1–Q8 sorgularının yazılması (`db/queries/`)
- [x] İndeksli ve indekssiz `EXPLAIN ANALYZE` karşılaştırmaları (`db/perf/RESULTS.md`)
- [x] Sonuçların tablo ve örnek yürütme planı olarak rapora aktarılması ([`docs/rapor/EMRE_BOLUMLER.md`](../rapor/EMRE_BOLUMLER.md) §7)
- [x] Ölçüm ortamının rapora ayrıca yazılması · **Emre** ([`EMRE_BOLUMLER.md`](../rapor/EMRE_BOLUMLER.md) §7.1). Performans ölçümleri 30 Ekim'de PostgreSQL **16.14** (Docker Desktop, varsayılan `shared_buffers`, tek bağlantı) üzerinde ve `db/perf/gen_perf_data.sql` scale=1 verisiyle (≈300 bin talep) yapıldı. Bu değerler Faz 6'daki demo ortamıyla (PostgreSQL 16.15) ve `data-gen` toplu yükleme hacmiyle (≈4,75M satır) karıştırılmamalı; ölçüm yeniden alınırsa iki ortam eşitlenir.

### Faz 6: Son Rapor ve Demo (27 Kasım – 3 Aralık) · Ortak (madde başına sorumlu belirtilmiştir)
- [x] Murat’ın mimari/backend/AI teknik katkı raporu [ortak son rapora](../rapor/SON_RAPOR.md) aktarıldı.
- [ ] Son raporun ders yönergesi teyidi · [Sekiz bölümlü PDF](../../output/pdf/SON_RAPOR.pdf) hazır ve özgün yönerge karşılaştırması O2'de açık.
- [x] Çalışan yerel demo ortamının donanımı, yazılımı ve VTYS sürümü · **Murat**. Ölçümler [teknik raporda](../../backend/REPORT.md). Ekip farklı bir sunum makinesi seçerse değerleri orada güncelleyecek. Performans ölçüm ortamı ayrıdır (Faz 5).
- [x] Raporlar ekranı kapsamı: (b) seçildi (26 Kasım). Onay süreleri (`v_department_approval_duration`, Q2 mantığı) ve lisans maliyeti (`v_project_license_cost`, Q3 mantığı) view, GRANT, uç ve ekranla eklendi. Demo adım 11'de `EXPLAIN ANALYZE` ayrıca psql ile gösterilir.
- [x] Uygulama tanıtımı ve 24 örnek kullanım ekran görüntüsü · **Ata**. Son rapor §5.5.
- [ ] Demo senaryosu provası (§11) · hepsi. Senaryo adımları: 1–5 ve 8 Murat/Ata (uygulama akışı), 9–11 Emre (DB kısıtları, roller, `EXPLAIN ANALYZE`), 6–7 Murat/Ata
- [ ] **Son rapor ve kod teslimi: 3 Aralık 23:59**

---

## 11. Demo Senaryosu Taslağı

1. Mühendis girişi → IntelliJ Ultimate talebi oluşturur.
2. Proje lideri girişi → Onay Kutusu'nda talebi görür ve onaylar.
3. Admin (IT) girişi → 2. onay → lisans otomatik oluşur (tek transaction).
4. Mühendis 3 kalemli bir masraf talebi girer (biri EUR) ve fiş görsellerini yükler → onaylayıcı fişleri inceleyip talebi reddeder ya da düzeltme ister → doğru talep finans onayından geçer → TL karşılığıyla ödeme kaydı oluşur.
5. Aynı fiş ikinci kez yüklenmeye çalışılır → SHA-256 UNIQUE ihlali → ROLLBACK.
6. Proje lideri izne çıkmadan önce vekil atar → yeni talep vekilin onay kutusuna düşer.
7. BEM Asistan'a "Bugün yemekte ne var?" ve "Yurt dışı yemek masrafında üst limit ne?" diye sorulur → cevaplar view'dan ve mevzuattan, kaynaklarıyla gelir.
8. Kalan bakiyeyi −5'in altına indirecek izin onayı denenir → **ROLLBACK** ve hata mesajı gösterilir.
9. Çakışan araç rezervasyonu denenir → exclusion constraint hatası gösterilir.
10. `workdesk_reporting` ve `workdesk_chatbot` rolleriyle ham tabloya erişim denenir → `permission denied`.
11. Rapor ekranı → analitik sorgular çalıştırılır, `EXPLAIN ANALYZE` ile indeks etkisi gösterilir.

---

## 12. Açık Sorular ve Ertelenen Kararlar

- **Masraf kuralları (sonra konuşulacak):** onay eşikleri, kategori limitleri
- **Ek talep türleri:** duruma göre eklenecek (eğitim/konferans, donanım, avans…)
- **Teslim formatları:** ara/son rapor formatı ve EER çizim aracı sonra kararlaştırılacak
- **BEM Asistan kapsamı:** çalışan kendi kişisel verisini de sorabilsin mi (ör. "kaç gün iznim kaldı?")? Sorabilirse asistanın yalnızca soran kişinin satırlarını görmesi gerekir (row-level security)
- **Sunucu donanımı:** yerel modeller için GPU gerekebilir. Demoyu hangi makinede çalıştıracağız?
