# WorkDesk - Murat Yılmaz Teknik Katkı Raporu

**Öğrenci** Murat Yılmaz, 241101063<br>
**Güncelleme tarihi** 27 Kasım 2026<br>
**İncelenen main commit'i** `c60fd72`<br>
**Kapsam** Mimari, backend, ODBC ve transaction akışları, BEM Asistan, Docker ve doğrulama.

Mimari, backend ve AI bölümleri (§2–5) ortak son rapora aktarılmak üzere hazırlanmıştır.

## 1. Projenin durumu

WorkDesk, çalışanların izin, masraf, araç ve yazılım taleplerini açtığı ve
yetkili kişilerin bu talepleri karara bağladığı bir şirket içi uygulamadır.
Veritabanında 41 tablo, 12 view ve sekiz analitik sorgu bulunur. Vekâlet ve
yönetim ekranları profil, proje üyeliği ve kişisel yemek puanı okumalarıyla
birlikte `main` dalındadır.

27 Kasım güncellemesi taslak düzenlemeyi, düzeltme istemeyi, vekâlet
sonlandırmayı, onay yeniden atamayı ve karar bağlamını arayüze taşıdı.
Raporlara onay süresi ve proje lisans maliyeti eklendi.
[Değişikliklerin test raporu](../TEST_RAPORU.md)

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
[Rapor kapsamı](workdesk/main.py) · [Uygulama rolleri](../YETKILENDIRME_MODELI.md)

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
ve en fazla beş kaynak numarası döndürür. API adaylarla eşleşen kaynakları
saklar ve arayüz belge başlığı, sürümü ve alıntılanan bölümü gösterir.
Geçerli kaynak yoksa kullanıcıya kaynaklı yanıt oluşturulamadığı bildirilir.

**İş yükü ve kapsam.** Model çağrıları açık bir DB transaction'ı
tutmaz. API süreci aynı anda en fazla dört mevzuat sorusunu işler.
Asistanın erişimi yetkili menü ve mevzuat view'ları ile sohbet
kayıtlarıyla sınırlıdır. İzin, masraf ve diğer onay akışları insan
kararı ve iş kurallarıyla yürür. Küçük model, lisans onayı veya otel
gibi açık uçlu sorularda birden fazla kuralı karıştırabilir.
[Asistan uygulaması](workdesk/ai.py) · [Model testleri](../TEST_RAPORU.md)

Beş kurgusal politika `backend/examples/` dizininde tutulur. Masraf
politikası sürüm 1.1, ret veya iptalden sonra fişin yeniden kullanılmasını
açıklar ve günlük yurt dışı yemek limitini 60 EUR olarak verir. Demo PDF'i
bu beş metinden üretilir. Önceki politika sürümü demo DB'sine yüklenmişse
yeni sürüm ayrı belge olarak yüklenir ve eski sürüm DB sahibi tarafından
pasifleştirilir. [Demo mevzuatı](../output/pdf/DEMO_MEVZUAT.pdf)

## 5. Docker kurulumu ve demo hazırlığı

`python3 setup_local.py --with-models` boş yerel demo için gizli
değerler üretir, DB rollerini hazırlar, küçük seed verisini yükler ve
API'nin ODBC hazırlığını denetler. `--with-models`, modelleri
bilgisayardaki Ollama'ya indirir. `GET /health/live` API sürecini,
`GET /health/ready` sekiz havuzu ve gerekli DB nesnelerini denetler.

Mevcut DB'ler için `db/README.md` güncellemesi uygulanır. Bu adım,
fişlerin aktiflik durumunu, ilgili kısıtları, fonksiyonları, view'ları,
indeksleri ve rol izinlerini kapsar. Demo öncesinde menü ve döviz kurları
`db/demo_refresh.sql` ile yenilenir. Beş mevzuat belgesinin ve 1.1 masraf
politikasının yayındaki sürümü kontrol edilir.
[Kurulum kılavuzu](README.md) · [DB güncellemesi ve demo](../db/README.md)

## 6. Ölçümler ve doğrulama

26 Kasım'da `test/bug-duzeltmeleri` dalı izole Docker ortamında
sınandı. Aynı ağaç 27 Kasım'da `main` dalına alındı.
[Test raporu §1–2](../TEST_RAPORU.md)

