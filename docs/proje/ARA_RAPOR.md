# BIL372 Veritabanı Sistemleri: Ara Rapor

**Proje adı:** WorkDesk: Şirket İçi Talep, Onay ve Operasyon Paneli
**Teslim tarihi:** 20 Ekim 2026

**Grup üyeleri**

| Ad Soyad | Öğrenci No | Sorumluluk alanı |
|----------|------------|------------------|
| Emre İnci | 231101068 | Veritabanı tasarımı ve uyarlaması |
| Murat Yılmaz | 241101063 | Backend (uygulama sunucusu), AI servisleri, Docker ortamı, rapor derleme |
| Bekir Ata Yıldırım | 241101057 | Frontend ve sentetik veri üretimi |

Her üye projenin tüm aşamalarında görev alır. Tablodaki alanlar, o kısmın sorumlusunu gösterir.

> Teslim sürümü: 19 Ekim 2026. Onay eşik tutarları örnek değerlerdir ve müşteriye göre `approval_rule` tablosundan değiştirilir.

---

## 1. Proje Konusu ve Domain Tanımı

### 1.1 Problem

Şirketlerde çalışanların günlük iç talepleri genellikle e-posta, anlık mesaj, Excel tabloları ve kâğıt fişlerle yürütülür. Bu talepler arasında izin, masraf iadesi, şirket aracı ve yazılım lisansı/abonelik talepleri sayılabilir. Bu yöntemin sonuçları şunlardır:

- Bir talebin kimin onayında beklediği bilinmez.
- Çok adımlı onaylar elle takip edilir. Örneğin bir izin talebi önce proje liderine, sonra Head of Engineering'e gider.
- İzin bakiyeleri ve lisans atamaları dağınık tablolarda tutulur, tutarsızlık oluşur.
- Masraf fişleri kaybolur, geri ödemeler gecikir.
- Yönetim; departman harcamalarını, onay sürelerini ve lisans maliyetlerini toplu olarak göremez.

### 1.2 Çözüm

**WorkDesk**, bir şirketin iç operasyonlarını tek bir web panelinde toplayan bir üründür:

- Çalışanlar talep oluşturur. Talep, şirketin organizasyon yapısına (departman → proje → proje lideri → departman başkanı) ve tanımlı **onay kurallarına** göre otomatik olarak ilgili yetkililerin ekranına düşer.
- Onaylanan talepler ilgili kaynağa işlenir: izin bakiyesi düşer, araç atanır, lisans açılır veya masraf ödemesi kaydedilir.
- Masraf fişlerinin görselleri yüklenir ve onaylayıcıya talebin ekinde sunulur. Fişleri inceleyip karar veren insandır.
- Masraflar varsayılan olarak TL'dir. Yurt dışı harcamalar döviz cinsinden girilebilir ve günlük kurla TL'ye çevrilir.
- İzne çıkan onaylayıcılar yetkilerini belirli bir süre için bir **vekile** devredebilir.
- Çalışanlar şirket yemekhanesinin günlük menüsünü görüp yemekleri puanlayabilir.
- **BEM Asistan**, şirketin kendi sunucusunda çalışan bir sohbet asistanıdır. Çalışanlar "Bugün yemekte ne var?" ya da şirket mevzuatı hakkında sorular sorabilir. Asistan cevabında kaynak dokümanı gösterir.
- Her değişiklik denetim kaydına (audit log) yazılır. Yöneticiler raporlar üzerinden analiz yapar.

### 1.3 Miniworld ve İş Modeli

WorkDesk bir **startup ürünü** olarak tasarlanmıştır. Hedef müşteriler orta ölçekli şirketler ve KOBİ'lerdir. Son kullanıcı ise bu şirketlerin çalışanlarıdır.

- Proje kapsamında ürün, **örnek bir şirket** üzerinde geliştirilip gösterilecektir: **BEM Software Technology**, ~1.500 çalışanlı bir yazılım şirketi.
- Yapay zekâ modelleri müşterinin kendi sunucusunda çalışır. İç mevzuat ve çalışan soruları şirket dışına çıkmaz.
- Her müşteri şirkete **ayrı bir kurulum ve ayrı bir veritabanı** sağlanır (single-tenant).
- Müşteriye özel ihtiyaçlar, şema değiştirilmeden **yapılandırma tablolarıyla** karşılanır: departmanlar, onay kuralları, izin türleri, masraf kategorileri, araç filosu ve yazılım kataloğu.

### 1.4 Neden Yüksek Veri Hacmi?

1.500 çalışanlı bir şirkette kişi başı yılda ortalama 50 talep ve talep başına 2–3 onay adımı vardır. Buna fiş kalemleri, bildirimler, denetim kayıtları, yemek puanları ve asistan mesajları eklenince 4 yıllık veri milyonlarca satıra ulaşır. Proje kapsamında ana işlem tablolarına **250.000+ satır** sentetik veri yüklenecektir (§5).

---

## 2. Gereksinim Analizi

### 2.1 Kullanıcı Rolleri

