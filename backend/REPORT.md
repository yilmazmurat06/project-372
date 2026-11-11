# WorkDesk - Murat Yılmaz Teknik Katkı Raporu

**Öğrenci:** Murat Yılmaz, 241101063<br>
**Durum tarihi:** 11 Kasım 2026<br>
**İncelenen başlangıç commit'i:** b67876c<br>
**Kapsam:** Backend, ODBC/transaction, BEM Asistan, Docker ve rapor derleme.

Bu belge son raporun mimari, backend, AI ve ortam bölümlerine aktarılabilecek
teknik içeriği ve mevcut doğrulama sınırlarını içerir. Ortak son raporun veya
ders sistemine yapılmış teslimin yerine geçmez.

## 1. Projenin mevcut durumu

Veritabanı şeması, bütünlük kuralları, servis rolleri, view'lar, sekiz analitik
sorgu ve performans ölçüm belgeleri repoda bulunuyor. FastAPI backend dört talep
türünü, onay zincirlerini, vekâletleri, masraf ödemelerini, dosya işlemlerini ve
yerel asistanı uyguluyor. Sentetik veri üreticisi mevcut; büyük veri yüklemesi
bu incelemede çalıştırılmadı.

Frontend giriş, dashboard, talepler, onay kutusu, yemekhane ve sohbet ekranlarını
içeriyor. Ayrı izinlerim, araç takvimi, lisanslar, vekâlet, analitik raporlar,
finans ve yönetim ekranları frontend README'sinde hâlâ sonraki işler olarak
listeleniyor. Bunlar Ata'nın sorumluluğunda; API'lerin bulunması ekranların
tamamlandığı anlamına gelmiyor.

## 2. Mimari ve veri erişimi

Uygulama üç katmanlıdır: React arayüzü HTTP üzerinden FastAPI'ye, FastAPI ham
parametreli SQL ve pyodbc üzerinden PostgreSQL'e erişir. ORM veya uygulama
çalışma zamanında SQLite kullanılmaz. SQLite yalnızca HTTP/transaction test
dublörüdür; PostgreSQL kilitlerini, GRANT'ları veya pgvector sıralamasını doğrulamaz.

Backend sekiz ayrı bağlantı havuzu kullanır: app, hr, finance, assets, cafeteria,
management, reporting ve chatbot. Her havuz ayrı sınırlı DB kimliğine bağlanır.
Kurulum/migration hesabı uygulama trafiğine verilmez. Havuz, bağlantının beklenen
rolü kullandığını ve superuser/BYPASSRLS olmadığını kontrol eder.

JWT kullanıcı kimliği taşır; güncel roller ve aktif hesap durumu veritabanından
yeniden okunur. Uygulama rolleri DB rollerine bire bir eşlenmez: örneğin FINANCE
kullanıcısının onayı app, ödeme işlemi finance havuzunda yürütülür. ADMIN rolü
doğrudan finans işlemi veya kendine onay yetkisi kazanmaz.

## 3. API ve transaction akışları

| Alan | API ve davranış |
|---|---|
| Kimlik | `/auth/token`, `/me`; JWT, güncel rol kontrolü ve giriş denemesi sınırı |
| Talepler | `/requests`; dört alt tür, taslak düzenleme, gönderim ve durum takibi |
| Onay | `/approvals`, karar/yeniden atama uçları; kişi, rol ve vekâlet denetimi |
| Masraf | Kalem ve fiş yükleme, tarihsel kur hesabı, finans ödeme kaydı |
| Kaynaklar | İzin bakiyesi, araç takvimi, lisanslar ve kataloglar |
| Yemekhane | Menü sorgulama, yemek puanlama ve yönetim uçları |
| Yönetim | Organizasyon, hesap, rol, izin hakkı, kur, katalog ve onay kuralları |
| Rapor | Departman harcaması; DEPT_HEAD için başkanı olduğu departman filtresi |
| Asistan | Doküman yükleme, sohbet, kaynak metni ve kullanıcıya özel geçmiş |

Bir iş işlemi tek bağlantı ve tek transaction kullanır. Hata halinde tüm SQL
yazmaları geri alınır; bağlantı temizlenerek havuza döner. Talep ve alt tür kaydı
birlikte oluşturulur. Gönderimde masraf kalemleri, fişler, kurlar ve onaylayıcılar
doğrulanır. Kararda talep/adım kilitlenir; son onayda kaynak etkisi aynı transaction
içinde `workdesk_apply_request_effect` fonksiyonuna devredilir. Bakiye, araç
çakışması ve lisans işlemlerinde DB bütünlük kuralları ikinci güvencedir.

