# WorkDesk - Murat Yılmaz Teknik Katkı Raporu

**Öğrenci:** Murat Yılmaz, 241101063<br>
**Durum tarihi:** 18 Kasım 2026<br>
**Bu güncellemenin taban commit'i:** 76bf0ac<br>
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

Arayüzde giriş, ana sayfa, talepler, onay, yemekhane, sohbet, izin, araç,
lisans, bildirim, finans ödemesi ve departman harcama ekranları var. Ata'nın
beklediği vekâlet ve yönetim okumaları bu dalda tamamlandı. Bu iki ekran ile
yeni alanların mevcut ekranlara bağlanması Ata'nın açık işleri arasındadır.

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
ODBC/SQL akışları doğrulandı. 18 Kasım'da bu kurulum boş ortamdan iki modeliyle birlikte çalıştırıldı.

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

18 Kasım provasındaki beş örnek belge 10 parçaya ayrıldı. Veritabanındaki
10 embedding'in her biri 768 boyutluydu. CPU üzerinde ilk mevzuat çağrısı
90 saniyelik zaman aşımına uğradı. Compose süresi 300 saniyeye çıkarıldı
ve modelden kullanılan parçaların numaralarını açıkça döndürmesi istendi.
Menü sorusu 2 ms'de günün yemeklerini getirdi. Günlük yurt dışı yemek sınırı
sorusu 91,4 saniyede “60 EUR” yanıtını verdi. Atıf, Masraf ve Seyahat
Politikası 1.0'ın ilk parçasındaki tutarla eşleşti ve sohbet geçmişine yazıldı.

## 6. Arayüz için tamamlanan API'ler

| Kullanım | Sorgu ve yetki |
|---|---|
| Başlık ve proje seçimi | `GET /me` ad, soyad ve departmanı döndürür. `GET /me/projects` ile talep oluşturmada aynı aktif üyelik koşulu kullanılır. |
| Vekil seçimi | `GET /employees` ad, soyad veya kullanıcı adıyla en çok 50 çalışan bulur. Arama sonucunda departman ve unvan gösterilir. |
| Çalışan ve izin yönetimi | İK ve ADMIN çalışanı, hesabını ve atanmış rollerini görür. İletişim ve istihdam ayrıntıları ile başka çalışanın izin bakiyeleri İK'ya açıktır. |
| Proje yönetimi | ADMIN proje listesini ve seçilen projedeki üyelik dönemlerini okuyabilir. |
| Yemek takvimi | `GET /menus` genel ortalama ve kullanıcının o menüdeki yemeğe verdiği puanı ayrı alanlarda döndürür. |

Eski kurulumlarda DB sahibi güncel `db/roles.sql` dosyasını bir transaction içinde
uygular. Ek izinler unvan, çalışan kimliği ve hesap bilgileri için sütun düzeyinde
verilir. İK ve yönetim servis rolleri parola özetini okuyamaz.

## 7. Doğrulama ve ortam

| 18 Kasım 2026 kontrolü | Gözlenen sonuç |
|---|---|
| Backend | 120 yerel pytest ve dağıtım imajında 9 canlı PostgreSQL/ODBC testi geçti. Ruff temiz. |
| SQL ve eşzamanlılık | Ayrı PostgreSQL konteynerinde 254 SQL kontrolü ve 10 kilit/eşzamanlılık kontrolü geçti. |
| Canlı API | `tests/live_e2e.py` ile 47 kontrol geçti. Yeni okumalar, İK ve ADMIN yetkileri, iki çalışanın farklı yemek puanları, izin iadesi, ödeme, lisans ve araç çakışması sınandı. |
| Frontend | Kilit dosyasındaki bağımlılıklarla TypeScript ve Vite üretim derlemesi başarılı. |
| Yerel demo | `setup_local.py --with-models` boş veritabanından küçük demo verisini kurdu. API, PostgreSQL ve Ollama hazırlık kontrollerinden geçti. |

Üç kalemli EUR/TRY masraf provasında yinelenen fiş 409 ile reddedildi. Taslak
ve ilk fiş korundu. Çalışan eksik fişi tamamlayıp talebi gönderdiğinde vekil
talebi kendi kutusunda gördü. Ret sonrasında adımda hem asıl onaylayıcı,
hem işlemi yapan vekil hem de kullanılan vekâlet kaydı doğrulandı.

| Çalışan yerel demo makinesi | Ölçülen sürüm veya donanım |
|---|---|
| İşlemci ve bellek | Apple M5, 10 mantıksal çekirdek, 24 GiB RAM |
| İşletim sistemi | macOS 27.0.1, arm64 |
| Backend | Python 3.12.16, pyodbc 5.5.0 ve PostgreSQL Unicode sürücüsü. Host testlerinde Python 3.14.5. |
| Veritabanı | PostgreSQL 16.15, pgvector 0.8.7 |
| Docker | Engine 29.4.3 ve Compose 5.1.4 |
| Yerel asistan | Ollama 0.6.8, qwen2.5:7b ve nomic-embed-text. Docker içindeki model CPU üzerinde çalıştı. |
| Frontend derlemesi | Node 26.0.0, npm 11.12.1, Vite 8.3.7 |

## 8. Normalizasyon incelemesi ve ortak teslim

Ara rapor §4.7, `TABLOLAR.md` ve çalışan DDL karşılaştırıldı. Örneğin
`software_product` içinde `product_id` ve `(vendor, name)` ayrı aday
anahtarlardır. `expense_item` anahtarı `(request_id, item_no)` olduğu için
aynı fiş sıra numarası ayrı taleplerde kullanılabilir. Dört alt tabloda
`request_type`, CHECK ile tablo başına tek bir değere sabitlenir. Bu sabit
alanın oluşturduğu bağımlılık ve bileşik FK ile sağladığı tür güvencesi,
Emre'nin tablo bazındaki normalizasyon değerlendirmesinde açıklanmalıdır.

Ata'nın uygulama ekran görüntüleri ve veri üretimi bölümü ile Emre'nin şema,
normalizasyon ve performans bölümleri hazır olduğunda Murat ortak raporu
derleyecek. Ekip sunum makinesini ve ders yönergesindeki sekiz başlığı son
okumada teyit edecek. Ara rapor PDF'i repoda mevcut. Ders sistemindeki
yükleme kaydı ekip tarafından kontrol edilmeli. Final teslim tarihi proje
planına göre 3 Aralık 2026 saat 23.59.

Bu çalışma sırasında Codex kod inceleme, uygulama, test ve belge derlemede
yardımcı olarak kullanılmıştır.