| Rol | Açıklama |
|-----|----------|
| Çalışan | Talep oluşturur ve izler, menüyü görür, yemek puanlar |
| Proje Lideri | Projesindeki çalışanların taleplerinde 1. onaylayıcıdır (projesiz taleplerde bu adımı talep edenin yöneticisi üstlenir) |
| Departman Başkanı | 2. onaylayıcıdır, departman raporlarını görür |
| İK | Çalışan kayıtlarını, izin türlerini ve bakiyelerini yönetir |
| Finans | Masraf taleplerini onaylar, ödeme kaydını girer. Finans adımı role atanır, rolü taşıyan herkes onaylayabilir |
| Yemekhane Sorumlusu | Yemekleri ve günlük menüleri girer |
| Sistem Yöneticisi (Admin / IT) | Şirketin IT ekibidir. Organizasyon yapısını, rolleri ve onay kurallarını; yazılım lisanslarını ve araç filosunu yönetir. Araç ve yazılım taleplerinde onay adımı bu role atanır, rolü taşıyan herkes onaylayabilir |

Bir çalışan birden fazla role sahip olabilir. Aktif kullanıcı hesabı ve aktif çalışan kaydı temel çalışan işlemleri için yeterlidir; özel izinler `employee_role` üzerinden gelir. Uygulama rolleri DB rollerine işlem bazında eşlenir. ADMIN, PostgreSQL yöneticisi değildir. Ayrıntılı kararlar [Yetkilendirme Modeli](YETKILENDIRME_MODELI.md) belgesindedir.

### 2.2 Fonksiyonel Gereksinimler

1. Çalışan dört tür talep oluşturabilmelidir: **izin, masraf iadesi, şirket aracı, yazılım/abonelik**.
2. Masraf talebi birden fazla fiş kalemi içerebilmelidir. Her kalemin kategorisi, tarihi, tutarı, para birimi (varsayılan TL), işletme adı ve fiş görseli tutulur. Aynı fiş görseli ikinci kez yüklenememelidir.
2b. Döviz cinsinden kalemlerin TL karşılığı, harcama tarihindeki kurla hesaplanmalıdır.
3. Talep, talep türüne ve onay kurallarına göre sıralı onay adımlarından geçmelidir. Herhangi bir adımda red gelirse talep reddedilir.
4. Onaylayıcı, kendisine düşen talepleri görüp yorumla onaylayabilmeli veya reddedebilmelidir.
4a. Onaylayıcı, belirli bir tarih aralığı (ve isteğe bağlı talep türü) için bir vekil atayabilmelidir. Atanan onaylayıcı değişmez; vekil onun adına karar verebilir. Kararı fiilen kimin verdiği ve hangi vekâletin kullanıldığı kaydedilir. Bir kişinin tarihleri çakışan iki vekâleti olamaz.
5. Onaylanan izin, çalışanın izin bakiyesinden düşülmelidir. Kalan bakiye en fazla 5 gün eksiye düşebilir (en düşük bakiye −5, avans izin). Onay sonrası kalan bakiye −5'in altına inecekse onay gerçekleşmemelidir.
6. Aynı araç, çakışan zaman aralıklarında birden fazla talebe atanamamalıdır.
7. Onaylanan yazılım talebi için çalışana lisans kaydı açılmalıdır.
8. Finans, onaylanmış masraf için ödeme kaydı girebilmelidir. Bir masrafa yalnızca bir ödeme yapılabilir.
9. Talep durum değişikliklerinde ilgili kişiye uygulama içi bildirim oluşmalıdır.
10. Çalışanlar günlük ve haftalık yemekhane menüsünü, alerjen bilgisiyle birlikte görebilmeli ve yemekleri 1–5 arası puanlayabilmelidir.
10a. Çalışanlar BEM Asistan'a doğal dilde soru sorabilmelidir. Asistan yemek menüsünü veritabanından, mevzuat sorularını yüklenmiş dokümanlardan cevaplamalı ve kaynak göstermelidir. Konuşmalar saklanmalıdır.
10b. Yetkili kullanıcı (İK/Admin) mevzuat dokümanı yükleyebilmelidir.
11. Yöneticiler; departman harcamaları, onay süreleri, izin kullanımı, lisans maliyetleri, yemek puanları üzerine raporlar görebilmelidir.
12. Tüm kritik değişiklikler denetim kaydına yazılmalıdır.

### 2.3 Fonksiyonel Olmayan Gereksinimler

- Birden fazla tabloyu etkileyen işlemler **transaction** içinde yapılmalı, hata durumunda geri alınmalıdır.
- Veritabanı erişimi servis bazlı 9 rolle sınırlandırılmalıdır. Backend kimlik, güncel izin, kayıt kapsamı ve durum kontrolü yapmalıdır. Raporlama rolü yalnızca izinli rapor view'larını okuyabilir; departman filtresi backend tarafından uygulanır.
- Sık kullanılan sorgular için uygun indeksler tanımlanmalıdır.
- Uygulama üç katmanlı olmalı ve veritabanına **ODBC** ile erişmelidir.
- AI modelleri (BEM Asistan) şirket içinde çalışmalı, veriler dışarı gönderilmemelidir. AI servisi çalışmasa bile talep süreci tıkanmamalıdır.
- Asistanın veritabanı erişimi, yalnızca kendisine açılmış view'larla sınırlı olmalıdır.

---

## 3. Kavramsal Tasarım (EER)