Fişler diskte, metadata ve SHA-256 özeti DB'de tutulur. Yinelenen fiş veya DB
hatasında yeni dosya temizlenir; başarılı değiştirmede eski dosya commit sonrası
kaldırılır. Disk ile DB arasında dağıtık transaction yoktur; süreç aniden kapanırsa
yetim dosya kalması bilinen sınırdır.

## 4. 11 Kasım'da tamamlanan eksikler

### İzin iptali ve İK düzeltmesi

Kullanıcı kararı doğrultusunda onaylı izin başlangıç gününden itibaren çalışan
tarafından iptal edilemez. Backend ve DB fonksiyonu aynı tarihi, DB CURRENT_DATE
değerini kullanır. Başlangıçtan önce iptal ve gün iadesi korunur.

İK için `/manage/leave-requests/{id}/cancel` ucu eklendi. İstek zorunlu bir
`reason` içerir. Güncel HR rolü, başka çalışana ait APPROVED izin ve kaynak
iadesinin henüz yapılmamış olması gerekir. Kendi başlamış iznini İK rolüyle
iptal etme yolu da kapalıdır. Gerekçe ve gerçek İK aktörü audit'e, bildirim
talep sahibine yazılır. Yeni DB rol yetkisi verilmez; işlem app havuzundadır.
Mevcut veritabanlarında güncel `db/functions.sql` ayrıca uygulanmalıdır.

### Dosya, kimlik doğrulama ve asistan

- PDF fişlerinde başlık kontrolüne ek olarak belge yapısı, şifre durumu, sayfa
  varlığı ve ilk sayfanın okunabilirliği doğrulanır. Geçersiz içerik yazılmadan reddedilir.
- Girişte IP başına varsayılan 60 saniyede 20 deneme sınırı uygulanır. Başarılı
  denemeler de sayılır; aşımda 429 ve Retry-After döner. Eşzamanlı sayaç erişimi
  kilitlidir, bellek kapasitesi sınırlıdır. Sayaç tek süreç içindir.
- Asistan MENU, POLICY ve OTHER ayrımı yapar. Politika sözcükleri yemek sözcüğünden
  önce değerlendirilir; kapsam dışı sorular model çağrısı olmadan yanıtlanır.

### Tek komutla yerel kurulum

`python3 setup_local.py --with-models` yerel demo için rastgele gizli değerleri
üretir, 0600 izinleriyle saklar, PostgreSQL'i başlatır, dokuz rol parolasını stdin
üzerinden atar, yalnızca boş veritabanına seed yükler ve API hazırlığını denetler.
Ollama modelleri ayrı kalıcı volume'a indirilir. Mevcut kullanıcı ayarlarının
üzerine yazılmaz; tekrar çalıştırmada aynı parolalar kullanılır ve seed atlanır.
Kurulum betiği mevcut şemayı migrate etmez. Backend Docker imajı ve gerçek
ODBC/SQL akışları doğrulandı; tam Compose kurulum betiği ve Ollama bu takip
çalışmasında yeniden sınanmadı.

## 5. BEM Asistan ve demo mevzuatı

Dil modeli qwen2.5:7b, embedding modeli nomic-embed-text olarak yapılandırılmıştır.
Backend yalnızca yapılandırılmış yerel Ollama adresine bağlanır; model SQL
üretemez. Yemek yanıtı güncel menü view'undan deterministik olarak oluşturulur.
Mevzuat yanıtı pgvector ile getirilen altı aday parçadan üretilir ve en fazla beş
geçerli kaynak kaydedilir. Model/embedding çağrıları DB transaction'ı dışında yapılır.

HR/ADMIN UTF-8 metin veya metin katmanlı PDF yükleyebilir. Metin 1.600 karakterlik,
200 karakter örtüşmeli parçalara ayrılır; 768 boyutlu sonlu ve sıfır olmayan
embedding'ler doğrulanır. Tüm embedding'ler hazır olduktan sonra belge ve parçalar
atomik yazılır. Kaynaksız yanıt politika bilgisi gibi sunulmaz; servis hatası
kontrollü mesajla ele alınır. Sözcük temelli niyet ayrımı dolaylı ifadeleri kaçırabilir.

`examples/` altında izin, masraf, araç, yazılım ve onay/asistan politikalarını
içeren beş kurgusal belge vardır. Bunlar gerçek şirket politikası değildir.
İzin örneği yeni iptal kuralına göre güncellendi. Önceden yüklenen demo dokümanını
güncellemek için yeni sürüm yüklenmeli, eski sürüm DB sahibi tarafından pasifleştirilmelidir.
Beş belge `output/pdf/DEMO_MEVZUAT.pdf` içinde 5 sayfa olarak derlendi;
plandaki 5-10 sayfa hedefi karşılandı.

## 6. Doğrulama ve ortam

