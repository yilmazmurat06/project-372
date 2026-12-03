# WorkDesk - Murat Yılmaz Teknik Katkı Raporu

**Öğrenci** Murat Yılmaz, 241101063<br>
**Güncelleme tarihi** 2 Aralık 2026<br>
**İncelenen main commit'i** `a930564`<br>
**Kapsam** Mimari, backend, ODBC ve transaction akışları, BEM Asistan, Docker ve doğrulama.

Mimari, backend ve AI bölümleri (§2–5) [ortak son rapora](../docs/rapor/SON_RAPOR.md) aktarıldı.

## 1. Projenin durumu

WorkDesk, çalışanların izin, masraf, araç ve yazılım taleplerini açtığı ve
yetkili kişilerin bu talepleri karara bağladığı bir şirket içi uygulamadır.
Veritabanında 41 tablo, 12 view ve sekiz analitik sorgu bulunur. Vekâlet ve
yönetim ekranları profil, proje üyeliği ve kişisel yemek puanı okumalarıyla
birlikte `main` dalındadır.

27 Kasım güncellemesi taslak düzenlemeyi, düzeltme istemeyi, vekâlet
sonlandırmayı, onay yeniden atamayı ve karar bağlamını arayüze taşıdı.
Raporlara onay süresi ve proje lisans maliyeti eklendi.
[Değişikliklerin test raporu](../docs/proje/TEST_RAPORU.md)

