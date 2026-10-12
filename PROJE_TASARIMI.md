# Asayiş, Radar ve PTS Koordinasyon Platformu — BIL372 Proje Tasarımı

Bu belge 12 Ekim 2026 tarihinde, kullanıcının yeni kapsamı ve BIL372 rehberi doğrultusunda güncellenmiştir. Kod, SQL veya servis konfigürasyonu içermez; aşağıdaki mimari, şema ve deneyler geliştirme planıdır. Veri indirme, servis kurulumu, veritabanı oluşturma ve performans ölçümü henüz yapılmamıştır.

**Güncel karar:** Kuruma satılan bir operasyon platformu; ana veri kaynağı PostgreSQL + PostGIS; harita akışı **OSM .osm.pbf → osm2pgsql → PostGIS → Martin → MapLibre GL JS**. Olay/ihbar, ekip, kamera, kontrol noktası, radar/PTS gözlemleri ve aranma eşleşmeleri aynı ilişkisel modelde tutulur. İşlem modeli 32 tablodur; OSM içe aktarma tabloları ve sunum view'ları bu sayıya dahil değildir.

## 1. Miniworld, ürün ve kapsam

**Ürün adı önerisi:** Asayiş, Radar ve PTS Koordinasyon Platformu (ATKS).

Müşteri, sistemi satın alan kurum; günlük kullanıcılar operatör, amir, saha personeli ve analisttir. Kuruma satış B2B, kamu kurumuna satış B2G olarak adlandırılır. Rehberdeki kendi startup fikri seçeneği çerçevesinde sunulur; konu uygunluğu ara raporda açıkça belirtilir. Vatandaş portalı ürünün zorunlu parçası değildir ve bu sürümdeki hesaba/şemaya dahil edilmemiştir.

İlk teslim tek müşteri kurulumu olarak tasarlanır. `kurum`, bu kurulum içindeki polis/jandarma gibi operasyon kurumlarını ifade eder; SaaS müşterisi/tenant kimliği değildir. Çok müşterili kurulum ve müşteriler arası veri yalıtımı ayrı bir sonraki sürümdür.

**Problem:** Ayrı listelerdeki ihbar, olay, ekip görevi ve sensör gözlemleri arasında zaman ve konum ilişkisini izlemek zordur. Operatör, bir olayın ekiplerini ve çevresindeki cihazları; analist ise bir plaka gözleminin geçerli araç/aranma kayıtlarıyla ilişkisini görebilmelidir. Bu gereksinim varsayımsal miniworld'dür; gerçek kurum sistemlerinin incelendiği iddiası yoktur.

Ana akışlar:

1. İhbar → değerlendirme → olay → ekip görevi → sonuçlandırma.
2. Sentetik PTS/radar çıktısı → gözlem/ölçüm → tarihli kayıtlarla eşleştirme → insan incelemesi.
3. OSM altlığı + özel operasyon katmanları → harita → yakınlık/bölge sorgusu → yetkili detay ve düzenleme.

### 1.1. Teslim kapsamı

- Kurum, birim, kullanıcı, rol, ekip ve görev yönetimi.
- İhbar/olay akışı, olay geçmişi ve kontrol noktası planları.
- Kamera, radar ve PTS cihazları; aktiflik ve yerleşim geçmişi.
- Plaka gözlemleri, hız ölçümleri, araç/plaka geçmişi, şahıs-araç ilişkileri ve aranma eşleşmeleri.
- OSM taban haritası, özel nokta/bölge katmanları, mekânsal sorgular ve haritadan kayıt düzenleme.
- DB rolleri, transaction, view'lar, toplu sentetik veri, beş karmaşık sorgu ve Execution Plan karşılaştırmaları.

### 1.2. Sınırlar

Gerçek kamera/OCR entegrasyonu, yüz tanıma, kesintisiz canlı kişi takibi, otomatik ceza veya işlem kararı ve gerçek kurum sistemlerine bağlantı bu teslimin parçası değildir. Sensör çıktıları ve şahıs/araç kayıtları kurgusaldır. Sistem aday eşleşme gösterir; araçla ilişkili şahsın o araçta bulunduğunu ileri sürmez. Radar/PTS verisi artık kapsam içindedir; görüntü tanıma algoritması geliştirmek kapsam dışındadır.

Graph veritabanı ve embedding araması sonraki olası genişletmelerdir. Harita verisi PostGIS'te tutulur; ilk teslimde Neo4j/vektör DB ve senkronizasyon yükü yoktur.

## 2. Roller ve veri erişimi

| Rol | İşlemler | Kapsam |
|---|---|---|
| Yönetici | Tanımlar, kullanıcı/rol, cihaz ve yetki yönetimi | Kurulum içindeki tüm birimler |
| Operatör | İhbar değerlendirme, olay açma, kamera ilişkilendirme | Kendi birimi |
| Amir | Ekip atama, kontrol planı, olay kapatma | Kendi birimi |
| Saha | Ekip görevlerini görme ve ilerletme | Aktif üyesi olduğu ekibin görevleri |
| Analist | Yetkili gözlem sorgusu, aranma kaydı ve eşleşme inceleme | Kendi birimi |

Bir kullanıcı birden fazla rol alabilir. Aynı kurulumda kurumlar arası otomatik açık erişim yoktur. İlk sürümde otomatik aranma eşleştirmesi yalnız gözlem cihazının birimi ile aranma kaydının birimi aynıysa çalışır. Merkezi yönetici yönetim erişimine sahip olsa da bu durum otomatik eşleştirme kapsamını kendiliğinden genişletmez.

Saha rolü ham PTS geçmişine/şahıs tablolarına erişmez. Harita katmanının görünür olması da o katmandaki tüm detaylara izin verildiği anlamına gelmez; kayıt detayları ayrıca kontrol edilir.

## 3. Sistem mimarisi ve teknoloji kararı

Ana uygulama üç katmandır: tarayıcı, Java web sunucusu, PostgreSQL/PostGIS. Sunucu veritabanına **JDBC** ile erişir. Martin harita sunumuna yardımcı servis, osm2pgsql ise veri yükleme aracıdır. Bunların kendi PostgreSQL sürücüleri kullanması, uygulamanın JDBC gereksinimini ortadan kaldırmaz.

```mermaid
flowchart LR
    PBF["OSM .osm.pbf / bölgesel kesit"] --> IMP["osm2pgsql / flex aktarım"]
    IMP --> OSM["PostGIS: osm şeması"]
    SIM["Sentetik radar / PTS verisi"] --> API["Java API / işlem ve yetki"]
    UI["Tarayıcı / MapLibre GL JS"] -->|"HTTPS / okuma ve düzenleme"| API
    API -->|JDBC| APP["PostGIS: app şeması"]
    OSM --> PUB["map_api: seçilmiş katmanlar"]
    APP --> PUB
    UI -->|"Tile isteği"| GW["Yetki kontrolü / tile geçidi"]
    GW --> MARTIN["Martin / MVT"]
    PUB --> MARTIN
    MARTIN -->|"Vektör tile"| GW
    GW --> UI
    API -->|"Detay / sınırlı GeoJSON"| UI
```

İlk sürümde aynı PostgreSQL veritabanında ayrı şemalar kullanılır:

| Şema | Amaç | Yazma sahibi |
|---|---|---|
| app | 32 ilişkisel operasyon tablosu | Yetkili Java API / kontrollü veri yükleyici |
| osm | OSM kaynaklı yol, bina, su, yer adı vb. harita verisi | osm2pgsql içe aktarma hesabı |
| osm_import | Güncelleme seçilirse gerekli içe aktarma/ara veri yapıları | osm2pgsql |
| map_api | Harita view'ları ve tile üretim fonksiyonları | Kurulum/migration hesabı |

OSM tabloları operasyon kayıtlarının sahibi değildir. Haritadan özel nokta eklemek `app` verisini değiştirir. OSM içe aktarma tablolarına IDE'den yapılan elle düzeltmeler bir sonraki importta kaybolabilir; kalıcı uygulama verisi oraya yazılmaz. IDE inceleme/sorgulama aracıdır; iş kurallı değişiklikler uygulamadan geçer.

### 3.1. Graph ve embedding kararı

Şahıs → tarihli araç ilişkisi → plaka tahsisi → gözlem → ölçüm noktası bağlantısı FK ve JOIN ile izlenebilir. Arayüzde ilişki grafiği göstermek mümkündür. Rehberdeki normalizasyon, FK ve JOIN şartları nedeniyle ana kayıt deposu ilişkisel kalır. Çok adımlı değişken derinlikli analiz ileride ölçülmüş ihtiyaç haline gelirse graph katmanı eklenebilir; ana kaynak ve senkronizasyon kuralları o aşamada tanımlanır.

Coğrafi vektörler nokta/çizgi/poligondur. Embedding vektörleri anlamsal benzerlik içindir. İhbar metni benzerliği gelecekte gerekirse ayrıca ele alınır; harita veya kesin plaka eşleştirmesi için embedding DB önerilmez.

## 4. Harita veri hattı: OSM → osm2pgsql → PostGIS → Martin → MapLibre

### 4.1. İçe aktarma kararı

İlk demo için tek il/ilçe kesiti seçilir; tüm planet dosyasının indirilmesi hedeflenmez. `.osm.pbf`, OSM verisinin aktarım biçimidir; Martin'in ürettiği MVT tile ile aynı veri yapısı değildir. Bu projede Planetiler/MBTiles ara aşaması kullanılmaz.

osm2pgsql ile kaynak, PostgreSQL/PostGIS'e aktarılır. Flex yapılandırması yol, bina, su/yeşil alan ve yer adlarının hangi alan ve geometrilerle tutulacağını tanımlar. Çıktı tablosu adları aktarım profiline bağlıdır; otomatik olarak sabit bir şema geleceği varsayılmaz. Kaynak OSM nesne türü ve kimliği korunur; node/way/relation kimlikleri tek başına ortak bir benzersiz numara alanı gibi yorumlanmaz. [osm2pgsql kılavuzu](https://osm2pgsql.org/doc/manual.html)

Proje kararı olarak ilk aktarım anlık görüntüdür. Kaynak dosya, tarih, kesit sınırı, checksum, aktarım profili/sürümü ve süre raporlanır. Güncelleme gerekiyorsa osm2pgsql güncelleme düzeni ayrıca kurulur; tekrar importun özel uygulama verisini etkilememesi şema ayrımıyla sağlanır. OSM yüklemesi dersin 250.000 satır **sentetik işlem verisi** şartı yerine sayılmaz.

### 4.2. Martin ve MapLibre sözleşmesi