![WorkDesk EER diyagramı](../eer.png)

> EER diyagramı [docs/diagram/build_eer.py](../diagram/build_eer.py) ile üretilir. Kalın çizgi total, ince çizgi partial katılımı gösterir. Aşağıda diyagramın içeriği metin olarak da verilmiştir.

### 3.1 Varlık Grupları

- **Organizasyon:** Department, Project, Employee, JobTitle, AppRole
- **Talepler:** Request (superclass) → LeaveRequest, ExpenseRequest, VehicleRequest, SoftwareRequest
- **Weak entity'ler:** ExpenseItem (ExpenseRequest'e bağlı), ApprovalStep (Request'e bağlı)
- **Kaynaklar:** LeaveType, LeaveBalance, ExpenseCategory, ReimbursementPayment, Vehicle, SoftwareProduct, SoftwareLicense, ApprovalRule, ApprovalDelegation, Currency, ExchangeRate
- **Yemekhane:** Cafeteria, Dish, Allergen, DailyMenu
- **Fiş dosyaları ve BEM Asistan:** ReceiptFile, PolicyDocument, PolicyChunk (weak), ChatSession, ChatMessage
- **İzlenebilirlik:** Notification, AuditLog

### 3.2 Kullanılan EER Yapıları

| Yapı | Projedeki karşılığı |
|------|---------------------|
| **Specialization (disjoint, total)** | `Request` → `LeaveRequest`, `ExpenseRequest`, `VehicleRequest`, `SoftwareRequest`. Her talep tam olarak bir alt türdendir ve her tür tek bir tabloyla eşleşir. Başlangıç kapsamı bu dört türle sınırlıdır. Ayırıcı nitelik: `request_type` |
| **Weak entity** | `ExpenseItem` (kısmi anahtar `item_no`), `ApprovalStep` (kısmi anahtar `step_no`), `PolicyChunk` (kısmi anahtar `chunk_no`) |
| **Recursive ilişki** | `Employee reports_to Employee`, `Department parent_of Department`, `Employee delegates_to Employee` (vekâlet, nitelikli M:N) |
| **M:N ilişki ve nitelikleri** | `Employee member_of Project` (rol, katılış ve ayrılış tarihi), `Employee has AppRole`, `DailyMenu includes Dish`, `Dish contains Allergen`, `ChatMessage cites PolicyChunk` |
| **Ternary ilişki** | `MealRating`: Employee × DailyMenu × Dish (puan, yorum) |
| **1:1 ilişki** | `Department headed_by Employee`, `ExpenseRequest paid_by ReimbursementPayment` |
| **Türetilmiş nitelik** | Masraf talebinin toplam tutarı (fiş kalemlerinden hesaplanır), kalemin TL karşılığı (kurdan hesaplanır), kalan izin günü |
| **Bileşik nitelik** | Çalışan adı (ad, soyad) |

### 3.3 İlişkiler ve Yapısal Kısıtlar

| İlişki | Kardinalite | Katılım |
|--------|-------------|---------|
| Employee works_in Department | N:1 | Employee: total |
| Employee reports_to Employee | N:1 | partial |
| Department parent_of Department | 1:N | partial |
| Department headed_by Employee | 1:1 | partial (`head_employee_id` UQ) |
| Project belongs_to Department | N:1 | Project: total |
| Project led_by Employee | N:1 | Project: total |
| Employee member_of Project | M:N | partial |
| Employee submits Request | 1:N | Request: total |
| Request has ApprovalStep | 1:N (identifying) | ApprovalStep: total |
| Employee assigned_to ApprovalStep | 1:N | partial (role atanan adımlarda boş; `approver_id` XOR `approver_role_id`) |
| AppRole assigned_to ApprovalStep | 1:N | partial (HR, FINANCE, ADMIN adımları) |
| ApprovalStep used ApprovalDelegation | N:1 | partial (yalnızca vekâleten verilen kararlarda) |
| ExpenseRequest contains ExpenseItem | 1:N (identifying) | ExpenseItem: total. Talepte en az 1 kalem şartı gönderimde (DRAFT → PENDING) kontrol edilir |
| ExpenseItem in ExpenseCategory | N:1 | ExpenseItem: total |
| VehicleRequest assigned Vehicle | N:1 | partial (onaydan önce boş) |
| SoftwareRequest for SoftwareProduct | N:1 | total |
| SoftwareLicense of Employee / SoftwareProduct | N:1 / N:1 | total |
| LeaveBalance of Employee / LeaveType | N:1 / N:1 | total |
| DailyMenu at Cafeteria | N:1 | total |
| ExpenseItem in Currency | N:1 | total |
| ExpenseItem has ReceiptFile | 1:1 | ReceiptFile: total (FK NOT NULL + UQ). ExpenseItem tarafı gönderimde total: DRAFT'ta fişsiz kalem olabilir, gönderimde her kalemin fişi şarttır |
| ApprovalStep decided_by Employee | N:1 | partial (vekil olabilir) |
| PolicyDocument split_into PolicyChunk | 1:N (identifying) | PolicyChunk: total |
| Employee opens ChatSession | 1:N | ChatSession: total |
| ChatSession contains ChatMessage | 1:N | ChatMessage: total |

---

## 4. Mantıksal Tasarım: Tablolar ve Anahtarlar

İlişkisel şema diyagramı `docs/sema.png` dosyasındadır. Tüm tabloların kolonları ve birbiriyle tutarlı örnek satırları `docs/proje/TABLOLAR.md` içindedir. İlk DDL taslağı `db/schema.sql` dosyasıdır.

![WorkDesk ilişkisel şema diyagramı](../sema.png)

Gösterim: **PK** = birincil anahtar, **FK** = yabancı anahtar, **UQ** = tekil, **CK** = check kısıtı.
EER'deki superclass/subclass yapısı, **"her sınıf için ayrı tablo, alt tablonun PK'si aynı zamanda üst tabloya FK"** yöntemiyle eşlenmiştir. Alt tür bütünlüğü şöyle sağlanır: `request` üzerinde UQ (request_id, request_type) bulunur; her alt tablo sabit bir `request_type` değeri (CK) taşır ve (request_id, request_type) ile `request`'e bağlanır. Böylece bir talep yanlış türde veya iki ayrı alt tabloda yer alamaz. "Her talebin bir alt kaydı vardır" kuralı ise talep oluşturma transaction'ında uygulanır.

### 4.1 Organizasyon

**department**
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| dept_id | SERIAL | PK |
| name | VARCHAR(100) | NOT NULL, UQ |
| parent_dept_id | INT | FK → department, ON DELETE SET NULL |
| head_employee_id | INT | UQ, FK → employee, ON DELETE SET NULL |

**job_title**
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| job_title_id | SERIAL | PK |
| name | VARCHAR(100) | NOT NULL, UQ |
| level | SMALLINT | CK 1–10 |

**employee**
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| employee_id | SERIAL | PK |
| first_name, last_name | VARCHAR(50) | NOT NULL |
| email | VARCHAR(120) | NOT NULL, UQ |
| phone | VARCHAR(20) | |
| hire_date | DATE | NOT NULL |
| dept_id | INT | NOT NULL, FK → department, ON DELETE RESTRICT |
| manager_id | INT | FK → employee, ON DELETE SET NULL |
| job_title_id | INT | NOT NULL, FK → job_title |
| employment_type | VARCHAR(20) | CK ∈ {FULL_TIME, PART_TIME, INTERN, CONTRACTOR} |
| is_active | BOOLEAN | DEFAULT TRUE |

**user_account**: (employee_id **PK, FK** → employee ON DELETE CASCADE, username UQ, password_hash, last_login_at)

**app_role**: (role_id **PK**, code UQ). Örnek değerler: EMPLOYEE, PROJECT_LEAD, DEPT_HEAD, HR, FINANCE, CAFETERIA, ADMIN.

**employee_role**: (**employee_id** FK ON DELETE CASCADE, **role_id** FK). PK = (employee_id, role_id).

**project**
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| project_id | SERIAL | PK |
| code | VARCHAR(20) | UQ |
| name | VARCHAR(120) | NOT NULL |
| dept_id | INT | NOT NULL, FK → department |
| lead_employee_id | INT | NOT NULL, FK → employee |
| start_date / end_date | DATE | CK end_date IS NULL OR end_date ≥ start_date |
| status | VARCHAR(20) | CK ∈ {ACTIVE, ON_HOLD, CLOSED} |

**project_member**: (**project_id** FK, **employee_id** FK, **joined_at**, left_at, role_in_project). PK = (project_id, employee_id, joined_at). Aynı kişi projeden ayrılıp tekrar katılabileceği için başlangıç tarihi anahtara dahildir. **Exclusion constraint:** aynı (project_id, employee_id) için üyelik dönemleri çakışamaz.

### 4.2 Talepler

**request** (superclass)
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| request_id | BIGSERIAL | PK |
| requester_id | INT | NOT NULL, FK → employee, ON DELETE RESTRICT |
| project_id | INT | FK → project, ON DELETE SET NULL |
| request_type | VARCHAR(10) | NOT NULL, CK ∈ {LEAVE, EXPENSE, VEHICLE, SOFTWARE}; UQ (request_id, request_type) |
| title | VARCHAR(150) | NOT NULL |
| description | TEXT | |
| priority | VARCHAR(10) | CK ∈ {LOW, NORMAL, HIGH} |
| status | VARCHAR(12) | NOT NULL, DEFAULT 'DRAFT', CK ∈ {DRAFT, PENDING, APPROVED, REJECTED, CANCELLED, FULFILLED} |
| created_at, updated_at | TIMESTAMPTZ | NOT NULL |
| closed_at | TIMESTAMPTZ | |

**leave_request**: (request_id **PK**, request_type CK = 'LEAVE'; FK (request_id, request_type) → request ON DELETE CASCADE, leave_type_id FK, start_date, end_date, day_count). CK end_date ≥ start_date, CK day_count > 0. `balance_applied` BOOLEAN NOT NULL DEFAULT FALSE: onayda bakiye düşülünce TRUE olur, aynı onay tekrar işlenmez; iptalde iade edilip FALSE yapılır.

**expense_request**: (request_id **PK**, request_type CK = 'EXPENSE'; FK (request_id, request_type) → request ON DELETE CASCADE, business_purpose, trip_start, trip_end).

**expense_item** (weak)
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| request_id | BIGINT | PK, FK → expense_request, ON DELETE CASCADE |
| item_no | SMALLINT | PK (kısmi anahtar) |
| category_id | INT | NOT NULL, FK → expense_category |
| spent_on | DATE | NOT NULL |
| merchant | VARCHAR(120) | |
| amount | NUMERIC(12,2) | NOT NULL, CK > 0 |
| currency_code | CHAR(3) | NOT NULL, DEFAULT 'TRY', FK → currency |
| description | VARCHAR(255) | |

Para birimi talep düzeyinde değil kalem düzeyinde tutulur, çünkü bir seyahatte hem TL hem döviz harcaması olabilir.

**vehicle_request**: (request_id **PK**, request_type CK = 'VEHICLE'; FK (request_id, request_type) → request ON DELETE CASCADE, vehicle_id FK → vehicle ON DELETE SET NULL, start_at, end_at, destination, purpose). CK end_at > start_at. `is_active` BOOLEAN NOT NULL DEFAULT TRUE (talep REJECTED/CANCELLED olunca FALSE yapılır, atanan araç geçmiş için korunur). **Exclusion constraint:** aynı `vehicle_id` için `[start_at, end_at)` aralıkları, yalnızca `is_active` kayıtlarda çakışamaz (kısmi exclusion).

**software_request**: (request_id **PK**, request_type CK = 'SOFTWARE'; FK (request_id, request_type) → request ON DELETE CASCADE, product_id FK, seat_count CK > 0, duration_months CK > 0, justification).

**approval_rule**: (rule_id **PK**, request_type, step_no, approver_kind, min_amount). UQ (request_type, step_no). approver_kind ∈ {PROJECT_LEAD, DEPT_HEAD, HR, FINANCE, ADMIN}.

**approval_step** (weak)
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| request_id | BIGINT | PK, FK → request, ON DELETE CASCADE |
| step_no | SMALLINT | PK (kısmi anahtar) |
| approver_id | INT | FK → employee (kişiye atanan onaylayıcı: PROJECT_LEAD, DEPT_HEAD) |
| approver_role_id | INT | FK → app_role (role atanan adım: HR, FINANCE, ADMIN) |
| decided_by_id | INT | FK → employee, ON DELETE SET NULL (fiilen karar veren, vekil olabilir) |
| delegation_id | INT | FK → approval_delegation, ON DELETE SET NULL (karar vekâleten verildiyse kullanılan vekâlet) |
| activated_at | TIMESTAMPTZ | Adımın PENDING olduğu an |
| status | VARCHAR(10) | CK ∈ {WAITING, PENDING, APPROVED, REJECTED, SKIPPED} |
| decided_at | TIMESTAMPTZ | |
| comment | VARCHAR(500) | |

Kısıt: CK tam olarak biri dolu (`approver_id` XOR `approver_role_id`). Karar veren (`decided_by_id`) talep sahibi olamaz; role atanan adımda karar veren o role sahip olmalıdır.

**Onaylayıcı belirleme kuralları** (talep oluşturma transaction'ında uygulanır):
1. PROJECT_LEAD adımı: `project_id` doluysa proje lideri, boşsa talep edenin yöneticisi.
2. Kendi talebini onaylama yasaktır. Atanacak kişi talep sahibiyse adım onun yöneticisine atanır.
3. HR, FINANCE, ADMIN adımları role atanır. O role sahip, talep sahibi olmayan herhangi bir çalışan karar verebilir; ilk karar adımı kapatır.
4. Uygun onaylayıcı yoksa (yönetici zinciri bitti, role sahip kimse yok) adım ADMIN rolüne atanır (`approver_role_id` = ADMIN), PENDING olur ve admin'e bildirim gider; talep sahibi olmayan aktif bir admin karar verir. Böylece adım hiçbir zaman sahipsiz kalmaz.
5. DEPT_HEAD adımı: talep edenin departmanından başlayıp `parent_dept_id` zincirinde yukarı çıkılır; talep sahibi ve önceki adımların onaylayıcıları dışında kalan ilk departman başkanı (`head_employee_id`) atanır.

**approval_delegation**: (delegation_id **PK**, delegator_id FK → employee ON DELETE CASCADE, delegate_id FK → employee ON DELETE CASCADE, start_date, end_date, request_type NULL (NULL = tüm türler), reason). CK delegator_id ≠ delegate_id, CK end_date ≥ start_date. **Exclusion constraint:** aynı `delegator_id` için tarih aralıkları çakışamaz.

### 4.3 Kaynaklar

- **leave_type**: (leave_type_id **PK**, name UQ, annual_quota, is_paid)
- **leave_balance**: (**employee_id** FK, **leave_type_id** FK, **year**, entitled_days, used_days; gün değerleri tam sayı, SMALLINT). CK 0 ≤ used_days ≤ entitled_days + 5 (kalan bakiye en az −5 gün; avans izin sınırı örnek değerdir). Yıl aşan izin başlangıç yılının bakiyesinden düşülür. Onaylı izin iptal edilirse gün sayısı iade edilir. Bakiye satırı `SELECT … FOR UPDATE` ile kilitlenerek güncellenir.
- **expense_category**: (category_id **PK**, name UQ, max_per_item)
- **reimbursement_payment**: (payment_id **PK**, request_id FK → expense_request **UQ** ON DELETE RESTRICT, amount_try, paid_at, paid_by FK → employee, bank_ref)
- **currency**: (currency_code CHAR(3) **PK**, name, symbol). Örnek: TRY, USD, EUR, GBP.
- **exchange_rate**: (**currency_code** FK → currency ON DELETE RESTRICT, **rate_date**, rate_to_try NUMERIC(18,6) CK > 0)
- **vehicle**: (vehicle_id **PK**, plate UQ, brand, model, seats, status CK ∈ {AVAILABLE, MAINTENANCE, RETIRED})
- **software_product**: (product_id **PK**, vendor, name, license_model, monthly_cost). UQ (vendor, name).
- **software_license**: (license_id **PK**, product_id FK, employee_id FK, request_id FK → software_request ON DELETE SET NULL, start_date, end_date, unit_monthly_cost NOT NULL, atama anındaki aylık fiyat; ürün fiyatı sonradan değişse de geçmiş maliyet korunur)

### 4.4 Yemekhane

- **cafeteria**: (cafeteria_id **PK**, name, location)
- **dish**: (dish_id **PK**, name UQ, category, calories, is_vegetarian)
- **allergen**: (allergen_id **PK**, name UQ)
- **dish_allergen**: (**dish_id** FK, **allergen_id** FK)
- **daily_menu**: (menu_id **PK**, cafeteria_id FK, menu_date, meal_period). UQ (cafeteria_id, menu_date, meal_period).
- **menu_item**: (**menu_id** FK ON DELETE CASCADE, **dish_id** FK)
- **meal_rating**: (**employee_id** FK, **menu_id**, **dish_id**, rating CK 1–5, comment, rated_at). FK (menu_id, dish_id) → menu_item.

### 4.5 Fiş Dosyaları ve BEM Asistan

**receipt_file**
| Kolon | Tip | Kısıt |
|-------|-----|-------|
| file_id | BIGSERIAL | PK |
| request_id, item_no | BIGINT, SMALLINT | FK → expense_item, ON DELETE CASCADE, **UQ** (her kalemin bir fişi) |
| storage_path | VARCHAR(255) | NOT NULL (görsel diskte, veritabanında yalnızca yolu) |
| mime_type | VARCHAR(50) | CK ∈ {image/jpeg, image/png, application/pdf} |
| size_bytes | INT | CK ≤ 10 MB |
| sha256 | CHAR(64) | **UQ** (aynı fiş iki kez yüklenemez) |
| uploaded_at | TIMESTAMPTZ | NOT NULL |

- **policy_document**: (doc_id **PK**, title, category, version, effective_date, storage_path, uploaded_by FK → employee, is_active). UQ (title, version).
- **policy_chunk** (weak): (**doc_id** FK ON DELETE CASCADE, **chunk_no**, content, embedding VECTOR). Anlamsal arama için PostgreSQL'in pgvector eklentisi kullanılır.
- **chat_session**: (session_id **PK**, employee_id FK ON DELETE CASCADE, started_at, last_message_at)
- **chat_message**: (message_id **PK**, session_id FK ON DELETE CASCADE, sender CK ∈ {USER, ASSISTANT}, content, intent CK ∈ {MENU, POLICY, LEAVE_BALANCE, OTHER}, latency_ms, created_at)
- **chat_message_source**: (**message_id** FK, **doc_id**, **chunk_no**). FK (doc_id, chunk_no) → policy_chunk. Asistanın kaynak gösterdiği parçalar.

### 4.6 İzlenebilirlik

- **notification**: (notification_id **PK**, recipient_id FK ON DELETE CASCADE, request_id FK ON DELETE CASCADE, message, is_read, created_at)
- **audit_log**: (log_id **PK**, actor_id FK ON DELETE SET NULL, entity_name, entity_id, action, old_value, new_value, created_at)

### 4.7 Normalizasyon Özeti

- **1NF:** Fiş kalemleri ve alerjenler çok değerli kolon yerine ayrı tablolarda tutulur (`expense_item`, `dish_allergen`).
- **2NF:** Bileşik anahtarlı tablolarda (`project_member`, `leave_balance`, `meal_rating`) anahtarın yalnızca bir parçasına bağlı kolon yoktur. Örneğin çalışan adı `project_member`'da değil, `employee`'de tutulur.
- **3NF:** Geçişli bağımlılık yoktur. Örneğin `employee` tablosunda departman adı tutulmaz (`employee_id → dept_id → name`).
- **BCNF:** Tüm fonksiyonel bağımlılıkların sol tarafı aday anahtardır. Örneğin `software_product`'ta `product_id` ve `(vendor, name)` aday anahtardır. Bu iddia henüz tablo bazında gösterilmemiştir; fonksiyonel bağımlılık ve aday anahtar listesi son raporda verilecektir.
- **Türetilmiş veri:** Masraf toplamı ve kalemlerin TL karşılığı saklanmaz, view ile hesaplanır. `leave_balance.used_days` ise performans için bilinçli olarak tutulur ve transaction ile tutarlı kalması sağlanır.

---

## 5. Uyarlama Planı (Özet)

| Konu | Plan |
|------|------|
| VTYS | PostgreSQL 16 + pgvector eklentisi |
| İndeksler | `request(requester_id, created_at)`, `request(status, request_type)`, `approval_step(approver_id) WHERE status='PENDING'` ve `approval_step(approver_role_id) WHERE status='PENDING'` (partial), `approval_delegation(delegator_id, start_date, end_date)`, `audit_log` BRIN(created_at), `daily_menu(menu_date)`, `notification(recipient_id, is_read, created_at DESC)`, `software_license(employee_id)`, araç çakışması için GiST, `policy_chunk.embedding` için HNSW |
| View'lar | `v_request_overview`, `v_my_pending_approvals`, `v_expense_request_total`, `v_expense_item_try`, `v_leave_balance_remaining`, `v_active_delegations`, `v_today_menu`, `v_department_monthly_spend`, `v_chatbot_menu`, `v_chatbot_policy` |
| DB rolleri | 9 rol: `workdesk_admin` (migration), `workdesk_app`, `workdesk_hr`, `workdesk_finance`, `workdesk_assets`, `workdesk_cafeteria`, `workdesk_management`, `workdesk_reporting`, `workdesk_chatbot`. Servis bazlı havuzlar ve hedefli GRANT/REVOKE; ayrıntılar [Yetkilendirme Modeli](YETKILENDIRME_MODELI.md) |
| Veri yükleme | Python (Faker) ile CSV üretimi ve `COPY` ile toplu yükleme. `request` ~300k, `approval_step` ~650k, `expense_item` ~250k, `meal_rating` ~300k, `chat_message` ~300k, `audit_log` ~1M satır |
| Analitik sorgular | Departman bazlı masraf (HAVING ve subquery), onaylayıcı darboğaz sıralaması (RANK), departman başına en maliyetli 3 proje (ROW_NUMBER), kümülatif izin kullanımı (SUM OVER), yemek puanı trendi (LAG), döviz masraflarının TL karşılığı (LATERAL, ROLLUP) |

---

## 6. Uygulama: Menüler ve Fonksiyonlar

**Mimari:** React (web arayüzü) ⇄ REST/JSON ⇄ Python FastAPI (uygulama sunucusu) ⇄ ODBC (pyodbc + psqlODBC) ⇄ PostgreSQL. Uygulama sunucusu ayrıca şirket içinde çalışan yerel AI servisine (Ollama) bağlanır. Bu servis asistan ve doküman araması için kullanılır.

| Menü | Fonksiyonlar | Kim görür |
|------|--------------|-----------|
| **Giriş** | Kullanıcı adı ve şifre ile giriş | Herkes |
| **Ana Sayfa** | Açık taleplerim, onayımı bekleyenler (sayı), izin bakiyem, bugünün menüsü, son bildirimler | Herkes |
| **Yeni Talep** | Tür seçimi. İzin: tür ve tarih aralığı. Masraf: fiş kalemi ekleme/çıkarma, para birimi seçimi, fiş görseli yükleme. Araç: tarih-saat, varış yeri, müsaitlik kontrolü. Yazılım: katalogdan ürün, koltuk, süre | Herkes |
| **Taleplerim** | Listeleme, durum/tür/tarih filtresi, detay, onay zinciri zaman çizelgesi, iptal | Herkes |
| **Onay Kutusu** | Bekleyen talepler (vekâleten gelenler dahil), detay, fiş görseli, TL karşılıkları, onayla/reddet ve yorum, geçmiş kararlar | Atanmış kişiler, atanmış role sahip çalışanlar ve geçerli kişisel vekiller |
| **Vekâlet** | Vekil atama (tarih aralığı, talep türü), aktif ve geçmiş vekâletler | Onaylayıcı rolleri |
| **BEM Asistan** | Sohbet ekranı, konuşma geçmişi, cevaplarda kaynak doküman bağlantısı | Herkes |
| **İzinlerim** | Bakiye (türe göre), izin geçmişi | Herkes |
| **Araçlar** | Filo listesi, araç takvimi (dolu ve boş saatler) | Herkes (görüntüleme), Admin (yönetim) |
| **Yazılım** | Katalog, lisanslarım, lisans atamaları | Herkes, Admin |
| **Masraf Ödemeleri** | Ödeme bekleyen onaylı masraflar, ödeme kaydı girme | Finans |
| **Yemekhane** | Günlük ve haftalık menü, alerjen filtresi, puanlama. Menü ve yemek girişi | Herkes, Yemekhane Sorumlusu |
| **Raporlar** | Departman harcamaları, onay süreleri, izin kullanımı, lisans maliyetleri, yemek puanları | Departman Başkanı, Finans, Admin |
| **Yönetim** | Departman, proje, çalışan, rol, onay kuralı, izin türü, masraf kategorisi, para birimi ve kur CRUD; mevzuat dokümanı yükleme | Admin: organizasyon/rol/ortak yapılandırma, araç ve lisans; İK: çalışan/izin; ikisi: mevzuat |

Menü görünürlüğü tek başına yetki kontrolü değildir. Her endpoint merkezi izin ve kayıt kapsamı kontrolü yapar; ADMIN tüm iş izinlerini otomatik kazanmaz. RLS ilk sürümde uygulanmış kabul edilmez.

### 6.1 Transaction Gerektiren Başlıca İşlemler

1. **Talep oluşturma:** `request` + alt tür + fiş kalemleri ve fiş dosyaları + onay adımları (atanan onaylayıcı kalır, vekâlet karar anında kaydedilir) + bildirim + log. Aynı fiş daha önce yüklenmişse ROLLBACK.
2. **Onay kararı:** karar verenin yetkisi (atanan kişi, role sahip veya aktif vekil; talep sahibi olamaz) doğrulanır → adım güncelleme (`decided_by_id`, vekâletse `delegation_id`) → sonraki adımı açma (`activated_at`) veya talebi sonuçlandırma → bildirim → log
3. **İzin onayı:** talep onayı + bakiye satırı kilitlenir + bakiye düşümü + `balance_applied` = TRUE. Onay sonrası kalan bakiye −5'in altına inecekse ROLLBACK. Onaylı izin iptalinde gün iade edilir.
4. **Araç onayı:** araç ataması. Zaman çakışması varsa ROLLBACK. Talep reddedilir veya iptal edilirse `is_active` = FALSE yapılır, araç serbest kalır.
5. **Masraf ödemesi:** ödeme kaydı (TL) + talep durumu FULFILLED + log
6. **Mevzuat dokümanı yükleme:** doküman + tüm parçaları ve embedding'leri. Biri bile başarısızsa hiçbiri eklenmez.

Her işlem tek servis bağlantısında ve tek transaction içinde tamamlanır. Onayda talep/adım, izin son onayında ayrıca bakiye satırı korunur; yetki ve durum yeniden doğrulanır. App rolünün kaynak yan etkileri dar kapsamlı DB fonksiyonlarıyla uygulanacak; genel ödeme, rol atama veya bakiye yönetimi yetkisi verilmeyecektir. Aktör kimliği doğrulanmış kullanıcıdan alınır.

### 6.2 Varsayılan Onay Kuralları (örnek şirket için)

| Talep türü | 1. adım | 2. adım | 3. adım |
|------------|---------|---------|---------|
| İzin | Proje Lideri | Departman Başkanı | — |
| Masraf | Proje Lideri | Finans | Departman Başkanı (masraf toplamı > 5.000 TL ise, örnek eşik) |
| Araç | Proje Lideri | Sistem Yöneticisi (ADMIN) | — |
| Yazılım | Proje Lideri | Sistem Yöneticisi (ADMIN) | Departman Başkanı (toplam aylık maliyet > 1.000 TL ise, örnek eşik) |

---

## 7. Mevcut Durum ve Sonraki Adımlar

- **Tamamlanan:** Gereksinim analizi, kavramsal tasarım, tablo ve anahtar tasarımı, menü planı
- **Ara raporla birlikte teslim edilecek:** ilişkisel şema diyagramı (`docs/sema.png`), tablo kataloğu (`docs/proje/TABLOLAR.md`), ilk DDL taslağı (`db/schema.sql`) ve EER diyagramı (`docs/eer.png`)
- **Sonraki adımlar:**

| Dönem | İş | Sorumlu |
|-------|----|---------|
| 21 Ekim – 2 Kasım | DDL, kısıtlar, roller, view'lar | Emre |
| 21 Ekim – 2 Kasım | Docker Compose ile Postgres ortamı | Murat |
| 21 Ekim – 2 Kasım | Sentetik veri üretimi ve toplu yükleme | Ata |
| 27 Ekim – 14 Kasım | Backend (REST API, transaction'lar) | Murat |
| 5 – 24 Kasım | Frontend | Ata |
| 10 – 26 Kasım | AI: BEM Asistan | Murat |
| 17 – 27 Kasım | Analitik sorgular ve performans ölçümleri | Emre |
| 27 Kasım – 3 Aralık | Son rapor ve demo (veritabanı/sorgu bölümleri Emre, mimari/backend/AI Murat, arayüz/veri üretimi Ata) | Hepsi |


---

## 8. Yapay Zekâ Kullanım Beyanı

Bu projenin hazırlık sürecinde yapay zekâ destekli bir araç kullanılmıştır: Anthropic tarafından geliştirilen **Claude** (Claude Code). Araç; gereksinim ve tasarım dokümanlarının (bu rapor, `docs/proje/PROJE_PLANI.md`, `docs/proje/TABLOLAR.md`, `docs/proje/YETKILENDIRME_MODELI.md`) taslaklarının yazılmasında ve düzenlenmesinde, ilk DDL taslağının (`db/schema.sql`) hazırlanmasında, EER ve şema diyagramlarını üreten betiklerin yazılmasında, tasarım tutarlılığının gözden geçirilmesinde ve raporun PDF'e dönüştürülmesinde yardımcı olarak kullanılmıştır.

Projenin konusu, kapsamı ve tasarım kararları grup üyelerine aittir. Üretilen içerik grup üyeleri tarafından incelenmiş, düzenlenmiş ve onaylanmıştır. Rapordaki içerikten ve teslim edilen çalışmadan grup üyeleri sorumludur.
