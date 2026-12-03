# WorkDesk | BIL372 Veritabanı Sistemleri Son Raporu

**Şirket içi talep, onay ve operasyon paneli**

| Grup üyesi | Öğrenci no | Sorumluluk alanı |
|---|---|---|
| Emre İnci | 231101068 | Veritabanı tasarımı, kısıtlar, analitik sorgular ve performans |
| Murat Yılmaz | 241101063 | Backend, ODBC, transaction, asistan, kurulum ve rapor derleme |
| Bekir Ata Yıldırım | 241101057 | Arayüz ve sentetik veri üretimi |

WorkDesk, izin, masraf, araç ve yazılım taleplerini organizasyon kurallarına göre yönlendirir. React arayüzü, FastAPI ve PostgreSQL'den oluşan üç katmanlı uygulamada veritabanı erişimi ODBC ile sağlanır. BEM Asistan, günlük menüyü veritabanından ve mevzuat cevaplarını kaynak göstererek yerel model üzerinden sunar.

**İçindekiler**

1. Gerçek dünya probleminin tanımı
2. Gereksinim analizi
3. Kavramsal tasarım (EER diyagramı)
4. Mantıksal tasarım ve şema diyagramı
5. Tasarımın uyarlanması
6. Uygulama programının tanıtımı ve örnek kullanım
7. Sonuç
8. Referanslar

## 1. Gerçek dünya probleminin tanımı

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

1.500 çalışanlı bir şirkette kişi başı yılda ortalama 50 talep ve talep başına 2–3 onay adımı vardır. Buna fiş kalemleri, bildirimler, denetim kayıtları, yemek puanları ve asistan mesajları eklenince 4 yıllık veri milyonlarca satıra ulaşır. Projede sekiz işlem ve olay tablosunun her birine **250.000’den fazla** sentetik satır yüklenmiştir (Bölüm 5.6).

## 2. Gereksinim analizi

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

Bir çalışan birden fazla role sahip olabilir. Aktif kullanıcı hesabı ve aktif çalışan kaydı temel çalışan işlemleri için yeterlidir; özel izinler `employee_role` üzerinden gelir. Uygulama rolleri DB rollerine işlem bazında eşlenir. ADMIN, PostgreSQL yöneticisi değildir. Ayrıntılı kararlar [Yetkilendirme Modeli](../proje/YETKILENDIRME_MODELI.md) belgesindedir.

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

## 3. Kavramsal tasarım (EER diyagramı)

> EER diyagramı [docs/diagram/build_eer.py](../diagram/build_eer.py) ile üretilir. Kalın çizgi **total participation**, ince çizgi **partial participation** gösterir. Bu gösterim bir varlığın ilişkiye katılımını belirtir.

![WorkDesk EER diyagramı](../eer.png)

### 3.1 Varlık Grupları

Organizasyon modeli çalışan, unvan, rol, departman ve projeyi kapsar. Taleplerin çevresinde onay, vekâlet, izin bakiyesi, masraf kalemi, fiş, ödeme, kur, araç ve lisans kayıtları bulunur. Menü, yemek ve alerjenler yemekhane alanına aittir. Mevzuat belgeleri, sohbetler, bildirimler ve denetim kayıtları diğer varlık gruplarıdır.

### 3.2 Enhanced Entity–Relationship (EER) yapıları

Elmasri ve Navathe’nin EER modelinde **total specialization**, üst sınıftaki her varlığın en az bir alt sınıfa ait olmasını gerektirir. **Partial specialization**, hiçbir alt sınıfa ait olmayan üst sınıf örneklerine de izin verir. WorkDesk’te `Request` için **total specialization** ve **disjoint specialization** birlikte uygulanır. [1]

| Yapı | Projedeki karşılığı |
|---|---|
| Total, disjoint specialization | Her `Request`, `request_type` ile belirlenen dört türden tam birine aittir. Alt türler izin, masraf, araç ve yazılımdır. |
| Weak entity | Masraf kalemi, onay adımı ve mevzuat parçası sahibinin anahtarı ve sırasıyla `item_no`, `step_no`, `chunk_no` ile tanımlanır. |
| Recursive relationship | Çalışanın yöneticisi ve vekili yine bir çalışandır. Üst departman yine bir departmandır. |
| Ternary relationship | `MealRating` bir çalışanın belirli bir menüdeki yemeğe verdiği puanı ve yorumunu tutar. |
| Composite ve derived attributes | Çalışanın adı, ad ve soyaddan oluşur. Masrafın TL toplamı kalemler ve kurlardan, kalan izin hakkı bakiye kaydından hesaplanır. |

### 3.3 Cardinality ve participation

One-to-many (1:N) satırlarında ok birden çoğa yönelir. Örneğin bir departmanda birden fazla çalışan bulunabilir, her çalışan tek bir departmana bağlıdır.

| Kardinalite | İlişkiler |
|---|---|
| **One-to-one (1:1)** | Departman–başkan, masraf–ödeme, masraf kalemi–fiş. Başkan ve ödeme isteğe bağlıdır. Taslakta fiş eksik olabilir, gönderimde her kalemin fişi zorunludur. |
| **1:N · organizasyon ve talep** | Departman → çalışan, proje ve alt departman. Yönetici → çalışan. Proje lideri → proje. Çalışan → açtığı talep ve sohbet oturumu. Üst departman ve yönetici isteğe bağlıdır. |
| **1:N · işlem ve kaynak** | Talep → onay adımı. Kişi veya rol → atanan adım. Karar veren ve kullanılan vekâlet → ilgili adımlar. Masraf → kalem. Kategori ve para birimi → kalemler. Araç → araç talepleri. Yazılım ürünü → yazılım talepleri. Çalışan ve ürün → lisanslar. Çalışan ve izin türü → bakiyeler. |
| **1:N · menü ve içerik** | Yemekhane → günlük menü, mevzuat belgesi → parça, sohbet oturumu → mesaj. Her alt kayıt bir üst kayda bağlıdır. |
| **Many-to-many (M:N)** | Çalışan–proje (üyelik dönemi), çalışan–rol, çalışan–vekil (geçerlilik dönemi), menü–yemek, yemek–alerjen ve mesaj–kaynak parça. |

Onay adımı bir kişiye veya bir role atanır. Fiilî karar veren karar anında, vekâlet yalnız vekil işlem yaptığında, araç ise tahsis sırasında kaydedilir.

## 4. Mantıksal tasarım ve şema diyagramı

### 4.1 EER-to-Relational Mapping

Relational schema, varlıkları ve ilişkileri primary key (PK), foreign key (FK) ve composite key kullanarak temsil eder. [1]

PostgreSQL 16 ve pgvector (mevzuat parçalarının anlamsal araması) kullanılır. Şema **41 tablo**dan oluşur. EER diyagramı
([docs/eer.png](../eer.png)) ilişkisel şemaya şu yöntemlerle çevrilmiştir:

| EER yapısı | İlişkisel karşılığı |
|---|---|
| `Request` → 4 alt tür (disjoint, total) | "Her sınıf için ayrı tablo": alt tablonun PK'si aynı zamanda `request`'e FK. Tür bütünlüğü `UNIQUE (request_id, request_type)` + alt tablodaki sabit `request_type` + bileşik FK ile, "her talebin bir alt kaydı vardır" kuralı ertelenebilir tetikleyiciyle sağlanır |
| Weak entities (`expense_item`, `approval_step`, `policy_chunk`) | Sahibinin PK'si + partial key (`item_no`, `step_no`, `chunk_no`), `ON DELETE CASCADE` |
| Recursive relationships | `employee.manager_id`, `department.parent_dept_id`, `approval_delegation` (vekâlet veren ↔ vekil) |
| M:N ve nitelikli M:N | `employee_role`, `project_member` (katılma/ayrılma tarihleri), `dish_allergen`, `menu_item`, `chat_message_source` |
| Ternary relationship | `meal_rating (employee_id, menu_id, dish_id)`; `(menu_id, dish_id) → menu_item` bileşik FK'si menüde olmayan yemeğin puanlanmasını engeller |
| Derived attributes | Masraf toplamı, TL karşılığı, kalan izin günü saklanmaz, view ile hesaplanır |

Tasarım kararlarının ayrıntısı ve tablo kataloğu: [TABLOLAR.md](../proje/TABLOLAR.md). Normalizasyon: [EMRE_NORMALIZASYON.md](EMRE_NORMALIZASYON.md).

![WorkDesk ilişkisel şema diyagramı](../sema.png)

### 4.2 Normal Forms ve Functional Dependencies

**First Normal Form (1NF).** Tüm tablolarda değerler atomiktir. Örneğin çok değerli öznitelikler (masraf kalemleri, alerjenler, kullanıcı
rolleri) ayrı tablolara alınmıştır. Bileşik aday anahtarların boş olmayan öz alt kümelerine bağımlı anahtar dışı sütun
saptanmamıştır. Her tablo için aday anahtarlar ve fonksiyonel bağımlılıklar çıkarılmıştır. 41 tablonun 34'ünde Boyce–Codd Normal Form (BCNF) açısından istisna saptanmamıştır. Dört alt tür tablosundaki sabit `request_type`, bileşik yabancı anahtarla
disjoint specialization kuralını bildirimsel olarak korur ve `∅ → request_type` bağımlılığını doğurur. `approval_step`'te vekâletli
karar alt kümesinde `delegation_id`, karar geçmişi için saklanan iki aktör sütununu belirler. `receipt_file` ve
`policy_chunk`'ta içerikten türeyen değerler (boyut, tür, vektör) saklanır. Ayrıca `leave_balance.used_days`
gibi türetilmiş değerler performans ve tutarlılık için bilinçli olarak tutulur ve satır kilitleri ile transaction'lar
tutarlılığı korur. Masraf toplamı ve kalemlerin TL karşılığı ise saklanmaz, view ile hesaplanır.

41 tablonun aday anahtar ve bağımlılık listesi, koşullu bağımlılıkların kapsamı ve inceleme notu [normalizasyon analizinde](EMRE_NORMALIZASYON.md) yer alır.

### 4.3 Normalization örneği · Masraf formu

Kâğıt masraf formundan başlayalım:

`MasrafFormu(form_no, çalışan_adı, departman_adı, departman_başkanı, proje_kodu, {kalem_no, kategori_adı, tarih, işyeri, tutar, döviz, kur, fiş_dosyası}, toplam_TL, durum)`

| Adım | Sorun | Çözüm |
|---|---|---|
| **First Normal Form (1NF)** | `{...}` tekrar eden kalem grubu | Kalemler ayrı tabloya: `expense_item(request_id, item_no, ...)` |
| **Second Normal Form (2NF)** | Kalem satırında tekrarlanacak talep sahibi ve proje, (`request_id`, `item_no`) anahtarının yalnız `request_id` bileşenine bağlıdır | Talep üst bilgisi `request` ve `expense_request` tablolarında kalır |
| **Third Normal Form (3NF)** | Kategori adı `category_id` ile, departman bilgisi `dept_id` ile belirlenir. Kur, para birimi ve kur tarihine bağlıdır | Kategori `expense_category`, organizasyon `employee` ve `department`, kur `exchange_rate(currency_code, rate_date)` tablolarında tutulur |
| **Derived attribute** | `toplam_TL` kalemlerden ve kurdan hesaplanabilir | `v_expense_request_total` view'ı kullanılır |
| **Bilinçli** | Fiş dosyasının özeti (SHA-256) tekrarın önlenmesi için gerekli | `receipt_file`; tekillik yalnız aktif fişler için |

## 5. Tasarımın uyarlanması

### 5.1 Yazılım ve donanım ortamı, VTYS seçimi

WorkDesk’in üç katmanı React arayüzü, FastAPI uygulama servisi ve PostgreSQL veritabanıdır. Aşağıdaki donanım kayıtları farklı ölçüm ortamlarını tanımlar. [2–6]

| Kullanım | Yazılım ve donanım |
|---|---|
| Uygulama | React ve TypeScript sunum katmanını, Python 3.12 ve FastAPI iş katmanını, PostgreSQL 16 veri katmanını oluşturur. API, PostgreSQL Unicode ODBC sürücüsünü kullanır. |
| Toplu veri yükleme ve SQL doğrulaması | Apple M5, 10 çekirdek, 24 GB birleşik bellek, arm64. Docker Compose 5.1.4, PostgreSQL 16.15 ve pgvector 0.8.7. |
| Uygulama yük testi | Apple M5 Pro, 15 çekirdek, Docker Desktop’a ayrılmış 7,7 GB bellek. PostgreSQL 16, iki Uvicorn işçisi. Yük üreticisi ve Ollama aynı makinede çalıştı. |
| İndeks deneyleri | macOS üzerinde Docker Desktop, Debian/aarch64 PostgreSQL 16.14, tek bağlantı ve varsayılan `shared_buffers`. |

**PostgreSQL seçimi.** Son onayda talep, karar ve kaynak kayıtları tek işlemde yazılmalıdır. PostgreSQL bunu transaction ve satır kilitleriyle sağlar. Araç kimliği ile rezervasyon zamanının birlikte denetlenmesi için `btree_gist` ve dışlama kısıtı kullanılır. Analitik raporlar pencere fonksiyonlarından ve yürütme planlarından, mevzuat araması ise pgvector uzantısından yararlanır.

#### Three-tier architecture ve ODBC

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
[Rapor kapsamı](../../backend/workdesk/main.py) · [Uygulama rolleri](../proje/YETKILENDIRME_MODELI.md)

Compose varsayılan olarak iki Uvicorn işçisi çalıştırır. IP başına
dakikada 20 giriş denemesi sınırı ve aynı anda dört mevzuat sorusu
sınırı her işçinin kendi sürecinde uygulanır. HTTP keep-alive süresi
30 saniyedir. Onay kutusu adaylarını kişi, rol ve vekâlet için
ayrı indeks dostu sorgu dallarından alır. Adayların güncel onay
yetkisi ayrıca denetlenir. 200 sanal kullanıcılı aynı ortamda bir
işçi 335, iki işçi 433 istek/sn verdi. Beş hesapta önceki aday
listesiyle eşleşme doğrulandı. [Uygulama yük ölçümü](../proje/YUK_TESTI_RAPORU.md)

#### Docker Compose altyapısı

Docker Compose, PostgreSQL ve FastAPI servislerini ayrı container’larda çalıştırır. Kalıcı veritabanı bir Docker volume üzerinde saklanır. Uvicorn, API’nin ASGI sunucusudur. [4, 5]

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

### 5.2 Tabloların oluşturulması

PostgreSQL 16 üzerinde Data Definition Language (DDL) komutları tablo ve kısıtları oluşturur. PL/pgSQL trigger ve function’ları tablolar arası kuralları uygular. [2]