| Kontrol | 11 Kasım 2026 sonucu |
|---|---|
| Backend pytest | 126 geçti (117 birim/HTTP + 9 canlı ODBC); atlanan yok |
| Ruff | Temiz |
| Frontend | TypeScript ve Vite üretim derlemesi başarılı |
| Yeni regresyonlar | PDF, giriş sınırı/eşzamanlılık, OTHER sohbeti, kurulumda veri koruma, izin/İK sınırları |
| Compose yapılandırması | Geçici demo ayarlarıyla `docker compose config --quiet` başarılı |
| SQL regresyonu | 254 SQL + 10 eşzamanlılık kontrolü başarılı; yeni izin/İK testi dahil |
| Canlı HTTP/ODBC | 37 kontrol geçti; sekiz havuz, izin, İK düzeltmesi, masraf, ödeme, lisans ve araç |
| Docker / AI | Backend imajı kuruldu; tam Compose kurulum betiği ve Ollama çağrıları bu takipte sınanmadı |

Birim/HTTP testlerindeki dış DB sınırı test dublörüyle temsil edilir. Ayrıca
`tests/live_e2e.py` gerçek ODBC ve PostgreSQL fonksiyonlarıyla 37 kontrolü geçti.
Başlayan iznin çalışan tarafından iptali, yetkisiz ADMIN ve gerekçesiz İK işlemi
reddedildi; İK düzeltmesi günleri bir kez iade etti ve talep sahibini bilgilendirdi.
Audit kaydında gerçek İK aktörü 150, bakiye değişiminde 10'dan 9'a iade doğrulandı.
SQL testleri tarih, rol iptali, pasif hesap ve ikinci iade sınırlarını da geçti.
Testler izole veritabanlarında yürütüldü; mevcut proje verileri değiştirilmedi.
10 Kasım AI doğrulama kaydı README'de tarihsel kayıt olarak korunmuştur.

| Ortam öğesi | Gözlenen veya yapılandırılmış değer |
|---|---|
| İnceleme host'u | macOS 27.0.1, arm64 |
| Test Python'ı | Host: 3.14.5; Docker tam test paketi: 3.12.16 |
| Dağıtım / ODBC | python:3.12-slim imajı kuruldu; pyodbc 5.5.0, PostgreSQL Unicode sürücüsü |
| Frontend araçları | Node 26.0.0, npm 11.12.1, TypeScript 5.6.3, Vite 8.3.7 |
| DB | PostgreSQL 16.15, pgvector 0.8.7, aarch64; gerçek test sunucusu |
| Ollama hedefi | Compose: 0.6.8; qwen2.5:7b ve nomic-embed-text |
| Docker / Compose | Engine 29.4.3 çalışıyor; Compose v5.1.4 |
| RAM/işlemci modeli | Bu ortamdan ölçülemedi; final demo makinesinde kaydedilmeli |

## 7. Canlı demo ve teslim için kalan işler

1. Kalıcı demo için yerel Compose kurulumunu çalıştırın. Docker başlatıldı. Mevcut ortamda önce güncel
   kaynak etkisi fonksiyonunu uygulayın. Ortamı silmek gerekmez.
2. SQL/kilit/GRANT ve canlı ODBC testleri tamamlandı. Sonraki kod değişikliklerinde
   `db/tests/run.sh` ve canlı ODBC paketini yeniden çalıştırın. Hosttan test için
   unixODBC/psqlODBC kurulmalı ve DSN sunucusu localhost olarak ayarlanmalıdır.
3. Demo mevzuatını yükleyip gerçek modelle kaynaklı yanıtı ve menü yanıtını
   gösterin. Yeni izin kuralı için demo dokümanının eski sürümünü devreden çıkarın.
4. Çalışanın başlayan iznini iptal edemediğini, İK gerekçeli düzeltmesinin
   gerçek aktörle kaydedildiğini ve tekrar iadenin reddedildiğini gösterin.
5. Ortak rapora frontend ekran görüntülerini ve DB performans tablolarını
   ekleyin. Repoda referans verilen TABLOLAR.md dosyası mevcut değil; tablo
   kataloğu ile normalizasyon kanıtı ekipçe tamamlanıp son okumadan geçmeli.
6. Ara rapor PDF'i `output/pdf/ARA_RAPOR.pdf` olarak derlendi; teslim edildiği doğrulanmadı. Son raporun
   ders yönergesindeki sekiz başlığı karşıladığı asıl yönergeyle kontrol edilmeli.
   Final teslim tarihi proje planına göre 3 Aralık 2026, 23:59'dur.

Bu çalışma sırasında Codex kod inceleme, uygulama, test ve belge derlemede
yardımcı olarak kullanılmıştır. Nihai akademik içerik ve teslim ekip tarafından
gözden geçirilmelidir.