| 26 Kasım kontrolü | Raporlanan sonuç |
|---|---|
| Backend ve ODBC | 150 backend testi ve 9 canlı ODBC bağlantı testi geçti. |
| SQL ve eşzamanlılık | 278 SQL kontrolü ve eşzamanlılık kontrolleri geçti. |
| Uçtan uca | Temiz ortam ve `setup_local.py` kurulumunda 47/47 canlı akış, 25/25 yeni özellik ve 72/74 sınır senaryosu. Kalan iki sınır senaryosu ürün davranışı olarak korundu. |
| Toplu veri | 4,76 milyon satırla `db/checks.sql` test raporundaki 18 kuralda sıfır ihlal bildirdi. |
| Asistan | Mevzuat sorularında ortalama 1,9 sn, doğru kaynak belge 17/17. |

Backend kurulum kılavuzu ortalama 2,4 sn ve önceki Docker CPU modeli
için yaklaşık 45 sn bildiriyor. 1,9 ve 2,4 sn, belgelerdeki ayrı
özet değerlerdir. [Kurulum ölçümü](README.md) · [Test raporu §5](../TEST_RAPORU.md)

### Yük testi

Test 10–700 sanal kullanıcıyla, her aşama 60 saniye olacak şekilde
yürütüldü. İstek üreten araç ve servisler aynı Apple M5 Pro
(15 çekirdek) makinede çalıştı. Docker'a 7,7 GB ayrıldı. Aşağıdaki p95
değeri, isteklerin %95'inin tamamlandığı süreyi gösterir.
[Test raporu §2 ve §5](../TEST_RAPORU.md)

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

### Ortam kayıtları

| Ortam | Ölçüm ve yapılandırma |
|---|---|
| 26 Kasım yük testi | Apple M5 Pro, 15 çekirdek, Docker için 7,7 GB. Yerel Ollama ve GPU üzerinde `qwen3.5:4b`. |
| 18 Kasım kişisel prova | Apple M5, 10 mantıksal çekirdek, 24 GiB RAM, macOS 27.0.1 arm64. PostgreSQL 16.15 ve pgvector 0.8.7. Docker Engine 29.4.3, Compose 5.1.4. API Python 3.12.16 ve pyodbc 5.5.0. |
| 18 Kasım asistan örneği | Önceki Docker CPU modelinde 60 EUR yanıtı, kaynağı ve sohbet geçmişi doğrulandı. |
| Sunum makinesi | Ekip demo makinesini seçtiğinde prova ortamındaki model, donanım ve sürümler kaydedilecek. |

27 Kasım inceleme düzeltmelerinden sonra 153 yerel backend testi, Ruff,
TypeScript ve Vite üretim derlemesi geçti. İzole Docker ortamındaki
PostgreSQL 16.15 ve pgvector 0.8.7 üzerinde 279 SQL, 14 eşzamanlılık,
9/9 canlı ODBC ve 47/47 HTTP kontrolü geçti. API'nin `/health/ready`
ucu HTTP 200 döndürdü. Güncellenen yerel seed veritabanı kopyasında
19 tutarlılık kuralının her biri sıfır ihlal bildirdi. Veri üreticisi
kontrolünde altı talep durumu için fiş aktifliği doğrulandı. Yük ve asistan
performans ölçümleri 26 Kasım koşusuna aittir.

## 7. Ortak rapora aktarım

Normalizasyon incelemesinde `software_product` için `product_id`
ve `(vendor, name)` ayrı aday anahtarlardır. `expense_item` anahtarı
`(request_id, item_no)` olduğundan aynı sıra numarası ayrı taleplerde
kullanılabilir. Dört alt tür tablosundaki sabit `request_type` alanı,
bileşik FK ile talep türü bütünlüğünü korur. Emre'nin tablo bazındaki
analizi bu noktaları ve izin bakiyesinin transaction tutarlılığını
birlikte ele alacak.

Mimari, backend ve asistan bölümleri ekip raporuna aktarılmaya hazırdır.
Bölüm birleştirme, Emre'nin veritabanı ve performans bölümleri, Ata'nın
arayüz ve veri üretimi bölümleri ile dersin özgün yönergesi üzerinden
yapılacak. Proje planında kod ve son rapor teslimi 3 Aralık 2026
saat 23.59 olarak kayıtlıdır. [Ekip teslim planı](../YAPILACAKLAR.md)

**Yapay zekâ kullanım beyanı.** Murat, Codex'i backend, ODBC ve
transaction kodunu inceleme ve düzenlemede, testleri yürütüp sonuçlarını
kontrol etmede ve rapor ile PDF'leri hazırlamada yardımcı olarak
kullandı. Kod ve belge değişiklikleri ekip incelemesine sunulur.