Kurulum hesabı boş PostgreSQL veritabanında önce `schema.sql` dosyasını çalıştırır. Katalog ve üst tablolar, onlara başvuran tablolardan önce oluşturulur. Örneğin `expense_item` oluşturulurken `expense_request`, `expense_category` ve `currency` hazırdır. Departman başkanının çalışana başvurması gibi karşılıklı bağımlılıklarda ikinci yabancı anahtar, iki tablo da oluşturulduktan sonra eklenir. Ardından sırasıyla `integrity.sql`, `functions.sql`, `views.sql`, `indexes_analytics.sql` ve `roles.sql` uygulanır. [Kurulum betiği](../../db/install.sh) · [Tablo tanımları](../../db/schema.sql)

**Örnek DDL.** Masraf kaleminin birincil anahtarı, talep kimliği ve kalem numarasından oluşur. Aynı sıra numarası iki farklı talepte kullanılabilir. Tutar pozitif olmalı, kategori ve para birimi katalogda bulunmalıdır.

```sql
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
```

Üst talep ile alt tür aynı işlemde yazılır. Bileşik yabancı anahtar, yanlış türde bir alt kaydı engeller. Ertelenebilir tetikleyici işlem sonunda her talebin doğru alt kaydının bulunduğunu denetler.

#### Integrity constraints

Şemada toplam **41 PRIMARY KEY, 56 FOREIGN KEY, 19 UNIQUE, 50 CHECK, 3 EXCLUDE** kısıtı ve 1 ertelenebilir kısıt tetikleyicisi bulunur.

| Kısıt | Ne sağlar |
|---|---|
| `vehicle_request`: `EXCLUDE USING gist (vehicle_id WITH =, tstzrange(start_at, end_at) WITH &&) WHERE (is_active AND vehicle_id IS NOT NULL)` | Aynı araç çakışan saatlerde iki aktif talebe atanamaz; reddedilen/iptal edilen talep `is_active = FALSE` olur ve aracı serbest bırakır, geçmiş atama korunur |
| `approval_delegation`: `EXCLUDE (delegator_id WITH =, daterange(start_date, end_date, '[]') WITH &&)` | Aynı kişinin tarihleri çakışan iki vekâleti olamaz |
| `project_member`: `EXCLUDE (project_id, employee_id, daterange(joined_at, left_at))` | Üyelik dönemleri çakışamaz; ayrılıp yeniden katılma desteklenir |
| `leave_balance`: `CHECK (used_days >= 0 AND used_days <= entitled_days + 5)` | Kalan bakiye en az −5 gün (avans izin) |
| `approval_step`: `CHECK ((approver_id IS NULL) <> (approver_role_id IS NULL))` | Adım ya kişiye ya role atanır, ikisi birden olmaz |
| `approval_step`: durum–zaman `CHECK`'leri | `WAITING` adımda zaman damgası yok, `PENDING/APPROVED/REJECTED` adımda `activated_at` var, karar zamanı ≥ aktivasyon |
| `uq_step_one_pending (request_id) WHERE status = 'PENDING'` | Bir talebin aynı anda en çok bir bekleyen adımı vardır (zincir sıralı) |
| `uq_receipt_sha256_active (sha256) WHERE is_active` | Aynı fiş, reddedilmemiş/iptal edilmemiş iki talepte kullanılamaz |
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

### 5.3 Roller ve yetkiler

Backend süper kullanıcıyla değil, işleme göre ayrılmış **8 sınırlı servis rolüyle** bağlanır; dokuzuncu rol (`workdesk_admin`) yalnızca kurulum ve migration içindir
ve nesnelerin sahibidir. Hiçbir rol süper kullanıcı değildir, `BYPASSRLS` yoktur, roller birbirinin yetkisini miras almaz (`NOINHERIT`). Backend her bağlantıda
`current_user`, `rolsuper` ve `rolbypassrls` değerlerini doğrular. Kullanıcıların kendi veritabanı hesabı yoktur; kimlik, rol ve kayıt kapsamı backend'de denetlenir
([Yetkilendirme Modeli](../proje/YETKILENDIRME_MODELI.md)).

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

### 5.4 Görüntüler (SQL Views)

PostgreSQL views, ortak JOIN ve GROUP BY sorgularını adlandırır. Raporlama ve asistan servisleri izin verilen sonuçları bu arayüz üzerinden okur.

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

### 5.5 İndeksler (Indexes)

PostgreSQL; B-tree, BRIN ve GiST erişim yöntemlerini sağlar. Vektör benzerliği araması için pgvector uzantısının HNSW indeksi kullanılır. [2, 7]

Şemada PK, UNIQUE ve EXCLUDE kısıtlarının otomatik indeksleri dışında **18 açıkça tanımlanmış indeks** vardır. Seçili indekslerin plan ve süre karşılaştırmaları Bölüm 5.8’de verilir.

| İndeks | Tür | Hizmet ettiği sorgu |
|---|---|---|
| `idx_request_requester (requester_id, created_at DESC)` | B-tree | "Taleplerim" (son 50 talep; sıralamayı da indeksten verir) |
| `idx_request_status_type (status, request_type)` | B-tree | Durum/tür filtresi ve sayımlar (Index Only Scan) |
| `idx_step_pending_person (approver_id) WHERE status='PENDING'`, `idx_step_pending_role (approver_role_id) WHERE status='PENDING'` | partial B-tree index | "Onayımı bekleyenler" |
| `uq_step_one_pending (request_id) WHERE status='PENDING'` | partial UNIQUE | Bir talepte tek bekleyen adım; aynı zamanda adım aramalarını da karşılar |
| `idx_expense_item_cat (category_id)` | B-tree | Kategori bazlı harcama |
| `idx_audit_created_brin (created_at)` | **BRIN** | Büyük denetim tablosunda tarih aralığı (indeks yalnızca 24 kB) |
| `idx_daily_menu_date (menu_date)` | B-tree | "Bugünün menüsü" |
| `idx_employee_dept`, `idx_project_member_emp` | B-tree | Organizasyon sorguları |
| `idx_delegation_period (delegator_id, start_date, end_date)` | B-tree | "Bu kişinin bugün vekili var mı?" |
| `idx_chunk_embedding (embedding vector_cosine_ops)` | **HNSW** (pgvector) | Asistanın mevzuat araması (en yakın komşu) |
| `idx_chat_msg_session (session_id, created_at)` | B-tree | Konuşma geçmişi |
| `idx_notification_recipient (recipient_id, is_read, created_at DESC)` | B-tree | Okunmamış son bildirimler |
| `idx_license_employee (employee_id)` | B-tree | "Lisanslarım" |
| `uq_receipt_sha256_active (sha256) WHERE is_active` | partial UNIQUE | Aynı fişin ikinci kez kullanılmaması |
| `idx_meal_rating_rated_at (rated_at)` | B-tree | Q5 (son 4 haftanın puanları) |
| `idx_meal_rating_menu_dish (menu_id, dish_id) INCLUDE (rating)` | B-tree (kapsayan) | Yemek takvimindeki ortalama puan hesabı (Index Only Scan) |

Ayrıca üç `EXCLUDE` kısıtı GiST indeksi kullanır; araç çakışma kısıtı araç müsaitliği sorgusu için indeks ölçümünde yaklaşık 149× hızlanma sağlamıştır.