Martin, izin verilen PostgreSQL mekânsal tablolarını veya tile fonksiyonlarını kaynak olarak kullanır. Bağlantı bilgileri sunucuda kalır; tarayıcı DB parolası almaz. Bu projede `map_api` kaynakları açık listeyle yayımlanır; bütün tabloların otomatik keşifle açılması seçilmez. [Martin PostgreSQL bağlantıları](https://maplibre.org/martin/pg-connections/), [yapılandırma](https://maplibre.org/martin/config-file/)

Martin kaynak kimliğine bağlı TileJSON ve z/x/y tile uçları sunar. Tasarımsal istek biçimi `/{source_id}/{z}/{x}/{y}`'dir; uygulama geçidi bunu `/tiles/...` altında sunabilir. Gerçek adres/source ID kurulumda doğrulanır, dosya uzantısı varsayılmaz. Tile formatı ilk sürümde MVT olarak sabitlenir. [Martin API](https://maplibre.org/martin/using/)

MapLibre GL JS tarayıcıda görüntüleyen kütüphanedir. Kaynak URL'si yanında layer/source-layer adları, çizgi/dolgu/simge kuralları ve gerekli font/sprite kaynaklarını içeren stil gerekir. OSM tablolarını bağlamak hazır bir sokak haritası stilini otomatik üretmez. Seçilen basit stil, importun ürettiği katman ve alan adlarıyla eşleşecektir. [MapLibre kaynak sözleşmesi](https://maplibre.org/maplibre-style-spec/sources/)

### 4.3. Katmanlar ve düzenleme

| Katman | Kaynak | Sunum |
|---|---|---|
| Yollar, binalar, su/yeşil alanlar, yer adları | osm | Martin üzerinden altlık MVT |
| Kameralar, radar/PTS noktaları, kontrol noktaları | app + map_api | Yetkili MVT; simge ve durum etiketi |
| Olaylar ve görev bölgeleri | app + map_api | Yetkili MVT; tür/öncelik/durum filtresi |
| Seçili zaman aralığındaki gözlem yoğunluğu | app + map_api | Uzak zoomda toplulaştırılmış katman |
| Seçilen gözlemin ayrıntısı | Java API | Yetki kontrollü detay; gerekirse küçük GeoJSON |

Harita üzerinde ekle/düzenle → Java API → doğrulama/yetki/transaction → PostGIS → ilgili katmanın yenilenmesi. Martin CRUD arka ucu değildir. Tile geometrileri kırpılmış/sadeleştirilmiş olabilir; düzenleme için özgün geometri API'den alınır. Tarayıcıda görüntülenmeyen özelliğin veritabanında bulunmadığı sonucu çıkarılmaz.

Özel katman isteklerinde geçit, oturumdaki birimi kaynak/filtreye güvenilir biçimde bağlar. Kullanıcının verdiği birim parametresine güvenilmez. Martin dışarıdan doğrudan erişilebilir bırakılmaz. Özel katmanlarda ilk sürüm tercihi paylaşılan önbelleği kapatmaktır; daha sonra açılırsa cache anahtarı yetki kapsamı, filtre ve veri sürümünü içermelidir. Kaydetme sonrası yalnız DB güncellemesi yetmez; eski tile/istemci kaynağı da yenilenir. Altlık tile'ları ayrı önbelleklenebilir.

Haritada `© OpenStreetMap contributors` atfı ve kaynak bağlantısı gösterilir. [OSM kaynak/atıf bilgisi](https://www.openstreetmap.org/copyright)

## 5. PostGIS veri ve fonksiyon tasarımı

`app.konum.geom` Point, `app.bolge.geom` MultiPolygon olarak EPSG:4326 kullanır. Özgün kayıt koordinatı tek kaynaktır. MVT üretimi için EPSG:3857 dönüşümü yapılır; bu kopya kullanıcı tarafından ayrı düzenlenmez. OSM çıktı katmanlarında proje tercihi 3857'dir; uzamsal JOIN'de SRID'ler eşleştirilir. Metre cinsinden yakınlık hesabı için 4326 geometrisinin geography karşılığı veya uygun yerel projeksiyon kullanılır; derece ve Web Mercator mesafesi doğrudan doğru arazi mesafesi sayılmaz.

| Fonksiyon / işlem | Bu projedeki kullanım |
|---|---|
| ST_MakePoint + ST_SetSRID | Boylam/enlemden koordinat sistemi tanımlı nokta oluşturma; SetSRID dönüşüm yapmaz. |
| ST_Transform | 4326/3857 arasında gerçek koordinat dönüşümü. |
| ST_DWithin | Olayın 500 m çevresindeki ölçüm/kontrol noktalarını bulma; geography ile metre. |
| ST_Distance | Yakınlık filtresinden geçen sonuçların mesafesini hesaplama/sıralama. |
| ST_Covers | Sınırı da dahil ederek bölgenin içindeki olay/noktaları seçme. |
| ST_Intersects | Görüntü alanı veya bölgeyle kesişen geometrileri filtreleme. |
| ST_IsValid | Bölge poligonunun geçerliliğini kontrol etme; ayrıca boş geometri, tip ve SRID denetimi. |
| ST_TileEnvelope | z/x/y için tile sınırını elde etme. |
| ST_AsMVTGeom + ST_AsMVT | Seçilen geometrileri tile koordinatlarına hazırlayıp MVT üretme. |
| ST_SimplifyPreserveTopology | Düşük zoom sunum geometrisini sadeleştirme; özgün geometriyi değiştirmez, komşu poligonların ortak sınır uyumunu tek başına garanti etmez. |
| ST_AsGeoJSON | Küçük seçili nesneyi detay/düzenleme ekranına aktarma. |

Fonksiyon referansları: [ST_MakePoint](https://postgis.net/docs/ST_MakePoint.html), [ST_SetSRID](https://postgis.net/docs/ST_SetSRID.html), [ST_Transform](https://postgis.net/docs/ST_Transform.html), [ST_DWithin](https://postgis.net/docs/ST_DWithin.html), [ST_Distance](https://postgis.net/docs/ST_Distance.html), [ST_Covers](https://postgis.net/docs/ST_Covers.html), [ST_Intersects](https://postgis.net/docs/ST_Intersects.html), [ST_IsValid](https://postgis.net/docs/ST_IsValid.html), [ST_TileEnvelope](https://postgis.net/docs/ST_TileEnvelope.html), [ST_AsMVTGeom](https://postgis.net/docs/ST_AsMVTGeom.html), [ST_AsMVT](https://postgis.net/docs/ST_AsMVT.html), [ST_AsGeoJSON](https://postgis.net/docs/ST_AsGeoJSON.html), [ST_SimplifyPreserveTopology](https://postgis.net/docs/ST_SimplifyPreserveTopology.html).

GiST indeksleri geometry alanlarında kullanılır. Geography'ye cast edilen yakınlık sorgusu için uygun expression indeksi ayrıca değerlendirilir; geometry indeksi her farklı ifadeyi otomatik hızlandırır varsayılmaz. Tile filtrelerinde mümkün olduğunca sorgu zarfı indekslenen kolonun SRID'sine dönüştürülür. Tile buffer ve filtre zarfı uyumlu tutulur. Yol üzerinden sürüş süresi, ST_Distance ile hesaplanan kuş uçuşu mesafeden ayrı bir problemdir; rota motoru bu teslimde yoktur. [PostGIS mekânsal indeksler](https://postgis.net/workshops/postgis-intro/indexing.html)

## 6. Kavramsal EER ve şema

EER'nin üst türü `cihaz`, alt türleri `kamera`, `radar`, `pts` olur. Uzmanlaşma **tam ve örtüşen** yapıdadır: her cihaz en az bir yeteneğe sahiptir; birleşik cihaz birden fazla alt türe katılabilir. Alt tür PK'si üst türe FK olur. Yalnız FK tam katılımı garanti etmez; commit anında denetlenen bütünlük kuralı planlanır.

Diğer yapısal kısıtlar: Her kullanıcı/ekip/cihaz bir birime aittir; her olayın türü/konumu/birimi ve ilk durum geçmişi vardır. İhbarın olay bağlantısı opsiyoneldir. Olay-ekip ve olay-kamera çoka-çok ilişkidir. Cihaz-nokta, şahıs-araç ve araç-plaka ilişkileri tarihli satırlardır. Aranma kaydı tam olarak bir şahıs veya aracı hedefler (XOR); bunun alt tür tablosuna çevrilmesi yerine iki nullable FK ve açık kısıt seçilmiştir.

```mermaid
flowchart TB
    C[CIHAZ] --> S{ISA: tam / ortusen}
    S --> K[KAMERA]
    S --> R[RADAR]
    S --> P[PTS]
```

Aşağıdaki modüler ER çizimleri ilişkileri, Bölüm 7 bütün nitelik ve anahtarları tanımlar. Ayrı çizimler aynı veritabanına aittir; OSM aktarım şeması işlem modelinin EER'sine dahil değildir.

### Operasyon ve organizasyon

```mermaid
erDiagram
    KURUM {
        int kurum_id PK
        string kurum_kodu UK
    }
    BIRIM {
        int birim_id PK
        int kurum_id FK
        string birim_kodu UK
    }
    KULLANICI {
        int kullanici_id PK
        int birim_id FK
        string kullanici_adi UK
        string sicil_no UK
    }
    ROL {
        int rol_id PK
        string rol_kodu UK
    }
    KULLANICI_ROL {
        int kullanici_id PK, FK
        int rol_id PK, FK
    }
    KONUM {
        int konum_id PK
        geometry geom
    }
    EKIP {
        int ekip_id PK
        int birim_id FK
        string ekip_kodu UK
    }
    EKIP_UYELIK {
        int ekip_uyelik_id PK
        int ekip_id FK
        int kullanici_id FK
        timestamp baslangic_zamani
        timestamp bitis_zamani
    }
    OLAY_TURU {
        int olay_turu_id PK
        string tur_adi UK
    }
    IHBAR {
        int ihbar_id PK
        int birim_id FK
        int konum_id FK
        int olay_id FK
        int kaydeden_kullanici_id FK
        int degerlendiren_kullanici_id FK
        string durum
    }
    OLAY {
        int olay_id PK
        string olay_no UK
        int sorumlu_birim_id FK
        int olay_turu_id FK
        int konum_id FK
        int acan_kullanici_id FK
        string durum
    }
    OLAY_DURUM_GECMISI {
        int gecmis_id PK
        int olay_id FK
        int degistiren_kullanici_id FK
    }
    GOREVLENDIRME {
        int gorevlendirme_id PK
        int olay_id FK
        int ekip_id FK
        int atayan_kullanici_id FK
        timestamp bitis_zamani
        string durum
    }
    KONTROL_NOKTASI {
        int kontrol_noktasi_id PK
        int birim_id FK
        int konum_id FK
        string nokta_kodu UK
    }
    KONTROL_NOKTASI_GOREVI {
        int kontrol_gorevi_id PK
        int kontrol_noktasi_id FK
        int ekip_id FK
        int planlayan_kullanici_id FK
        string durum
    }
    BOLGE {
        int bolge_id PK
        int birim_id FK
        string bolge_kodu UK
        geometry geom
    }
    KURUM ||--o{ BIRIM : icerir
    BIRIM ||--o{ KULLANICI : baglidir
    KULLANICI ||--o{ KULLANICI_ROL : alir
    ROL ||--o{ KULLANICI_ROL : atanir
    BIRIM ||--o{ EKIP : yonetir
    EKIP ||--o{ EKIP_UYELIK : icerir
    KULLANICI ||--o{ EKIP_UYELIK : katilir
    BIRIM ||--o{ IHBAR : ilk_alici
    KONUM ||--o{ IHBAR : bildirilen_yer
    OLAY o|--o{ IHBAR : baglanir
    BIRIM ||--o{ OLAY : sorumlu
    OLAY_TURU ||--o{ OLAY : siniflandirir
    KONUM ||--o{ OLAY : gerceklesir
    OLAY ||--|{ OLAY_DURUM_GECMISI : izlenir
    OLAY ||--o{ GOREVLENDIRME : gerektirir
    EKIP ||--o{ GOREVLENDIRME : atanir
    BIRIM ||--o{ KONTROL_NOKTASI : yonetir
    KONUM ||--o{ KONTROL_NOKTASI : konumlanir
    KONTROL_NOKTASI ||--o{ KONTROL_NOKTASI_GOREVI : planlanir
    EKIP ||--o{ KONTROL_NOKTASI_GOREVI : katilir
    BIRIM ||--o{ BOLGE : tanimlar
```

### Cihaz, yerleşim ve gözlem

```mermaid
erDiagram
    CIHAZ {
        int cihaz_id PK
        int birim_id FK
        string cihaz_kodu UK
        string durum
    }
    KAMERA {
        int cihaz_id PK, FK
    }
    RADAR {
        int cihaz_id PK, FK
    }
    PTS {
        int cihaz_id PK, FK
    }
    OLCUM_NOKTASI {
        int olcum_noktasi_id PK
        int birim_id FK
        int konum_id FK
        string nokta_kodu UK
    }
    CIHAZ_YERLESIMI {
        int yerlesim_id PK
        int cihaz_id FK
        int olcum_noktasi_id FK
        timestamp baslangic_zamani
        timestamp bitis_zamani
    }
    GECIS_GOZLEMI {
        int gozlem_id PK
        int yerlesim_id FK
        timestamp gozlem_zamani
        string ham_plaka
        string ulke_kodu
    }
    RADAR_OLCUMU {
        int radar_olcum_id PK
        int yerlesim_id FK
        timestamp olcum_zamani
        decimal hiz_kmh
        int gozlem_id FK
    }
    OLAY_KAMERA {
        int olay_id PK, FK
        int kamera_id PK, FK
        int ekleyen_kullanici_id FK
    }
    BIRIM ||--o{ CIHAZ : yonetir
    CIHAZ ||--o| KAMERA : alt_tur
    CIHAZ ||--o| RADAR : alt_tur
    CIHAZ ||--o| PTS : alt_tur
    BIRIM ||--o{ OLCUM_NOKTASI : yonetir
    KONUM ||--o{ OLCUM_NOKTASI : konumlanir
    CIHAZ ||--o{ CIHAZ_YERLESIMI : yerlestirilir
    OLCUM_NOKTASI ||--o{ CIHAZ_YERLESIMI : barindirir
    CIHAZ_YERLESIMI ||--o{ GECIS_GOZLEMI : pts_gozlemi
    CIHAZ_YERLESIMI ||--o{ RADAR_OLCUMU : radar_olcumu
    GECIS_GOZLEMI o|--o{ RADAR_OLCUMU : dogrulanmis_bag
    OLAY ||--o{ OLAY_KAMERA : iliskilidir
    KAMERA ||--o{ OLAY_KAMERA : secilir
```

### Araç, şahıs ve aranma eşleşmesi

```mermaid
erDiagram
    ARAC {
        int arac_id PK
        string arac_kodu UK
    }
    PLAKA_TAHSISI {
        int tahsis_id PK
        int arac_id FK
        string ulke_kodu
        string normalize_plaka
        timestamp baslangic_zamani
        timestamp bitis_zamani
    }
    SAHIS {
        int sahis_id PK
        string sahis_kodu UK
    }
    SAHIS_ARAC_ILISKISI {
        int iliski_id PK
        int sahis_id FK
        int arac_id FK
        timestamp baslangic_zamani
        timestamp bitis_zamani
    }
    ARANMA_KAYDI {
        int aranma_id PK
        int birim_id FK
        int arac_id FK
        int sahis_id FK
        int olay_id FK
        timestamp baslangic_zamani
        timestamp bitis_zamani
        int acan_kullanici_id FK
    }
    ESLESME {
        int eslesme_id PK
        int gozlem_id FK
        int aranma_id FK
        int iliski_id FK
        string durum
        int inceleyen_kullanici_id FK
    }
    GOZLEM_ARAC_COZUM {
        int gozlem_id PK, FK
        int tahsis_id FK
    }
    ARAC ||--o{ PLAKA_TAHSISI : tarihli_plaka
    SAHIS ||--o{ SAHIS_ARAC_ILISKISI : baglidir
    ARAC ||--o{ SAHIS_ARAC_ILISKISI : baglidir
    BIRIM ||--o{ ARANMA_KAYDI : acar
    ARAC o|--o{ ARANMA_KAYDI : hedef_xor
    SAHIS o|--o{ ARANMA_KAYDI : hedef_xor
    OLAY o|--o{ ARANMA_KAYDI : baglam
    GECIS_GOZLEMI ||--o| GOZLEM_ARAC_COZUM : cozumlenir
    PLAKA_TAHSISI ||--o{ GOZLEM_ARAC_COZUM : dayanak
    GOZLEM_ARAC_COZUM ||--o{ ESLESME : aday_uretir
    ARANMA_KAYDI ||--o{ ESLESME : eslesir
    SAHIS_ARAC_ILISKISI o|--o{ ESLESME : sahis_dayanagi
```

Gösterim: `||` tam bir, `o|` sıfır/bir, `o{` sıfır/çok, `|{` bir/çok. Çizimlerde anahtarlar ve temel nitelikler gösterilir; bütün alanlar aşağıdadır. Aynı ad farklı modülde aynı varlıktır. Kullanıcıların kaydeden/inceleyen olarak kurduğu FK’ler okunabilirlik için sözlükte tanımlanır. Cihaz alt türlerinin birlikte tam/örtüşen olma kuralı yukarıdaki ISA çizimiyle tamamlanır.

## 7. Mantıksal şema ve veri sözlüğü

**32 uygulama tablosu.** PK birincil anahtar, FK yabancı anahtar, UQ tekil değer/aday anahtar anlamındadır. Opsiyonel denmeyen alan zorunludur. Kimlikler tamsayı, zamanlar saat dilimi farkını koruyan tarih-saat, açıklamalar metindir. Veritabanında zamanlar tutarlı tutulur; arayüz Europe/Istanbul gösterir. Aralıklar başlangıç dahil, bitiş hariçtir; boş bitiş açık uçtur. Başlangıçtan önce veya eşit bitişe izin verilmez (anlık görev bitişlerinde ayrıca belirtilen eşitlik hariç).

### 7.1. `kurum`

Polis ve jandarma gibi kurumları tutar.

| Alan | Kural / açıklama |
|---|---|
| kurum_id | PK |
| kurum_kodu | UQ; örnek: POLIS, JANDARMA |
| kurum_adi | Görünen ad |
| aktif_mi | Yeni işlemlerde kullanılabilirlik |

### 7.2. `birim`

Bir kuruma bağlı operasyonel birimi tutar. İlk sürümde alt birim hiyerarşisi yoktur.

| Alan | Kural / açıklama |
|---|---|
| birim_id | PK |
| kurum_id | FK → kurum |
| birim_kodu | UQ |
| birim_adi | Örnek: Örnek İlçe Asayiş Birimi |
| aktif_mi | Aktif/pasif |

### 7.3. `kullanici`

Sisteme giriş yapan kurum personelini tutar. Operasyon konusu şahıslar ayrı varlıklardır.

| Alan | Kural / açıklama |
|---|---|
| kullanici_id | PK |
| birim_id | FK → birim |
| kullanici_adi | UQ; giriş adı |
| sicil_no | UQ; platform genelinde kurgusal personel sicili |
| ad_soyad | Kurgusal personel adı |
| parola_ozeti | Düz metin parola tutulmaz |
| aktif_mi | Hesabın kullanılabilirliği |
| olusturulma_zamani | Tarih-saat |

Bir kullanıcı birden fazla personel rolü alabilir. İlk sürümde birim değiştirme ve vatandaş hesabı yoktur. İşlem geçmişi olan hesap pasife alınır.

### 7.4. `rol`

| Alan | Kural / açıklama |
|---|---|
| rol_id | PK |
| rol_kodu | UQ; YONETICI, OPERATOR, AMIR, SAHA, ANALIST |
| rol_adi | Arayüzde görünen ad |

### 7.5. `kullanici_rol`

| Alan | Kural / açıklama |
|---|---|
| kullanici_id | PK parçası, FK → kullanici |
| rol_id | PK parçası, FK → rol |

Birleşik PK `(kullanici_id, rol_id)` aynı rolün aynı kullanıcıya tekrar atanmasını engeller.

### 7.6. `konum`

Adres ve tek bir fiziksel noktayı temsil eder.

| Alan | Kural / açıklama |
|---|---|
| konum_id | PK |
| il | Metin |
| ilce | Metin |
| mahalle | Opsiyonel metin |
| adres_aciklamasi | Adres veya yer tarifi |
| geom | Opsiyonel geometry(Point,4326); konumun tek koordinat kaynağı |

Koordinat bilinmiyorsa ihbar/olay yalnız adresle açılabilir ve haritada gösterilmez. Ölçüm noktası ve kontrol noktasında koordinat zorunludur. Enlem/boylam ayrı güncellenebilir kolonlarda tekrar edilmez; gerektiğinde geom üzerinden türetilir. X boylam, Y enlemdir. Tarihsel cihaz yerleşimi veya gözlem tarafından kullanılan konum yerinde değiştirilmez; yeni konum kaydı oluşturulur.

### 7.7. `ekip`

| Alan | Kural / açıklama |
|---|---|
| ekip_id | PK |
| birim_id | FK → birim |
| ekip_kodu | UQ; örnek: P-01, J-01 |
| ekip_adi | Görünen ad |
| aktif_mi | Görevlendirmeye açık olup olmadığı |

### 7.8. `ekip_uyelik`

| Alan | Kural / açıklama |
|---|---|
| ekip_uyelik_id | PK |
| ekip_id | FK → ekip |
| kullanici_id | FK → kullanici |
| baslangic_zamani | Üyeliğin başlangıcı |
| bitis_zamani | Opsiyonel; boşsa üyelik sürüyor |

Bitiş varsa başlangıçtan sonra olmalıdır. Bir personel aynı anda tek ekibe üye olabilir ve ekibiyle aynı birime bağlı olmalıdır. İlk sürümde geçmişe dönük üyelik düzenleme yapılmaz. Devam eden görevi bulunan ekipte üyelik değiştirme engellenerek göreve erişim belirsizliği önlenir. Birim değişikliği işlemleri ilk sürüme dahil edilmez.

### 7.9. `olay_turu`

| Alan | Kural / açıklama |
|---|---|
| olay_turu_id | PK |
| tur_adi | UQ; örnek: Gürültü, Hırsızlık İhbarı, Trafik Güvenliği, Şüpheli Durum |
| aciklama | Opsiyonel metin |
| aktif_mi | Yeni olaylarda seçilebilirlik |

Bu değerler ders projesinin sınıflandırmasıdır; resmî suç sınıflandırması iddiası taşımaz.

### 7.10. `ihbar`

Personelin telefon, yüz yüze veya diğer kanallardan kaydettiği bildirimdir.

| Alan | Kural / açıklama |
|---|---|
| ihbar_id | PK |
| birim_id | FK → birim; ilk alıcı birim, değişmez |
| konum_id | FK → konum |
| olay_id | Opsiyonel FK → olay |
| kaydeden_kullanici_id | FK → kullanici |
| degerlendiren_kullanici_id | Opsiyonel FK → kullanici |
| kanal | TELEFON, YUZ_YUZE, DIGER |
| aciklama | İhbar metni |
| ihbar_zamani | Bildirimin alındığı tarih-saat |
| durum | BEKLIYOR, OLAYA_BAGLANDI, ISLEME_ALINMADI |
| degerlendirme_notu | Opsiyonel; işleme alınmazsa zorunlu |
| degerlendirme_zamani | Opsiyonel; değerlendirilmişse zorunlu |

OLAYA_BAGLANDI durumunda olay_id doludur, diğer durumlarda boştur. Değerlendirilmiş kayıtta değerlendiren ve zaman zorunludur. Operatör kendi biriminin olayına bağlar; yönetici yanlış birime gelen ihbarı başka birimin olayına bağlayabilir. İlk alıcı birim korunur; olayın sorumlu biriminden farklı olabilir. Bu nedenle olay_id → ihbar.birim_id bağımlılığı varsayılmaz. Değerlendirilmiş ihbarı yeniden açma ilk sürümde yoktur.

### 7.11. `olay`

| Alan | Kural / açıklama |
|---|---|
| olay_id | PK |
| olay_no | UQ; kullanıcıya gösterilen takip numarası |
| sorumlu_birim_id | FK → birim |
| olay_turu_id | FK → olay_turu |
| konum_id | FK → konum; değerlendirilmiş olay yeri |
| acan_kullanici_id | FK → kullanici |
| baslik | Kısa özet |
| aciklama | Ayrıntılı açıklama |
| oncelik | DUSUK, NORMAL, YUKSEK, ACIL |
| durum | ACIK, ISLEMDE, SONUCLANDI, IPTAL |
| acilis_zamani | Olay kaydının oluşturulması |
| kapanis_zamani | Opsiyonel; SONUCLANDI veya IPTAL durumunda zorunlu |
| sonuc_notu | Opsiyonel; SONUCLANDI veya IPTAL durumunda zorunlu |

Olayın konumu ile ilk ihbarın konumu farklı olabilir; biri bildirilen, diğeri değerlendirilmiş konumu temsil eder. Kapanış zamanı açılıştan önce olamaz. Açık/işlemde olayın kapanış alanları boş olur. Öncelik kullanıcı tarafından belirlenir; otomatik risk puanlaması yapılmaz.

### 7.12. `olay_durum_gecmisi`

| Alan | Kural / açıklama |
|---|---|
| gecmis_id | PK |
| olay_id | FK → olay |
| onceki_durum | Opsiyonel; yalnız ilk kayıtta boş |
| yeni_durum | Olay için tanımlanan durumlardan biri |
| degistiren_kullanici_id | FK → kullanici |
| degisim_zamani | Değişiklik zamanı |
| aciklama | Opsiyonel işlem notu |

Geçmiş kayıtları normal ekranlardan değiştirilmez veya silinmez. Güncel durum `olay` tablosunda, geçişler bu tabloda tutulur. Bu kontrollü tekrar, liste sorgularını basitleştirir; iki kayıt her zaman aynı transaction içinde güncellenir. Zaman eşitliğinde `gecmis_id` sıralaması kullanılır.

### 7.13. `gorevlendirme`

| Alan | Kural / açıklama |
|---|---|
| gorevlendirme_id | PK |
| olay_id | FK → olay |
| ekip_id | FK → ekip |
| atayan_kullanici_id | FK → kullanici |
| atanma_zamani | Görevin oluşturulması |
| varis_zamani | Opsiyonel; ekibin olay yerine vardığı zaman |
| bitis_zamani | Opsiyonel; tamamlanan veya iptal edilen görevde zorunlu |
| durum | ATANDI, YOLDA, OLAY_YERINDE, TAMAMLANDI, IPTAL |
| gorev_notu | Opsiyonel açıklama; iptal gerekçesi burada tutulur |

Zaman sırası atanma ≤ varış ≤ bitiş olmalıdır; varış kaydı olmayan iptal görevinde atanma ≤ bitiş yeterlidir. `OLAY_YERINDE` ve `TAMAMLANDI` için varış zorunludur. Açık görevde bitiş boştur. Aynı ekibin aynı olaya yeniden atanması geçmişte mümkündür; dolayısıyla `(olay_id, ekip_id)` tüm geçmiş için benzersiz değildir. Aynı anda yalnız bir açık olay görevi kuralı aşağıda tanımlanır.

### 7.14. `kamera`

Cihaz üst türünün görüntüleme yeteneğini temsil eden alt türüdür.

| Alan | Kural / açıklama |
|---|---|
| cihaz_id | PK ve FK → cihaz |
| gorus_acisi | Opsiyonel derece; 0’dan büyük, en fazla 360 |

Konum, birim ve çalışma durumu burada tekrarlanmaz. Konum cihaz_yerlesimi üzerinden, birim/durum cihaz üzerinden bulunur. Canlı görüntü işleme bu ders teslimine dahil değildir.

### 7.15. `olay_kamera`

| Alan | Kural / açıklama |
|---|---|
| olay_id | PK parçası, FK → olay |
| kamera_id | PK parçası, FK → kamera.cihaz_id |
| ekleyen_kullanici_id | FK → kullanici |
| eklenme_zamani | İlişki kayıt zamanı |
| iliski_notu | Kameranın olayla neden ilgili olduğu |

Birleşik PK `(olay_id, kamera_id)` aynı kameranın aynı olaya tekrar eklenmesini önler. Bu tablo görüntü kaydı veya delil dosyası içermez. Yalnız olayın sorumlu birimine ait cihazlar seçilir; birim cihaz tablosundan bulunur. Olayla ilişkili kamera seçimi, o anda cihazın çalıştığını veya görüntü bulunduğunu ispatlamaz.

### 7.16. `kontrol_noktasi`

| Alan | Kural / açıklama |
|---|---|
| kontrol_noktasi_id | PK |
| birim_id | FK → birim |
| konum_id | FK → konum |
| nokta_kodu | UQ |
| nokta_adi | Görünen ad |
| tur | SABIT, GECICI |
| aktif_mi | Yeni görev planlanabilirliği |
| aciklama | Opsiyonel metin |

Kontrol noktası fiziksel yeri temsil eder; o yerde hangi ekibin hangi saatlerde görev yaptığı ayrı tabloda tutulur. Bir noktanın aktif olması, o anda personel bulunduğu anlamına gelmez.

### 7.17. `kontrol_noktasi_gorevi`

| Alan | Kural / açıklama |
|---|---|
| kontrol_gorevi_id | PK |
| kontrol_noktasi_id | FK → kontrol_noktasi |
| ekip_id | FK → ekip |
| planlayan_kullanici_id | FK → kullanici |
| plan_baslangic | Planlanan başlangıç |
| plan_bitis | Planlanan bitiş |
| gercek_baslangic | Opsiyonel; görev başlayınca doldurulur |
| gercek_bitis | Opsiyonel; başlamış görev tamamlanınca veya iptal edilince doldurulur |
| durum | PLANLANDI, DEVAM_EDIYOR, TAMAMLANDI, IPTAL |
| gorev_notu | Opsiyonel açıklama; iptal gerekçesi burada tutulur |

Plan bitişi başlangıçtan sonra olmalıdır. DEVAM_EDIYOR durumunda gerçek başlangıç dolu, gerçek bitiş boştur. TAMAMLANDI durumunda her iki gerçek zaman doludur. Başlamadan iptal edilen görevde gerçek zamanlar boş kalır. Başladıktan sonra iptal edilirse gerçek bitiş de kaydedilir. Gerçek bitiş başlangıçtan önce olamaz.

### 7.18. `cihaz`

Kamera, radar ve PTS donanımlarının ortak envanteridir.

| Alan | Kural / açıklama |
|---|---|
| cihaz_id | PK |
| birim_id | FK → birim |
| cihaz_kodu | UQ |
| cihaz_adi | Metin |
| durum | AKTIF, ARIZALI, BAKIMDA, PASIF |
| son_durum_zamani | Durumun son güncellendiği tarih-saat |

Her cihaz en az bir alt türe katılır; birleşik cihaz aynı anda kamera, radar ve PTS olabilir. Güncel AKTIF durumu geçmişte veya şu anda kesintisiz çalışmanın kanıtı değildir. İlk sürümde durum manuel güncellenir; canlı bağlantı kontrolü yoktur.

### 7.19. `radar`

Hız ölçümü yeteneği olan cihaz alt türü.

| Alan | Kural / açıklama |
|---|---|
| cihaz_id | PK ve FK → cihaz |
| olcum_teknigi | DOPPLER, LIDAR, DIGER |

Ders kapsamı anlık hız ölçümüdür. Ortalama hız koridoru ve otomatik ceza üretimi kapsam dışıdır.

### 7.20. `pts`

Plaka okuma çıktısı üreten cihaz alt türü.

| Alan | Kural / açıklama |
|---|---|
| cihaz_id | PK ve FK → cihaz |
| okuyucu_surumu | Metin; demo veri üreticisinin sürümü de olabilir |

Gerçek OCR yazılımı geliştirilmeyecek; cihaz çıktısı sentetik veriyle temsil edilecektir.

### 7.21. `olcum_noktasi`

Cihazların yerleştirilebildiği fiziksel noktayı tanımlar.

| Alan | Kural / açıklama |
|---|---|
| olcum_noktasi_id | PK |
| birim_id | FK → birim |
| konum_id | FK → konum; geom zorunlu |
| nokta_kodu | UQ |
| nokta_adi | Metin |
| yon_aciklamasi | Opsiyonel yol/yön tarifi |
| aktif_mi | Yeni yerleşime açık mı |

Ölçüm noktası ile personelli kontrol noktası farklı kavramlardır; aynı konumu paylaşabilirler. Tarihsel yerleşimi olan noktanın konum bağlantısı değiştirilmez.

### 7.22. `cihaz_yerlesimi`

Bir cihazın belirli zaman aralığında hangi noktada bulunduğunu tutar.

| Alan | Kural / açıklama |
|---|---|
| yerlesim_id | PK |
| cihaz_id | FK → cihaz |
| olcum_noktasi_id | FK → olcum_noktasi |
| baslangic_zamani | Dahil başlangıç |
| bitis_zamani | Opsiyonel, hariç bitiş; boşsa sürüyor |

Aynı cihazın yerleşimleri zaman bakımından çakışamaz. Aynı noktada birden fazla cihaz olabilir. Cihaz taşınırsa eski yerleşim kapatılıp yenisi açılır. Gözlem zamanında geçerli yerleşim sonradan gelen kayıtlarda da korunur. Nokta ile cihaz aynı birime ait olmalıdır.

### 7.23. `gecis_gozlemi`

PTS cihazından alınmış plaka gözlemidir; doğrulanmış araç kimliği değildir.

| Alan | Kural / açıklama |
|---|---|
| gozlem_id | PK |
| yerlesim_id | FK → cihaz_yerlesimi; cihazın PTS alt türü olmalı |
| kaynak_kayit_no | Yerleşim kapsamında tekil kaynak olay kimliği |
| gozlem_zamani | Cihazdaki olay zamanı |
| alinma_zamani | Sunucunun alım zamanı |
| ham_plaka | Okuyucunun özgün çıktısı |
| ulke_kodu | Opsiyonel; belirsizse otomatik eşleşme yapılmaz |
| okuma_guveni | 0–1 arası sayısal değer |
| yon | Opsiyonel geçiş yönü |

UQ: (yerlesim_id, kaynak_kayit_no). Gözlem zamanı yerleşim aralığında bulunmalıdır. Ham kayıt değişmez; bir yanlış okuma doğrulanmış araç geçişi sayılmaz. Araç kimliği doğrudan zorunlu FK yapılmaz: hiç tanınmayan plakalar da saklanır. Normalize plaka, ham metinden ortak kuralla view/sorguda türetilir; bağımsız güncellenebilir ikinci alan değildir. Biçim normalizasyonu bulanık kimlik eşleştirmesi değildir; 0/O gibi karakterler tahminle değiştirilmez.

### 7.24. `radar_olcumu`

Radar cihazından alınan hız ölçümü.

| Alan | Kural / açıklama |
|---|---|
| radar_olcum_id | PK |
| yerlesim_id | FK → cihaz_yerlesimi; cihazın radar alt türü olmalı |
| kaynak_kayit_no | Yerleşim kapsamında tekil kaynak olay kimliği |
| olcum_zamani | Cihazdaki ölçüm zamanı |
| alinma_zamani | Sunucunun alım zamanı |
| hiz_kmh | Sıfır veya pozitif ondalıklı sayı |
| gozlem_id | Opsiyonel FK → gecis_gozlemi |
| eslestirme_dayanagi | Opsiyonel; gözlem bağlantısı varsa zorunlu |

UQ: (yerlesim_id, kaynak_kayit_no). Zaman yerleşim aralığında olmalıdır. Radar hız, PTS plaka üretir; aynı noktada yakın zamanda kayıt gelmesi tek başına aynı aracı göstermez. Bağlantı, doğrulanmış ortak geçiş kimliği veya kayıtlı inceleme gerekçesiyle kurulur. Hız limiti aşımı/ceza kararı bu tablodan otomatik türetilmez.

### 7.25. `arac`

Plakadan bağımsız araç kimliğidir.

| Alan | Kural / açıklama |
|---|---|
| arac_id | PK |
| arac_kodu | UQ; kurgusal iç kimlik |
| marka | Opsiyonel metin |
| model | Opsiyonel metin |
| renk | Opsiyonel metin |

Plaka PK değildir; araç zaman içinde farklı plaka kullanabilir. Gerçek tescil sistemi entegrasyonu varsayılmaz.

### 7.26. `plaka_tahsisi`

Plaka ile araç arasındaki tarihli bağ.

| Alan | Kural / açıklama |
|---|---|
| tahsis_id | PK |
| arac_id | FK → arac |
| ulke_kodu | Metin |
| normalize_plaka | Metin |
| baslangic_zamani | Dahil başlangıç |
| bitis_zamani | Opsiyonel, hariç bitiş |
| kaynak_aciklamasi | Bağlantının kurgusal kayıt kaynağı |

Aynı (ulke_kodu, normalize_plaka) için geçerlilik aralıkları çakışamaz. Basitleştirilmiş miniworld’de aracın aynı anda bir aktif plakası vardır. Plaka yeniden tahsis edilirse yeni satır açılır. Bilinmeyen tarih aralıklarına keyfî başlangıç verilmez; böyle bağlantılar otomatik eşleştirmeye alınmaz.

### 7.27. `sahis`

Olay/aranma incelemesindeki kişidir; uygulama kullanıcısından bağımsızdır.

| Alan | Kural / açıklama |
|---|---|
| sahis_id | PK |
| sahis_kodu | UQ; kurgusal iç kimlik |
| ad_soyad | Kurgusal ad-soyad |

Ad-soyad benzersiz değildir ve tek başına kimlik eşleştirme anahtarı olarak kullanılamaz. Gerçek kimlik numarası veya biyometrik veri gerekmez.

### 7.28. `sahis_arac_iliskisi`

Şahıs ile araç arasında kaynağı belirtilen, tarihli ilişki.

| Alan | Kural / açıklama |
|---|---|
| iliski_id | PK |
| sahis_id | FK → sahis |
| arac_id | FK → arac |
| iliski_turu | SAHIPLIK, KULLANIM, DIGER |
| baslangic_zamani | Dahil başlangıç |
| bitis_zamani | Opsiyonel, hariç bitiş |
| kaynak_aciklamasi | İlişkinin kayıt kaynağı |

UQ: (sahis_id, arac_id, iliski_turu, baslangic_zamani). Aynı üçlü için dönemler çakışmaz. Farklı şahısların aynı araçla ilişkisi olabilir. İlişki, belirli bir geçişte araçta bulunduğunu göstermez.

### 7.29. `aranma_kaydi`

Şahıs veya araç için tarihli inceleme hedefi.

| Alan | Kural / açıklama |
|---|---|
| aranma_id | PK |
| birim_id | FK → birim |
| arac_id | Opsiyonel FK → arac |
| sahis_id | Opsiyonel FK → sahis |
| olay_id | Opsiyonel FK → olay; bağlam |
| baslangic_zamani | Dahil başlangıç |
| bitis_zamani | Opsiyonel, hariç bitiş |
| kayit_zamani | Sisteme giriş zamanı |
| acan_kullanici_id | FK → kullanici |
| kapatma_notu | Opsiyonel; bitiş varsa zorunlu |

Tam olarak bir hedef doludur: arac_id XOR sahis_id. Etkinlik zamandan türetilir; ayrıca çelişebilecek aktif_mi saklanmaz. Güncel kapanış eski geçerli eşleşmeleri silmez. İlk sürümde kayıt açıldıktan sonra hedef/başlangıç değişmez; geçerlilik iptalinde bitiş eklenir. Anlık bildirim ile sonradan yapılan tarihsel tarama ayrılır.

### 7.30. `eslesme`

Bir PTS gözleminin aranma kaydıyla incelemeye sunulan bağlantısı.

| Alan | Kural / açıklama |
|---|---|
| eslesme_id | PK |
| gozlem_id | FK → gozlem_arac_cozum.gozlem_id |
| aranma_id | FK → aranma_kaydi |
| iliski_id | Opsiyonel FK → sahis_arac_iliskisi; şahıs hedefinde zorunlu |
| olusturulma_zamani | Eşleşmenin üretildiği zaman |
| kural_surumu | Eşleştirme kuralının sürümü |
| durum | ADAY, DOGRULANDI, REDDEDILDI |
| inceleyen_kullanici_id | Opsiyonel FK → kullanici |
| inceleme_zamani | Opsiyonel; karar verilmişse zorunlu |
| inceleme_notu | Opsiyonel; karar verilmişse zorunlu |

UQ: (gozlem_id, aranma_id); aynı çift için tekrar teslim mükerrer eşleşme üretmez. Kural sürümü ilk üretimden sonra değiştirilmez; yeni sürümle yeniden değerlendirme ayrı bir ileriki özelliktir. Tahsis gozlem_arac_cozum üzerinden bulunur. Araç hedefinde çözümlenen araç hedefle, şahıs hedefinde ilişki şahsı hedefle ve ilişki aracı çözümlenen araçla eşleşmelidir. Aynı şahıs/araç için birden fazla geçerli ilişki varsa kural sürümü deterministik bir dayanak seçer ve iliski_id ile saklar. Gözlem zamanı tüm ilgili geçerlilik aralıklarında olmalıdır. Şahıs ilişkili eşleşme, şahsın görüldüğü anlamına gelmez. ADAY kayıtta inceleme alanları boş; diğer durumlarda doludur.

### 7.31. `bolge`

Uygulamanın yönettiği mekânsal görev/inceleme alanıdır.

| Alan | Kural / açıklama |
|---|---|
| bolge_id | PK |
| birim_id | FK → birim |
| bolge_kodu | UQ |
| bolge_adi | Metin |
| geom | geometry(MultiPolygon,4326); boş olmayan geçerli geometri |
| aktif_mi | Aktif/pasif |

OSM idari sınırından bağımsız özel uygulama katmanıdır; bölgeler örtüşebilir. Sınır üzerinde bulunan noktaların dahil sayılması için ST_Covers kuralı seçilir. Şekli güncellemek eski birim atamalarını otomatik değiştirmez; yetki belirleme yalnız mekânsal yakınlığa bırakılmaz.

### 7.32. `gozlem_arac_cozum`

Ham plaka gözleminin tarihli araç kaydına çözümlenmesini ayrı tutar.

| Alan | Kural / açıklama |
|---|---|
| gozlem_id | PK ve FK → gecis_gozlemi |
| tahsis_id | FK → plaka_tahsisi |
| cozum_zamani | Çözümün kaydedildiği tarih-saat |
| kural_surumu | Biçim ve tarih eşleme kuralı sürümü |

Her gözlemin sıfır veya bir çözümü vardır. Ülke, normalize ham plaka ve gözlem zamanı tahsisle eşleşmelidir. Çözüm, aracın fiziksel kimliğinin kesin doğrulandığı iddiası değildir. Aynı gözlem birçok aranma kaydıyla eşleşebilir; tahsis her eşleşmede tekrarlanmaz. İlk sürümde çözüm satırı değişmez; dayanak tahsisin geçmiş aralığı daraltılarak mevcut çözüm geçersiz bırakılamaz. Yanlış okuma eşleşme incelemesinde reddedilir; çözüm düzeltme/sürüm geçmişi sonraki özelliktir.

## 8. İş akışları, durumlar ve transaction sınırları

### 8.1. İhbar, olay ve görev

İhbar BEKLIYOR → OLAYA_BAGLANDI veya ISLEME_ALINMADI olur. Operatör kendi birimindeki açık olaya bağlar veya yeni olay açar. Yönetici yanlış birime gelmiş ihbarı başka birimin açık olayına bağlayabilir. İlk alıcı birim kaydı korunur; ilk alıcı birim kendi ihbarını görür, başka birimin olay ayrıntılarını otomatik göremez. Sorumlu birim olaya bağlı ihbarları görebilir.

Olay ACIK → ISLEMDE → SONUCLANDI akışını izler; gerekçeyle ACIK → SONUCLANDI veya ACIK/ISLEMDE → IPTAL mümkündür. İlk atama olayı ISLEMDE yapar. Tüm görevler bitmeden olay sonuçlandırılmaz; görevlerin bitmesi olayı otomatik kapatmaz. Olay iptalinde açık görevler de iptal edilir. Kapalı olaya yeni ihbar/görev eklenmez; yeniden açma ilk sürümde yoktur.

Görev ATANDI → YOLDA → OLAY_YERINDE → TAMAMLANDI olur; açık durumdan gerekçeyle IPTAL mümkündür. Saha personeli ilerletir, amir atar/iptal eder. Her yeni olayın ilk durum geçmişi aynı işlemde oluşturulur; güncel olay durumu ile geçmiş birlikte güncellenir.

### 8.2. Ekip ve kontrol noktası

Pasif veya aktif üyesi olmayan ekip atanamaz. Ekip olay/kontrol noktasıyla aynı birimdedir. Bir personel aynı anda tek ekibe üyedir; devam eden görevde üyelik değiştirilmez. Ekibin en fazla bir açık olay görevi bulunur. İptal edilmemiş kontrol planları aynı ekip için çakışmaz; farklı ekipler aynı noktada birlikte görev yapabilir.

Olay görevi başlatılırken devam eden veya o anı kapsayan kontrol görevi tamamlanmalı/iptal edilmelidir. Geleceğe kontrol görevi planlanabilir; başlatma anında açık olay ve diğer kontrol görevleri tekrar denetlenir. Plan bitişi geçmiş olması görevi kendiliğinden tamamlamaz. Açık işi olan birim/ekip/nokta pasife alınmadan önce işleri kapatılır. Kullanılmış kayıtlar fiziksel silme yerine uygun pasif/iptal durumuyla korunur.

### 8.3. Gözlem alımı ve eşleştirme

1. Kaynağın radar/PTS alt türü, kimliği, kaynak olay numarası ve zaman alanları doğrulanır.
2. Gözlem/ölçüm zamanındaki yerleşim bulunur. Bulunamayan veya alt türü uyuşmayan veri kalıcı operasyon kaydına kabul edilmez; yükleme hata raporuna alınır.
3. Tekrarlanan kaynak kayıt numarası varsa mevcut kayıt döndürülür; yeni gözlem/ölçüm üretilmez. Kaynak kimliğinin yerleşim kapsamında kararlı olması veri sözleşmesidir.
4. PTS plaka metni biçimsel olarak normalize edilir. Ülke veya plaka belirsizse ya da güven eşiğinin altındaysa otomatik eşleşme oluşturulmaz; gözlem saklanır. Demo eşiği örneğin 0,90 seçilebilir; bu değer hukuki veya evrensel doğruluk standardı değildir.
5. (ülke, normalize plaka) ve **gözlem zamanı** üzerinden geçerli plaka tahsisi bulunur ve gozlem_arac_cozum kaydı oluşturulur. Mevcut tarihli tahsise bakmak yeterli değildir.
6. Aynı birimde, o anda geçerli araç aranma kaydı bulunursa doğrudan araç eşleşmesi oluşturulur. Şahıs hedefinde, o anda geçerli şahıs-araç ilişkisi de gerekir.
7. Eşleşme ADAY olarak yazılır; gözlem, aranma, tahsis, varsa ilişki ve kural sürümü tutulur. Analist DOGRULANDI veya REDDEDILDI kararını notuyla verir. Karar alanları ilk sürümde sonradan değiştirilmez; yeniden inceleme geçmişi ileriki özelliktir.

Bir plaka okuması aracın fiziksel kimliğini tek başına kanıtlamaz. Şahıs hedefli sonucun arayüz etiketi “aranan şahısla ilişkili araç gözlemi”dir; “şahıs görüldü” değildir. Okuma güveni, eşleştirme kuralı ve insan inceleme durumu farklı kavramlardır.

Geç gelen veride `gozlem_zamani` ile `alinma_zamani` ayrı tutulur. İlerideki gözlem zamanı veya aşırı saat farkı yapılandırılabilir toleransla reddedilir/incelemeye alınır. Yeni aranma kaydından sonra eski gözlemler tarih aralığıyla taranabilir; böyle sonuç “tarihsel eşleşme” diye sunulur. Gözlemden sonra açılan aranma, geçmişte olmayan aranma durumunu varmış gibi göstermez; başlangıç aralığı gerçekten o zamanı kapsamalıdır. Aranma kapatılınca önceki eşleşmeler silinmez; ekranda güncel aktiflik ayrıca gösterilir.

### 8.4. Çok tablolu atomik işlemler

| İşlem | Birlikte tamamlanacak adımlar |
|---|---|
| İhbardan olay açma | Olay + ilk geçmiş + ihbar bağlantısı ve değerlendirme |
| İlk ekip atama | Görev + olay durumu + geçmiş |
| Olay iptali | Açık görevlerin iptali + olay kapanışı + geçmiş |
| Birleşik cihaz ekleme | Cihaz üst türü + seçilen alt türler |
| Cihaz taşıma | Eski yerleşimin bitişi + yeni yerleşim; tarihsel nokta/konum değişmez |
| PTS alımı | Gözlem + varsa araç çözümü + o an bulunan aday eşleşmeler; tekrar teslimde çoğaltma yok |
| Eşleşme inceleme | Durum + inceleyen + zaman + not |

Java sunucusu aynı JDBC bağlantısında otomatik commit'i kapatır; BEGIN/COMMIT/ROLLBACK mantığı uygular. Ara adımda hata varsa bütün işlem geri alınır. Alt fonksiyonlar dış transaction'ı kendi başlarına commit etmez. Sonradan toplu tarihsel eşleştirme ayrı, tekrar çalıştırılabilir batch işlemidir.

Görevlendirme/kontrol yolları aynı ekip kaydını; cihaz taşıma aynı cihaz kaydını kilitler. İhbar değerlendirmede ihbar, olay güncellemede olay kilidi veya sürüm kontrolü vardır. Kilit sırası tutarlıdır. Çakışmazlık/tekillik gibi kritik kurallar VTYS kısıtlarıyla desteklenir; yalnız önceden yapılan SELECT'e güvenilmez. Aranma açma/kapama ile eşleştirme aynı transaction görünürlüğü ve gerekli kayıt kilitleriyle tutarlı olmalıdır; geçerli yeni kayıtlar için sonradan tarama mükerrer sonuç üretmemelidir.

## 9. Normalizasyon: 1NF, 2NF, 3NF, BCNF

Yapay PK eklemek normalizasyonu tek başına sağlamaz. Aşağıdaki aday anahtarların her biri ilişkideki diğer nitelikleri belirler. Zaman aralığı çakışmazlığı sıradan bir işlevsel bağımlılık değildir; ayrıca uygulanır.

| İlişki grubu | Aday anahtar / belirleyici |
|---|---|
| kurum, birim, ekip, olay, cihaz, olcum_noktasi, kontrol_noktasi, arac, sahis, bolge | PK ve zorunlu tekil kod/no alanı ayrı aday anahtarlardır. |
| kullanici | kullanici_id, kullanici_adi, sicil_no ayrı aday anahtarlardır. |
| rol, olay_turu | PK ve rol_kodu / tur_adi ayrı aday anahtarlardır. |
| kamera, radar, pts | cihaz_id; üst türe ait ortak alanlar tekrar edilmez. |
| kullanici_rol | (kullanici_id, rol_id); anahtar dışı alan yok. |
| olay_kamera | (olay_id, kamera_id) → ekleyen, zaman, ilişki notu. |
| gecis_gozlemi, radar_olcumu | PK ve (yerlesim_id, kaynak_kayit_no) ayrı aday anahtarlardır. |
| sahis_arac_iliskisi | iliski_id ve (sahis_id, arac_id, iliski_turu, baslangic_zamani). |
| gozlem_arac_cozum | gozlem_id → tahsis_id, çözüm zamanı ve kural sürümü. |
| eslesme | eslesme_id ve (gozlem_id, aranma_id). |
| konum, ekip_uyelik, ihbar, olay_durum_gecmisi, gorevlendirme, kontrol_noktasi_gorevi, cihaz_yerlesimi, plaka_tahsisi, aranma_kaydi | PK → diğer alanlar; zaman kurallarından türeyen ek aday anahtarlar fiziksel tasarımda açıkça korunur. |

**1NF:** Ekip üyeleri, kameralar ve şahıs-araç ilişkileri liste/metin içinde tutulmaz; ayrı satırlardır. PostGIS geometry, desteklenen tipte tek bir mekânsal niteliktir; virgülle ayrılmış cihaz listesi yerine kullanılmaz.

**2NF:** Olay-kamera ilişkisinde kamera adı/konumu veya olay başlığı saklanmaz. Bu alanlar birleşik anahtarın yalnız bir parçasına bağlı olurdu; ilişki notu bağlantının tamamına aittir.

**3NF:** Ekip içinde kurum adı, gözlem içinde cihazın birimi/nokta adresi ve eşleşme içinde araç marka/modeli tekrar edilmez. Kullanıcıya bağlı birim adı kullanıcı tablosunda bulunmaz. Gözlem yerleşime, yerleşim cihaz/noktaya bağlanır; bu zincirin ara bilgileri gözleme kopyalanmaz.

**BCNF:** Belirlenen ilişki içi bağımlılıklarda belirleyici süper anahtar olmalıdır. Örneğin cihaz adı/aktifliği radar alt türüne kopyalanırsa ortak bilgide güncelleme sorunu oluşur. Plaka → araç bağımlılığı zaman boyutundan bağımsız kabul edilmez; tarihli tahsis ayrı ilişkidir. İlk alıcı birim ile olayın sorumlu birimi farklı anlamdadır. Ad-soyad, adres metni veya plaka okuma sonucu doğal tekil kişi/araç anahtarı sayılmaz.

Kayıpsız ayrıştırma örneği: ekip/birim/kurum adlarını tek ilişkide saklamak yerine kurum, birim ve ekip tabloları ayrılır; ortak belirleyici üst ilişkinin anahtarı olur. Bağımlılıklar kendi ilişkilerinde korunur, FK üzerinden birleştirilir.

Kontrollü tekrarlar: `olay.durum` son geçmiş satırıyla; normalize gözlem plakası view/sorgu ifadesidir, bağımsız saklanan kolon değildir. Gözlem → tahsis bağımlılığı nedeniyle tahsis bilgisi eşleşmelere kopyalanmamış, gozlem_arac_cozum ilişkisine ayrılmıştır. Geometry'nin tile için dönüşmüş/sadeleştirilmiş çıktısı sunum verisidir. Bu tekrarlar belgelenir; ilişki bazında BCNF iddiası tablolar arası bakım sorunlarını ortadan kaldırmaz. Son raporda bütün tablolara ait bağımlılıklar ve varsayımlar veri sözlüğüyle birlikte sunulur.

## 10. Veritabanı kısıtları ve FK politikası

### 10.1. Kısıtlar

PK/FK/UQ, zorunlu alanlar, durum değerleri, pozitif hız, 0–1 güven, tarih sıraları ve aranma hedefi XOR veritabanında korunur. Geçerli geometri, SRID, nokta/bölge tipi ve boş geometri kısıtları tanımlanır. Kaynak kayıtlarının tekilliği ve eşleşme çiftinin tekilliği yeniden gönderimi güvenli kılar.

Yerleşim, plaka tahsisi, üyelik ve ekip planı aralıklarında ilgili çakışmazlık kuralları exclusion kısıtı veya eşdeğer güvenli transaction/kısıt düzeniyle uygulanır. Cihaz alt türünün en az bir olması, gözlem/ölçüm kaynağının doğru alt türde bulunması, eşleşmedeki tarihli bağların tutarlılığı gibi çok tablolu kurallar commit anı kısıt tetikleyicileri/denetimli rutinlerle desteklenir. Normal CHECK'in başka tabloların doğruluğunu kendiliğinden sağlayacağı varsayılmaz.

### 10.2. ON DELETE / ON UPDATE

**Bütün FK'lerde ON UPDATE RESTRICT:** Yapay kimlikler değişmez; iş kodu değişikliği PK güncellemesi gerektirmez. **Aşağıdaki istisnalar dışındaki bütün FK'lerde ON DELETE RESTRICT** uygulanır; bu kural Bölüm 7'deki her FK için geçerlidir.

| FK grubu | ON DELETE | Gerekçe |
|---|---|---|
| kamera/radar/pts.cihaz_id → cihaz | CASCADE | Silinmesine izin verilen kullanılmamış cihazın yetenek satırları temizlenir. Yerleşim/olay referansı varsa silme yine engellenir. |
| kullanici_rol.kullanici_id → kullanici | CASCADE | Silinebilen, işlem geçmişi bulunmayan hesabın izin bağları temizlenir. |
| kullanici_rol.rol_id → rol | RESTRICT | Kullanımdaki rolün sessizce kaybolması önlenir. |
| Diğer tüm FK'ler: kurum/birim, konum, olay/ihbar/görev, cihaz yerleşimi, gözlem/ölçüm, şahıs/araç/tahsis, aranma/eşleşme | RESTRICT | Operasyonel ve tarihsel bağlar korunur. |

Opsiyonel FK'lerde de otomatik SET NULL kullanılmaz. Örneğin ihbar.olay_id veya eslesme.iliski_id boşaltılırsa bağın anlamı ve durum kısıtları bozulabilir. Kullanılmış cihaz, kullanıcı, olay, tahsis ve aranma kaydı fiziksel olarak silinmez; geçerli iş akışına göre kapatılır/pasife alınır. Silme politikası hem DB hem arayüzde aynı anlamı taşır.

## 11. DB rolleri, GRANT/REVOKE ve harita erişimi

Uygulama `rol` tablosu tek başına DB güvenliği değildir. VTYS'de ayrı roller oluşturulur; web bağlantısı owner/superuser olmaz.

| DB rolü | İzinler | Sınır |
|---|---|---|
| db_owner | Şema/kısıt/rol ve migration yönetimi | Uygulama trafiğinde kullanılmaz. |
| db_admin | Tanım yönetimi ve yetkili operasyon rutinleri | Geçmişi keyfî değiştiren genel izin yok. |
| db_operator | İhbar/olay view SELECT; değerlendirme/açma rutin EXECUTE | Kullanıcı/rol ve atama yönetemez. |
| db_amir | Operasyon view SELECT; görev/plan/kapama EXECUTE | Yetki dağıtamaz. |
| db_saha | Görev view SELECT; ilerletme EXECUTE | Ham PTS ve şahıs kayıtlarına erişmez. |
| db_analist | Gözlem/aranma/eşleşme view SELECT; aranma/inceleme EXECUTE | Başka birimin kayıtları API kapsamına alınmaz. |
| db_ingest | Doğrulamalı sensör kabul rutinlerinde EXECUTE | Personel/rol/karar tablolarında doğrudan UPDATE yok. |
| db_raporlama | Sınırlı rapor view SELECT | INSERT/UPDATE/DELETE yok. |
| db_auth | Hesap doğrulama için dar rutin EXECUTE | Operasyon tablolarını okuyamaz. |
| db_osm_import | Yalnız osm/osm_import içinde gereken create/yazma | app üzerinde yazamaz. |
| db_martin | İlan edilmiş map_api view SELECT ve tile fonksiyon EXECUTE | Ham kullanıcı/şahıs/plaka/eşleşme tablolarını yayınlayamaz. |
| db_yukleme | Test verisi için geçici toplu INSERT | Demo web trafiğinde kullanılmaz; yükleme sonunda izin geri alınır. |

Şema USAGE ve gerekiyorsa sequence izinleri ayrıca verilir; genel PUBLIC/rutin izinleri gözden geçirilir. Yetkiler GRANT ile verilir, gereksiz/geçici haklar REVOKE ile kaldırılır. Privileged rutinlerde sahiplik ve nesne çözümleme yolu kontrollüdür. [PostgreSQL GRANT](https://www.postgresql.org/docs/current/sql-grant.html)

JDBC bağlantıları rol grubuna göre ayrılmış servis hesapları kullanır; etkin kullanıcı/rol/birim güvenilir sunucu oturumundan gelir. DB rolü nesne iznini, sunucu/rutinler kayıt kapsamını denetler. Bir view tek başına hangi web kullanıcısının istek yaptığını bilemez. İlk sürüm servis hesabının ele geçirilmesine karşı kişi bazlı RLS yalıtımı iddiası taşımaz.

Martin geçidi aynı kapsam kuralını uygular. Kaynak listesi ve feature alanları sınırlıdır; arayüzde gizlemek veriyi tile'dan çıkarmaz. İsim, plaka ve iç inceleme notu genel altlık tile'ına yazılmaz; gereken ayrıntı yetkili API çağrısındadır. Tile önbelleği başka birime veri taşımamalıdır.

Demo: db_raporlama ile UPDATE reddi, db_saha ile ham gözlem okuma reddi, REVOKE sonrasında iznin kalkması, yetkisiz tile/ID isteğinin reddi gösterilir.

## 12. Menü, ekran ve servis işlevleri

| Menü | Ekran/işlem |
|---|---|
| Giriş ve ana panel | Yetkili birim özetleri, açık olay, bekleyen ihbar ve aday eşleşme sayıları |
| Harita | OSM altlığı, katman aç/kapat, zaman filtresi, alan seçimi, mesafe sorgusu, kayıt detayı |
| İhbar/Olay | Liste, değerlendirme, ekip/kamera bağlama, zaman çizelgesi, sonuçlandırma |
| Ekip/Görevlerim | Üyelik, atama, görev ilerletme ve geçmiş |
| Kontrol noktaları | Yer, aktiflik ve ekip zaman planı |
| Cihazlar | Kamera/radar/PTS yetenekleri, durum, nokta ve yerleşim geçmişi |
| Gözlemler/Ölçümler | Kaynak, zaman, plaka/güven/hız filtresi; radar–PTS bağlantısı |
| Araç/Şahıs | Ayrı kimlik kayıtları, plaka geçmişi ve tarihli ilişkiler |
| Aranma/Eşleşmeler | Hedef ve geçerlilik, adaylar, bağlantı gerekçesi, inceleme kararı |
| Raporlar | Analitik sorgular ve yetkili özetler |
| Yönetim | Kurum, birim, kullanıcı, rol, olay türü ve bölge tanımları |

Liste sorguları sayfalıdır. Haritada görünür alan ve tarih aralığı sorguya gönderilir; milyonlarca gözlem tarayıcıya tek seferde yüklenmez. Durumlar renk yanında metinle gösterilir. Nokta tıklanınca benzersiz nesne kimliği üzerinden yetkili detay alınır. Harita düzenleme özgün geometri ve kayıt sürümüyle çalışır; başka kullanıcının güncellemesi sessizce ezilmez.

Sunucu işlevleri oturum, tanım yönetimi, olay akışı, görev akışı, sensör kabulü, aranma/eşleşme, mekânsal sorgu ve rapor olarak ayrılır. Kritik işlemler genel “bütün alanları güncelle” yerine kendi kurallı işlemidir. İlk teslimde vatandaş kayıt/giriş ekranı bulunmaz.

## 13. View'lar ve harita sunum katmanı

| View / fonksiyon grubu | Kaynak ve çıktı |
|---|---|
| v_acik_olaylar | Olay + tür + birim + konum; liste/harita özeti |
| v_ekip_gorevleri | Görevlendirme + ekip + olay; görev özeti |
| v_cihaz_guncel_yerlesim | Cihaz + o anda geçerli yerleşim + nokta + konum; yetenekler ayrı veya ön toplamayla |
| v_aktif_radar_pts_noktalari | Güncel yerleşim + AKTIF cihaz + radar/PTS alt türü; birleşik cihazın JOIN nedeniyle iki kez sayılması önlenir. Aktif envanter durumudur, canlı bağlantı kanıtı değildir. |
| v_gozlem_detay | Gözlem + yerleşim + cihaz + nokta; cihazın bugünkü konumuna taşınmaz |
| v_eslesme_inceleme | Eşleşme + aranma + gözlem + gözlem çözümü + tahsis + isteğe bağlı şahıs-araç ilişkisi |
| v_kontrol_plani | Kontrol görevi + nokta + ekip + birim |
| map_api altlık kaynakları | OSM yollar/binalar/su/yer adları; yalnız stilin istediği alanlar |
| map_api özel tile fonksiyonları | Yetkili birim, zaman, zoom ve görünür alan için operasyon geometrileri |

Normal view sonuç saklamaz; kullanılması kendiliğinden performans artışı değildir. Yoğunluk özetleri ileride materialized view olursa yenileme sıklığı ve gecikme açıkça belirtilir. İlk sürümde düşük zoom için sorgu sırasında kontrollü toplama seçilir. OSM kaynak profili değişirse MapLibre layer sözleşmesi birlikte güncellenir.

## 14. Sentetik veri ve toplu yükleme

Küçük işlevsel set: 2 kurum, 4 birim, 12 kullanıcı, 4 ekip, 6 olay türü, 12 cihaz (en az bir birleşik radar+PTS), 8 ölçüm noktası, 4 kontrol noktası, 20 ihbar, 12 olay, örnek araç/şahıs/aranma ve zaman sınırı senaryoları. Bu set performans şartını karşılamaz.

| Büyük veri tablosu | Hedef satır |
|---|---:|
| olay | 250.000 |
| ihbar | 500.000 |
| gorevlendirme | 400.000 |
| olay_durum_gecmisi | En az 750.000; durum zincirlerine göre |
| kontrol_noktasi_gorevi | 250.000 |
| gecis_gozlemi | 2.000.000 |
| radar_olcumu | 500.000 |
| eslesme | 250.000; yalnız geçerli eşleşmeler üretilerek |
| Diğer ana veri/ilişki tabloları | Senaryonun gerektirdiği kadar; örneğin 120 birim, 1.000 ekip, 4.000 kullanıcı, 5.000 cihaz |

250.000 şartını yalnız toplamda veya OSM yol satırlarıyla karşılamak yerine ana işlem tablolarında ayrı ayrı sağlamak seçilmiştir. Eşleşme oranı gerçek dünyaya ait istatistik olarak sunulmaz; sentetik senaryo hedefidir. Anlamsız eşleşmeler ekleyerek tablo doldurulmaz.

Üretici sabit tohum, kurgusal kimlikler ve yaklaşık iki yıllık tarih aralığı kullanır. Birim, saat, konum, tür ve durum dağılımları eşit değildir. Zaman aralıkları cihaz/ekip/plaka kısıtlarına uyar; açık görev sayısı uygun ekip sayısını aşmaz. Plaka yeniden tahsisi, geç gelen gözlem, düşük güven, bilinmeyen ülke, başarısız eşleşme ve yinelenen kaynak numarası örnekleri ayrı hazırlanır. Son ikisi kısıtları ihlal eden kalıcı veri olarak yüklenmez; reddetme/tekrar işleme testidir.

Yükleme sırası: tanımlar/konum → birim/kullanıcı → ekip/üyelik → cihaz ve alt türler/noktalar/yerleşimler → araç/şahıs/tahsis/ilişkiler → olay ve ilk geçmiş → ihbar/görev/kontrol planı → aranma → gözlem/ölçüm → gözlem çözümü → eşleşme. Birlikte zorunlu kayıtlar aynı transaction'da tamamlanır. Sentetik üretici alt tür ve zaman kurallarını korumalıdır.

PostgreSQL COPY veya JDBC batch kullanılır; satır başına COMMIT/bağlantı açılmaz. İlk parti hedefi 5.000–10.000 mantıksal kayıttır, ortam ölçümüne göre ayarlanır. Başarısız parti geri alınır, kararlı kimliklerle tekrar yüklenir. PK/UQ ve bütünlük kuralları kalıcı kaldırılmaz; performans indeksleri sonradan eklenebilir. [COPY belgesi](https://www.postgresql.org/docs/current/sql-copy.html)

Yükleme sonunda sayılar, yetim FK, yinelenen kod, dönem çakışması, eşleşme hedef/tarih tutarlılığı, geometri/SRID ve olay-geçmiş uyumu denetlenir. İstatistikler güncellenir. Tohum, tarih aralığı, dosya boyutu, batch boyutu, süre, satır/saniye, hata/tekrar sayısı ve DB/indeks boyutu raporlanır. OSM import süreleri ayrı ölçülür.

## 15. En az beş karmaşık analitik sorgu

A1–A5'in **her biri** en az üç tablo JOIN, bir gerçek alt sorgu ve GROUP BY/HAVING veya pencere fonksiyonu içerecektir. SQL henüz yazılmadı; aşağıdaki sözleşmeler sorgu tasarımıdır. A6 ek radar analizidir.

| Kod / soru | JOIN tabloları | Alt sorgu | Toplama/pencere ve çıktı |
|---|---|---|---|
| A1 — Olay yoğunluğu hangi birimlerde yüksek? | olay + birim + kurum + olay_turu | Seçili tarih/türde birim olay adetlerinin ortalaması | GROUP BY birim; HAVING ortalamanın üstü; adet ve ortalama |
| A2 — Ekiplerin varış süreleri nasıl sıralanıyor? | gorevlendirme + ekip + birim + olay | En az 20 geçerli varış kaydı olan ekipler | Ekip bazında ortalama; birim içinde DENSE_RANK; iptal/varışsızlar dışarıda |
| A3 — Hangi noktalarda kayıtlı araç gözlemleri yoğun? | gecis_gozlemi + cihaz_yerlesimi + olcum_noktasi + plaka_tahsisi + arac | Seçili aralıkta nokta başına çözümlenmiş gözlem sayılarının ortalaması | Tarihli tahsis JOIN'i; nokta bazında GROUP BY/HAVING; ham toplam, çözümlenmiş ve farklı araç adetleri ayrı tanımlanır |
| A4 — Aday eşleşmelerin inceleme sonuçları nasıl değişiyor? | eslesme + aranma_kaydi + gecis_gozlemi + cihaz_yerlesimi + cihaz + birim | En az 20 incelenmiş eşleşmesi olan birimleri seçme | Birim/kural sürümü bazında GROUP BY; doğrulanan/red/bekleyen adetleri ve incelenenler içindeki oran |
| A5 — Seçili bölgedeki ölçüm noktalarının gözlem yoğunluğu nedir? | bolge + konum + olcum_noktasi + cihaz_yerlesimi + gecis_gozlemi | Bölge içindeki nokta başına gözlem sayılarının ortalaması | ST_Covers ile mekânsal filtre; GROUP BY/HAVING ve yoğunluğa göre sıralama |
| A6 — Radar hız dağılımı nokta/ay bazında nasıl değişiyor? | radar_olcumu + cihaz_yerlesimi + olcum_noktasi + cihaz | En az 100 ölçümü olan noktalar | Aylık ortalama/ölçüm adedi; LAG ile önceki veri ayı farkı; ceza kararı çıkarılmaz |

A1 karşılaştırması seçili kapsamda olayı bulunan birimlerdir. A3'te ülke/plaka ve zaman aralığına uyan tekil tahsis kullanılır; tanınmayan plaka da ham toplamda kalacaksa LEFT JOIN yapılır ve çözümlenmiş alt kümenin ortalaması ayrı hesaplanır. A4'te payda yalnız DOGRULANDI + REDDEDILDI'dir; bekleyenler doğrulama oranını düşürmek için paydaya eklenmez. A5 seçilmiş tek bölge içinde hesaplanır; örtüşen bölgeler karşılaştırılırsa sayılar toplanıp tekil genel toplam diye sunulmaz. A6'da eksik aylar doldurulmadığında LAG önceki mevcut veri ayıdır.

Birden fazla bire-çok tablo bağlanırken satır çoğalması kontrol edilir: ön toplama, EXISTS veya gerekçeli farklı kimlik sayımı kullanılır. Sonuçlar önce küçük sette elle doğrulanır. Büyük sette indeks öncesi/sonrası aynı parametrelerle aynı sonucu vermelidir.

Ek işlevsel mekânsal sorgular: olayın 500 m çevresindeki aktif radar/PTS noktaları; harita görünür alanındaki açık olaylar; olay zamanında seçili noktada bulunan cihazlar. Bunlar A1–A5 koşulunu tek başına karşılamaz, ayrı demo örnekleridir.

## 16. İndeksler ve Execution Plan deneyi

| Hedef | Başlangıç indeks adayı |
|---|---|
| Birim/durum/tarih olay listesi | olay(sorumlu_birim_id, durum, acilis_zamani) |
| Tür/tarih analizi | olay(olay_turu_id, acilis_zamani) |
| İhbar ilişkisi ve kuyruk | ihbar(olay_id), ihbar(birim_id, durum, ihbar_zamani) |
| Ekip/görev | gorevlendirme(ekip_id, atanma_zamani), gorevlendirme(olay_id, durum) |
| Geçmiş | olay_durum_gecmisi(olay_id, degisim_zamani) |
| Yerleşimden gözlem | gecis_gozlemi(yerlesim_id, gozlem_zamani) |
| Plakadan tarihli gözlem | Gözlem üzerinde ülke + ham plakanın normalize ifadesi + gözlem zamanı; expression indeksi |
| Tahsis bulma | plaka_tahsisi(ulke_kodu, normalize_plaka, baslangic_zamani); çakışmazlık indeksiyle birlikte değerlendirilir |
| Eşleşme kuyruğu | eslesme(durum, olusturulma_zamani), eslesme(aranma_id) |
| Radar raporu | radar_olcumu(yerlesim_id, olcum_zamani) |
| Nokta/bölge/tile sorguları | konum.geom, bolge.geom ve sunulan OSM geometri kolonlarında GiST |
| Metre tabanlı yakınlık | Sorgu ifadesiyle uyumlu geography expression GiST indeksi |

Her FK için otomatik olarak uygun indeks bulunduğu varsayılmaz. Kompozit indekslerin kolon sırası gerçek filtrelere göre seçilir; liste indeksleri bütün analitik sorguları hızlandırmayabilir.

Deney iki durumda aynı veriyle yapılır: A'da PK/UQ ve bütünlük için gereken indeksler vardır, aday performans indeksleri yoktur; B'de seçilmiş adaylar eklenir. Çakışmazlık sağlayan exclusion indeksleri A'da da korunur. “İndekssiz” bütünlüğün kaldırılması değildir.

1. Veri doğrulanır, planlayıcı istatistikleri güncellenir; donanım/VTYS/sürümler kaydedilir.
2. A1–A5 için dar ve geniş aralık parametreleri sabitlenir; Execution Plan alınır.
3. EXPLAIN (ANALYZE, BUFFERS) ile tahminî maliyet/satırlar, gerçek satırlar, tarama/JOIN türleri, süre ve buffer hit/read kaydedilir.
4. İndeks eklenir; aynı sorgu/parametre/ortamla tekrar ölçülür. Sonuç eşitliği kontrol edilir.
5. İlk çalışma ayrı tutulur; ısınmadan sonra en az beş ölçümün medyanı raporlanır. Önbellek sıfırlanmadıysa “soğuk önbellek” denmez.
6. İndeks boyutu/oluşturma süresi ve batch yazmaya etkisi değerlendirilir. Geniş veri aralığında sıralı tarama seçilmesi hata sayılmaz.

Maliyet milisaniye değil planlayıcı tahminidir; ANALYZE sorguyu gerçekten yürütür. [PostgreSQL EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)

Harita deneyi ayrıca yapılır: belirli bir z/x/y ve filtre seti için SQL planı ile uçtan uca tile yanıt süresi/byte boyutu ayrı ölçülür. Martin/HTTP cache isabeti DB indeks kazancı diye sunulmaz. Soğuk/ılık tile cache durumu belirtilir. Küçük zoom yoğun geometriler toplulaştırılır/sadeleştirilir; özgün operasyon geometrileri korunur. Büyük gözlem tablosunda tarih bölümleme başlangıç zorunluluğu değildir; ölçüm gerekçe gösterirse eklenir.

Rapor şablonu: sorgu kodu, parametre, sonuç adedi, indeks kümesi, tahminî maliyet/satır, gerçek satır, tarama/JOIN yöntemi, medyan süre, buffer değerleri, indeks boyutu. Henüz hiçbir hızlanma oranı ölçülmedi.

## 17. Kabul ölçütleri ve demo senaryoları

| Deneme | Beklenen sonuç |
|---|---|
| Aynı cihaz koduyla ikinci kayıt | UQ reddi |
| Alt türsüz cihaz kaydı | Commit anında kısıt reddi |
| Kamera-only cihazdan PTS gözlemi | Kaynak alt türü doğrulaması reddeder |
| Aynı cihazın çakışan yerleşimleri | Kısıt/transaction reddi |
| Cihaz taşındıktan sonra eski gözlemi gösterme | Eski nokta/konum korunur |
| Aynı kaynak gözlemini iki kez gönderme | Bir gözlem ve çift başına en fazla bir eşleşme |
| Bir plaka iki araca farklı tarihlerde tahsisli | Gözlem tarihindeki araç seçilir |
| Aynı plakanın çakışan tahsisleri | Reddedilir |
| Aranma başlamadan önceki gözlem | O aralıkla eşleşmez |
| Düşük güven/bilinmeyen ülke | Kayıt saklanır; otomatik aday üretmez |
| Şahısla ilişkili aracın gözlemi | “İlişkili araç” olarak sunulur; şahsın görüldüğü söylenmez |
| Aynı ekibe eşzamanlı iki olay atama | Yalnız biri başarılı |
| Çok tablolu işlemin ortasında hata | ROLLBACK; kısmi kayıt yok |
| Yanlış SRID/geçersiz bölge/boş geometri | Doğrulama reddi; hata açıklanır |
| Bölge sınırındaki nokta | ST_Covers kararıyla dahil |
| Başka birimin tile/nesne ID'sini isteme | Geçit/API reddi; cache başka kapsam döndürmez |
| Haritadan özel nokta düzenleme | app güncellenir, OSM değişmez; katman yenilenir |
| Yeniden OSM importu | app kayıtları ve tarihsel bağlar korunur |
| db_raporlama ile UPDATE | VTYS reddi |
| İndeks öncesi/sonrası A1–A5 | Sonuç aynı, ölçüm tabloları karşılaştırılabilir |

**Demo hikâyesi:** Seçili şehrin OSM altlığı açılır → bir ölçüm noktası ve birleşik radar/PTS cihazı gösterilir → kurgusal araç, plaka tahsisi ve aranma kaydı açılır → örnek gözlem gelir → aday eşleşmenin tarihli bağlantıları gösterilir → analist inceleme yapar → olay/ekip akışı yürütülür → cihaz taşınıp eski gözlemin konumunun değişmediği gösterilir → büyük veri sayıları ve beş sorgunun planları sunulur. Bir rollback ve bir yetki reddi ayrıca gösterilir.

## 18. Geliştirme sırası, ekip ve teslimler

### 18.1. Aşamalar

1. Miniworld, bu şema, EER kısıtları ve ekranların ortak incelemesi.
2. PostgreSQL/PostGIS, kurum/rol/konum ve küçük veri; JDBC bağlantısı.
3. İhbar/olay/ekip akışı ve transaction/DB rol testleri.
4. Cihaz/yerleşim, araç/plaka, gözlem/aranma/eşleşme akışı.
5. Bölgesel OSM importu, basit altlık stili, Martin, özel katmanlar ve harita düzenleme.
6. Sentetik büyük veri, analitik sorgular, indeks/mekânsal performans deneyleri ve rapor.

Bu, önceki 19 tabloluk taslaktan daha geniş bir teslimdir. Harita, PTS eşleşmesi ve dersin teknik şartları önceliklidir; canlı donanım entegrasyonu, graph DB, rota motoru, vatandaş portalı ve çok müşterili SaaS ertelenmiştir. 32 tablonun çoğu küçük tanım/ilişki tablolarıdır; ekranlar modül bazında birleştirilir, her tablo için ayrı menü açılmaz.

### 18.2. Ara rapor — 19 Ekim 2026, 23:59

Grup üyeleri, proje konusu ve domain, gereksinimler, EER/ilişkisel şema, tablo/anahtar/kısıtlar, normalizasyon, menüler/fonksiyonlar ve mimari sunulur. O ana kadarki elektronik tasarım/uyarlama kopyaları eklenir. Bu belge temel kaynaktır; üye isimleri henüz verilmediği için uydurulmadı. Diyagramlar rapora okunabilir ölçekte aktarılır; dersin EER çizim notasyonuna göre biçimlendirilir.

### 18.3. Son rapor — 3 Aralık 2026, 23:59

Rehber sırası korunur: gerçek dünya problemi; gereksinimler; EER; mantıksal şema/normalizasyon; uyarlama; uygulama tanıtımı; sonuç; referanslar. Uyarlamada şunlar yer alır:

- İşletim sistemi, CPU/RAM/disk, Java/JDBC/PostgreSQL/PostGIS/osm2pgsql/Martin/MapLibre sürümleri ve çalışma ortamı.
- Tablo/kısıt/FK davranışları, view'lar, DB rolleri ve GRANT/REVOKE kanıtları.
- OSM kaynak tarihi ve aktarım profili; sentetik veri üretimi ve bulk/batch ölçümleri ayrı ayrı.
- Transaction/rollback, beş karmaşık sorgu, indeks ve Execution Plan karşılaştırmaları.
- Harita veri/stil/katman sözleşmesi, PostGIS fonksiyonları, uygulama ekranları ve demo.
- Tasarım, ileride yazılacak SQL, veri üretimi ve uygulama dosyalarının elektronik kopyaları.

### 18.4. Takvim ve katkı

| Tarih | Hedef |
|---|---|
| 12–15 Ekim | Ekip/konu, kapsam ve şema kararı |
| 16–18 Ekim | EER, normalizasyon, menüler ve ara rapor kontrolü |
| 19 Ekim | Ara teslim |
| 20 Ekim–1 Kasım | Veritabanı, güvenlik, JDBC ve ana iş akışı |
| 2–15 Kasım | Radar/PTS ve harita uçtan uca senaryosu |
| 16–23 Kasım | Sentetik büyük veri, toplu yükleme ve sorgular |
| 24–29 Kasım | İndeks/PostGIS/tile performansı, yetki ve rollback testleri |
| 30 Kasım–2 Aralık | Son rapor ve demo provası |
| 3 Aralık | Son teslim |

Saatler Europe/Istanbul'dur. Rehbere göre grup 2–3 kişi, tercihen 3 kişidir. Her aşamada yürütücü/inceleyen/test-rapor sorumlusu dönüşür; her üye tasarım, DB, uygulama ve deneylere katkı verir. Katkı günlüğü tutulur; tek kişinin yalnız arayüze ayrılması önerilmez.

## 19. Rehber uygunluğu ve mevcut durum

| Gereksinim | Karşılık | Durum |
|---|---|---|
| Startup miniworld | Kuruma satılan operasyon platformu | Kullanıcı kapsamı esas alındı; ders sunumunda kurum müşteri modeli doğru adlandırılacak |
| 2–3 kişilik ekip/eşit katkı | Bölüm 18 | Üye isimleri bekleniyor |
| Gereksinim analizi | Bölüm 1–5, 8, 12 | Tasarım hazır |
| EER/kardinalite/katılım | Bölüm 6–7 | Cihaz uzmanlaşması ve şema hazır |
| 1NF–BCNF | Bölüm 9 | Anahtar/bağımlılık analizi hazır |
| Tablo/FK silme-güncelleme | Bölüm 7, 10 | Tasarım hazır; SQL yok |
| DB rolü/GRANT/REVOKE | Bölüm 11 | Matris hazır; uygulanmadı |
| Üç katman ve JDBC | Bölüm 3 | Mimari hazır; kod yok |
| Transaction | Bölüm 8 | İşlem sınırları hazır; çalıştırılmadı |
| View'lar | Bölüm 13 | Tasarlandı; oluşturulmadı |
| 250.000+ sentetik işlem/bulk | Bölüm 14 | Hedef hazır; yüklenmedi |
| Beş non-trivial sorgu | Bölüm 15 | Sözleşmeler hazır; SQL yok |
| Execution Plan/indeks | Bölüm 16 | Deney hazır; ölçüm yok |
| OSM/PostGIS/Martin/MapLibre | Bölüm 3–5 | Kullanıcı tercihiyle tasarlandı; kurulum yok |
| Ara/son teslim | Bölüm 18 | İçerik/takvim hazır; teslim edilmedi |

## 20. Açık tasarım kararları

- Grup üye bilgileri ve hocanın startup domain sunumuna ilişkin geri bildirimi.
- İlk harita kesiti: hangi il/ilçe? Veri aktarımı seçilen bölgeyle sınırlandırılacak.
- Kurulacak kesin yazılım sürümleri ve demo donanımı; sürüm bazlı ayarlar kurulumda doğrulanacak.
- Varsayılan gözlem zaman filtresi, demo güven eşiği ve özel katman yenileme süresi.

Bunlar mevcut tasarımın hazırlanmasına engel değildir. Ek donanım veya servis satın alma varsayımı yapılmamıştır.

## 21. Referanslar

- Kullanıcının paylaştığı **BIL372 Veritabanı Sistemleri Proje Rehberi**: teslim ve teknik koşulların birincil kaynağı.
- Kullanıcının OSM → osm2pgsql → PostGIS → Martin → MapLibre önerisi: seçilen harita mimarisinin girdisi.
- [osm2pgsql Manual](https://osm2pgsql.org/doc/manual.html): import ve flex yaklaşımı.
- [Martin PostgreSQL Connections](https://maplibre.org/martin/pg-connections/), [Configuration](https://maplibre.org/martin/config-file/), [API Endpoints](https://maplibre.org/martin/using/): kaynak/servis sözleşmesi.
- [MapLibre Style Sources](https://maplibre.org/maplibre-style-spec/sources/): tile kaynağı ve stil ilişkisi.
- Bölüm 5'te bağlantılı PostGIS fonksiyon belgeleri: koordinat, mekânsal sorgu ve MVT işlemleri.
- [OSM Copyright / Attribution](https://www.openstreetmap.org/copyright): kaynak atfı.
- [PostgreSQL GRANT](https://www.postgresql.org/docs/current/sql-grant.html), [COPY](https://www.postgresql.org/docs/current/sql-copy.html), [EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): izin, toplu aktarım ve performans.
- [PostgreSQL JDBC](https://jdbc.postgresql.org/documentation/use/): uygulama bağlantısı.

Kaynaklar tasarım için incelenmiştir; kurulmuş sistem veya ölçülmüş sonuç kanıtı değildir. Son raporda gerçek kullanılan sürümler ve erişim tarihleri sabitlenecektir.