2 Aralık güncellemesi onay kutusunun sorgusunu ve API süreç
yapılandırmasını değiştirdi. Ödeme bekleyen masraflar en yeniden
başlayarak sıralanır. Talep detayında ödeme tutarı, tarihi ve banka
referansı, karar bağlamında kullanılan kur görünür. Geçersiz durum ve
tür filtreleri 422, menüde bulunmayan yemeği puanlama 404 döndürür.
Yönetim güncellemeleri yalnız gönderilen alanları değiştirir. Yemek
takviminde alerjen filtresi ve ana sayfada son beş bildirim bulunur.
[2 Aralık değişiklikleri ve yük raporu](../docs/proje/YUK_TESTI_RAPORU.md#6-düzeltmeler)

## 2. Mimari ve ODBC veri erişimi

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
`Europe/Istanbul`'dur. [Veri erişim katmanı](workdesk/db.py) · [DB rol sözleşmesi](DB_CONTRACT.md)

JWT kimliği taşır. Aktif hesap ve güncel uygulama rolleri DB'den okunur.
Kayıt sahibi, atanmış onaycı, onay rolü ve vekâlet kapsamı API tarafından
denetlenir. Örneğin FINANCE kullanıcısı onayda `app` havuzunu,
ödeme işleminde `finance` havuzunu kullanır. Raporlarda ADMIN ve FINANCE
şirket kapsamına, DEPT_HEAD başkanı olduğu departmanlara erişir.
[Rapor kapsamı](workdesk/main.py) · [Uygulama rolleri](../docs/proje/YETKILENDIRME_MODELI.md)

Compose varsayılan olarak iki Uvicorn işçisi çalıştırır. IP başına
dakikada 20 giriş denemesi sınırı ve aynı anda dört mevzuat sorusu
sınırı her işçinin kendi sürecinde uygulanır. HTTP keep-alive süresi
30 saniyedir. Onay kutusu adaylarını kişi, rol ve vekâlet için
ayrı indeks dostu sorgu dallarından alır. Adayların güncel onay
yetkisi ayrıca denetlenir. 200 sanal kullanıcılı aynı ortamda bir
işçi 335, iki işçi 433 istek/sn verdi. Beş hesapta önceki aday
listesiyle eşleşme doğrulandı. [2 Aralık yük ölçümü](../docs/proje/YUK_TESTI_RAPORU.md)

## 3. Backend iş akışları ve transaction örnekleri

`Database.transaction()` bir havuzdan tek bağlantı alır. İlk SQL
ifadesi transaction'ı açar. İşlem tamamlandığında `commit()`, hata
durumunda `rollback()` çalışır. Bağlantı temizlenip havuza döner.
Rollback başarısız olmuşsa bağlantı kapatılır.

### Talep, onay ve kaynak etkisi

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
[İş akışları](workdesk/workflow.py) · [Bütünlük kuralları](../db/integrity.sql)

### Arayüzün kullandığı API'ler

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
mesajla gösterilir. [API kılavuzu](README.md)

## 4. BEM Asistan ve yapay zekâ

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
ve en fazla beş kaynak numarası döndürür. İstem JSON çıktısının örneğini
içerir ve model yanıtı şemayla doğrulanır. Kaynak numaraları 1'den
başlar. API adaylarla eşleşen kaynakları
saklar ve arayüz belge başlığı, sürümü ve alıntılanan bölümü gösterir.
Geçerli kaynak yoksa kullanıcıya kaynaklı yanıt oluşturulamadığı bildirilir.

**İş yükü ve kapsam.** Model çağrıları açık bir DB transaction'ı
tutmaz. Her API işçisi aynı anda en fazla dört mevzuat sorusunu işler.
Asistanın erişimi yetkili menü ve mevzuat view'ları ile sohbet
kayıtlarıyla sınırlıdır. İzin, masraf ve diğer onay akışları insan
kararı ve iş kurallarıyla yürür. Küçük model, lisans onayı veya otel
gibi açık uçlu sorularda birden fazla kuralı karıştırabilir.
[Asistan uygulaması](workdesk/ai.py) · [Model testleri](../docs/proje/TEST_RAPORU.md)

Beş kurgusal politika `backend/examples/` dizininde tutulur. Masraf
politikası sürüm 1.1, ret veya iptalden sonra fişin yeniden kullanılmasını
açıklar ve günlük yurt dışı yemek limitini 60 EUR olarak verir. Demo PDF'i
bu beş metinden üretilir. Önceki politika sürümü demo DB'sine yüklenmişse
yeni sürüm ayrı belge olarak yüklenir ve eski sürüm DB sahibi tarafından
pasifleştirilir. [Demo mevzuatı](../output/pdf/DEMO_MEVZUAT.pdf)

## 5. Docker kurulumu ve demo hazırlığı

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
[Kurulum kılavuzu](README.md) · [DB güncellemesi ve demo](../db/README.md)

## 6. Ölçümler ve doğrulama

| Kontrol | Sonuç |
|---|---|
| Backend | 154 test ve Ruff başarılı. Varsayılan koşu 9 canlı bağlantı testini atlar. |
| PostgreSQL | 279 SQL ve 14 eşzamanlılık kontrolü başarılı. |
| Canlı servis | 9/9 ODBC ve 47/47 HTTP kontrolü. |
| Arayüz | TypeScript ve Vite üretim derlemesi başarılı. |
| Fonksiyonel paket | 2 Aralık teslim doğrulamasında 289/289 kontrol başarılı. Kaynak metninin açılması ayrı sayıldı. İlk ekip koşusu 288/288. |
| Toplu veri | 4.762.559 satır ve 300.000 taleple 19 bütünlük kuralı sıfır ihlal bildirdi. |
| Yerel model | Son izole koşuda Ollama 0.40.18 ile 31/31 kontrol ve 11/11 soru geçti. 12 eşzamanlı soruda 8 kaynaklı yanıt ve 4 yoğunluk yanıtı alındı. |

[SQL koşucusu](../db/tests/run.sh) · [Canlı HTTP senaryoları](tests/live_e2e.py) · [Fonksiyonel paket ve yük testi](../docs/proje/YUK_TESTI_RAPORU.md)

### Yük testi

26 Kasım'daki ilk test 10–700 sanal kullanıcıyla, her aşama 60 saniye olacak şekilde
yürütüldü. İstek üreten araç ve servisler aynı Apple M5 Pro
(15 çekirdek) makinede çalıştı. Docker'a 7,7 GB ayrıldı. Aşağıdaki p95
değeri, isteklerin %95'inin tamamlandığı süreyi gösterir.
[Test raporu §2 ve §5](../docs/proje/TEST_RAPORU.md)

| Sanal kullanıcı | Önce istek/sn | Önce p95 | Sonra istek/sn | Sonra p95 |
|---:|---:|---:|---:|---:|
| 10 | 4,6 | 0,75 sn | 5,0 | 0,04 sn |
| 50 | 16 | 2,2 sn | 24 | 0,03 sn |
| 100 | 16 | 6,7 sn | 47 | 0,04 sn |
| 200 | - | - | 94 | 0,03 sn |
| 400 | - | - | 187 | 0,06 sn |
| 700 | - | - | 301 | 0,46 sn |

Test raporu tüm yük aşamalarını hatasız kaydetti. 700 kullanıcılık ölçüm
ikinci tur eklemelerinden önce alındı. Yemek puanı sorgusu
`idx_meal_rating_menu_dish` ile 761 ms'den 1,3 ms'ye indi.
150 eşzamanlı girişte BCrypt kontrolü havuz dışında çalışınca
diğer isteklerin süresi 5,2 sn'den 47 ms'ye düştü. 45 eşzamanlı
mevzuat sorusunda model sınırıyla diğer istekler en çok 66 ms sürdü.

2 Aralık ölçümünde iki işçi ve çok süreçli istek üreticisiyle 200
sanal kullanıcıda p95 245 ms, 400 kullanıcıda 969 ms ölçüldü.
100 kullanıcıyla 25 dakikada 451.599 istek hata kaydedilmeden
tamamlandı. İstek üreticisinin yapısı ve yığın yapılandırması ilk
testten farklıdır. [İkinci yük koşusu](../docs/proje/YUK_TESTI_RAPORU.md#5-yük-sonuçları)

### Ortam kayıtları

| Ortam | Ölçüm ve yapılandırma |
|---|---|
| 26 Kasım yük testi | Apple M5 Pro, 15 çekirdek, Docker için 7,7 GB. Yerel Ollama ve GPU üzerinde `qwen3.5:4b`. |
| 2 Aralık yük testi | Apple M5 Pro, 15 çekirdek, Docker için 7,7 GB. İki API işçisi ve ana makinede Ollama. |
| 2 Aralık kişisel doğrulama | Apple M5, 10 çekirdek, 24 GB birleşik bellek, arm64. Docker Compose 5.1.4, PostgreSQL 16.15 ve pgvector 0.8.7. İzole model tekrarında Ollama 0.40.18, Metal. |
| 18 Kasım asistan örneği | Önceki Docker CPU modelinde 60 EUR yanıtı, kaynağı ve sohbet geçmişi doğrulandı. |
| Sunum makinesi | Ekip demo makinesini seçtiğinde prova ortamındaki model, donanım ve sürümler kaydedilecek. |

27 Kasım inceleme düzeltmelerinden sonra 153 yerel backend testi, Ruff,
TypeScript ve Vite üretim derlemesi geçti. İzole Docker ortamındaki
PostgreSQL 16.15 ve pgvector 0.8.7 üzerinde 279 SQL, 14 eşzamanlılık,
9/9 canlı ODBC ve 47/47 HTTP kontrolü geçti. API'nin `/health/ready`
ucu HTTP 200 döndürdü. Güncellenen yerel seed veritabanı kopyasında
19 tutarlılık kuralının her biri sıfır ihlal bildirdi. Veri üreticisi
kontrolünde altı talep durumu için fiş aktifliği doğrulandı.

## 7. Ortak rapora aktarım

Normalizasyon incelemesinde `software_product` için `product_id`
ve `(vendor, name)` ayrı aday anahtarlardır. `expense_item` anahtarı
`(request_id, item_no)` olduğundan aynı sıra numarası ayrı taleplerde
kullanılabilir. Dört alt tür tablosundaki sabit `request_type` alanı,
bileşik FK ile talep türü bütünlüğünü korur. Tablo bazında aday
anahtarlar, koşullu bağımlılıklar ve izin bakiyesi güncellemesi
[normalizasyon analizinde](../docs/rapor/EMRE_NORMALIZASYON.md) incelendi.

Mimari, backend ve asistan bölümleri Emre'nin veritabanı ve
performans bölümleri ile Ata'nın arayüz ve veri üretimi metinleriyle
[son raporda](../docs/rapor/SON_RAPOR.md) birleştirildi. Ders
yönergesiyle birebir başlık karşılaştırması ekip teslim planında
takip ediliyor. [Ekip teslim planı](../docs/proje/YAPILACAKLAR.md)

**Yapay zekâ kullanım beyanı.** Murat, Codex'i backend, ODBC ve
transaction kodunu inceleme ve düzenlemede, testleri yürütüp sonuçlarını
kontrol etmede ve rapor ile PDF'leri hazırlamada yardımcı olarak
kullandı. Kod ve belge değişiklikleri ekip incelemesine sunulur.