### 5.6 Sentetik veri ve toplu yükleme

#### Amaç

Dersin hacim koşulu, ana işlem tablolarının her birine en az 250.000 sentetik satır yüklenmesidir. WorkDesk'te
gerçek şirket verisi kullanılamayacağı için bütün veri sentetik olarak üretildi. Hedef yalnızca hacim değil: verinin
iş kurallarına uyması (her kısıt sağlanmalı) ve analitik sorguların (Q1–Q8) gösterdiği örüntüleri gerçekten
içermesi gerekiyordu. Dağılım ve kural şartnamesini veritabanı tarafı ([`db/perf/DISTRIBUTIONS.md`](../../db/perf/DISTRIBUTIONS.md))
verdi; üretici bu şartnameye göre yazıldı.

#### Yöntem

Üretici [`data-gen/`](../../data-gen/README.md) altında bir Python paketidir (Python 3, Faker `tr_TR`, psycopg 3). PostgreSQL’in COPY protokolü toplu aktarımı sağlar. [8]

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
  PostgreSQL’e aktarılır. Üretici 4.762.559 satır için 31,6 saniye bildirdi.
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

#### Üretilen hacimler

İzole yükleme, yaklaşık dört yıllık bir dönem boyunca 1.500 çalışanın işlemlerini kapsar. Aşağıdaki sayılar kullanıcı senaryoları başlamadan önce üreticinin yüklediği satırlardır.

| Tablo | Satır | Şartname hedefi |
|---|---:|---:|
| request | 300.000 | 300.000 |
| ↳ leave / expense / vehicle / software_request | 54.176 / 137.931 / 35.872 / 72.021 | %18 / %46 / %12 / %24 |
| approval_step | 611.046 | ≈ 630.000 |
| expense_item / receipt_file | 265.461 / 258.572 | ≥ 250.000 |
| meal_rating | 298.699 | ≈ 300.000 |
| chat_message | 298.414 | 300.000 |
| notification | 954.371 | 800.000 |
| audit_log | 1.071.258 | ≈ 970.000 |
| software_license / reimbursement_payment | 96.638 / 106.173 | ≈ 95.000 / ≈ 103.000 |
| daily_menu / menu_item | 6.000 / 30.000 | 5.840 / ≈ 29.000 |
| leave_balance | 25.812 | |
| employee / project | 1.500 / 80 | 1.500 çalışan |
| exchange_rate | 3.216 | ≈ 3.100 |

Talep türlerinin oranı hedef dağılıma yakındır (%18,1 / %45,9 / %12,0 / %24,0). Masraf kalemi sayısı fiş sayısından
fazladır, çünkü taslak masraflarda fiş zorunlu değildir.

Bildirim ve denetim kaydı sayıları hedefin üstündedir: olaylardan türetildikleri için sayıyı tutturmak amacıyla
keyfi olarak kırpılmadı.

Sekiz tabloda 250.000 satır eşiği ayrı ayrı aşıldı. Yüklemenin ardından 19 bütünlük kuralı sıfır ihlal verdi. Q5 yemek puanı sorgusu 10 satır döndürdü.

#### Analitik sorgular için yerleştirilen örüntüler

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

#### Doğrulama

Yüklemeden sonra [`db/checks.sql`](../../db/checks.sql) çalıştırılır ve bütün kontrollerin 0 ihlal vermesi beklenir.
Kontroller şemanın tek başına ifade edemediği kuralları sınar: her talebin türüne uygun tek alt kaydı olması,
gönderilmiş masrafta her kalemin fişi olması, talep sahibinin kendi talebine karar verememesi, vekâleten kararlarda
geçerli bir vekâlet bulunması, durum ile onay adımlarının tutarlılığı, ödeme tutarının kalemlerin TL toplamına
eşit olması, izin bakiyesinin −5'in altına düşmemesi, aynı aracın aktif rezervasyonlarının çakışmaması ve
hiyerarşilerde döngü olmaması.

Kontroller bir kural hatasını da ortaya çıkardı. İlk denetimde yerel veritabanında 19 kontrolden 18'i 0 ihlal verdi;
kalan 1 ihlal #299192 numaralı masraf talebiydi (3 kalem, 1 fiş). Talep hiç onaya gönderilmeden, taslakken iptal
edilmişti. Durum makinesi `DRAFT → CANCELLED` geçişine izin verir ve taslakta fiş zorunlu değildir; kural ise
"taslak olmayan" her masrafta her kalemin fişini arıyordu. Yani veri değil kural hatalıydı. Kural, onay adımı hiç
açılmamış (gönderilmemiş) iptal taslaklarını kapsam dışı bırakacak şekilde daraltıldı; aynı düzeltme döviz kuru
kuralına da uygulandı. Düzeltilmiş kurallarla aynı veritabanında 19 kontrolün tümü sıfır ihlal verdi.

#### Örnek kullanım

```powershell
cd data-gen
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m datagen --reset --dry   # üret, yükle, ROLLBACK (deneme)
python -m datagen --reset         # bütün tabloları boşalt, üret, yükle, COMMIT
```

Demo için 11 hesap sabit kullanıcı adıyla üretilir (bölüm, takım lideri, çalışan, finans, IT, İK ve yemekhane
rolleri); diğer çalışanların kullanıcı adı `ad.soyad` biçimindedir.

### 5.7 Analitik sorgular (Q1–Q8)

PostgreSQL sorgularında Common Table Expression (CTE), correlated subquery, window function ve aggregation kullanılır. Yürütme planı ve buffer kullanımı `EXPLAIN (ANALYZE, BUFFERS)` ile okunur. [2]

Sekiz sorgu `db/queries/` altındadır. Sorgular tablo birleştirmeleriyle alt sorgu, gruplama, pencere fonksiyonu ve aralık hesabı gibi teknikleri kullanır.
Aşağıdaki örnek sonuçlar `db/perf/gen_perf_data.sql` ile üretilen yaklaşık 300 bin talepli veride alınmıştır.

| # | Soru | Teknikler | Örnek bulgu (sentetik veri) |
|---|---|---|---|
| Q1 | Son 12 ayda departman başına aylık masraf; şirket ortalamasının üstündekiler | Görüntü açıldığında 7 temel tablo, `LATERAL` kur, `GROUP BY/HAVING`, alt sorgu, CTE | Şirket ortalaması aylık ≈ 387 bin TL; Backend Platform ≈ 1,38 milyon TL ile en üstte |
| Q2 | Onay darboğazları: karar veren başına ortalama süre ve departman içi sıra | 4 tablo `JOIN`, `AVG(interval)`, `HAVING`, `RANK() OVER (PARTITION BY departman)` | Karar süresi adımın sıra ona geldiği andan ölçülür (`decided_at − activated_at`); en yavaş onaylayıcılar ortalama ≈ 15 saat |
| Q3 | Her departmanda en çok lisans maliyeti üreten ilk 3 proje | 5 tablo `JOIN`, CTE, `ROW_NUMBER() OVER (PARTITION BY departman ORDER BY maliyet DESC)` | Maliyet = atama anındaki birim fiyat × süre; ürün fiyatı sonradan değişse de tarihsel maliyet bozulmaz |
| Q4 | Yıllık iznin %80'inden fazlasını kullananlar ve aylara göre kümülatif dağılım | 5 tablo `JOIN`, `HAVING`, `SUM() OVER (PARTITION BY çalışan ORDER BY ay)` | Örn. hakkı 23 günün 22'sini kullanan çalışanın aylık birikimi |
| Q5 | Yemekhanede puanı son 4 haftada en çok düşen yemekler | 3 temel tablo, haftalık `AVG`, `LAG()`, `HAVING` | Son 4 haftalık pencere veriyi üretildiği güne göre okur (bkz. Bölüm 5.8) |
| Q6 | Araç filosu aylık doluluk oranı | `generate_series` takvimi, `CROSS JOIN` + `LEFT JOIN`, aralık kesişimi (`LEAST/GREATEST`) | Araç başına ≈ %14–17 doluluk; ay sınırını aşan rezervasyon aylara bölünür |
| Q7 | Hiç reddedilmemiş ama ortalamadan uzun bekleyen proje ve talep türleri | korelasyonlu `NOT EXISTS`, `HAVING` içinde korelasyonlu skaler alt sorgu | Örn. bir projenin izin talepleri ortalama 12,35 gün beklerken tür ortalaması 5,77 gün |
| Q8 | Döviz masraflarının TL karşılığı: para birimi × çeyrek, ara ve genel toplam | 5 temel tablo, `LATERAL` (en yakın önceki kur), `GROUP BY ROLLUP`, `GROUPING()` | EUR/USD/GBP için çeyrek bazında toplamlar ve genel toplam satırı |

