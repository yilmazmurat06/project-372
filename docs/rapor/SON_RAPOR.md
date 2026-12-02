# WorkDesk | BIL372 Veritabanı Sistemleri Son Raporu

**Şirket içi talep, onay ve operasyon paneli**<br>
**Planlanan teslim tarihi** 3 Aralık 2026

| Grup üyesi | Öğrenci no | Sorumluluk alanı |
|---|---|---|
| Emre İnci | 231101068 | Veritabanı tasarımı, kısıtlar, analitik sorgular ve performans |
| Murat Yılmaz | 241101063 | Backend, ODBC, transaction, asistan, kurulum ve rapor derleme |
| Bekir Ata Yıldırım | 241101057 | Arayüz ve sentetik veri üretimi |

WorkDesk, izin, masraf, araç ve yazılım taleplerini organizasyon kurallarına göre yönlendirir. React arayüzü, FastAPI ve PostgreSQL'den oluşan üç katmanlı uygulamada veritabanı erişimi ODBC ile sağlanır. BEM Asistan, günlük menüyü veritabanından ve mevzuat cevaplarını kaynak göstererek yerel model üzerinden sunar.

Raporun sekiz bölümü depodaki [proje planı](../../PROJE_PLANI.md) ve [son teslim planı](../../SON_MURAT.md) temel alınarak düzenlendi. Dersin özgün başlık sırası ve 250.000 satır eşiğinin hangi tablolara uygulandığı ders yönergesi üzerinden teyit bekliyor. WorkDesk, müşteri başına kurulan ve son kullanıcıları müşteri şirketin çalışanları olan bir startup ürünü varsayımıyla sunulur.

**İçindekiler**

1. Proje tanımı ve gereksinimler
2. Kavramsal tasarım (EER)
3. Mantıksal tasarım ve normalizasyon
4. Veritabanı uygulaması, sorgular ve performans
5. Uygulama mimarisi, backend ve arayüz
6. Sentetik veri ve toplu yükleme
7. Doğrulama ve bilinen sınırlar
8. Demo ve yapay zekâ kullanım beyanı

## 1. Proje tanımı ve gereksinimler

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


### 1.5 Gereksinim analizi

#### Kullanıcı rolleri

| Rol | Açıklama |
|-----|----------|
| Çalışan | Talep oluşturur ve izler, menüyü görür, yemek puanlar |
| Proje Lideri | Projesindeki çalışanların taleplerinde 1. onaylayıcıdır (projesiz taleplerde bu adımı talep edenin yöneticisi üstlenir) |
| Departman Başkanı | 2. onaylayıcıdır, departman raporlarını görür |
| İK | Çalışan kayıtlarını, izin türlerini ve bakiyelerini yönetir |
| Finans | Masraf taleplerini onaylar, ödeme kaydını girer. Finans adımı role atanır, rolü taşıyan herkes onaylayabilir |
| Yemekhane Sorumlusu | Yemekleri ve günlük menüleri girer |
| Sistem Yöneticisi (Admin / IT) | Şirketin IT ekibidir. Organizasyon yapısını, rolleri ve onay kurallarını; yazılım lisanslarını ve araç filosunu yönetir. Araç ve yazılım taleplerinde onay adımı bu role atanır, rolü taşıyan herkes onaylayabilir |

Bir çalışan birden fazla role sahip olabilir. Aktif kullanıcı hesabı ve aktif çalışan kaydı temel çalışan işlemleri için yeterlidir; özel izinler `employee_role` üzerinden gelir. Uygulama rolleri DB rollerine işlem bazında eşlenir. ADMIN, PostgreSQL yöneticisi değildir. Ayrıntılı kararlar [Yetkilendirme Modeli](../../YETKILENDIRME_MODELI.md) belgesindedir.

#### Fonksiyonel gereksinimler

1. Çalışan dört tür talep oluşturabilmelidir: **izin, masraf iadesi, şirket aracı, yazılım/abonelik**.
2. Masraf talebi birden fazla fiş kalemi içerebilmelidir. Her kalemin kategorisi, tarihi, tutarı, para birimi (varsayılan TL), işletme adı ve fiş görseli tutulur. Bir fiş aynı anda yalnız bir etkin masrafta kullanılabilir; ret veya iptalde yeniden yüklenebilir.
2b. Döviz cinsinden kalemlerin TL karşılığı, harcama tarihindeki veya öncesindeki en yakın kurla hesaplanmalıdır.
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
11. Yöneticiler; departman harcamaları, onay süreleri, izin kullanımı, lisans maliyetleri, yemek puanları üzerine raporlara erişebilmelidir. İzin kullanımı ve yemek puanları Q4 ve Q5 SQL sorgularıyla incelenir.
12. Tüm kritik değişiklikler denetim kaydına yazılmalıdır.

#### Fonksiyonel olmayan gereksinimler

- Birden fazla tabloyu etkileyen işlemler **transaction** içinde yapılmalı, hata durumunda geri alınmalıdır.
- Veritabanı erişimi servis bazlı 9 rolle sınırlandırılmalıdır. Backend kimlik, güncel izin, kayıt kapsamı ve durum kontrolü yapmalıdır. Raporlama rolü yalnızca izinli rapor view'larını okuyabilir; departman filtresi backend tarafından uygulanır.
- Sık kullanılan sorgular için uygun indeksler tanımlanmalıdır.
- Uygulama üç katmanlı olmalı ve veritabanına **ODBC** ile erişmelidir.
- AI modelleri (BEM Asistan) şirket içinde çalışmalı, veriler dışarı gönderilmemelidir. AI servisi çalışmasa bile talep süreci tıkanmamalıdır.
- Asistanın veritabanı erişimi, menü ve mevzuat için yetkili view'larla, konuşma geçmişi için sohbet kayıtlarıyla sınırlı olmalıdır.

## 2. Kavramsal tasarım (EER)

> EER diyagramı [docs/diagram/build_eer.py](../diagram/build_eer.py) ile üretilir. Kalın çizgi total, ince çizgi partial katılımı gösterir. Aşağıda diyagramın içeriği metin olarak da verilmiştir.

![WorkDesk EER diyagramı](../eer.png)

### 2.1 Varlık Grupları

