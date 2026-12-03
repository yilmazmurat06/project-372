# WorkDesk ekip görev durumu

**26 Kasım güncellemesi.** Aşağıdaki 18 Kasım tablosundaki Ata'ya ait vekâlet, yönetim ve API bağlama
işleri `main`'dedir. Test turunda bulunan hatalar ve eksiklerin düzeltmeleri 27 Kasım'da `main`'e alındı;
ayrıntı [test raporunda](TEST_RAPORU.md), güncel görevler [yapılacaklar listesinde](YAPILACAKLAR.md). Rapor, ekran
görüntüleri ve demo provası hâlâ açıktır.

**18 Kasım 2026.** Yerel `main` ve `origin/main` aynı commit'teydi (`76bf0ac`). GitHub'da açık issue bulunmuyordu. Aşağıdaki durum, bu commit ve `codex/murat-backend-teslim` dalındaki değişiklikler için geçerlidir.

## Murat Yılmaz

**2 Aralık güncellemesi.** Ata'nın alerjen filtresi ve bildirim kartı, Emre'nin backend ve SQL değişiklikleri incelendi. Virgüllü alerjen adları ve bildirim kartının erişilebilirliği düzeltildi. Normalizasyon incelemesi tamamlandı. [Ortak son rapor](../rapor/SON_RAPOR.md), [son rapor PDF'i](../../output/pdf/SON_RAPOR.pdf) ve [teknik rapor](../../backend/REPORT.md) hazır. Ders yönergesi ve ders sistemi teslim kaydı ortak takipte.

**27 Kasım güncellemesi.** Backend incelemesi ve düzeltmeleri tamamlandı. Teknik rapor, demo mevzuatı ve
API menü listesi güncellendi. Ortak rapora aktarılacak mimari, backend ve AI bölümleri hazır.
Kalan ortak girdiler ve ders sistemi teyidi [güncel listede](YAPILACAKLAR.md#2-murat-backend-ai).
[Teknik rapor ve doğrulama](../../backend/REPORT.md) · [API menü kapsamı](../../backend/README.md#menü-ve-api-kapsamı)

### 18 Kasım kaydı

Ata'nın 17 Kasım tarihli beş backend isteği bu dalda tamamlandı. Vekâlet ve yönetim ekranlarında kullanılacak okuma uçları hazır. Profil, talep formu ve yemekhane için gereken alanlar da döndürülüyor. İK ve ADMIN erişimleri ayrı servis rolleriyle gerçek PostgreSQL üzerinde sınandı. Eski bir yerel veritabanını kullanan ekip üyesi kılavuzdaki `roles.sql` adımını bir kez uygulamalı. [API sözleşmesi ve kurulum](../../backend/README.md) · [İnceleme maddeleri 11–15](REVIEW_BACKEND.md#frontendden-istekler-ata-17-kasım-2026)

Mimari, backend, AI, transaction örnekleri ve ölçülen demo ortamı son rapora aktarılmaya hazır. 120 yerel test ve 9 canlı ODBC testi geçti. Ayrıca 47 canlı HTTP kontrolü, 254 SQL kontrolü, 10 eşzamanlılık kontrolü ve frontend üretim derlemesi başarılı oldu. [Teknik rapor](../../backend/REPORT.md) · [Canlı akışlar](../../backend/tests/live_e2e.py)

Yerel demo beş mevzuat belgesiyle kuruldu. BEM Asistan günlük yurt dışı yemek limitini “60 EUR” olarak yanıtladı ve tutarın geçtiği belge parçasını gösterdi. Vekâleten ret ve yinelenen fişin geri alınması ayrıca gerçek API ile prova edildi.

## Bekir Ata Yıldırım

**2 Aralık güncellemesi.** K1 kararındaki iki özellik eklendi: yemekhanede alerjen filtresi ve ana sayfada son 5 bildirim.
Rapor bölümleri ([ATA_BOLUMLER.md](../rapor/ATA_BOLUMLER.md)) ölçülen satır sayıları, `checks.sql` bulgusunun nedeni ve
çözümü, güncel menü tablosu ve 24 ekran görüntüsüyle hazır. Kalan: demo makinesinde veri yenileme ve doğrulama (A7).

| Açık iş | Tamamlanma ölçütü |
|---|---|
| Vekâlet ekranı | Kullanıcı çalışanı ad veya kullanıcı adıyla bulur, tarih ve talep türünü seçerek vekâlet verir. Kendi verdiği ve aldığı vekâletleri tarihleriyle görür. `GET /employees`, `POST /delegations`, `GET /delegations` hazır. |
| Yönetim ekranları | İK çalışan, hesap, izin hakkı ve gerekçeli izin düzeltmesini kullanabilir. ADMIN rol, proje üyeliği, katalog, onay kuralı ve döviz kurunu ilgili formlardan yönetebilir. Mevzuat yükleme İK ve ADMIN için kullanılabilir. Detay ve güncelleme sonrasında mevcut değerler ekranda görünür. |
| Üç mevcut ekranı API'ye bağlama | Menü başlığında `/me` üzerinden ad soyad görünür. Yeni Talep'te proje `/me/projects` listesinden seçilir. Yemek takviminde `my_rating` sayfa yenilendiğinde de görünür. |
| Rapor ve sunum | Arayüz ve veri üretimi bölümlerini, kullanılan veri hacimlerini ve örnek kullanım ekran görüntülerini ortak rapora ekler. Menü listesini gerçek ekranlarla son kez karşılaştırır. |

İzin, araç takvimi, lisans, finans ödemesi, bildirim, yemekhane, asistan ve departman harcama ekranları repoda bulunuyor. Sentetik veri üreticisi ile önceki toplu yüklemenin hacimleri belgelenmiş. Bu kontrolde frontend derlendi. Yaklaşık 4,75 milyon satırlık yükleme önceki çalışma kaydıdır. [Arayüz rotaları](../../frontend/src/App.tsx) · [Veri üretimi ve hacimler](../../data-gen/README.md)

## Emre İnci

**2 Aralık güncellemesi.** Normalizasyon, şema/EER, veritabanı raporu ve demo komutları hazır ([normalizasyon](../rapor/EMRE_NORMALIZASYON.md) · [rapor bölümleri](../rapor/EMRE_BOLUMLER.md) · [demo](../../db/demo_db.sql)). `checks.sql` taslakken iptal edilen masrafı yanlışlıkla ihlal sayıyordu. Kural düzeltildi ve Murat'ın normalizasyon okuması tamamlandı. SQL demo betiği 300.000 talepli izole veride sınandı. Ekip sunum provası açık.

| Açık iş | Tamamlanma ölçütü |
|---|---|
| Tablo bazında normalizasyon | Her ilişki için aday anahtarları, iş kurallarından çıkan fonksiyonel bağımlılıkları ve ulaşılan normal formu gösterir. Murat'ın incelemesinde `software_product` için hem `product_id` hem de `(vendor, name)` doğrulandı. Dört talep alt tablosundaki sabit `request_type` alanını ve bileşik FK gerekçesini ayrıca açıklamak gerekir. Ara rapor §4.7'deki genel BCNF iddiası bu analizle güncellenmeli. |
| Performans ve DB rapor bölümleri | Q1–Q8 için hazır süre ve plan tablolarını, örnek plan ekran görüntülerini ve yorumları ortak rapora aktarır. Örneğin Q5'te 21,056 ms → 2,910 ms kazancı ile Q8'deki yavaşlamayı açıklayabilir. |
| DB demo provası | Çakışan araç rezervasyonunu, sınırlı rollerin erişim reddini ve seçilen sorgunun indeksli/indekssiz planını ekip önünde gösterir. |

Şema diyagramı, tablo kataloğu, DDL, kısıtlar, roller, sekiz sorgu ve ölçüm tabloları mevcut. [Şema ve anahtarlar](ARA_RAPOR.md#4-mantıksal-tasarım-tablolar-ve-anahtarlar) · [Tablo kataloğu](TABLOLAR.md) · [Performans sonuçları](../../db/perf/RESULTS.md) · [Ölçümlerin yorumu](../../db/perf/ANALYSIS.md)

## Ortak teslim

- **Son durum (2 Aralık).** Emre ve Ata'nın değişiklikleri `main`'de incelendi. Murat [son raporu](../../output/pdf/SON_RAPOR.pdf) derledi. Açık teslim kalemleri [SON_MURAT.md](SON_MURAT.md) üzerinden izleniyor. Teslim 3 Aralık 23:59.

- **2 Aralık yük ve işlevsellik testi.** Kural tabanlı paket (288 kontrol), yerel model testi, 400 eşzamanlı kullanıcıya kadar yük ve 7 rol ajanı. Bulunan sorunların çoğu düzeltildi; API artık 2 işçiyle çalışır (`backend/compose.yaml`), onay kutusu sorgusu yeniden yazıldı. Açık ürün kararları raporun §7'sinde: [YUK_TESTI_RAPORU.md](YUK_TESTI_RAPORU.md). Güncellemeden sonra `cd backend && docker compose --profile local-db up --build -d` ile API'yi yeniden kurun.

- **Menü kapsamı.** Çalışan rapor ekranı aylık departman harcamasını gösteriyor. Ara rapordaki onay süresi, izin kullanımı, lisans maliyeti ve yemek puanı analizlerinin SQL karşılıkları mevcut. Emre ve Ata, demoda hangi sonuçların SQL üzerinden gösterileceğini son raporda belirtmeli. [Rapor ekranı](../../frontend/src/pages/Reports.tsx) · [Analitik sorgular](../../db/queries)
- **Son okuma ve prova.** Birleşik raporun Murat kapsamındaki okuması tamamlandı. Üç üyeli son okuma, özgün yönergeyle başlık karşılaştırması ve ekip provası açık. Sunum makinesi seçildiğinde donanım ve yazılım ölçümleri kaydedilecek. [Faz planı ve demo senaryosu](PROJE_PLANI.md#10-faz-planı)
- **Ders teyitleri.** Ekip, B2E ürün kapsamının kabulünü ve 250.000 satır koşulunun hangi işlem tablolarına uygulandığını hocanın yönergesiyle teyit etmeli. Ara rapor PDF'i repoda var. 20 Ekim yükleme kaydını Murat ders sisteminden doğrulayacak. Son rapor ve kodun teslimi proje planına göre **3 Aralık 2026 saat 23.59**. [Ders gereksinimleri](PROJE_PLANI.md#1-ders-yönergesinden-çıkan-zorunlu-maddeler)