### 5.8 Sorgu maliyetleri ve indeks performansı

#### Uygulama verisiyle yürütme planı karşılaştırması

İzole ortamda uygulama işlemlerinin ardından tabloda 300.028 talep vardı. 452 numaralı çalışanın 257 talebinden en yeni 50 kayıt getirildi. Ardından 68002 numaralı sohbetin 22 mesajı tarih sırasıyla okundu. Her sorgu kendi hedef indeksiyle ve bu indeks işlem içinde kaldırılarak çalıştırıldı. İşlem sonunda `ROLLBACK` indeksi geri getirdi. Tablodaki süreler tek çalıştırmanın `Execution Time` değerleridir. [SQL ölçüm betiği](../../db/demo_db.sql)

| Sorgu | Hedef indeks yok | Hedef indeks var | Süre oranı |
|---|---:|---:|---:|
| Son 50 talep · `idx_request_requester` | 5,655 ms | 0,139 ms | 40,7× |
| Sohbet geçmişi · `idx_chat_msg_session` | 6,998 ms | 0,025 ms | 279,9× |

**“Taleplerim” yürütme planı.** İndeksle `Limit → Index Scan` kullanıldı. Kök düğümde 22 tampon isabeti ve 30 blok okuma kaydedildi. İndeks kaldırılınca `Limit → Gather Merge → Sort → Parallel Seq Scan` planına geçildi. Kök düğümde 951 isabet ve 3.909 okuma görüldü. Bileşik indeks çalışanın kayıtlarını tarih sırasıyla sunduğu için ilk 50 kayıt bulunduğunda tarama durabildi.

#### Çok tekrarlı indeks karşılaştırmaları

Q1–Q8 ve diğer indeksler için en son tam seri, 300.000 talepli SQL veri kümesinde PostgreSQL 16.14 ile alınmıştır. Her koşulda hedef indeks olmadan ve varken beşer çalıştırma yapıldı. İlk çalıştırma ayrıldı, kalan dördün ayrık medyanı alındı. Aşağıdaki tablolar bu seriyi gösterir. [Yöntem ve sonuçlar](../../db/perf/RESULTS.md)

| Sorgu / indeks | İndekssiz | İndeksli | Hızlanma | Plan değişimi |
|---|---:|---:|---:|---|
| Durum + tür sayımı (`idx_request_status_type`) | 7,009 ms | 0,082 ms | 86× | Seq Scan → Index Only Scan |
| Onayımı bekleyenler, kişi (partial index) | 0,435 ms | 0,025 ms | 17× | Index Scan → Bitmap Heap Scan |
| Okunmamış son 20 bildirim | 9,086 ms | 0,007 ms | 1298× | Seq Scan → Bitmap Heap Scan |
| Son 7 günün denetim kaydı (BRIN) | 24,131 ms | 1,031 ms | 23× | Seq Scan → Bitmap Heap Scan; indeks **24 kB** |
| "Lisanslarım" | 1,706 ms | 0,012 ms | 142× | Seq Scan → Bitmap Heap Scan |
| Araç çakışma sorgusu (GiST) | 1,041 ms | 0,007 ms | 149× | Seq Scan → Bitmap Heap Scan |
| Mevzuat araması, 20.000 parça (HNSW) | 35,437 ms | 0,362 ms | 98× | tam tarama → yaklaşık en yakın komşu |
| Kategori toplamı, sık kategori (%12) | 5,243 ms | 3,737 ms | 1,4× | seçiciliğe bağlı: indeksin kazancı küçük |
| Departman çalışanları (1.500 satırlık küçük tablo) | 0,050 ms | 0,022 ms | 2,3× | mutlak fark ihmal edilebilir |
| Onayımı bekleyenler, rol (partial index) | 0,964 ms | 0,960 ms | 1,0× | **kazanç yok**: `uq_step_one_pending` ve PK zaten aynı sorguyu karşılıyor |

Yemek takvimi ve ana sayfa her menü satırı için ortalama puanı okur. Yük testinde 297 bin puanlı tabloda bu sorgu 761 ms sürdü; `idx_meal_rating_menu_dish` ile **1,3 ms**'ye indi (Index Only Scan, indeks 9 MB).

#### Analitik sorgularda aday indekslerin etkisi

| Sorgu | Aday indeks yok (ms) | Aday indeks var (ms) | Kalıcı şema kararı |
|---|---:|---:|---|
| Q1 · `expense_item(spent_on)` | 109,508 | 93,216 | Eklenmedi. |
| Q2 · `approval_step(decided_at) WHERE decided_at IS NOT NULL` | 60,046 | 52,462 | Eklenmedi. |
| Q3 · `software_license(request_id) + request(project_id)` | 48,842 | 49,192 | Eklenmedi. |
| Q4 · `leave_request(start_date) WHERE balance_applied` | 18,295 | 18,015 | Eklenmedi. |
| Q5 · `meal_rating(rated_at)` | 21,056 | 2,910 | Eklendi. Dar tarih aralığında 7,2× hızlanma. |
| Q6 · `vehicle_request(start_at) WHERE is_active AND vehicle_id IS NOT NULL` | 74,304 | 73,267 | Eklenmedi. |
| Q7 · `request(project_id, request_type, status)` | 587,521 | 630,183 | Eklenmedi. |
| Q8 · `expense_item(currency_code, spent_on) WHERE currency_code <> 'TRY'` | 79,879 | 112,022 | Eklenmedi. |

Aday indeks Q7 ve Q8’de süreyi artırdı. Q5’te dar tarih aralığı, puan kayıtlarının küçük bir bölümünün okunmasına olanak verdi. İndekslerin yazma maliyeti bu deneyde ölçülmedi. Q5, sorgunun çalıştığı güne göre son dört haftanın puanlarını kullanır. [Ölçümlerin yorumu](../../db/perf/ANALYSIS.md)

### 5.9 Ara rapordan farklar

