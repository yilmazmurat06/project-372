<style>
@page {size:A4; margin:18mm 16mm 17mm; @top-left {content:"BIL372   /   VERİTABANI SİSTEMLERİ"; font:8pt sans-serif; color:#516a71} @top-right {content:"WorkDesk"; font:bold 9pt sans-serif; color:#185751} @bottom-left {content:"WorkDesk  ·  Aralık 2026"; font:8pt sans-serif; color:#526770} @bottom-right {content:counter(page); font:8pt sans-serif; color:#526770}}
@page wide {size:A4 landscape; margin:14mm 11mm}
body {font-family:"Helvetica Neue",Arial,sans-serif; font-size:10.5pt; line-height:1.43; color:#1a303b}
h1 {font-size:29pt; line-height:1.13; color:#103c46; border:0; margin:3mm 0}
h2 {font-size:18pt; color:#103c46; border:0; margin:6mm 0 3mm}
h3 {font-size:13.5pt; color:#185951; margin:4mm 0 2mm}
p {margin:2.5mm 0} h4 {font-size:10.8pt; margin:3mm 0 1mm}
table {width:100%; border-collapse:collapse; font-size:9.5pt; line-height:1.32; margin:3mm 0}
th,td {padding:1.8mm 2.1mm; border:0; border-bottom:.5pt solid #c5d3d4; vertical-align:top;text-align:left}
th {background:#dcece9;color:#114c4b} tr,pre {break-inside:avoid}
code,pre {font-family:Menlo,"DejaVu Sans Mono",monospace; font-size:8.4pt}
code {background:none; padding:0} pre {white-space:pre-wrap; overflow-wrap:anywhere; background:#f2f6f6; border-left:2.2pt solid #317770; padding:2.7mm 3.5mm; line-height:1.38; margin:2mm 0 3mm}
a {color:#185951} img {max-width:100%}
.wide {page:wide; break-before:page; break-after:page; text-align:center}
.wide img {max-width:100%; max-height:174mm}
hr.newpage {border:0; height:0; margin:0; break-after:page}
figure {margin:3mm 0; text-align:center; break-inside:avoid}
figure img {max-height:69mm; width:auto} figcaption {font-size:9pt; color:#395963; margin:1mm 0}
</style>

**BIL372 · Veritabanı Sistemleri · 2 Aralık 2026**

# WorkDesk

**Şirket içi talep ve onay sistemi | Veritabanı proje son raporu**

Emre İnci (231101068) · Murat Yılmaz (241101063) · Bekir Ata Yıldırım (241101057)

## 1. Gerçek dünya probleminin tanımı

Bir çalışan yurt dışı masrafını e-postayla bildirdiğinde finans ekibinin üç soruyu yanıtlaması gerekir. Fiş hangi talebe aittir? Ödemeyi kim onaylamıştır? Harcama hangi günün kuruyla TL’ye çevrilmelidir? Fiş, onay yazışması ve ödeme tablosu ayrı yerlerde tutulduğunda aynı fiş iki kez ödenebilir. Benzer bir sorun, iki çalışanın aynı aracı aynı saatler için istemesinde ortaya çıkar.

WorkDesk bu işlemleri yaklaşık 1.500 çalışanlı örnek bir şirket için modeller. Her izin, masraf, araç ve yazılım talebinin tek bir kimliği vardır. Onay sırası ve karar geçmişi bu kimlikle izlenir. Bir yöneticinin departman harcamalarını karşılaştırması için kullandığı tutar ile finansın ödeme sırasında okuduğu tutar aynı kalemlerden ve kur kayıtlarından hesaplanır.

## 2. Gereksinim analizi

| Kullanıcı ve işlem | Veritabanında karşılanması gereken koşul |
|---|---|
| Çalışan, talep açar ve gönderir. | Her talebin bir sahibi ve tam bir alt türü vardır. Masraf gönderildiğinde her kalemin fişi bulunmalıdır. |
| Proje lideri, departman başkanı veya yetkili rol karar verir. | Bir talepte aynı anda en çok bir adım bekler. Vekâletli kararda atanan kişi, fiilen karar veren kişi ve kullanılan vekâlet izlenir. |
| İK izinleri, IT araç ve yazılım tahsisini yönetir. | Son onay, izin bakiyesini −5 günün altına düşüremez. Aynı araç için aktif rezervasyonlar çakışamaz. Yazılım lisansları onaylanan koltuk sayısıyla eşleşir. |
| Finans onaylı masrafı öder. | Harcama tarihine kadar geçerli son kur kullanılır. Bir masraf için en çok bir ödeme kaydı açılır. |
| Çalışan yemek puanlar, yönetici rapor okur. | Yalnızca menüdeki yemek puanlanabilir. Yöneticiye gösterilen toplamlar yetkili olduğu kapsamdan hesaplanır. |

**Teknik kabul koşulları.** Uygulama ODBC üzerinden üç katmanlı erişim sağlamalıdır. Ana işlem tablolarına toplu yöntemle en az 250.000’er sentetik satır yüklenmeli, en az beş çok tablolu analitik sorgu çalıştırılabilmeli ve indeks etkisi yürütme planında gösterilebilmelidir. Bu koşulların karşılıkları Bölüm 5 ve 6’dadır.

<hr class="newpage">

## 3. Kavramsal tasarım (EER diyagramları)

Modelin merkezinde **Çalışan**, **Talep** ve **Onay Adımı** yer alır. Bir çalışanın zaman içinde çok sayıda talebi olabilir. Her talep tam bir çalışana aittir. Taslak bir talebin henüz onay adımı olmayabilir. Talep gönderildiğinde sıralı adımlar oluşur. Her adım bir kişiye veya bir role atanır.

| Kavramsal yapı | WorkDesk örneği ve anlamı |
|---|---|
| Tam ve ayrık uzmanlaşma | Talep, izin, masraf, araç ve yazılım alt türlerine ayrılır. Her talep bu dört türden tam birine aittir. Masraftaki seyahat tarihleri ile araçtaki rezervasyon saatleri kendi alt türlerinde tanımlıdır. |
| Zayıf varlık ve tanımlayıcı ilişki | Masraf kaleminin sıra numarası yalnız bağlı olduğu masraf içinde anlamlıdır. Benzer biçimde onay adımı, ait olduğu talep ve adım numarasıyla tanımlanır. |
| Nitelikli çoktan çoğa ilişki | Bir çalışan birden fazla projeye katılabilir. Bir projede birçok çalışan bulunabilir. Üyeliğin başlangıç ve bitiş tarihi ilişkiye aittir. |
| Özyinelemeli ilişki | Çalışanın yöneticisi yine bir çalışandır. Departmanın üst birimi yine bir departmandır. En üst düzeyde üst kayıt boş olabilir. |
| Üçlü ilişki | Bir yemek puanı, çalışan, günlük menü ve yemek birleşimine aittir. Aynı yemek farklı menülerde ayrı ayrı değerlendirilebilir. |
| İsteğe bağlı bire bir ilişki | Bir masraf henüz ödenmemiş olabilir. Oluşturulan her ödeme bir masrafa aittir ve aynı masrafa ikinci ödeme açılamaz. |

**Şekil 1’i okuma.** Sonraki sayfadaki EER diyagramında çift çerçeve zayıf varlığı, “d” dairesi ayrık alt türleri, kalın ilişki ucu tam katılımı gösterir. Masraf sürecini izlemek için Talep → Masraf Talebi → Masraf Kalemi yolunu takip etmek yeterlidir. Bu yolun ilişkisel anahtarları Bölüm 4’te verilir.

![Şekil 1. WorkDesk kavramsal EER diyagramı](../eer.png)

## 4. Mantıksal tasarım ve şema diyagramları

EER modeli **41 temel tabloya** dönüştürülmüştür. Sonraki sayfada tam ilişkisel şema verilmiştir. Aşağıdaki kesit masraf ve onay işlemlerindeki anahtarları özetler.

| İlişki | Birincil anahtar | Yabancı anahtar ve anlamı |
|---|---|---|
| `request` | `request_id` | `requester_id → employee`. Talep sahibi zorunlu, proje bağlantısı isteğe bağlıdır. |
| `expense_request` | `request_id` | `(request_id, request_type) → request`. Sabit tür değeri yanlış üst kayda bağlanmayı engeller. |
| `expense_item` | `(request_id, item_no)` | Talep, masraf kategorisi ve para birimine başvurur. Bir masraftaki 1 numaralı kalem başka bir masraftaki 1 numaralı kalemden ayrıdır. |
| `receipt_file` | `file_id` | `(request_id, item_no) → expense_item` tekildir. Her fiş tek bir kaleme bağlanır. |
| `approval_step` | `(request_id, step_no)` | Talep, kişi veya rol ve varsa kullanılan vekâlet kaydıyla bağlantı kurar. |
| `reimbursement_payment` | `payment_id` | `request_id` masrafa başvurur ve tekildir. Eşzamanlı iki ödeme girişiminde de tekillik korunur. |

### Masraf formunun normalleştirilmesi

**1NF.** Bir formda tekrarlanan fiş kalemleri ayrı satırlara taşınır. **2NF.** Talep sahibi yalnızca `request_id` ile belirlenir. Bu nedenle bileşik anahtarlı her kalemde tekrarlanması yerine üst kayıtta tutulur. **3NF.** Kategori adı kategori kimliğiyle, döviz kuru ise para birimi ve kur tarihiyle belirlenir. Kategori ve kur kendi tablolarına ayrılır. TL toplamı bir görüntüden hesaplanır.

**Bütünlük için tutulan değerler.** Dört alt türün sabit `request_type` sütunu bileşik yabancı anahtarı mümkün kılar. Kalan izin, hak edilen ve kullanılan günden hesaplanırken kullanılan gün sayısı son onayda işlem içinde güncellenir. Bu iki tercih tablo bazındaki normalizasyon incelemesinde gerekçelendirilmiştir. [1]

**Şekil 2’yi okuma.** Talep alt türlerinde aynı kimlik hem birincil anahtar hem üst tabloya bağlantıdır. Yemek puanında `(menu_id, dish_id)` bileşik yabancı anahtarı, puanlanan yemeğin o menüde gerçekten sunulmasını sağlar.

![Şekil 2. WorkDesk ilişkisel şeması](../sema.png)

## 5. Tasarımın uyarlanması

### 5.1 Üç katman ve ODBC erişimi

| Katman | Teknoloji | Bir masraf ödemesinde görev |
|---|---|---|
| Sunum | React ve TypeScript | Finans görevlisi onaylı masrafı seçer. Tarayıcı API’ye HTTP/JSON ile ödeme isteği gönderir. |
| Uygulama | FastAPI, Python 3.12, `pyodbc` | Kimliği ve yetkiyi denetler. Finans bağlantı havuzundan bir bağlantı alır. SQL değerleri `?` parametreleriyle gönderilir. |
| Veri | PostgreSQL 16, PostgreSQL Unicode ODBC sürücüsü | API, psqlODBC üzerinden sorgu çalıştırır. Veritabanı talebi kilitler ve tekil ödeme kısıtını uygular. API başarıda işlemi onaylar, hatada geri alır. |

Sekiz uygulama bağlantı havuzunun her biri sınırlı bir veritabanı rolü kullanır. Örneğin raporlama rolü yetkili görüntüleri okuyabilir. Şemayı kuran hesap ayrı tutulur. İzole ortamda gerçek PostgreSQL sürücüsü üzerinden yürütülen **9 ODBC kontrolünün 9’u** başarılıdır. [2]

### 5.2 Yazılım, donanım ve VTYS seçimi

| Kullanım | Kaydedilmiş ortam |
|---|---|
| 2 Aralık toplu yük ve işlev doğrulaması | Apple M5, 10 çekirdek, 24 GB birleşik bellek, arm64. Docker Compose 5.1.4, PostgreSQL 16.15, pgvector 0.8.7. |
| 30 Ekim indeks karşılaştırması | macOS üzerinde Docker Desktop, Debian/aarch64 PostgreSQL 16.14, tek bağlantı ve varsayılan `shared_buffers`. Bu serideki süreler aynı veri kümesi içinde karşılaştırılmıştır. |

PostgreSQL seçimi üç ihtiyaca dayanır. Birden fazla tabloya yayılan son onay işlemi tek transaction gerektirir. Araç rezervasyonları için aralık türleri ve GiST dışlama kısıtı gerekir. Analitik raporlar pencere fonksiyonları, toplama ve plan incelemesi gerektirir. `btree_gist`, araç kimliğindeki eşitliği zaman aralığındaki çakışmayla aynı kısıtta birleştirir. `vector` uzantısı mevzuat parçalarının vektör alanını destekler. [1, 2]

### 5.3 Kurulum sırası

Boş veritabanına önce `schema.sql`, ardından `integrity.sql`, `functions.sql`, `views.sql`, `indexes_analytics.sql` ve `roles.sql` uygulanır. Böylece bir görüntü tanımlandığında başvurduğu ilişkiler, bir role izin verildiğinde ilgili nesne hazırdır. Küçük örnek veri ve tam hacimli sentetik veri ayrı kurulum seçenekleridir. [1]

<hr class="newpage">

### 5.4 Tabloların oluşturulması ve bütünlük

Aşağıdaki DDL projedeki menü puanı tablosunu oluşturur. Çalışan kimliği, menü ve yemek birlikte birincil anahtardır. Bu seçim aynı çalışanın aynı öğeyi ikinci kez puanlamasını engeller. İki sütunlu yabancı anahtar, yalnız o menüdeki yemeklerin puanlanabilmesini sağlar.

```sql
CREATE TABLE meal_rating (
    employee_id INT NOT NULL REFERENCES employee(employee_id),
    menu_id     INT NOT NULL,
    dish_id     INT NOT NULL,
    rating      SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment     VARCHAR(255),
    rated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (employee_id, menu_id, dish_id),
    FOREIGN KEY (menu_id, dish_id) REFERENCES menu_item(menu_id, dish_id)
);
```

**Talep türü ve rezervasyon.** Üst kayıt ile alt tür farklı SQL ifadeleriyle yazıldığı için talebin alt kayda sahip olması `DEFERRABLE INITIALLY DEFERRED` kısıt tetikleyicisiyle işlem sonunda denetlenir. Araçta `EXCLUDE USING gist`, aktif iki rezervasyonun araç kimliği eşitken zaman aralıklarının kesişmesini engeller. Böylece aynı anda gelen iki tahsis isteği de kurala tabidir. [1]

### 5.5 Görüntüler (view)

`db/views.sql` içinde **12 görüntü** tanımlıdır. Aşağıdaki örnekler aynı ilişkilerin farklı kullanıcıların ihtiyacına göre nasıl sunulduğunu gösterir.

| Görüntü | Kaynak ve kullanım |
|---|---|
| `v_expense_item_try` | Masraf kalemini kategori ve talep sahibiyle birleştirir. Döviz için `LATERAL` alt sorgusu harcama günü veya öncesindeki son kuru seçer. |
| `v_expense_request_total` | Kalemler ve fişlerden talep başına TL toplamı, kalem ve fiş sayısı ile kuru eksik kalem sayısını üretir. |
| `v_my_pending_approvals` | Kişiye, role ve vekâlete göre bekleyen onayların okunabileceği satırları üretir. |
| `v_department_monthly_spend` | Departmanın aylık masraf toplamını raporlama rolüne açar. Uygulama kullanıcıya ait departman kapsamını ayrıca uygular. |

Örneğin `SELECT request_id, item_count, receipt_count, total_try FROM v_expense_request_total WHERE request_id = ?` ifadesinde API, seçili talep numarasını ODBC parametresi olarak bağlar.

<hr class="newpage">

### 5.6 Sentetik veri üretimi ve toplu yükleme

Üretici önce katalogları ve çalışanları, ardından talepleri ve onay zincirlerini, son olarak bunlardan doğan ödeme, bildirim ve denetim kayıtlarını üretir. Türkiye yerel ayarlı Faker ve 372 rastgelelik tohumu kullanılır. Tarih pencereleri üretim gününe bağlıdır. Dört talep türü aynı üst işlem tablosunda toplanır. Alt türlerin satır sayısı kendi talep sıklığına göre değişir. [3]

**Yükleme yöntemi.** Python üreticisi her tablo için tek bir `COPY ... FROM STDIN` akışı açar. Satırlar akışa yazılır ve veritabanına toplu aktarılır. Bu bakım aracı psycopg 3 kullanır. Kullanıcı işlemlerinin erişim yolu Bölüm 5.1’deki ODBC bağlantısıdır. Yük tek transaction içinde tamamlanır. Geçmiş olayları son halleriyle yüklemek için ilgili kullanıcı tetikleyicileri geçici olarak kapatılır. Yabancı anahtar, tekillik, `CHECK` ve `EXCLUDE` kısıtları açık kalır. Sonunda tetikleyiciler açılır, kimlik sayaçları düzeltilir ve planlayıcı istatistikleri `ANALYZE` ile güncellenir. [3, 6]

| Ana işlem veya olay tablosu | 2 Aralık yükünde satır | Kaydedilen olay |
|---|---:|---|
| `request` | 300.000 | Tekil talep |
| `approval_step` | 611.046 | Talebin onay adımı |
| `expense_item` | 265.461 | Masraf kalemi |
| `receipt_file` | 258.572 | Fiş dosyasının üstverisi |
| `meal_rating` | 298.699 | Çalışanın yemek puanı |
| `chat_message` | 298.414 | Oturum mesajı |
| `notification` | 954.371 | Kullanıcı bildirimi |
| `audit_log` | 1.071.258 | Denetim olayı |

**Yük sonucu.** Sekiz tablonun her biri 250.000 eşiğini aştı. 41 tablonun toplamı **4.762.559 satır**, üreticinin bildirdiği süre **31,6 saniye** oldu. Talep alt türleri izin 54.176, masraf 137.931, araç 35.872 ve yazılım 72.021 satırdır. Bu dört sayı üst tablodaki 300.000 talebi verir. Ödeme ve lisans gibi yan etki tablolarının hacmi yalnızca uygun duruma ulaşan taleplerden oluşur.

**Veri geçerliliği.** Yükün ardından `db/checks.sql` ile sınanan **19 kuralın tamamı sıfır ihlal** verdi. Bunlar arasında gönderilen masrafın fişleri, bekleyen talebin aktif adımı, TL cinsinden ödemenin kalem toplamına eşitliği ve vekâletin karar tarihinde geçerliliği bulunur. [3]

<hr class="newpage">

### 5.7 İndisler (index) ve sorgu maliyeti

Bir çalışanın son 50 talebini göstermek için önce sahibiyle filtrelemek, sonra en yeni tarihten başlamak gerekir. `idx_request_requester (requester_id, created_at DESC)` iki işi aynı erişim yoluyla karşılar. Denetim kayıtlarında ise fiziksel satır sırası tarihle birlikte ilerler. Bu nedenle `created_at` üzerindeki küçük bir BRIN indeksi, ilgisiz blok aralıklarını topluca elemek için uygundur.

**Ölçüm yöntemi.** 30 Ekim deneyinde SQL veri üreticisiyle 300.000 talep, 615.073 onay adımı ve 308.374 yemek puanı içeren bir küme oluşturuldu. Her sorgu hedef indeks yokken ve varken beşer kez çalıştırıldı. İlk koşu önbellek ısınması için ayrıldı. Tablodaki değer, kalan dört sürenin SQL betiğinde kullanılan ayrık medyanıdır. Her koşulda `ANALYZE` çalıştırıldı. Diğer indeksler yerinde kaldı. [4]

| Erişim ve hedef indeks | İndekssiz, ms | İndeksli, ms | Gözlenen plan farkı |
|---|---:|---:|---|
| Son 50 talep · bileşik B-tree | 6,178 | 0,011 | Sıralı taramadan indeks sırasıyla okumaya |
| Durum ve tür sayımı · bileşik B-tree | 7,009 | 0,082 | Sıralı taramadan yalnız indeks taramasına |
| Son 7 günün denetimi · BRIN (24 kB) | 24,131 | 1,031 | Sıralı taramadan bitmap ile blok seçimine |
| Q5 · yemek puanının tarihi | 21,056 | 2,910 | Tarih filtresi bitmap indeks taraması kullanıyor |
| Q8 · dövizli kalemler için kısmi indeks | 79,879 | 112,022 | Bitmap planı seçiliyor, toplam süre artıyor |

**Gerçek plan kesiti.** Ayrı bir örnek çalıştırmada 300.000 talep içinde 612 numaralı çalışanın 245 talebi vardı. Her iki plan aynı son 50 satırı döndürdü. Aşağıdaki süreler tek çalıştırmaya aittir. [4]

| Aynı sorgunun planı | Tarama düğümünde tampon kullanımı | Yürütme |
|---|---|---:|
| `Limit → Index Scan` | 50 paylaşılan blok isabeti, 3 blok okuma | 0,053 ms |
| `Limit → Gather Merge → Sort → Parallel Seq Scan` | 7.958 isabet, 574 okuma | 6,950 ms |

İndeksli planda PostgreSQL 50 eşleşme bulunca durur. Diğer planda paralel işçiler tabloyu tarar, eşleşen kayıtları sıralar ve sonuçlarını birleştirir. `Buffers` satırları bu iki yaklaşımın yaptığı işi gösterir. Planın `cost=a..b` alanında ilk satırı üretmenin ve tüm düğümü tamamlamanın **tahmini maliyeti**, `Execution Time` alanında **ölçülen milisaniye** bulunur. Arşivlenen örnek plan tahmini maliyetleri gizler. Bölüm 6’daki komut bu alanları açarak iki değeri birlikte gösterir. [4, 6]

<hr class="newpage">

### 5.8 Analitik sorguların tasarımı

Projede sekiz analitik sorgu vardır. Aşağıdaki beş örnekte kullanılan temel tablolar, alt sorgular ve sonuçların nasıl okunacağı SQL dosyalarından çıkarılmıştır. Her örnek en az üç farklı temel tabloya erişir. Q1’deki görüntü açılarak temel tablolar sayılmıştır. Q3’te `WITH` içindeki adlandırılmış alt sorgular ara sonuçları oluşturur. [5]

| Sorgu ve ölçülen büyüklük | Temel tablolar | Alt sorgu ve toplama |
|---|---|---|
| Q1 · Ortalamanın üstünde aylık masrafı olan departmanlar | `expense_item`, `expense_request`, `request`, `employee`, `expense_category`, `exchange_rate`, `department` | Görüntüde `LATERAL` ile kur seçilir. Aylık toplamları içeren CTE üzerinde skaler ortalama ve `HAVING` uygulanır. |
| Q3 · Departman başına en yüksek lisans maliyetli üç proje | `software_license`, `software_request`, `request`, `project`, `department` | `project_cost` alt sorgusu proje maliyetlerini gruplar. `ranked` bunları departman içinde `ROW_NUMBER()` ile sıralar. |
| Q4 · Yıllık izin hakkının %80’inden fazlasını kullanan çalışanlarda aylık birikim | `leave_balance`, `leave_request`, `request`, `employee`, `department` | Yıl skaler alt sorgudan alınır. Aylık günler `GROUP BY/HAVING` ile hesaplanır. `SUM() OVER` çalışan bazında birikir. |
| Q7 · Hiç reddedilmemiş ve tür ortalamasından uzun sürmüş proje talepleri | `request`, `project`, `department` | Korelasyonlu `NOT EXISTS` ret içeren grubu eler. `HAVING` içindeki ikinci alt sorgu aynı türün ortalamasını verir. |
| Q8 · Para birimi ve çeyrek bazında dövizli masraflar | `expense_item`, `expense_request`, `request`, `currency`, `exchange_rate` | Her kalem için `LATERAL` alt sorgusu son geçerli kuru seçer. `ROLLUP` dönem, para birimi ve genel toplam satırlarını üretir. |

**Sonuçları yorumlama.** Q1’in karşılaştırma değeri, harcaması olan departman-ay kayıtlarının ortalamasıdır. Q3 lisansın atama anındaki aylık fiyatını talep süresiyle çarpar. Q7 açık taleplerde ölçüm anına kadar geçen süreyi hesaba katar. Q8’de farklı para birimleri yalnız TL’ye çevrilmiş sütunda ortak bir toplam olarak yorumlanabilir.

**Diğer üç sorgu.** Q2, en az 20 kararı olan kişileri departman içinde ortalama karar süresine göre sıralar. Q5, üç temel tabloyu (`meal_rating`, `daily_menu`, `dish`) birleştirir ve `LAG()` ile yeterli oya sahip haftaları karşılaştırır. Q6 rezervasyonları ay sınırlarında bölerek her araç için saat bazında doluluk hesaplar. [5]

<hr class="newpage">

### 5.9 Bir sorgunun SQL’den sonuca izlenmesi

Q7’nin her satırı bir proje ve bir talep türüdür. Aşağıdaki SQL, proje kodunu, departmanı ve gruptaki talep sayısını verir. Teslim kodundaki tam sorgu ayrıca grubun ve türün ortalama bekleme süresini gün olarak gösterir. [5]

```sql
SELECT d.name, p.code, r.request_type, count(*) AS requests
FROM request r
JOIN project p ON p.project_id = r.project_id
JOIN department d ON d.dept_id = p.dept_id
WHERE r.status <> 'DRAFT'
  AND NOT EXISTS (
      SELECT 1 FROM request x
      WHERE x.project_id = r.project_id
        AND x.request_type = r.request_type
        AND x.status = 'REJECTED'
  )
GROUP BY d.name, p.project_id, p.code, r.request_type
HAVING avg(coalesce(r.closed_at, now()) - r.created_at) > (
    SELECT avg(coalesce(c.closed_at, now()) - c.created_at)
    FROM request c
    WHERE c.request_type = r.request_type AND c.status <> 'DRAFT'
);
```

Referans veri kümesinde bir projenin izin grubunda ortalama bekleme **12,35 gün**, tüm şirketin aynı talep türündeki ortalaması **5,77 gün** bulundu. Bir proje tek bir izin talebini reddetseydi o grubun tamamı ilk alt sorguda elenirdi. Q7’de aday indeksle yürütme süresi 587,521 ms’den 630,183 ms’ye çıktı. İlgili aday kalıcı şemaya alınmadı. [4, 5]

### 5.10 Zaman penceresi ve indeks seçiciliği

Q5, içinde bulunulan haftanın başlangıcından dört hafta geriye gider. Her yemek-hafta grubu için en az beş puan ister. `LAG()`, bu eşiği geçen önceki haftanın ortalamasını getirir. 2 Aralık toplu verisinde sorgu 10 satır döndürdü. Örneğin Cacık için ilk ortalama 3,76 ve dört karşılaştırmadaki toplam değişim −1,45 puandı. Bu değer sentetik şirket verisine aittir.

**Sekiz analitik sorgunun karşılaştırması.** Aşağıdaki çiftlerde ilk değer aday indeks olmadan, ikinci değer aday indeks eklenince ölçülen yürütme süresidir. Birim milisaniyedir. [4]

| Sorgu | Önce → sonra | Sorgu | Önce → sonra |
|---|---:|---|---:|
| Q1 · Departman masrafı | 109,508 → 93,216 | Q5 · Yemek puanı | 21,056 → 2,910 |
| Q2 · Onay darboğazı | 60,046 → 52,462 | Q6 · Araç doluluğu | 74,304 → 73,267 |
| Q3 · Lisans maliyeti | 48,842 → 49,192 | Q7 · Uzun bekleyen gruplar | 587,521 → 630,183 |
| Q4 · İzin kullanımı | 18,295 → 18,015 | Q8 · Dövizli masraflar | 79,879 → 112,022 |

Q5’te tarih indeksi 30 Ekim ölçümünde süreyi **7,2 kat** azalttığı için kalıcı kurulumda yer alır. Q8 ise geniş bir dövizli harcama kümesini birleştirir ve toplar. O veri dağılımında aday indeks eklenince sorgu yavaşlamıştır. Bu iki sonuç, kararın filtrelenen satır oranına ve kalan toplama işine bağlı olduğunu gösterir. [4]

<hr class="newpage">

## 6. Uygulama programının tanıtımı ve örnek kullanım

### Çalışanın masrafından finans ödemesine

1. Çalışan **Yeni Talep → Masraf** ekranında fiş kalemlerini, tarih ve para birimini girer. Taslak üst kayıtla alt türü aynı işlemde oluşturur. Gönderimde gerekli fişler ve döviz kuru kontrol edilir.
2. Yetkili kişi **Onay Kutusu** üzerinden kararı verir. Uygulama bekleyen adımla talebi kilitler. Bir sonraki adım etkinleşir veya zincirin son kararı kaydedilir.
3. Finans görevlisi **Ödemeler** ekranından onaylı masrafı öder. Ödeme kaydı, talebin `FULFILLED` durumuna geçmesi ve bildirim aynı işlemde yazılır. İkinci ödeme girişimi tekillik kuralıyla engellenir. [1, 2]

<figure><img src="../ekran/04b-yeni-talep-masraf-kalem.png" alt="Masraf talebinde kategori, tarih, tutar ve para birimi alanları"><figcaption>Şekil 3. Çalışanın girdiği masraf kalemi, bağlı olduğu talep ve sıra numarasıyla saklanır.</figcaption></figure>

<figure><img src="../ekran/15-odemeler.png" alt="Finans görevlisinin ödemeler ekranı"><figcaption>Şekil 4. Finans görevlisinin ödeme işlemi TL toplamını ve onay durumunu kullanır.</figcaption></figure>

<hr class="newpage">

### Demo sırasında yürütme planının gösterilmesi

**1. Veri hacmini doğrula.** Toplu sentetik verinin yüklü olduğu demo veritabanında aşağıdaki sorguyu çalıştır. Talep ve denetim kaydının her biri için 250.000 üzerindeki satır sayısını göster. Yemek puanı sorgusu tarih penceresi kullandığı için demo gününe göre üretilmiş veri seçilir.

```sql
SELECT 'request' AS tablo, count(*) AS satir FROM request
UNION ALL
SELECT 'audit_log', count(*) FROM audit_log;
```

**2. Aynı kullanıcı, aynı sınır ve aynı sıralama ile iki plan al.** Aşağıdaki blok, psql oturumunda en çok talebi olan çalışanı seçer. İkinci ölçümde yalnız hedef indeks işlemin içinde kaldırılır. Sondaki geri alma indeksi yeniden kullanılabilir hale getirir. Depodaki demo betiğinin 11. adımı aynı sorguyu çalıştırır. Buradaki sürüm tahmini maliyetleri de ekrana basar. [4, 6]

```sql
SELECT requester_id AS calisan FROM request
GROUP BY requester_id ORDER BY count(*) DESC, requester_id LIMIT 1 \gset

EXPLAIN (ANALYZE, BUFFERS, COSTS ON)
SELECT request_id, title, status, created_at FROM request
WHERE requester_id = :calisan ORDER BY created_at DESC LIMIT 50;

BEGIN;
DROP INDEX idx_request_requester;
EXPLAIN (ANALYZE, BUFFERS, COSTS ON)
SELECT request_id, title, status, created_at FROM request
WHERE requester_id = :calisan ORDER BY created_at DESC LIMIT 50;
ROLLBACK;
```

**3. Planı yorumla.** Üstteki `Limit` düğümünde toplam tahmini maliyeti, tarama türünü, `Buffers` değerlerini ve en alttaki `Execution Time` satırını karşılaştır. Çalışana ait son 50 kaydı bulmak için indeksin sıralama adımını nasıl ortadan kaldırdığını açıkla. Kayıtlı karşılaştırma Bölüm 5.7’dedir.

**4. Analitik sorguları göster.** Proje kökünden açılmış, toplu veri veritabanına bağlı bir psql oturumunda aşağıdaki beş komut, Bölüm 5.8’deki sorguların tam metinlerini çalıştırır. Q5, tarih indisiyle ek gösterim olarak kullanılabilir. [5]

```text
\i db/queries/q1_department_spend_above_average.sql
\i db/queries/q3_top_license_cost_projects.sql
\i db/queries/q4_leave_heavy_users_cumulative.sql
\i db/queries/q7_never_rejected_slow_requests.sql
\i db/queries/q8_fx_expense_by_quarter.sql
```

<hr class="newpage">

## 7. Sonuç

WorkDesk’te bir masraf talebi, kaleminden son onayına ve ödemesine kadar aynı ilişkisel anahtarlarla izlenebilir. Kayıt bütünlüğü birincil ve yabancı anahtarlar, tekillik kuralları, dışlama kısıtları ve işlem sınırlarıyla korunur. Üç katmanlı uygulama bu modeli gerçek PostgreSQL ODBC sürücüsü üzerinden kullanır.

| Ders ölçütü | Projedeki karşılığı |
|---|---|
| Kavramsal ve mantıksal tasarım | EER uzmanlaşması, zayıf varlıklar ve nitelikli ilişkiler 41 tabloya dönüştürüldü. İki diyagram Bölüm 3 ve 4’te yer alır. |
| Ana işlem tablolarında en az 250.000 satır ve toplu yükleme | Sekiz tabloda eşik ayrı ayrı aşıldı. 4.762.559 satır `COPY FROM STDIN` yöntemiyle yüklendi. 19 bütünlük kontrolü sıfır ihlal verdi. |
| Karmaşık analitik sorgular | Sekiz sorgu ölçüldü. En az üç tablo, alt sorgu ve gruplama veya pencere işlevi kullanan beş tasarım Bölüm 5.8’de açıklandı. |
| İndeksin ölçülmesi ve gösterimi | Q5’te 21,056 ms’den 2,910 ms’ye düşüş, Q8’de 79,879 ms’den 112,022 ms’ye artış gözlendi. Canlı karşılaştırma komutları Bölüm 6’dadır. |

Süreler tek bağlantılı ölçüm ortamına ve kullanılan sentetik dağılıma aittir. Bu deney, kayıt ekleme maliyetini veya üretim ortamındaki yanıt süresini ölçmez. Sonuçların genellenebilen kısmı, aynı sorguda hangi tarama ve sıralama adımlarının değiştiğidir.

## 8. Referanslar

Proje kaynaklarının dosya yolları teslim edilen WorkDesk kaynak kodunun kök dizinine göredir. İncelenen proje sürümü `e3d4426` (2 Aralık 2026).

1. **Şema, kurallar ve normalizasyon.** `db/schema.sql`, `db/integrity.sql`, `db/functions.sql`, `db/views.sql`, `db/roles.sql`, `db/install.sh`, `docs/rapor/EMRE_NORMALIZASYON.md`. Diyagramlar: `docs/eer.png` ve `docs/sema.png`.
2. **Üç katman, ODBC ve işlem sınırları.** `backend/workdesk/db.py`, `backend/REPORT.md`, `backend/compose.yaml`. Sürücü belgeleri: [PostgreSQL Global Development Group, psqlODBC](https://odbc.postgresql.org/).
3. **Sentetik veri ve doğrulama.** `data-gen/README.md`, `data-gen/datagen/db.py`, `db/checks.sql`. 2 Aralık toplu yükleme özeti: `docs/rapor/SON_RAPOR.md`, bölüm 6.
4. **Karşılaştırmalı ölçümler ve demo.** `db/perf/RESULTS.md`, `db/perf/ANALYSIS.md`, `db/perf/run_explain.sh`, `db/indexes_analytics.sql`, `db/demo_db.sql`. Örnek plan: `docs/rapor/EMRE_BOLUMLER.md`, bölüm 7.3.
5. **Sekiz analitik sorgu ve örnek sonuçlar.** `db/queries/` altındaki Q1–Q8 SQL dosyaları. `docs/rapor/EMRE_BOLUMLER.md`, bölüm 6.
6. **PostgreSQL 16 belgeleri.** Plan düğümleri, tahmini maliyet ve gerçekleşen çalışma istatistikleri: [Using EXPLAIN](https://www.postgresql.org/docs/16/using-explain.html). Toplu istemci aktarımı: [COPY](https://www.postgresql.org/docs/16/sql-copy.html).