- **Organizasyon:** Department, Project, Employee, JobTitle, AppRole
- **Talepler:** Request (superclass) → LeaveRequest, ExpenseRequest, VehicleRequest, SoftwareRequest
- **Weak entity'ler:** ExpenseItem (ExpenseRequest'e bağlı), ApprovalStep (Request'e bağlı)
- **Kaynaklar:** LeaveType, LeaveBalance, ExpenseCategory, ReimbursementPayment, Vehicle, SoftwareProduct, SoftwareLicense, ApprovalRule, ApprovalDelegation, Currency, ExchangeRate
- **Yemekhane:** Cafeteria, Dish, Allergen, DailyMenu
- **Fiş dosyaları ve BEM Asistan:** ReceiptFile, PolicyDocument, PolicyChunk (weak), ChatSession, ChatMessage
- **İzlenebilirlik:** Notification, AuditLog

### 2.2 Kullanılan EER Yapıları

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

### 2.3 İlişkiler ve Yapısal Kısıtlar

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

## 3. Mantıksal tasarım ve normalizasyon

### 3.1 EER'den tablolara geçiş

PostgreSQL 16 ve pgvector (mevzuat parçalarının anlamsal araması) kullanılır. Şema **41 tablo**dan oluşur. EER diyagramı
([docs/eer.png](../eer.png)) ilişkisel şemaya şu yöntemlerle çevrilmiştir:

| EER yapısı | İlişkisel karşılığı |
|---|---|
| `Request` → 4 alt tür (disjoint, total) | "Her sınıf için ayrı tablo": alt tablonun PK'si aynı zamanda `request`'e FK. Tür bütünlüğü `UNIQUE (request_id, request_type)` + alt tablodaki sabit `request_type` + bileşik FK ile, "her talebin bir alt kaydı vardır" kuralı ertelenebilir tetikleyiciyle sağlanır |
| Zayıf varlıklar (`expense_item`, `approval_step`, `policy_chunk`) | Sahibinin PK'si + kısmi anahtar (`item_no`, `step_no`, `chunk_no`), `ON DELETE CASCADE` |
| Özyinelemeli ilişkiler | `employee.manager_id`, `department.parent_dept_id`, `approval_delegation` (vekâlet veren ↔ vekil) |
| M:N ve nitelikli M:N | `employee_role`, `project_member` (katılma/ayrılma tarihleri), `dish_allergen`, `menu_item`, `chat_message_source` |
| Üçlü ilişki | `meal_rating (employee_id, menu_id, dish_id)`; `(menu_id, dish_id) → menu_item` bileşik FK'si menüde olmayan yemeğin puanlanmasını engeller |
| Türetilmiş nitelikler | Masraf toplamı, TL karşılığı, kalan izin günü saklanmaz, view ile hesaplanır |

Tasarım kararlarının ayrıntısı ve tablo kataloğu: [TABLOLAR.md](../../TABLOLAR.md). Normalizasyon: [EMRE_NORMALIZASYON.md](EMRE_NORMALIZASYON.md).

![WorkDesk ilişkisel şema diyagramı](../sema.png)

### 3.2 1NF, 2NF, 3NF ve BCNF

**Normalizasyon.** Bütün tablolar birinci normal formdadır: çok değerli öznitelikler (masraf kalemleri, alerjenler, kullanıcı
rolleri) ayrı tablolara alınmıştır. Bileşik aday anahtarların boş olmayan öz alt kümelerine bağımlı anahtar dışı sütun
saptanmamıştır. Her tablo için aday anahtarlar ve fonksiyonel bağımlılıklar çıkarılmıştır. 41 tablonun 34'ünde Boyce-Codd
normal formu açısından istisna saptanmamıştır. Dört alt tür tablosundaki sabit `request_type`, bileşik yabancı anahtarla
*disjoint* özelleştirmeyi bildirimsel olarak korur ve `∅ → request_type` bağımlılığını doğurur. `approval_step`'te vekâletli
karar alt kümesinde `delegation_id`, karar geçmişi için saklanan iki aktör sütununu belirler. `receipt_file` ve
`policy_chunk`'ta içerikten türeyen değerler (boyut, tür, vektör) saklanır. Ayrıca `leave_balance.used_days`
gibi türetilmiş değerler performans ve tutarlılık için bilinçli olarak tutulur ve satır kilitleri ile transaction'lar
tutarlılığı korur. Masraf toplamı ve kalemlerin TL karşılığı ise saklanmaz, view ile hesaplanır.

41 tablonun aday anahtar ve bağımlılık listesi, koşullu bağımlılıkların kapsamı ve inceleme notu [normalizasyon analizinde](EMRE_NORMALIZASYON.md) yer alır.

### 3.3 Örnek normalleştirme: masraf formu

Kâğıt masraf formundan başlayalım:

`MasrafFormu(form_no, çalışan_adı, departman_adı, departman_başkanı, proje_kodu, {kalem_no, kategori_adı, tarih, işyeri, tutar, döviz, kur, fiş_dosyası}, toplam_TL, durum)`

| Adım | Sorun | Çözüm |
|---|---|---|
| **1NF** | `{...}` tekrar eden kalem grubu | Kalemler ayrı tabloya: `expense_item(request_id, item_no, ...)` |
| **2NF** | Kalem satırında tekrarlanacak talep sahibi ve proje, (`request_id`, `item_no`) anahtarının yalnız `request_id` bileşenine bağlıdır | Talep üst bilgisi `request` ve `expense_request` tablolarında kalır |
| **3NF** | Kategori adı `category_id` ile, departman bilgisi `dept_id` ile belirlenir. Kur, para birimi ve kur tarihine bağlıdır | Kategori `expense_category`, organizasyon `employee` ve `department`, kur `exchange_rate(currency_code, rate_date)` tablolarında tutulur |
| **Türetilmiş değer** | `toplam_TL` kalemlerden ve kurdan hesaplanabilir | `v_expense_request_total` view'ı kullanılır |
| **Bilinçli** | Fiş dosyasının özeti (SHA-256) tekrarın önlenmesi için gerekli | `receipt_file`; tekillik yalnız aktif fişler için |

## 4. Veritabanı uygulaması, sorgular ve performans

### 4.1 Kısıtlar

Şemada toplam **41 PRIMARY KEY, 56 FOREIGN KEY, 19 UNIQUE, 50 CHECK, 3 EXCLUDE** kısıtı ve 1 ertelenebilir kısıt tetikleyicisi bulunur.

**Gelişmiş kısıtlar (demoda gösterilenler işaretlidir):**

| Kısıt | Ne sağlar |
|---|---|
| ★ `vehicle_request`: `EXCLUDE USING gist (vehicle_id WITH =, tstzrange(start_at, end_at) WITH &&) WHERE (is_active AND vehicle_id IS NOT NULL)` | Aynı araç çakışan saatlerde iki aktif talebe atanamaz; reddedilen/iptal edilen talep `is_active = FALSE` olur ve aracı serbest bırakır, geçmiş atama korunur |
| `approval_delegation`: `EXCLUDE (delegator_id WITH =, daterange(start_date, end_date, '[]') WITH &&)` | Aynı kişinin tarihleri çakışan iki vekâleti olamaz |
| `project_member`: `EXCLUDE (project_id, employee_id, daterange(joined_at, left_at))` | Üyelik dönemleri çakışamaz; ayrılıp yeniden katılma desteklenir |
| ★ `leave_balance`: `CHECK (used_days >= 0 AND used_days <= entitled_days + 5)` | Kalan bakiye en az −5 gün (avans izin) |
| `approval_step`: `CHECK ((approver_id IS NULL) <> (approver_role_id IS NULL))` | Adım ya kişiye ya role atanır, ikisi birden olmaz |
| `approval_step`: durum–zaman `CHECK`'leri | `WAITING` adımda zaman damgası yok, `PENDING/APPROVED/REJECTED` adımda `activated_at` var, karar zamanı ≥ aktivasyon |
| `uq_step_one_pending (request_id) WHERE status = 'PENDING'` | Bir talebin aynı anda en çok bir bekleyen adımı vardır (zincir sıralı) |
| ★ `uq_receipt_sha256_active (sha256) WHERE is_active` | Aynı fiş, reddedilmemiş/iptal edilmemiş iki talepte kullanılamaz |
| `department.head_employee_id UNIQUE` | Bir çalışan en çok bir departmanın başkanıdır |
| `reimbursement_payment.request_id UNIQUE` | Bir masrafa en çok bir ödeme |
| `receipt_file.size_bytes ≤ 10 MB`, `mime_type ∈ {jpeg, png, pdf}` | Fiş dosyası sınırları |

#### ON DELETE ve ON UPDATE

Silme davranışı iş anlamına göre seçilmiştir. 56 yabancı anahtarın dökümü: **CASCADE 20, SET NULL 9, RESTRICT 5, NO ACTION 22**
(NO ACTION: referanslı kayıt silinirse işlem reddedilir; katalog satırlarında bilinçli varsayılandır). **ON UPDATE CASCADE** yalnızca para birimi koduna bağlı iki FK'dedir.

| Kural | Uygulandığı yer | Gerekçe |
|---|---|---|
| `CASCADE` | alt tür talepler, `expense_item`, `approval_step`, `receipt_file` → üst kayıt; `notification`, `chat_session`/`chat_message` → çalışan/oturum; `policy_chunk` → doküman; `approval_delegation`, `user_account`, `employee_role` → çalışan; `menu_item`, `dish_allergen` → menü/yemek | Alt kayıt üst kayıt olmadan anlamsız (zayıf varlık) ya da kişiye özel veri |
| `RESTRICT` | `request.requester_id` → `employee`, `employee.dept_id` → `department`, `reimbursement_payment.request_id` → `expense_request`, `expense_item`/`exchange_rate` → `currency` | Çalışan silinmez (`is_active = FALSE` yapılır); ödenmiş masraf silinemez; kullanımdaki para birimi silinemez |
| `SET NULL` | `employee.manager_id`, `department.head_employee_id`/`parent_dept_id`, `vehicle_request.vehicle_id`, `request.project_id`, `software_license.request_id`, `approval_step.decided_by_id`/`delegation_id`, `audit_log.actor_id` | Geçmiş kayıt korunur; yönetici/başkan/araç/proje ilişkisi boşa düşer. Denetim kaydı hiçbir zaman silinmemelidir |
| `ON UPDATE CASCADE` | `expense_item.currency_code`, `exchange_rate.currency_code` | Para birimi kodu düzeltilirse bağlı kalemler ve kurlar birlikte güncellenir |

#### Tablolar arası bütünlük kuralları

Tek tabloyla ifade edilemeyen kurallar `db/integrity.sql` içindedir ve uygulama atlansa bile geçerlidir. Backend ayrıca aynı kuralları
kendi katmanında denetler (ikinci güvence).

| Tetikleyici | Kural |
|---|---|
| `ctrg_request_has_subtype` (COMMIT'te) | Her talebin türüne uygun tam bir alt kaydı vardır |
| `trg_request_status_flow` | Durum makinesi: `DRAFT → PENDING/CANCELLED`, `PENDING → APPROVED/REJECTED/CANCELLED/FULFILLED (yalnız yazılım)`, `APPROVED → FULFILLED (yalnız ödenmiş masraf)/CANCELLED`; son durumlardan çıkış yok; türü ve sahibi değişmez |
| `trg_approval_step_rules` | Talep sahibi kendi talebini onaylayamaz/karara bağlayamaz; role atanan adımda karar veren role sahip olmalı; vekâletle karar için geçerli (kişi, tarih, tür) vekâlet gerekir; verilmiş karar değiştirilemez |
| `trg_payment_rules` | Ödeme yalnızca `APPROVED` masrafa ve `FINANCE` rolündeki ödeyene |
| `trg_audit_immutable`, `trg_audit_no_truncate` | Denetim kaydı değiştirilemez, silinemez, boşaltılamaz (tek istisna: çalışan silinince `actor_id → NULL` referans eylemi) |
| `trg_employee_manager_cycle`, `trg_department_cycle` | Yönetici zinciri ve departman ağacında döngü oluşamaz |
| `trg_request_release_receipts` | Reddedilen/iptal edilen masrafın fişleri `is_active = FALSE` olur |

Kaynak etkisi (izin bakiyesi, araç ataması, lisans açma) tek bir dar kapsamlı fonksiyondadır:
`workdesk_apply_request_effect` (`SECURITY DEFINER`, sabit `search_path`, yalnızca `workdesk_app`'e `EXECUTE`). Bakiye satırını `FOR UPDATE`
ile kilitler, çalışan başına danışma kilidi (`pg_advisory_xact_lock`) ile aynı çalışanın eşzamanlı onaylarını sıraya sokar,
−5 sınırını ve aynı tarihlerde ikinci onaylı izni reddeder, aynı onayın iki kez işlenmesini engeller.

### 4.2 İndeksler

Şemada PK, UNIQUE ve EXCLUDE kısıtlarının otomatik indeksleri dışında **18 açıkça tanımlanmış indeks** vardır. Seçili indekslerin plan ve süre karşılaştırmaları §4.6'da verilir.

| İndeks | Tür | Hizmet ettiği sorgu |
|---|---|---|
| `idx_request_requester (requester_id, created_at DESC)` | B-tree | "Taleplerim" (son 50 talep; sıralamayı da indeksten verir) |
| `idx_request_status_type (status, request_type)` | B-tree | Durum/tür filtresi ve sayımlar (Index Only Scan) |
| `idx_step_pending_person (approver_id) WHERE status='PENDING'`, `idx_step_pending_role (approver_role_id) WHERE status='PENDING'` | kısmi B-tree | "Onayımı bekleyenler" |
| `uq_step_one_pending (request_id) WHERE status='PENDING'` | kısmi UNIQUE | Bir talepte tek bekleyen adım; aynı zamanda adım aramalarını da karşılar |
| `idx_expense_item_cat (category_id)` | B-tree | Kategori bazlı harcama |
| `idx_audit_created_brin (created_at)` | **BRIN** | Büyük denetim tablosunda tarih aralığı (indeks yalnızca 24 kB) |
| `idx_daily_menu_date (menu_date)` | B-tree | "Bugünün menüsü" |
| `idx_employee_dept`, `idx_project_member_emp` | B-tree | Organizasyon sorguları |
| `idx_delegation_period (delegator_id, start_date, end_date)` | B-tree | "Bu kişinin bugün vekili var mı?" |
| `idx_chunk_embedding (embedding vector_cosine_ops)` | **HNSW** (pgvector) | Asistanın mevzuat araması (en yakın komşu) |
| `idx_chat_msg_session (session_id, created_at)` | B-tree | Konuşma geçmişi |
| `idx_notification_recipient (recipient_id, is_read, created_at DESC)` | B-tree | Okunmamış son bildirimler |
| `idx_license_employee (employee_id)` | B-tree | "Lisanslarım" |
| `uq_receipt_sha256_active (sha256) WHERE is_active` | kısmi UNIQUE | Aynı fişin ikinci kez kullanılmaması |
| `idx_meal_rating_rated_at (rated_at)` | B-tree | Q5 (son 4 haftanın puanları) |
| `idx_meal_rating_menu_dish (menu_id, dish_id) INCLUDE (rating)` | B-tree (kapsayan) | Yemek takvimindeki ortalama puan hesabı (Index Only Scan) |

Ayrıca üç `EXCLUDE` kısıtı GiST indeksi kullanır; araç çakışma kısıtı aynı zamanda araç müsaitliği sorgusunu hızlandırır (148×).

### 4.3 Roller ve yetkiler

Backend süper kullanıcıyla değil, işleme göre ayrılmış **8 sınırlı servis rolüyle** bağlanır; dokuzuncu rol (`workdesk_admin`) yalnızca kurulum ve migration içindir
ve nesnelerin sahibidir. Hiçbir rol süper kullanıcı değildir, `BYPASSRLS` yoktur, roller birbirinin yetkisini miras almaz (`NOINHERIT`). Backend her bağlantıda
`current_user`, `rolsuper` ve `rolbypassrls` değerlerini doğrular. Kullanıcıların kendi veritabanı hesabı yoktur; kimlik, rol ve kayıt kapsamı backend'de denetlenir
([Yetkilendirme Modeli](../../YETKILENDIRME_MODELI.md)).

`db/roles.sql` önce `PUBLIC`'ten ve tüm rollerden her şeyi alır (`REVOKE ALL`), sonra hedefli verir. Yeni nesneler otomatik yetki kazanmaz (`ALTER DEFAULT PRIVILEGES`).

| Rol | Yapabildikleri | Yapamadıkları |
|---|---|---|
| `workdesk_app` | Kimlik, talep/alt tür/kalem/fiş/onay adımı/vekâlet yazma, bildirim, yemek puanı, sohbet geçmişi okuma; `workdesk_apply_request_effect` | Rol atama, ödeme, katalog yönetimi, bakiye/lisans yazma, `audit_log` UPDATE/DELETE, `request_type` güncelleme |
| `workdesk_hr` | Çalışan ve izin türü yönetimi, izin hakkı (`entitled_days`), hesap açma, mevzuat yükleme | Uygulama rolü atama, parola özetini okuma, `used_days` değiştirme |
| `workdesk_finance` | Onaylı masrafı okuma, ödeme ekleme, ilgili talep durumunu kapatma | Ödemeyi değiştirme/silme |
| `workdesk_assets` | Araç ve yazılım kataloğu, lisans atama | Finans ve çalışan verisi |
| `workdesk_cafeteria` | Yemek, alerjen, menü yönetimi | Diğer tüm tablolar |
| `workdesk_management` | Organizasyon, proje, rol atama, onay kuralı, kategori, kur, mevzuat | İzin bakiyesi, parola özeti, çalışanın e-posta/telefon gibi alanları (sütun düzeyinde izin) |
| `workdesk_reporting` | Yalnızca 3 rapor view'ı | Ham tablo |
| `workdesk_chatbot` | 2 asistan view'ı, sohbet kaydı ekleme | Masraf, çalışan ve diğer ham veri |

Yetkilerin bir kısmı **sütun düzeyindedir** (örneğin `workdesk_hr` parola özetini okuyamaz, `workdesk_management` yalnızca çalışanın ad, departman ve unvan numarasını okur).
`db/tests/03_role_grants.sql` (136 kontrol), backend'in her havuzda çalıştırdığı gerçek SQL'lerin çalıştığını ve yetkisiz işlemlerin `permission denied` verdiğini sınar.

### 4.4 View'lar (12)

| View | Amaç |
|---|---|
| `v_request_overview` | Talep + talep eden + departman + proje + mevcut adım |
| `v_my_pending_approvals` | Onaylayıcıya göre bekleyen adımlar (atanan kişi, role üye, aktif vekil) |
| `v_expense_item_try`, `v_expense_request_total` | Kalemin TL karşılığı (`LATERAL` ile harcama tarihindeki ya da öncesindeki en yakın kur), talep başına toplam |
| `v_leave_balance_remaining` | Kalan izin günü (negatif olabilir, en az −5) |
| `v_active_delegations` | Bugün geçerli vekâletler |
| `v_today_menu` | Bugünün menüsü, alerjenler, ortalama puan |
| `v_department_monthly_spend` | Raporlama: departman × ay masraf (yalnız `APPROVED` ve `FULFILLED`) |
| `v_department_approval_duration` | Raporlama: departman × talep türü onay süreleri (son 12 ay) |
| `v_project_license_cost` | Raporlama: projeye göre lisans maliyeti |
| `v_chatbot_menu`, `v_chatbot_policy` | Asistanın okuyabildiği tek veri kaynakları (aktif ve yürürlükteki mevzuat) |

### 4.5 Analitik sorgular (Q1–Q8)

Sekiz sorgu `db/queries/` altındadır. Sorgular tablo birleştirmeleriyle alt sorgu, gruplama, pencere fonksiyonu ve aralık hesabı gibi teknikleri kullanır.
Aşağıdaki örnek sonuçlar `db/perf/gen_perf_data.sql` ile üretilen yaklaşık 300 bin talepli veride alınmıştır.

| # | Soru | Teknikler | Örnek bulgu (sentetik veri) |
|---|---|---|---|
| Q1 | Son 12 ayda departman başına aylık masraf; şirket ortalamasının üstündekiler | 5 tablo `JOIN` (view içinde `LATERAL` kur), `GROUP BY/HAVING`, alt sorgu, CTE | Şirket ortalaması aylık ≈ 387 bin TL; Backend Platform ≈ 1,38 milyon TL ile en üstte |
| Q2 | Onay darboğazları: karar veren başına ortalama süre ve departman içi sıra | 4 tablo `JOIN`, `AVG(interval)`, `HAVING`, `RANK() OVER (PARTITION BY departman)` | Karar süresi adımın sıra ona geldiği andan ölçülür (`decided_at − activated_at`); en yavaş onaylayıcılar ortalama ≈ 15 saat |
| Q3 | Her departmanda en çok lisans maliyeti üreten ilk 3 proje | 5 tablo `JOIN`, CTE, `ROW_NUMBER() OVER (PARTITION BY departman ORDER BY maliyet DESC)` | Maliyet = atama anındaki birim fiyat × süre; ürün fiyatı sonradan değişse de tarihsel maliyet bozulmaz |
| Q4 | Yıllık iznin %80'inden fazlasını kullananlar ve aylara göre kümülatif dağılım | 5 tablo `JOIN`, `HAVING`, `SUM() OVER (PARTITION BY çalışan ORDER BY ay)` | Örn. hakkı 23 günün 22'sini kullanan çalışanın aylık birikimi |
| Q5 | Yemekhanede puanı son 4 haftada en çok düşen yemekler | 4 tablo `JOIN`, haftalık `AVG`, `LAG()`, `HAVING` | Son 4 haftalık pencere veriyi üretildiği güne göre okur (bkz. §4.6) |
| Q6 | Araç filosu aylık doluluk oranı | `generate_series` takvimi, `CROSS JOIN` + `LEFT JOIN`, aralık kesişimi (`LEAST/GREATEST`) | Araç başına ≈ %14–17 doluluk; ay sınırını aşan rezervasyon aylara bölünür |
| Q7 | Hiç reddedilmemiş ama ortalamadan uzun bekleyen proje ve talep türleri | korelasyonlu `NOT EXISTS`, `HAVING` içinde korelasyonlu skaler alt sorgu | Örn. bir projenin izin talepleri ortalama 12,35 gün beklerken tür ortalaması 5,77 gün |
| Q8 | Döviz masraflarının TL karşılığı: para birimi × çeyrek, ara ve genel toplam | 4 tablo `JOIN`, `LATERAL` (en yakın önceki kur), `GROUP BY ROLLUP`, `GROUPING()` | EUR/USD/GBP için çeyrek bazında toplamlar ve genel toplam satırı |

### 4.6 Performans

#### Yöntem ve ölçüm ortamı

- **Veri:** `db/perf/gen_perf_data.sql` (yalnızca SQL, `generate_series`), ölçek 1: 300.000 talep, 266.229 masraf kalemi, 259.378 fiş, 615.073 onay adımı, 800.000 bildirim, 971.931 denetim kaydı, 308.374 yemek puanı, 300.000 sohbet mesajı. Dağılımlar [`db/perf/DISTRIBUTIONS.md`](../../db/perf/DISTRIBUTIONS.md)'dedir.
- **Ölçüm:** her sorgu önce indeks yokken, sonra indeks varken `EXPLAIN (ANALYZE, BUFFERS)` ile 5 kez çalıştırılır; ilk çalıştırma önbelleği ısıttığı için atılır, **kalan 4'ün medyanı** alınır. Her ölçümden önce `ANALYZE`. Betik: `db/perf/run_explain.sh`; ham sonuç: [`db/perf/RESULTS.md`](../../db/perf/RESULTS.md); yorum: [`db/perf/ANALYSIS.md`](../../db/perf/ANALYSIS.md).
- **Ortam:** PostgreSQL 16.14 (Debian, aarch64), Docker Desktop (macOS), varsayılan `shared_buffers`, tek bağlantı. Süreler üretim donanımını temsil etmez; **oranlar ve plan değişimleri** anlamlıdır.
- **Ortam farkı notu:** Ölçüm 30 Ekim'de yapılmıştır. Demo ortamı farklı bir PostgreSQL yan sürümü ve farklı bir veri kümesi (`data-gen`, toplam ≈ 4,76 milyon satır) kullanabilir; iki ortamın sayıları karıştırılmamalıdır.

#### Şema indeksleri

| Sorgu / indeks | İndekssiz | İndeksli | Hızlanma | Plan değişimi |
|---|---:|---:|---:|---|
| "Taleplerim" (`idx_request_requester`) | 6,178 ms | 0,011 ms | 562× | Seq Scan → Index Scan |
| Durum + tür sayımı (`idx_request_status_type`) | 7,009 ms | 0,082 ms | 86× | Seq Scan → Index Only Scan |
| Onayımı bekleyenler, kişi (kısmi indeks) | 0,435 ms | 0,025 ms | 17× | Index Scan → Bitmap Heap Scan |
| Okunmamış son 20 bildirim | 9,086 ms | 0,007 ms | 1298× | Seq Scan → Bitmap Heap Scan |
| Konuşma geçmişi | 5,252 ms | 0,002 ms | 2626× | Seq Scan → Index Scan |
| Son 7 günün denetim kaydı (BRIN) | 24,131 ms | 1,031 ms | 23× | Seq Scan → Bitmap Heap Scan; indeks **24 kB** |
| "Lisanslarım" | 1,706 ms | 0,012 ms | 142× | Seq Scan → Bitmap Heap Scan |
| Araç çakışma sorgusu (GiST) | 1,041 ms | 0,007 ms | 149× | Seq Scan → Bitmap Heap Scan |
| Mevzuat araması, 20.000 parça (HNSW) | 35,437 ms | 0,362 ms | 98× | tam tarama → yaklaşık en yakın komşu |
| Kategori toplamı, sık kategori (%12) | 5,243 ms | 3,737 ms | 1,4× | seçiciliğe bağlı: indeksin kazancı küçük |
| Departman çalışanları (1.500 satırlık küçük tablo) | 0,050 ms | 0,022 ms | 2,3× | mutlak fark ihmal edilebilir |
| Onayımı bekleyenler, rol (kısmi indeks) | 0,964 ms | 0,960 ms | 1,0× | **kazanç yok**: `uq_step_one_pending` ve PK zaten aynı sorguyu karşılıyor |

Yemek takvimi ve ana sayfa her menü satırı için ortalama puanı okur. 26 Kasım yük testinde 297 bin puanlı tabloda bu sorgu 761 ms sürdü; `idx_meal_rating_menu_dish` ile **1,3 ms**'ye indi (Index Only Scan, indeks 9 MB).

#### Örnek yürütme planı

Demo betiği ([`db/demo_db.sql`](../../db/demo_db.sql), adım 11) "Taleplerim" sorgusunu aynı transaction içinde indeksi kaldırarak ve geri alarak ölçer. 300.000 talepli veride bir çalışanın (245 talebi var) son 50 talebi:

```text
-- İndeksli
Limit (actual time=0.021..0.048 rows=50 loops=1)
  ->  Index Scan using idx_request_requester on request (actual time=0.020..0.045 rows=50 loops=1)
        Index Cond: (requester_id = 612)
        Buffers: shared hit=50 read=3
Execution Time: 0.053 ms

-- İndekssiz
Limit (actual time=5.599..6.944 rows=50 loops=1)
  ->  Gather Merge
        ->  Sort (Sort Key: created_at DESC, top-N heapsort)
              ->  Parallel Seq Scan on request (actual time=0.163..4.488 rows=82 loops=3)
                    Filter: (requester_id = 612)
                    Rows Removed by Filter: 99918
                    Buffers: shared hit=7958 read=574
Execution Time: 6.950 ms
```

İndeks, okunan sayfa sayısını yaklaşık 8.500'den 53'e, süreyi 6,95 ms'den 0,053 ms'ye (≈ 130×) düşürür. Sıralama da indeksten geldiği için `Sort` düğümü ortadan kalkar.

#### Analitik sorguların indeks ölçümü

Q1–Q8'in indekssiz süreleri bu hacimde **0,02–0,6 sn** aralığındadır. Aday indekslerin çoğu fayda sağlamadığı için eklenmemiştir: bu sorgular tablonun büyük bölümünü
birleştirip topladığından (12 aylık pencere ≈ verinin %25'i) PostgreSQL sıralı taramayı doğru olarak seçer.

| Sorgu | İndekssiz | Aday indeks | Sonuç |
|---|---:|---|---|
| Q1 | 110 ms | `expense_item(spent_on)` | 1,2×; eklenmedi |
| Q2 | 60 ms | `approval_step(decided_at)` kısmi | 1,1×; eklenmedi |
| Q3 | 49 ms | `software_license(request_id)`, `request(project_id)` | 1,0×; eklenmedi |
| Q4 | 18 ms | `leave_request(start_date)` kısmi | 1,0×; eklenmedi |
| **Q5** | 21,1 ms | `meal_rating(rated_at)` | **7,2× → 2,9 ms; eklendi** (dar zaman penceresi seçici) |
| Q6 | 74 ms | `vehicle_request(start_at)` kısmi | 1,0×; eklenmedi |
| Q7 | 588 ms | `request(project_id, request_type, status)` | 0,9×; eklenmedi (korelasyonlu alt sorgular baskın) |
| Q8 | 80 ms | `expense_item(currency_code, spent_on)` kısmi | **0,7× (daha yavaş)**; eklenmedi |

Sonuç: indeks **seçici erişim desenlerinde** (kullanıcıya ait liste, bildirim, konuşma, zaman penceresi, vektör arama) büyük kazanç sağlar; **toplu analitik** sorgularda ek indeks
kazandırmaz, hatta Q8'de yavaşlatır ve yazma maliyeti ekler. Aday indekslerin INSERT/UPDATE maliyeti ölçülmemiştir.

**Not (zaman pencereli sorgular):** Q5 ("son 4 hafta") ve 12 aylık pencereli sorgular, verinin üretildiği güne göre sonuç verir. Veri haftalar önce üretildiyse son 4 haftada puan kalmaz ve Q5 boş döner.
Demodan önce `data-gen` verisi demo gününde yeniden üretilmelidir (≈ 1,5 dk). Performans ölçüm verisinin (`gen_perf_data.sql`) tarih aralığı 30 Ekim'de sabitlenmiştir.

### 4.7 Ara rapordan farklar

| Konu | Ara rapor | Son durum |
|---|---|---|
| Fiş tekilliği | `sha256` UNIQUE | `receipt_file.is_active` sütunu, `sha256` **kısmi UNIQUE** indeks (yalnız aktif fişlerde) ve `trg_request_release_receipts`: reddedilen/iptal edilen talebin fişi yeniden kullanılabilir; onaylı, ödenmiş ya da bekleyen talebin fişi kullanılamaz |
| View'lar | 10 | **12**: `v_department_approval_duration`, `v_project_license_cost` eklendi; raporlama rolü 3 view'a erişir |
| İndeksler | ≈ 15 | **18**: `idx_meal_rating_rated_at`, `idx_meal_rating_menu_dish`, `uq_step_one_pending`, `uq_receipt_sha256_active` eklendi |
| Tablolar arası kurallar | "onay transaction'ında doğrulanır" | `integrity.sql`: durum makinesi, öz-onay yasağı, vekâlet geçerliliği, ödeme koşulları, denetim kaydı değişmezliği, hiyerarşi döngüleri veritabanında da zorlanır |
| Kaynak etkileri | planlanıyordu | `workdesk_apply_request_effect` fonksiyonu: izin bakiyesi (−5, iade), araç ataması, lisans; çalışan başına danışma kilidiyle çakışan izin onayları sıralanır |
| DB rolleri | "6 rol" (şema afişinde) | **9 rol**; yetkiler sütun düzeyinde |
| Normalizasyon | "tüm tablolar BCNF" | 34 tabloda BCNF istisnası saptanmadı. Yedi tabloda sabit alanlar, koşullu bağımlılıklar ve içerikten türetilen değerler açıklandı. [Analiz](EMRE_NORMALIZASYON.md) |
| Onaylı iznin iptali | tanımsızdı | Başlangıç gününden itibaren yalnızca İK düzeltebilir (gerekçe zorunlu, gerçek aktör denetim kaydında) |

Veri bütünlüğü ve kısıt tasarımı, 17 Ekim tasarım incelemesinde ([REVIEW.md](../../REVIEW.md)) bulunan yedi bulgunun tamamını kapatır (alt tür tamlığı, onaylayıcı seçimi, vekâlet kaydı, iptal edilen araç rezervasyonu, Q2/Q3 için eksik veri, kardinalite, izin bakiyesi yaşam döngüsü).

## 5. Uygulama mimarisi, backend ve arayüz

### 5.1 Mimari ve ODBC

React arayüzü HTTP/JSON üzerinden FastAPI'ye bağlanır. API, Python 3.12
dağıtım imajında `pyodbc` ve PostgreSQL Unicode ODBC sürücüsü (`psqlODBC`)
ile PostgreSQL'e erişir. Veri katmanı SQL değerlerini `?` yer tutucularına
parametre olarak bağlar. HTTP ve transaction testleri bellek içi SQLite
dublörünü kullanır. PostgreSQL kilitleri, rol izinleri ve pgvector
davranışı canlı DB testleriyle doğrulanır.

API sekiz bağlantı havuzuna ayrılır. Her havuz kendi sınırlı DB rolüyle
açılır. Havuz adları `app`, `hr`, `finance`, `assets`, `cafeteria`,
`management`, `reporting` ve `chatbot` şeklindedir. Bağlantı açılırken
beklenen rol adı, superuser ve BYPASSRLS nitelikleri kontrol edilir.
Şema kurulumu ve güncelleme ayrı DB sahibi kimliğiyle yapılır.
DB oturumunda şirketin saat dilimi ayarlanır. API zaman damgalarını
`WORKDESK_TIMEZONE` ayarının ofsetiyle döndürür. Varsayılan değer
`Europe/Istanbul`'dur. [Veri erişim katmanı](../../backend/workdesk/db.py) · [DB rol sözleşmesi](../../backend/DB_CONTRACT.md)

JWT kimliği taşır. Aktif hesap ve güncel uygulama rolleri DB'den okunur.
Kayıt sahibi, atanmış onaycı, onay rolü ve vekâlet kapsamı API tarafından
denetlenir. Örneğin FINANCE kullanıcısı onayda `app` havuzunu,
ödeme işleminde `finance` havuzunu kullanır. Raporlarda ADMIN ve FINANCE
şirket kapsamına, DEPT_HEAD başkanı olduğu departmanlara erişir.
[Rapor kapsamı](../../backend/workdesk/main.py) · [Uygulama rolleri](../../YETKILENDIRME_MODELI.md)

Compose varsayılan olarak iki Uvicorn işçisi çalıştırır. IP başına
dakikada 20 giriş denemesi sınırı ve aynı anda dört mevzuat sorusu
sınırı her işçinin kendi sürecinde uygulanır. HTTP keep-alive süresi
30 saniyedir. Onay kutusu adaylarını kişi, rol ve vekâlet için
ayrı indeks dostu sorgu dallarından alır. Adayların güncel onay
yetkisi ayrıca denetlenir. 200 sanal kullanıcılı aynı ortamda bir
işçi 335, iki işçi 433 istek/sn verdi. Beş hesapta önceki aday
listesiyle eşleşme doğrulandı. [2 Aralık yük ölçümü](../../YUK_TESTI_RAPORU.md)

### 5.2 Backend iş akışları ve transaction

`Database.transaction()` bir havuzdan tek bağlantı alır. İlk SQL
ifadesi transaction'ı açar. İşlem tamamlandığında `commit()`, hata
durumunda `rollback()` çalışır. Bağlantı temizlenip havuza döner.
Rollback başarısız olmuşsa bağlantı kapatılır.

#### Talep, onay ve kaynak etkisi

- **Taslak ve gönderim.** `POST /requests` üst talebi, alt türü ve denetim
  kaydını birlikte yazar. Sahibi `PUT /requests/{id}` ile taslağı düzenler.
  Gönderim proje üyeliğini, alt tür kurallarını ve onaylayıcıları doğrular,
  zinciri oluşturur ve ilk adımı aynı transaction içinde açar.
- **Karar ve düzeltme.** API, talep ile bekleyen onay adımını kilitler.
  Yetkili kişi veya vekil karar verir. `REVISE`, gerekçesi ve denetim
  kaydıyla mevcut talebi ret durumunda kapatır. Çalışan doldurulmuş
  alanlarla yeni bir talep açabilir. Yorum sınırı onay ve rette 500,
  düzeltme isteğinde 480 karakterdir. Düzeltme bildiriminde gerekçe özeti,
  karar geçmişinde gerekçenin tamamı bulunur.
- **Vekâlet.** Karar sırasında vekâlet kaydı kilitlenir. Aynı gün
  kullanılmış vekâlet ertesi gün sonlandırılabilir. Daha önce kullanılmış
  vekâlet sonlandırıldığında karar geçmişi korunur.
- **Son onayın kaynak etkisi.** `workdesk_apply_request_effect`
  izin bakiyesini düşer, aracı ayırır veya lisansı oluşturur.
  Son izin onayları çalışan bazında sıraya alınır. Tarih çakışması,
  -5 günün altına inen izin bakiyesi veya aynı araca çakışan rezervasyon
  işlemi geri aldırır. Talep ve onay adımı beklemede kalır.
  Başlangıçtan önce onaylı izin sahibi iptal edebilir. Başlamış izin için
  İK, başka bir çalışanın kaydını gerekçeyle iptal eder ve bakiye iadesi
  aynı işlemde yapılır.
- **Masraf ve ödeme.** Kalemler harcama tarihindeki veya öncesindeki en
  yakın kurla TL'ye çevrilir. Onaylı masrafın ödeme kaydı, talebin
  `FULFILLED` durumuna geçişi ve bildirim tek transaction içinde yazılır.
  Talep kilidi ve tekil ödeme kuralı çift ödemeyi önler.

Fiş dosyası diskte, metadata ve SHA-256 özeti DB'de saklanır.
`receipt_file.is_active` ile kısmi tekil indeks, bir dosya özetinin
aynı anda tek aktif fişte kullanılmasını sağlar. Ret veya iptalde
tetikleyici fişi pasifleştirir ve geçmiş kayıt korunur. Toplu veri
yükleyicisi fişin aktifliğini talebin yüklenen durumundan belirler.
Veritabanı yazması başarısız olduğunda yeni dosya temizlenir. Başarılı
fiş değişiminde eski dosya commit'ten sonra kaldırılır. Sürecin bu iki
adım arasında kapanması diskte sahipsiz dosya bırakabilir.
[İş akışları](../../backend/workdesk/workflow.py) · [Bütünlük kuralları](../../db/integrity.sql)

#### Arayüzün kullandığı API'ler

| Alan | API ve davranış |
|---|---|
| Kimlik ve profil | `POST /auth/token` giriş denemelerini sınırlar. `GET /me` ad, soyad ve departmanı, `GET /me/projects` aktif proje üyeliklerini döndürür. BCrypt doğrulaması DB bağlantısını tutmadan çalışır. |
| Talepler ve onay | `GET /requests/{id}` talep sahibi ve karar bağlamını döndürür. `/approvals` yetkili onay kutusunu, `POST /requests/{id}/reassign` yönetici için onay atamasını sunar. |
| Vekâlet ve bildirim | `GET /employees` çalışan aramasını, `GET` ve `POST /delegations` listeleme ve oluşturmayı, `DELETE /delegations/{id}` sonlandırmayı sağlar. `/notifications` bildirimleri listeler ve okundu işaretler. |
| Kaynaklar ve yemekhane | İzin bakiyesi, araç takvimi, kişisel lisans ve katalog okumaları. `GET /menus` menü, alerjen, ortalama puan ve kullanıcının kendi puanını döndürür. |
| Yönetim | Çalışan ve izin, proje/üyelik, rol, kur, katalog ve onay kuralı işlemleri. HR ve ADMIN mevzuat yükleyebilir. |
| Raporlar | `GET /reports/department-spend` aylık harcama, `GET /reports/approval-duration` talep türüne göre süre, `GET /reports/license-cost` proje bazında lisans maliyeti verir. |

SQLSTATE kodları veri çakışmasında 409, sınır dışı girdide 422 ve
bağlantı ya da şema hazırlığı sorununda 503 yanıtına çevrilir. Fiş
tekrarı, çakışan araç ve yetersiz izin bakiyesi gibi durumlar Türkçe
mesajla gösterilir. [API kılavuzu](../../backend/README.md)

### 5.3 BEM Asistan

Varsayılan dil modeli `qwen3.5:4b`, embedding modeli
`nomic-embed-text`'tir. API konteyneri `host.docker.internal:11434`
üzerinden makinedeki Ollama'ya bağlanır. 26 Kasım ölçümünde model
Apple M5 Pro'nun GPU'sunda çalıştı. Compose'taki `docker-ai` profili
CPU tabanlı yedek seçenektir.

**Mevzuat yükleme.** HR veya ADMIN, UTF-8 metin ya da metin katmanlı
PDF yükler. Metin 1.600 karakterlik, 200 karakter örtüşmeli parçalara ayrılır.
Embedding'lerin 768 boyutlu, sonlu ve sıfırdan farklı olduğu doğrulanır.
Tüm model çağrıları tamamlandıktan sonra doküman ve parçaları tek
transaction içinde yazılır.

**Soru yönlendirme.** Bugünün veya yarının menüsü, `v_chatbot_menu`
üzerinden deterministik biçimde hazırlanır. Kişisel izin bakiyesi sorusu
kullanıcıyı İzinlerim ekranına yönlendirir. Mevzuat sorusunda pgvector
kosinüs uzaklığıyla altı aday parça bulunur. Model yapılandırılmış yanıt
ve en fazla beş kaynak numarası döndürür. İstem JSON biçiminde bir
örnek içerir. Kaynak numaraları 1'den başlar ve yanıt şeması bunu
doğrular. API adaylarla eşleşen kaynakları
saklar ve arayüz belge başlığı, sürümü ve alıntılanan bölümü gösterir.
Geçerli kaynak yoksa kullanıcıya kaynaklı yanıt oluşturulamadığı bildirilir.

**İş yükü ve kapsam.** Model çağrıları açık bir DB transaction'ı
tutmaz. Her API işçisi aynı anda en fazla dört mevzuat sorusunu işler.
Asistanın erişimi yetkili menü ve mevzuat view'ları ile sohbet
kayıtlarıyla sınırlıdır. İzin, masraf ve diğer onay akışları insan
kararı ve iş kurallarıyla yürür. Küçük model, lisans onayı veya otel
gibi açık uçlu sorularda birden fazla kuralı karıştırabilir.
[Asistan uygulaması](../../backend/workdesk/ai.py) · [Model testleri](../../TEST_RAPORU.md)

Beş kurgusal politika `backend/examples/` dizininde tutulur. Masraf
politikası sürüm 1.1, ret veya iptalden sonra fişin yeniden kullanılmasını
açıklar ve günlük yurt dışı yemek limitini 60 EUR olarak verir. Demo PDF'i
bu beş metinden üretilir. Önceki politika sürümü demo DB'sine yüklenmişse
yeni sürüm ayrı belge olarak yüklenir ve eski sürüm DB sahibi tarafından
pasifleştirilir. [Demo mevzuatı](../../output/pdf/DEMO_MEVZUAT.pdf)

### 5.4 Docker kurulumu

`python3 setup_local.py --with-models` boş yerel demo için gizli
değerler üretir, DB rollerini hazırlar, küçük seed verisini yükler ve
API'nin ODBC hazırlığını denetler. `--with-models`, bilgisayardaki
Ollama'ya yalnızca eksik modelleri indirir. `GET /health/live` API sürecini,
`GET /health/ready` sekiz havuzu ve gerekli DB nesnelerini denetler.

Mevcut DB'ler için `db/README.md` güncellemesi uygulanır. Bu adım,
fişlerin aktiflik durumunu, ilgili kısıtları, fonksiyonları, view'ları,
indeksleri ve rol izinlerini kapsar. Demo öncesinde menü ve döviz kurları
`db/demo_refresh.sql` ile yenilenir. Beş mevzuat belgesinin ve 1.1 masraf
politikasının yayındaki sürümü kontrol edilir.
[Kurulum kılavuzu](../../backend/README.md) · [DB güncellemesi ve demo](../../db/README.md)

### 5.5 Kullanıcı arayüzü

#### Teknoloji ve yapı

Arayüz React 18 + TypeScript ile yazılmış tek sayfalı bir uygulamadır (Vite ile derlenir, yönlendirme React Router 7).
Backend'e REST/JSON ile bağlanır; veritabanına doğrudan erişmez.

| Parça | Görevi |
|---|---|
| `src/api.ts` | Bütün API çağrıları, oturum belirteci, hata yanıtlarının Türkçe ve alan adlı mesajlara çevrilmesi |
| `src/auth.tsx` | Oturum, kullanıcının rolleri ve `can(izin)` denetimi (backend'deki izin tablosuyla aynı) |
| `src/pages/` | 25 ekran bileşeni (yönetim paneli sekmeleri dahil) |
| `src/components/` | Ortak bileşenler: kart, form alanı, çalışan arama, basılı tutarak onay, bildirim (toast) |
| `src/theme.tsx`, `styles.css` | Açık/koyu tema, ortak renk ve boşluk jetonları |

Görsel bileşenlerin bir kısmı açık kaynak React Bits kütüphanesinden uyarlandı (ana sayfa ızgarası, kartlar,
yükleniyor göstergesi, basılı tutma düğmesi, bildirimler). Bağımlılık sayısı bilinçli olarak az tutuldu:
çalışma zamanında yalnızca React, React Router ve animasyon için `motion` kullanılır.

#### Yetki ve menü görünürlüğü

Menüde bir bağlantının görünmesi yetki değildir. Arayüz, kullanıcının rollerinden gelen izinlere (`can("leave.manage")`
gibi) göre yalnızca kullanabileceği menüleri ve yönetim sekmelerini gösterir; asıl denetim her uç noktada backend'de
yapılır. Rol gerektiren bir sayfanın adresine (ör. `/odemeler`) doğrudan gidilirse ana sayfaya yönlendirilir; arayüz atlatılsa bile backend 403 döndürür.

#### Menüler ve fonksiyonlar

Ara rapordaki menü listesi uygulamayla tek tek karşılaştırıldı ([karşılaştırma](../MENU_KARSILASTIRMA.md)).
Aşağıdaki tablo uygulamanın son halidir.

| Menü | Fonksiyonlar | Kim görür |
|------|--------------|-----------|
| **Giriş** | Kullanıcı adı ve şifre ile giriş | Herkes |
| **Ana Sayfa** | Talep durumlarım (sayılar), onayımı bekleyenler, okunmamış bildirim sayısı ve son 5 bildirim, izin bakiyem, bugünün menüsü, yeni talep kısayolları | Herkes (onay kartı onay rolü veya bekleyen işi olana) |
| **Yeni Talep** | Tür seçimi, isteğe bağlı proje. İzin: tür, tarih aralığı. Masraf: fiş kalemi ekleme/çıkarma, para birimi, fiş görseli yükleme/kaldırma. Araç: tarih-saat, varış yeri, amaç. Yazılım: katalogdan ürün, koltuk, süre. Taslak kaydetme ve taslağı düzenleme | Herkes |
| **Taleplerim** | Listeleme, durum/tür filtresi, sayfalama, detay, onay adımları, fiş görüntüleme, ödenen masrafta ödeme bilgisi, iptal; düzeltme istenen/reddedilen talebi düzeltip yeniden başvurma | Herkes |
| **Onay Kutusu** | Bekleyen talepler (vekâleten gelenler dahil), detay, fiş görseli, TL karşılıkları, izinde kalan bakiye, yazılımda maliyet, araçta boş araçlar; onayla / reddet / düzeltme iste ve yorum; son kararlar | Atanmış kişiler, atanmış role sahip çalışanlar ve geçerli vekiller |
| **Vekâlet** | İsimle vekil arama, tarih aralığı ve talep türüyle vekâlet verme; verilen/alınan vekâletler; aktif vekâleti sonlandırma | Onaylayıcı rolleri (İK, Admin, Finans, Proje Lideri, Departman Başkanı) |
| **BEM Asistan** | Sohbet ekranı, konuşma geçmişi, menü soruları, kaynaklı mevzuat yanıtları ve kaynak metni görüntüleme | Herkes |
| **İzinlerim** | Türe göre bakiye (bu yıl ve geçmiş yıllar), son izin talepleri | Herkes |
| **Araçlar** | Araç seçimi, haftalık doluluk takvimi | Herkes |
| **Lisanslarım** | Üzerime atanmış lisanslar, aktif lisansların aylık maliyeti | Herkes |
| **Bildirimler** | Bildirim listesi, okundu işaretleme | Herkes |
| **Ödemeler** | Ödeme bekleyen onaylı masraflar, ödeme kaydı girme | Finans |
| **Yemekhane** | Haftalık menü (öğle/akşam), alerjen bilgisi ve alerjen filtresi (seçilen alerjeni içeren yemekleri gizler), 1–5 puanlama | Herkes |
| **Raporlar** | Aylık departman harcamaları, departman karşılaştırması, onay süreleri, lisans maliyetleri | Departman Başkanı, Finans, Admin |
| **Yönetim** | Çalışan (bilgi, hesap, rol, izin hakkı), gerekçeli izin düzeltmesi, proje ve üyeler, onay yeniden atama; departman, unvan, izin türü, onay kuralı, masraf kategorisi, araç, yazılım ürünü, yemekhane, yemek, alerjen, menü kataloğu; para birimi ve kur; mevzuat yükleme | Sekmeler izne göre: Admin organizasyon/rol/yapılandırma/araç-lisans; İK çalışan/izin; Yemekhane Sorumlusu menü; Admin ve İK mevzuat |

Ara rapordan farklar: Bildirimler ve Lisanslarım ayrı ekran oldu; taslak düzenleme, "düzeltme iste" kararı, vekâlet
sonlandırma, onay yeniden atama, gerekçeli izin düzeltmesi ve ödenen masrafta ödeme bilgisi eklendi. Taleplerim'deki
tarih filtresi (API'de tarih parametresi yok), araç talebinde müsaitlik kontrolü (müsaitlik Araçlar takviminden ve
onay ekranından görülür; çakışma onayda veritabanı kısıtıyla engellenir), Admin'in bütün lisans atamalarını gördüğü
ekran ve raporlardaki izin kullanımı ile yemek puanı tabloları arayüzde yoktur; bu iki rapor demoda SQL sorgusu
(`db/queries`) olarak gösterilir.

#### Kullanılabilirlik kararları

- **Anlamlı hata mesajları.** Backend'in doğrulama hataları (`422`) alan adlarıyla Türkçeye çevrilir
  (ör. teknik `String should have at least 1 character` yerine "Başlık boş bırakılamaz." gösterilir).
- **Geri alınamaz işlemler basılı tutularak onaylanır.** Talep iptali ve reddetme tek tıkla değil, düğmeyi
  basılı tutarak yapılır; yanlışlıkla tıklama ile karar verilmesi önlenir.
- **Karar için gereken bilgi karar ekranında.** Onaylayıcı masrafta kalemlerin TL karşılığını, izinde onaydan
  sonra kalacak bakiyeyi, yazılımda toplam maliyeti, araçta o saatlerde boş araçları görür.
- **Açık ve koyu tema** aynı yapı ve vurgu rengiyle; seçim yapılmamışsa sistem teması kullanılır.
  Hareket azaltma tercihine uyulur.
- **Dar ekran desteği.** 760 px altında yan menü üst çubuktaki düğmeyle açılır; 375 px genişlikte yatay taşma yoktur.

#### Ekran görüntüleri

Görüntüler sentetik demo veritabanından alındı. Masaüstü görüntüleri 1120 px genişlikte çekildi. Ana sayfa ve yemekhane görüntüleri, son beş bildirim ve alerjen filtresi eklenmeden önceki ekran düzenini gösterir.

##### Çalışan

![Şekil 1. Giriş ekranı](../ekran/01-giris.png)

*Şekil 1. Giriş ekranı*

![Şekil 2. Ana sayfa: talep durumları, okunmamış bildirimler, izin bakiyesi (avans izinle −5), bugünün menüsü](../ekran/02-ana-sayfa.png)

*Şekil 2. Ana sayfa: talep durumları, okunmamış bildirimler, izin bakiyesi (avans izinle −5), bugünün menüsü*

![Şekil 3a. Yeni masraf formu](../ekran/04a-yeni-talep-masraf.png)

*Şekil 3a. Yeni masraf formu*

![Şekil 3b. Yeni masraf talebi: kalem, para birimi ve fiş](../ekran/04b-yeni-talep-masraf-kalem.png)

*Şekil 3b. Yeni masraf talebi: kalem, para birimi ve fiş*

![Şekil 4. Taleplerim: tür filtresiyle masraf talepleri](../ekran/03-taleplerim.png)

*Şekil 4. Taleplerim: tür filtresiyle masraf talepleri*

![Şekil 5. Talep detayı: kalemler, TL toplamı ve onay adımları](../ekran/05-talep-detayi.png)

*Şekil 5. Talep detayı: kalemler, TL toplamı ve onay adımları*

![Şekil 6. İzinlerim: bu yıl ve geçmiş yıllar](../ekran/06-izinlerim.png)

*Şekil 6. İzinlerim: bu yıl ve geçmiş yıllar*

![Şekil 7. Lisanslarım: koltuklar ve aylık maliyet](../ekran/07-lisanslarim.png)

*Şekil 7. Lisanslarım: koltuklar ve aylık maliyet*

![Şekil 8. Araç takvimi: haftalık doluluk](../ekran/08-arac-takvimi.png)

*Şekil 8. Araç takvimi: haftalık doluluk*

![Şekil 9. Yemek takvimi: alerjen bilgisi ve puanlama](../ekran/09-yemek-takvimi.png)

*Şekil 9. Yemek takvimi: alerjen bilgisi ve puanlama*

![Şekil 10. Bildirimler](../ekran/10-bildirimler.png)

*Şekil 10. Bildirimler*

![Şekil 11. BEM Asistan: kaynaklı mevzuat yanıtı](../ekran/11a-asistan.png)

*Şekil 11. BEM Asistan: kaynaklı mevzuat yanıtı*

![Şekil 12. BEM Asistan: kaynağa tıklanınca açılan belge metni](../ekran/11b-asistan-kaynak.png)

*Şekil 12. BEM Asistan: kaynağa tıklanınca açılan belge metni*

##### Onaylayıcı (proje lideri)

![Şekil 13. Onay kutusu](../ekran/12-onay-kutusu.png)

*Şekil 13. Onay kutusu*

![Şekil 14. Karar ekranı: döviz kalemin TL karşılığı; onayla, düzeltme iste, basılı tutarak reddet](../ekran/13-karar-ekrani.png)

*Şekil 14. Karar ekranı: döviz kalemin TL karşılığı; onayla, düzeltme iste, basılı tutarak reddet*

![Şekil 15. Vekâlet verme ve verilen vekâletler](../ekran/14-vekalet.png)

*Şekil 15. Vekâlet verme ve verilen vekâletler*

##### Finans

![Şekil 16. Ödeme bekleyen masraflar](../ekran/15-odemeler.png)

*Şekil 16. Ödeme bekleyen masraflar*

![Şekil 17. Raporlar: aylık masraf grafiği](../ekran/16a-raporlar.png)

*Şekil 17. Raporlar: aylık masraf grafiği*

![Şekil 18. Raporlar: onay süreleri ve en yüksek lisans maliyetli projeler](../ekran/16b-raporlar-tablolar.png)

*Şekil 18. Raporlar: onay süreleri ve en yüksek lisans maliyetli projeler*

##### Sistem yöneticisi ve İK

![Şekil 19. Yönetim paneli (Admin): çalışanın rolleri](../ekran/17a-yonetim-roller.png)

*Şekil 19. Yönetim paneli (Admin): çalışanın rolleri*

![Şekil 20. Yönetim paneli (Admin): kataloglar](../ekran/17b-yonetim-kataloglar.png)

*Şekil 20. Yönetim paneli (Admin): kataloglar*

![Şekil 21. Yönetim paneli (İK): mevzuat yükleme](../ekran/18-mevzuat-yukleme.png)

*Şekil 21. Yönetim paneli (İK): mevzuat yükleme*

##### Tema ve dar ekran

![Şekil 22. Koyu tema](../ekran/19-koyu-tema.png)

*Şekil 22. Koyu tema*

![Şekil 23. 375 px genişlikte talep detayı](../ekran/20-mobil.png)

*Şekil 23. 375 px genişlikte talep detayı*

## 6. Sentetik veri ve toplu yükleme

### Amaç

Ders, analitik sorguların ve indekslerin anlamlı ölçülebilmesi için en az 250.000 satırlık veri istiyor. WorkDesk'te
gerçek şirket verisi kullanılamayacağı için bütün veri sentetik olarak üretildi. Hedef yalnızca hacim değil: verinin
iş kurallarına uyması (her kısıt sağlanmalı) ve analitik sorguların (Q1–Q8) gösterdiği örüntüleri gerçekten
içermesi gerekiyordu. Dağılım ve kural şartnamesini veritabanı tarafı ([`db/perf/DISTRIBUTIONS.md`](../../db/perf/DISTRIBUTIONS.md))
verdi; üretici bu şartnameye göre yazıldı.

### Yöntem

Üretici [`data-gen/`](../../data-gen/README.md) altında bir Python paketidir (Python 3, Faker `tr_TR`, psycopg 3).

| Katman | Modül | Ürettiği tablolar |
|---|---|---|
| 1. Kataloglar | `catalog.py` | rol, unvan, departman, izin türü, masraf kategorisi, para birimi, döviz kuru, araç, yazılım ürünü, onay kuralı, yemekhane, alerjen, yemek |
| 2. Organizasyon | `org.py` | çalışan, kullanıcı hesabı, çalışan rolü, proje, proje üyeliği |
| 3–4. Talepler ve yan etkiler | `requests.py` | vekâlet, talep + 4 alt tür, masraf kalemi, fiş dosyası, onay adımı, izin bakiyesi, yazılım lisansı, masraf ödemesi |
| 5a. Yemekhane | `cafeteria.py` | günlük menü, menü kalemi, yemek puanı |
| 5b. BEM Asistan | `assistant.py` | mevzuat dokümanı ve parçaları, sohbet, mesaj, mesaj kaynağı |
| 5c. İzleme | `events.py` | bildirim, denetim kaydı |

Tasarım kararları ve gerekçeleri:

- **Toplu yükleme `COPY ... FROM STDIN` ile.** Satırlar bellekte liste olarak tutulmaz, üreteçten doğrudan
  PostgreSQL'e akar. Tek tek `INSERT`'e göre çok daha hızlıdır; tam yükleme (≈ 4,75 milyon satır) yaklaşık
  1,5 dakika sürer.
- **Tek transaction.** Bütün yükleme tek transaction'dır. Bir hata olursa hiçbir satır kalmaz; `--dry` seçeneği
  her şeyi üretip yükledikten sonra `ROLLBACK` yapar (deneme için).
- **Kısıtlar açık kalır.** FK, CHECK, UNIQUE ve EXCLUDE kısıtları yükleme sırasında da denetlenir; yani üretilen
  her satır şemanın kabul ettiği bir satırdır. Yalnızca `integrity.sql`'deki satır tetikleyicileri
  (ör. durum geçişi denetimleri) yükleme boyunca kapatılır ve sonda açılır, çünkü geçmiş tarihli
  tamamlanmış talepler tetikleyicinin beklediği adım adım akışla değil, son halleriyle yüklenir.
- **Talepler zaman sırasıyla simüle edilir.** Her talep oluşturulma anından itibaren onay zincirinden geçirilir;
  yan etkiler son onay anı sırasıyla uygulanır. Böylece izin bakiyesi onaylı izinlerin toplamına eşit olur ve
  −5 sınırını aşacak son onay `functions.sql`'deki kuralla aynı şekilde reddedilir; araçlar çakışmasız atanır;
  onaylayıcının izinli olduğu günlerde kişisel adımlara vekili karar verir (≈ %5); talepler yalnızca o gün üyesi
  olunan, kapanmamış projelere bağlanır.
- **Türetilen tablolar uydurulmaz.** Bildirimler ve denetim kayıtları simülasyondaki olaylardan türetilir;
  lisanslar ve ödemeler tamamlanmış taleplerden çıkar. Denetim kaydı `created_at` sırasıyla yüklenir
  (BRIN indeksinin işe yaraması için).
- **Tekrarlanabilirlik.** Sabit seed (372) ile her çalıştırma aynı veriyi üretir; tarihler bugüne göre
  hesaplandığı için yalnızca çalıştırılan gün değişince sayılar küçük farklar gösterir.
- **Sonda `ANALYZE`.** Yeni yüklenen tabloların istatistikleri hemen toplanır; aksi halde planlayıcı yanlış
  plan seçer ve ölçümler bozulur.

### Üretilen hacimler

Tarih aralığı 1 Kasım 2022 – bugün (4 yıl), 1.500 çalışan.

Sayılar 1 Aralık 2026'da yerel veritabanından `count(*)` ile alındı. Bu veritabanı 7 Kasım'da üretildi; sonradan
menü takvimini ileri taşıyan demo yenilemesi ve arayüz testlerinde açılan 2 talep eklendi. Bütün tablolardaki toplam
satır sayısı ≈ 4,76 milyondur.

| Tablo | Satır | Şartname hedefi |
|---|---:|---:|
| request | 300.002 | 300.000 |
| ↳ leave / expense / vehicle / software_request | 54.156 / 137.644 / 36.150 / 72.052 | %18 / %46 / %12 / %24 |
| approval_step | 611.297 | ≈ 630.000 |
| expense_item / receipt_file | 265.594 / 258.893 | ≥ 250.000 |
| meal_rating | 292.360 | ≈ 300.000 |
| chat_message | 298.436 | 300.000 |
| notification | 954.840 | 800.000 |
| audit_log | 1.071.788 | ≈ 970.000 |
| software_license / reimbursement_payment | 97.355 / 106.029 | ≈ 95.000 / ≈ 103.000 |
| daily_menu / menu_item | 5.920 / 29.600 | 5.840 / ≈ 29.000 |
| leave_balance | 25.821 | |
| employee / project | 1.500 / 80 | 1.500 |
| exchange_rate | 3.207 | ≈ 3.100 |

Talep türlerinin oranı şartnameyle aynıdır (%18,1 / %45,9 / %12,0 / %24,0). Masraf kalemi sayısı fiş sayısından
fazladır, çünkü taslak masraflarda fiş zorunlu değildir.

Bildirim ve denetim kaydı sayıları hedefin üstündedir: olaylardan türetildikleri için sayıyı tutturmak amacıyla
keyfi olarak kırpılmadı.

2 Aralık'ta Murat ayrı bir doğrulama veritabanında sıfırdan 4.762.559 satır, 300.000 talep, 611.046 onay adımı, 265.461 masraf kalemi, 258.572 fiş ve 298.699 yemek puanı üretti. Yükleme yaklaşık 32 saniye sürdü. On dokuz bütünlük kuralı sıfır ihlal verdi ve Q5 on satır döndürdü.

### Analitik sorgular için yerleştirilen örüntüler

Rastgele veri, analitik sorguların "bir şey bulmasını" sağlamaz. Bu yüzden şartnamedeki örüntüler veriye
bilinçli olarak yerleştirildi; sorgular bunları bulduğunda hem sorgunun hem verinin doğru olduğu görülür.

| Örüntü | Veride nasıl | Sorgu |
|---|---|---|
| Departman masraf seviyesi | Satış 1,7×, İK 0,8×, Finans 0,7× gibi çarpanlar | Q1 |
| Yavaş onaylayıcılar | `id % 7 = 0` kişiler ortalama ≈ 3,2 gün, diğerleri ≈ 0,6 gün | Q2 |
| Lisans fiyat artışı | Atama anındaki birim fiyat yılda %12 artar | Q3 |
| İzin kullanımı | Hak kıdemle 14 → 26 gün; kullanım hakkın %70–135'i | Q4 |
| Yemek puanı düşüşü | `dish_id % 9 = 0` yemeklerin puanı son 4 haftada ≈ 1,8 puan düşer | Q5 |
| Araç doluluğu | Hafta içi slotlara çakışmasız dağılım, ≈ %14 doluluk | Q6 |
| Yavaş / hiç reddetmeyen projeler | `project_id % 10 = 0` 1,8× yavaş; `% 5 = 0` izin ve araç reddetmez | Q7 |
| Döviz | Masraf kalemlerinin ≈ %25'i EUR/USD/GBP; her harcama günü için kur var | Q1, Q8 |
| Haftalık ritim ve büyüme | Pazartesi 1,8×, hafta sonu 0,08×; şirket büyüdükçe talep sayısı artar | genel |
| Durum dağılımı | Eski taleplerin %80'i tamamlanmış, %8 red, %5 iptal; son 10 günün %55'i bekliyor | genel, Q7 |

### Doğrulama

Yüklemeden sonra [`db/checks.sql`](../../db/checks.sql) çalıştırılır ve bütün kontrollerin 0 ihlal vermesi beklenir.
Kontroller şemanın tek başına ifade edemediği kuralları sınar: her talebin türüne uygun tek alt kaydı olması,
gönderilmiş masrafta her kalemin fişi olması, talep sahibinin kendi talebine karar verememesi, vekâleten kararlarda
geçerli bir vekâlet bulunması, durum ile onay adımlarının tutarlılığı, ödeme tutarının kalemlerin TL toplamına
eşit olması, izin bakiyesinin −5'in altına düşmemesi, aynı aracın aktif rezervasyonlarının çakışmaması ve
hiyerarşilerde döngü olmaması.

Kontroller bir kural hatasını da ortaya çıkardı. 1 Aralık'ta yerel veritabanında 19 kontrolden 18'i 0 ihlal verdi;
kalan 1 ihlal #299192 numaralı masraf talebiydi (3 kalem, 1 fiş). Talep hiç onaya gönderilmeden, taslakken iptal
edilmişti. Durum makinesi `DRAFT → CANCELLED` geçişine izin verir ve taslakta fiş zorunlu değildir; kural ise
"taslak olmayan" her masrafta her kalemin fişini arıyordu. Yani veri değil kural hatalıydı. Kural, onay adımı hiç
açılmamış (gönderilmemiş) iptal taslaklarını kapsam dışı bırakacak şekilde daraltıldı; aynı düzeltme döviz kuru
kuralına da uygulandı. Düzeltilmiş kurallarla aynı veritabanında 2 Aralık'taki sonuç: 19 kontrol, 0 ihlal.

### Örnek kullanım

```powershell
cd data-gen
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m datagen --reset --dry   # üret, yükle, ROLLBACK (deneme)
python -m datagen --reset         # bütün tabloları boşalt, üret, yükle, COMMIT
```

Demo için 11 hesap sabit kullanıcı adıyla üretilir (bölüm, takım lideri, çalışan, finans, IT, İK ve yemekhane
rolleri); diğer çalışanların kullanıcı adı `ad.soyad` biçimindedir.

## 7. Doğrulama ve bilinen sınırlar

### 7.1 Test kanıtı

| Katman | Sonuç | Kaynak |
|---|---|---|
| Backend | 154 otomatik test ve Ruff başarılı. Varsayılan koşuda 9 canlı ODBC testi atlanır. | [Teknik rapor](../../backend/REPORT.md) |
| Veritabanı | 279 SQL ve 14 eşzamanlılık kontrolü başarılı. | [SQL testleri](../../db/tests/run.sh) |
| Canlı servis | Canlı ODBC için 9/9, HTTP akışları için 47/47 doğrulama kaydı. | [Teknik rapor](../../backend/REPORT.md) |
| Arayüz | TypeScript ve Vite üretim derlemesi başarılı. | [Arayüz kılavuzu](../../frontend/README.md) |
| Fonksiyonel paket | Son izole koşuda 289/289. Kaynak metninin açılması ayrı kontrol. Önceki ekip koşusu 288/288. | [İşlevsel paket](../../loadtest/functional.py) ve [yük testi](../../YUK_TESTI_RAPORU.md) |
| Yerel modeller | Ollama 0.40.18 ile 31/31 kontrol ve 11/11 asistan sorusu geçti. | [Model paketi](../../loadtest/models_check.py) |
| Toplu veri bütünlüğü | 19 kontrol, sıfır ihlal. | [SQL bütünlük kontrolleri](../../db/checks.sql) |

### 7.2 Uygulama yükü

2 Aralık ölçümünde Apple M5 Pro (15 çekirdek, Docker'a 7,7 GB), yaklaşık 4,76 milyon sentetik satır, iki Uvicorn işçisi ve aynı ana makinede çalışan yük üreticisi kullanıldı. Bu ortam, §4.6'daki PostgreSQL sorgu planı ölçümünden ayrıdır.

| Sanal kullanıcı | İstek/sn | p95 | 5xx / kilitlenme |
|---:|---:|---:|---:|
| 100 | 290 | 23,2 ms | 0 / 0 |
| 200 | 433 | 245 ms | 0 / 0 |
| 400 | 376 | 969 ms | 0 / 0 |

100 sanal kullanıcıyla 25 dakikalık dayanıklılık koşusunda 451.599 istek ve p95 28,8 ms ölçüldü. Koşu sonunda 19 bütünlük kontrolü sıfır ihlal verdi. 200 sanal kullanıcıda bir işçiden ikiye geçiş 335'ten 433 istek/sn'ye çıktı. Bu değerler kullanılan test ortamına aittir. [Yöntem ve tam sonuçlar](../../YUK_TESTI_RAPORU.md)

### 7.3 Bilinen sınırlar

- **Düzeltme iste** talebi `REJECTED` olarak kapatır. Çalışan doldurulmuş alanlarla yeni bir talep açar.
- İzin günü formdan alınır, resmî tatil takvimi kullanılmaz. Geriye dönük izin kabul edilir. −5 gün sınırı son onayda denetlenir ve ücretsiz izinde de uygulanır.
- Masraf kategori limiti onaylayana uyarı verir. Aynı çalışanın aynı saate iki araç talebi göndermesi mümkündür. Aynı aracın çakışan saatlere atanmasını veritabanı engeller.
- Yönetim yetkileri rol bazındadır. İK, ADMIN ve FINANCE hesapları dışındaki parolaları değiştirebilir. Bazı zincirlerde aynı ADMIN iki adımı onaylayabilir.
- Vekilin kararı fiilî karar verende görünür. Aynı gün kullanılmış vekâlet ertesi gün sonlandırılabilir. Onay kutusu en eski bekleyen talepten başlar.
- Ham API'nin bazı doğrulama mesajları İngilizcedir. Arayüz bunları Türkçeleştirir. Raporlar varsayılan limit ve sayfalama uygular.
- Küçük model birden fazla kuralı birleştiren mevzuat sorularında hatalı yanıt verebilir. Kaynak metni arayüzden açılabilir. Prova için menü ve belgede açıkça verilen 60 EUR sorusu seçildi.

[İşlev, ajan ve yük raporu](../../YUK_TESTI_RAPORU.md) · [İlk test turu ve ürün kararları](../../TEST_RAPORU.md)

## 8. Demo ve yapay zekâ kullanım beyanı

### 8.1 Demo akışı

Toplu veri demo gününde üretilir ve 19 bütünlük kontrolü çalıştırılır. Üreticinin rastgele vektörlü mevzuatı pasifleştirilir. Beş demo politikası yetkili İK hesabıyla yüklenir. Masraf politikası 1.1 sürümündedir. Kayıtlar sentetiktir. [Demo mevzuatı](../../output/pdf/DEMO_MEVZUAT.pdf) · [Kurulum ve demo hesabı kılavuzu](../../db/README.md)

| Adım | İş | Hesap | Sunan | Dikkat |
|---:|---|---|---|---|
| 1 | IntelliJ IDEA Ultimate talebi | `mert.kaya` | Murat/Ata | 1 koltuk |
| 2 | Proje lideri onayı | `kerem.aydin` | Murat/Ata | |
| 3 | IT onayı, lisans oluşur | `can.ozkan` | Murat/Ata | |
| 4 | 3 kalemli masraf (biri EUR), düzeltme iste/ret, doğru talep, ödeme | `mert.kaya`, onaylayanlar, `selin.ozturk` | Murat/Ata | 5.000 TL üstünde departman başkanı adımı da açılır: **küçük seed'de `ayse.demir`, toplu veride Mert'in başkanı `derya.tevetoglu`** (`ayse.demir` yalnız Engineering'i yönetir) |
| 5 | Aynı fişi ikinci kez yükleme | `mert.kaya` | Murat/Ata | **Onaylı, ödenmiş veya bekleyen** talebin fişini kullanın; reddedilen/iptal talebin fişi artık kabul edilir |
| 6 | Vekil atama, talebin vekile düşmesi | `kerem.aydin` + vekil | Murat/Ata | Önceki provadan kalan vekâleti sonlandırın |
| 7 | Asistana menü ve yurt dışı yemek limiti sorusu | herhangi | Murat/Ata | Hazır soruları kullanın; küçük model serbest sorularda bulanık cevap verebiliyor |
| 8 | Bakiyeyi −5'in altına indiren izin onayı → ROLLBACK | çalışan + onaylayan | Murat/Ata | Gönderim geçer, **son onayda** reddedilir |
| 9 | Çakışan araç rezervasyonu → exclusion hatası | 2 talep + `can.ozkan` | Emre | İki talebe aynı aracı atayın (SQL yedeği: [db/demo_db.sql](../../db/demo_db.sql)) |
| 10 | Sınırlı rollerle ham tablo erişimi → `permission denied` | psql | Emre | |
| 11 | Raporlar ekranı ve `EXPLAIN ANALYZE` | `ayse.demir` + psql | Emre | Komutlar [db/demo_db.sql](../../db/demo_db.sql). Toplu veri şart; Q5 için veri **demo günü** üretilmiş olmalı |

DB demo betiğinde araç çakışmasının `23P01` döndürmesi, sınırlı rollerin ham tablolarda `permission denied` alması ve `EXPLAIN ANALYZE` planındaki değişim gösterilir. Betik deneme işlem ve indeks değişikliklerini geri alır. Q5 için veri güncel olmalıdır. 2 Aralık'ta izole yığında tam fonksiyonel koşu ve ikinci odaklı prova yapıldı. İkinci provada IntelliJ tek koltuk akışı, 122 uygulama kontrolü ve üç SQL demo adımı doğrulandı. Kişisel ortam ve yük ölçüm ortamı [teknik raporda](../../backend/REPORT.md) kayıtlıdır. Ekip sunum makinesi ve ortak prova ayrıca teyit edilir.

### 8.2 Yapay zekâ kullanım beyanı

| Üye | Kullanım kapsamı |
|---|---|
| Murat Yılmaz | Codex, backend/ODBC ve transaction kodunun incelenmesi, testler, rapor bütünleştirme ve PDF doğrulamasında kullanıldı. |
| Bekir Ata Yıldırım | Claude, arayüz ve veri üreticisi geliştirme, hata ayıklama, tarayıcı kontrolleri, görüntü alma ve ilk rapor taslağı için kullanıldı. Kod ve metin Ata tarafından incelenip denendi. |
| Emre İnci | Depodaki beyan taslağı Claude Code kullanımını DDL, diyagram üretimi, kısıtlar, SQL testleri, analitik sorgular, ölçüm betikleri ve rapor taslağı için kaydeder. Üye onayı beklenmektedir. |

2 Aralık çalışmasında Claude Code rol ajanları yedi kullanıcı rolünü izole test yığınında denedi. Kural tabanlı test paketi ve SQL testleri ayrı doğrulama kayıtlarıdır. Üye beyanları, uygulamanın içinde çalışan Qwen ve embedding modellerinin işlevinden ayrı olarak geliştirme süreçlerini belgeler. [Murat](../../backend/REPORT.md#7-ortak-rapora-aktarım) · [Ata](ATA_BOLUMLER.md#yapay-zekâ-kullanım-beyanı-ata) · [Emre](EMRE_BOLUMLER.md#11-yapay-zekâ-kullanım-beyanı-emre)