| Konu | Ara rapor | Son durum |
|---|---|---|
| Fiş tekilliği | `sha256` UNIQUE | `receipt_file.is_active` sütunu, `sha256` **partial UNIQUE** indeks (yalnız aktif fişlerde) ve `trg_request_release_receipts`: reddedilen/iptal edilen talebin fişi yeniden kullanılabilir; onaylı, ödenmiş ya da bekleyen talebin fişi kullanılamaz |
| View'lar | 10 | **12**: `v_department_approval_duration`, `v_project_license_cost` eklendi; raporlama rolü 3 view'a erişir |
| İndeksler | ≈ 15 | **18**: `idx_meal_rating_rated_at`, `idx_meal_rating_menu_dish`, `uq_step_one_pending`, `uq_receipt_sha256_active` eklendi |
| Tablolar arası kurallar | "onay transaction'ında doğrulanır" | `integrity.sql`: durum makinesi, öz-onay yasağı, vekâlet geçerliliği, ödeme koşulları, denetim kaydı değişmezliği, hiyerarşi döngüleri veritabanında da zorlanır |
| Kaynak etkileri | planlanıyordu | `workdesk_apply_request_effect` fonksiyonu: izin bakiyesi (−5, iade), araç ataması, lisans; çalışan başına danışma kilidiyle çakışan izin onayları sıralanır |
| DB rolleri | "6 rol" (şema afişinde) | **9 rol**; yetkiler sütun düzeyinde |
| Normalizasyon | "tüm tablolar BCNF" | 34 tabloda BCNF istisnası saptanmadı. Yedi tabloda sabit alanlar, koşullu bağımlılıklar ve içerikten türetilen değerler açıklandı. [Analiz](EMRE_NORMALIZASYON.md) |
| Onaylı iznin iptali | tanımsızdı | Başlangıç gününden itibaren yalnızca İK düzeltebilir (gerekçe zorunlu, gerçek aktör denetim kaydında) |

Veri bütünlüğü ve kısıt tasarımı, tasarım incelemesinde ([REVIEW.md](../proje/REVIEW.md)) bulunan yedi bulgunun tamamını kapatır (alt tür tamlığı, onaylayıcı seçimi, vekâlet kaydı, iptal edilen araç rezervasyonu, Q2/Q3 için eksik veri, kardinalite, izin bakiyesi yaşam döngüsü).

## 6. Uygulama programının tanıtımı ve örnek kullanım

### 6.1 Backend iş akışları ve transaction

FastAPI istekleri işler, PyJWT kullanıcı kimliğini taşır ve bcrypt parola doğrulamasını yapar. Veri katmanı, pyodbc ve psqlODBC üzerinden aynı PostgreSQL bağlantısı içinde commit veya rollback uygular. [3, 4]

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
`receipt_file.is_active` ile partial unique index, bir dosya özetinin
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

### 6.2 BEM Asistan

Retrieval-augmented generation (RAG) akışında pgvector ilgili mevzuat parçalarını seçer. Ollama, embedding ve kaynak numaralarını taşıyan structured output üretir. [7]

Varsayılan dil modeli `qwen3.5:4b`, embedding modeli
`nomic-embed-text`'tir. API konteyneri `host.docker.internal:11434`
üzerinden makinedeki Ollama'ya bağlanır. Model doğrulamasında Ollama 0.40.18, Apple M5 üzerinde Metal ile çalıştı. Compose'taki `docker-ai` profili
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
[Asistan uygulaması](../../backend/workdesk/ai.py) · [Model testleri](../proje/TEST_RAPORU.md)

Beş kurgusal politika `backend/examples/` dizininde tutulur. Masraf
politikası sürüm 1.1, ret veya iptalden sonra fişin yeniden kullanılmasını
açıklar ve günlük yurt dışı yemek limitini 60 EUR olarak verir. Demo PDF'i
bu beş metinden üretilir. Önceki politika sürümü demo DB'sine yüklenmişse
yeni sürüm ayrı belge olarak yüklenir ve eski sürüm DB sahibi tarafından
pasifleştirilir. [Demo mevzuatı](../../output/pdf/DEMO_MEVZUAT.pdf)

### 6.3 Kullanıcı arayüzü

#### Teknoloji ve yapı

Arayüz React 18 ve TypeScript ile geliştirilmiş bir single-page application’dır. Vite 8 geliştirme sunucusu ve production build, React Router 7 ise client-side routing için kullanılır. [6]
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
| **Ana Sayfa** | Talep durumlarım (sayılar), onayımı bekleyenler, okunmamış bildirim sayısı ve son 5 bildirim, izin bakiyem, bugünün menüsü, yeni talep kısayolları | Herkes (onay kartı onay rolü veya bekleyen işi olana) |
| **Yeni Talep** | Tür seçimi, isteğe bağlı proje. İzin: tür, tarih aralığı. Masraf: fiş kalemi ekleme/çıkarma, para birimi, fiş görseli yükleme/kaldırma. Araç: tarih-saat, varış yeri, amaç. Yazılım: katalogdan ürün, koltuk, süre. Taslak kaydetme ve taslağı düzenleme | Herkes |
| **Taleplerim** | Listeleme, durum/tür filtresi, sayfalama, detay, onay adımları, fiş görüntüleme, ödenen masrafta ödeme bilgisi, iptal; düzeltme istenen/reddedilen talebi düzeltip yeniden başvurma | Herkes |
| **Onay Kutusu** | Bekleyen talepler (vekâleten gelenler dahil), detay, fiş görseli, TL karşılıkları, izinde kalan bakiye, yazılımda maliyet, araçta boş araçlar; onayla / reddet / düzeltme iste ve yorum; son kararlar | Atanmış kişiler, atanmış role sahip çalışanlar ve geçerli vekiller |
| **Vekâlet** | İsimle vekil arama, tarih aralığı ve talep türüyle vekâlet verme; verilen/alınan vekâletler; aktif vekâleti sonlandırma | Onaylayıcı rolleri (İK, Admin, Finans, Proje Lideri, Departman Başkanı) |
| **BEM Asistan** | Sohbet ekranı, konuşma geçmişi, menü soruları, kaynaklı mevzuat yanıtları ve kaynak metni görüntüleme | Herkes |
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

![Şekil 1. Ana sayfa: talep durumları, okunmamış bildirimler, izin bakiyesi (avans izinle −5), bugünün menüsü](../ekran/02-ana-sayfa.png)

*Şekil 1. Ana sayfa: talep durumları, okunmamış bildirimler, izin bakiyesi (avans izinle −5), bugünün menüsü*

![Şekil 2. Yeni masraf formu](../ekran/04a-yeni-talep-masraf.png)

*Şekil 2. Yeni masraf formu*

![Şekil 3. Taleplerim: tür filtresiyle masraf talepleri](../ekran/03-taleplerim.png)

*Şekil 3. Taleplerim: tür filtresiyle masraf talepleri*

![Şekil 4. Talep detayı: kalemler, TL toplamı ve onay adımları](../ekran/05-talep-detayi.png)

*Şekil 4. Talep detayı: kalemler, TL toplamı ve onay adımları*

![Şekil 5. İzinlerim: bu yıl ve geçmiş yıllar](../ekran/06-izinlerim.png)

*Şekil 5. İzinlerim: bu yıl ve geçmiş yıllar*

![Şekil 6. Araç takvimi: haftalık doluluk](../ekran/08-arac-takvimi.png)

*Şekil 6. Araç takvimi: haftalık doluluk*

![Şekil 7. Yemek takvimi: alerjen bilgisi ve puanlama](../ekran/09-yemek-takvimi.png)

*Şekil 7. Yemek takvimi: alerjen bilgisi ve puanlama*

![Şekil 8. Bildirimler](../ekran/10-bildirimler.png)

*Şekil 8. Bildirimler*

![Şekil 9. BEM Asistan: kaynaklı mevzuat yanıtı](../ekran/11a-asistan.png)

*Şekil 9. BEM Asistan: kaynaklı mevzuat yanıtı*

![Şekil 10. BEM Asistan: kaynağa tıklanınca açılan belge metni](../ekran/11b-asistan-kaynak.png)

*Şekil 10. BEM Asistan: kaynağa tıklanınca açılan belge metni*

##### Onaylayıcı (proje lideri)

![Şekil 11. Onay kutusu](../ekran/12-onay-kutusu.png)

*Şekil 11. Onay kutusu*

![Şekil 12. Karar ekranı: döviz kalemin TL karşılığı; onayla, düzeltme iste, basılı tutarak reddet](../ekran/13-karar-ekrani.png)

*Şekil 12. Karar ekranı: döviz kalemin TL karşılığı; onayla, düzeltme iste, basılı tutarak reddet*

![Şekil 13. Vekâlet verme ve verilen vekâletler](../ekran/14-vekalet.png)

*Şekil 13. Vekâlet verme ve verilen vekâletler*

##### Finans

![Şekil 14. Ödeme bekleyen masraflar](../ekran/15-odemeler.png)

*Şekil 14. Ödeme bekleyen masraflar*

![Şekil 15. Raporlar: aylık masraf grafiği](../ekran/16a-raporlar.png)

*Şekil 15. Raporlar: aylık masraf grafiği*

##### Sistem yöneticisi ve İK

![Şekil 16. Yönetim paneli (Admin): çalışanın rolleri](../ekran/17a-yonetim-roller.png)

*Şekil 16. Yönetim paneli (Admin): çalışanın rolleri*

![Şekil 17. Yönetim paneli (İK): mevzuat yükleme](../ekran/18-mevzuat-yukleme.png)

*Şekil 17. Yönetim paneli (İK): mevzuat yükleme*

##### Dar ekran

![Şekil 18. 375 px genişlikte talep detayı](../ekran/20-mobil.png)

*Şekil 18. 375 px genişlikte talep detayı*

### 6.4 Yapay zekâ kullanım beyanı

| Üye | Kullanım kapsamı |
|---|---|
| Murat Yılmaz | Codex, backend/ODBC ve transaction kodunun incelenmesi, testler, rapor bütünleştirme ve PDF doğrulamasında kullanıldı. |
| Bekir Ata Yıldırım | Claude, arayüz ve veri üreticisi geliştirme, hata ayıklama, tarayıcı kontrolleri, görüntü alma ve ilk rapor taslağı için kullanıldı. Kod ve metin Ata tarafından incelenip denendi. |
| Emre İnci | DDL, EER ve şema diyagramlarının üretimi, kısıtlar, SQL testleri, analitik sorgular, ölçüm betikleri ve rapor taslağının hazırlanmasında Claude Code kullanıldı. |

Claude Code rol ajanları yedi kullanıcı rolünü izole test yığınında denedi. Kural tabanlı test paketi ve SQL testleri ayrı doğrulama kayıtlarıdır. Üye beyanları, uygulamanın içinde çalışan Qwen ve embedding modellerinin işlevinden ayrı olarak geliştirme süreçlerini belgeler. [Murat](../../backend/REPORT.md#7-ortak-rapora-aktarım) · [Ata](ATA_BOLUMLER.md#yapay-zekâ-kullanım-beyanı-ata) · [Emre](EMRE_BOLUMLER.md#11-yapay-zekâ-kullanım-beyanı-emre)

## 7. Sonuç

WorkDesk, dört tür talebin onay, kaynak tahsisi ve ödeme kayıtlarını aynı ilişkisel modelde birleştirir. 41 tabloluk şemaya toplu yöntemle 4.762.559 sentetik satır yüklendi. Sekiz ana işlem ve olay tablosu 250.000 satırı aştı. 19 bütünlük kontrolünde ihlal görülmedi. SQL plan karşılaştırmasında bir çalışanın son 50 talebini okumak için bileşik indeks kullanıldığında ayrı sıralama adımı ortadan kalktı.

### 7.1 Test kanıtı

| Katman | Sonuç | Kaynak |
|---|---|---|
| Backend | 154 otomatik test ve Ruff başarılı. Varsayılan koşuda 9 canlı ODBC testi atlanır. | [Teknik rapor](../../backend/REPORT.md) |
| Veritabanı | 279 SQL ve 14 eşzamanlılık kontrolü başarılı. | [SQL testleri](../../db/tests/run.sh) |
| Canlı servis | Canlı ODBC için 9/9, HTTP akışları için 47/47 doğrulama kaydı. | [Teknik rapor](../../backend/REPORT.md) |
| Arayüz | TypeScript ve Vite üretim derlemesi başarılı. | [Arayüz kılavuzu](../../frontend/README.md) |
| Fonksiyonel paket | Son izole koşuda 289/289. Kaynak metninin açılması ayrı kontrol. Önceki ekip koşusu 288/288. | [İşlevsel paket](../../loadtest/functional.py) ve [yük testi](../proje/YUK_TESTI_RAPORU.md) |
| Yerel modeller | Ollama 0.40.18 ile 31/31 kontrol ve 11/11 asistan sorusu geçti. | [Model paketi](../../loadtest/models_check.py) |
| Toplu veri bütünlüğü | 19 kontrol, sıfır ihlal. | [SQL bütünlük kontrolleri](../../db/checks.sql) |

### 7.2 Son uygulama yükü ve iyileştirme öncelikleri

İki işçiyle yapılan tam yük serisi 4.762.467 satırla başladı. Aşağıdaki her basamak 60 saniyedir. p95, isteklerin %95’inin tamamlandığı süreyi gösterir. Bu koşuda tüm basamaklarda sunucu hatası (5xx), bağlantı kopması ve kilitlenme sayısı sıfırdı. [Yük raporu, bölüm 5](../proje/YUK_TESTI_RAPORU.md)

| Sanal kullanıcı | İstek/sn | p50 | p95 | p99 |
|---:|---:|---:|---:|---:|
| 10 | 30,6 | 7,3 ms | 18,5 ms | 35 ms |
| 50 | 148 | 6,3 ms | 16,0 ms | 50 ms |
| 100 | 290 | 7,8 ms | 23,2 ms | 63 ms |
| 200 | 433 | 90 ms | 245 ms | 360 ms |
| 400 | 376 | 663 ms | 969 ms | 1.137 ms |

100 kullanıcıyla 25 dakikalık dayanıklılık koşusunda **451.599 istek**, ortalama **301 istek/sn**, **28,8 ms p95** ve **75 ms p99** kaydedildi. Hata sayısı sıfırdı. Koşu sonunda 19 bütünlük denetiminin tamamı geçti.

**Uygulanmış iyileştirmeler.** Onay kutusu sorgusu kişi, rol ve vekâlet için üç dala ayrıldığında sıradan çalışan sorgusu 26,8 ms’den 4,7 ms’ye, çağrı başına ortalama 23,7 ms’den 9,6 ms’ye düştü. Beş hesapta sonuç kümeleri eşleşti. 200 kullanıcıda tek işçiden ikiye geçiş verimi 335’ten 433 istek/sn’ye çıkardı ve p95’i 451 ms’den 245 ms’ye indirdi.

| Öncelik | Ölçümün gösterdiği sorun | İyileştirme yönü |
|---|---|---|
| 1. Raporlar ve fiş yükleme | 200’den 400 kullanıcıya çıkıldığında verim düştü. Rapor ve fiş yükleme uçlarında p95 yaklaşık 1,1–1,3 saniyeye ulaştı. | Raporlarda veri toplama ve sorgu süresini, fişlerde dosya yazımı ve veritabanı işlemini ayrı izlemek ilk adımdır. Mevcut kayıtta bu bileşenlerin süre payları ayrıştırılmamıştır. |
| 2. Analitik sorgular | Q7, sekiz sorgu içinde en uzun süreyi aldı. Denenen indeks Q7’yi 587,521’den 630,183 ms’ye, Q8’i 79,879’dan 112,022 ms’ye çıkardı. | Q7’de talep türü ortalamasını bir kez gruplayıp sonuçla birleştirmek incelenebilir. Q8 için denenen partial index kalıcı şemaya alınmadı. |
| 3. Asistan kapasitesi | Son model koşusunda 11 sorunun ortalaması 1,8 saniye, en yavaş yanıt 4,1 saniyeydi. 12 eşzamanlı sorunun 8’i yanıtlandı ve 4’ü yoğunluk bildirimi aldı. Aynı basamakta ana sayfanın en uzun yanıtı 141 ms idi. | Asistan kapasitesi artırılacaksa kaynaklı yanıt sayısı ve diğer uçların gecikmesi birlikte izlenmelidir. Mevcut işçi başına dört soru sınırı aşırı yükte hızlı geri bildirim verir. |

Dört işçili ölçüm daha küçük bir veri kümesinde yapıldı. 400 kullanıcıda 501 istek/sn görülse de p95 1.788 ms’ye çıktı. Bu sonucu iki işçili seriyle doğrudan kıyaslayarak işçi sayısını artırmak için yeterli kanıt yoktur. Yük üreticisi, API, VTYS ve model aynı ana makinenin kaynaklarını paylaşmıştır.

### 7.3 Bilinen sınırlar

- **Düzeltme iste** talebi `REJECTED` olarak kapatır. Çalışan doldurulmuş alanlarla yeni bir talep açar.
- İzin günü formdan alınır, resmî tatil takvimi kullanılmaz. Geriye dönük izin kabul edilir. −5 gün sınırı son onayda denetlenir ve ücretsiz izinde de uygulanır.
- Masraf kategori limiti onaylayana uyarı verir. Aynı çalışanın aynı saate iki araç talebi göndermesi mümkündür. Aynı aracın çakışan saatlere atanmasını veritabanı engeller.
- Yönetim yetkileri rol bazındadır. İK, ADMIN ve FINANCE hesapları dışındaki parolaları değiştirebilir. Bazı zincirlerde aynı ADMIN iki adımı onaylayabilir.
- Vekilin kararı fiilî karar verende görünür. Aynı gün kullanılmış vekâlet ertesi gün sonlandırılabilir. Onay kutusu en eski bekleyen talepten başlar.
- Ham API'nin bazı doğrulama mesajları İngilizcedir. Arayüz bunları Türkçeleştirir. Raporlar varsayılan limit ve sayfalama uygular.
- Küçük model birden fazla kuralı birleştiren mevzuat sorularında hatalı yanıt verebilir. Kaynak metni arayüzden açılabilir.

[İşlev, ajan ve yük raporu](../proje/YUK_TESTI_RAPORU.md) · [İlk test turu ve ürün kararları](../proje/TEST_RAPORU.md)

<div style="break-before: page" markdown="1">

## 8. Referanslar

### Akademik kaynak ve teknoloji dokümantasyonu

1. Ramez Elmasri ve Shamkant B. Navathe. *Fundamentals of Database Systems*, 7. baskı, Pearson. EER specialization ve participation, ilişkisel modele dönüşüm, functional dependencies ve normal forms için başvurulan bölümler: 4, 9 ve 14. ISBN 9780133970777. [Yayınevi ve içindekiler](https://www.pearson.com/en-us/subject-catalog/p/redirected-product/P200000003546/9780133970777)
2. PostgreSQL Global Development Group. *PostgreSQL 16 Documentation*. Şema kısıtları, indeks yöntemleri ve yürütme planlarının yorumlanması. [Constraints](https://www.postgresql.org/docs/16/ddl-constraints.html) · [Index Types](https://www.postgresql.org/docs/16/indexes-types.html) · [Using EXPLAIN](https://www.postgresql.org/docs/16/using-explain.html)
3. PostgreSQL Global Development Group ve pyodbc projesi. PostgreSQL Unicode ODBC sürücüsü ve Python bağlantı arayüzü. [psqlODBC](https://odbc.postgresql.org/) · [pyodbc Wiki](https://github.com/mkleehammer/pyodbc/wiki)
4. FastAPI, Uvicorn ve PyJWT. HTTP endpoint tanımları, OpenAPI dokümantasyonu, ASGI sunucusu ve JWT doğrulaması. [FastAPI](https://fastapi.tiangolo.com/) · [Uvicorn](https://uvicorn.dev/) · [PyJWT](https://pyjwt.readthedocs.io/en/stable/)
5. Docker. *Docker Compose*. Çok servisli uygulamanın çalıştırılması, ağ ve kalıcı depolama yapılandırması. [Docker Compose](https://docs.docker.com/compose/)
6. React, TypeScript, React Router ve Vite. Arayüz bileşenleri, statik tür denetimi, client-side routing ve build araçları. [React](https://react.dev/) · [TypeScript](https://www.typescriptlang.org/docs/) · [React Router](https://reactrouter.com/) · [Vite](https://vite.dev/guide/)
7. pgvector ve Ollama. PostgreSQL üzerinde vektör indeksleme, yerel embedding üretimi ve yapılandırılmış model yanıtları. [pgvector](https://github.com/pgvector/pgvector) · [Embeddings](https://docs.ollama.com/capabilities/embeddings) · [Structured Outputs](https://docs.ollama.com/capabilities/structured-outputs)
8. Faker, Psycopg ve PostgreSQL. Sentetik kayıt üretimi ve PostgreSQL COPY protokolüyle bulk loading. [Faker](https://faker.readthedocs.io/en/master/) · [Psycopg 3 COPY](https://www.psycopg.org/psycopg3/docs/basic/copy.html) · [PostgreSQL COPY](https://www.postgresql.org/docs/16/sql-copy.html)

### Proje kaynakları

| Konu | Teslim deposundaki kaynak |
|---|---|
| Model ve normalizasyon | `docs/eer.png`, `docs/sema.png`, `docs/proje/TABLOLAR.md`, `docs/rapor/EMRE_NORMALIZASYON.md` |
| Şema, yetkiler ve iş kuralları | `db/schema.sql`, `db/integrity.sql`, `db/functions.sql`, `db/views.sql`, `db/roles.sql` |
| Toplu yükleme ve ölçümler | `data-gen/README.md`, `db/checks.sql`, `db/queries/`, `db/perf/RESULTS.md`, `db/perf/ANALYSIS.md` |
| Uygulama ve doğrulama | `backend/REPORT.md`, `backend/compose.yaml`, `frontend/README.md`, `docs/proje/YUK_TESTI_RAPORU.md` |

</div>
