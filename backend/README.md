# WorkDesk backend — Murat Yılmaz

Bu dizin `docs/proje/PROJE_PLANI.md` Faz 3, Faz 4b ve Murat’a atanmış Docker ortamı kapsamındadır.
11 Kasım izin iptali kuralı backend, `db/functions.sql` ve yetkilendirme belgesinde birlikte uygulanmıştır.

## Durum

FastAPI uygulaması ve Swagger arayüzü çalışır. JWT, merkezi izinler, sekiz
servis havuzu, dört talep türü, onay/vekâlet/iptal/ödeme akışları, dosya
erişimi, katalog/yemekhane/yönetim API'leri, yerel Ollama adaptörü
ve kaynaklı mevzuat sohbeti uygulanmıştır.

**Veritabanı nesneleri hazırdır:** roller, view'lar, kaynak etkisi fonksiyonu ve bütünlük
kuralları `../db/` altındadır (kurulum: `../db/README.md`). Canlı DB, rol parolaları
(`../db/set-role-passwords.sh`), kullanıcı/katalog verisi ve ODBC bağlantısı olmadan
iş endpoint'leri kullanılamaz. Docker Compose üzerindeki PostgreSQL, API ve Ollama ağı ile
canlı ODBC bağlantıları doğrulanmıştır. Ollama yalnızca asistan/embedding için gereklidir;
masraf akışı AI çağrısı yapmaz. Ayrıntılı arayüz ve kabul sınırları: [DB_CONTRACT.md](DB_CONTRACT.md).

## Docker ile çalıştırma (önerilen)

Yeni yerel demo için Python 3.12+ ve çalışan Docker ile tek komut:

```sh
python3 setup_local.py --with-models
```

**Model bu bilgisayarda çalışır.** Önce [Ollama](https://ollama.com) kurulu ve açık olmalıdır; API
konteyneri ona `host.docker.internal:11434` üzerinden bağlanır ve GPU kullanılır. Apple M5 Pro'da
`qwen3.5:4b` ile mevzuat yanıtı ortalama 2,4 sn sürdü (Docker içindeki CPU modeliyle ~45 sn).
Kurulum `qwen3.5:4b` ve `nomic-embed-text` modellerinden yalnızca eksik olanları indirir.
İlk indirmede kayıt sunucusu daha yeni bir Ollama sürümü isterse
[güncel Ollama sürümünü](https://github.com/ollama/ollama/releases) kurup komutu tekrarlayın.

Ollama kurulamıyorsa Docker içindeki CPU modeli yedek olarak kullanılabilir: `.env` içinde
`WORKDESK_OLLAMA_URL=http://ollama:11434` yazın, komutlara `--profile docker-ai` ekleyin ve modelleri
`docker compose --profile docker-ai exec ollama ollama pull …` ile indirin. Linux'ta bilgisayardaki
Ollama konteynerden erişilebilir bir adreste dinlemelidir (`OLLAMA_HOST`).

**Eski `.env` dosyası olanlar** `WORKDESK_OLLAMA_URL=http://host.docker.internal:11434` ve
`WORKDESK_CHAT_MODEL=qwen3.5:4b` satırlarını güncellemelidir.

Bu komut `workdesk-local` Compose projesini kullanır; JWT ve dokuz rol için ayrı
rastgele parolalar üretir, gizli dosyaları 0600 izinleriyle yazar, PostgreSQL'i
başlatır, rol parolalarını stdin üzerinden atar ve yalnızca boş DB'ye küçük demo
verisini yükler. API/ODBC hazırlığını kontrol eder ve iki Ollama modelini indirir.
Model indirmek istenmiyorsa `--with-models` çıkarılabilir. Ürettiği ayarlarla tekrar
çalıştırıldığında parolaları korur ve seed'i tekrar yüklemez. Kullanıcı tarafından
oluşturulmuş `.env` dosyası veya ayarsız kalmış eski volume varsa durur; veri silmez.
İlk kurulum sırasında kesinti olmuş ve gizli dosyalar eksik kalmışsa manuel adımlar
izlenmelidir. Üst seviye/migration parolaları API konteynerine aktarılmaz.

Docker'da CPU ile çalışan dil modelinin ilk mevzuat yanıtı 90 saniyeyi aşabilir.
Compose, yerel model çağrısına varsayılan 300 saniye tanır. Süreyi değiştirmek
için `.env` içinde `WORKDESK_AI_TIMEOUT` değerini saniye olarak ayarlayın.

### Manuel kurulum veya mevcut ortam

Docker Desktop ve Docker Compose gerekir. Komutlar bu dizinde çalıştırılır. İlk kurulumda
`.env` ve `.db-password` hazırlanır; mevcut dosyaların üzerine yazılmamalıdır:

```sh
cp .env.example .env
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
# Üretilen değeri .env içinde WORKDESK_JWT_SECRET olarak yazın.
# .db-password içine yalnızca PostgreSQL kurulum parolasını yazın.
```

Yerel `db` servisiyle sekiz ODBC bağlantısının her biri ayrı sınırlı runtime rolünü kullanmalı ve
`SERVER=db;PORT=5432;DATABASE=workdesk` içermelidir. Parola/token/DSN git'e eklenmez. Compose,
API için Ollama adresini `http://ollama:11434` olarak verir; host portu açmak gerekmez.

```sh
ollama pull qwen3.5:4b
ollama pull nomic-embed-text
docker compose --profile local-db up --build -d
```

API, sağlıklı DB ve Ollama servislerini bekler. Modeller ilk çalıştırmada indirilir ve `models`
volume'unda saklanır; fişler `receipts`, veritabanı `database` volume'unda kalıcıdır.

- Swagger: http://127.0.0.1:8000/docs
- Süreç kontrolü: `GET /health/live` (DB olmadan 200)
- DB hazırlık kontrolü: `GET /health/ready` (sekiz havuz + nesneler; eksikte 503)
- OpenAPI: `GET /openapi.json`
- Servis durumu/logları: `docker compose --profile local-db ps` ve `docker compose logs -f api ollama`
- Durdurma: `docker compose --profile local-db down` (`-v` verileri siler; kullanmayın)

`local-db` profili `../db/` altındaki `schema`, `integrity`, `functions`, `views`,
`indexes_analytics` ve `roles` SQL dosyalarını **yalnızca boş DB volume'unun ilk açılışında**
sırayla çalıştırır. Mevcut DB'yi migrate etmez ve seed üretmez. Roller parolasız oluşur;
`/health/ready` için `../db/set-role-passwords.sh` ile parolalar atanmalı ve `.env` içindeki
sekiz bağlantı metni aynı parolalarla doldurulmalıdır. Küçük demo verisi yalnızca boş veritabanına
bir kez şu şekilde yüklenebilir:

```sh
docker compose cp ../db/seed_minimal.sql db:/tmp/seed_minimal.sql
docker compose exec db psql -U postgres -d workdesk -X -v ON_ERROR_STOP=1 -f /tmp/seed_minimal.sql
```

11 Kasım değişikliğinden önce oluşturulmuş veritabanında izin iptali fonksiyonunu
DB sahibiyle güncelleyin. Bu işlem mevcut kayıtları silmez ve mevcut fonksiyon
sahipliği/EXECUTE yetkilerini korur:

```sh
docker compose exec -T db psql -U postgres -d workdesk -X -v ON_ERROR_STOP=1 < ../db/functions.sql
```

18 Kasım öncesi oluşturulmuş yerel veritabanında çalışan araması ve yönetim okumaları için
güncel sütun izinlerini uygulayın. `backend/` içinden, mevcut veriler ve rol parolalarıyla çalışır.

```sh
docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X -1 -v ON_ERROR_STOP=1 -f - < ../db/roles.sql
```

Harici PostgreSQL kullanılıyorsa profil olmadan `docker compose up --build -d` çalıştırılır ve
DSN'lerde `db` yerine harici sunucu/port ile gerekiyorsa TLS ayarları kullanılır. Yerel Compose DB
imajı TLS yapılandırmaz. Ollama yalnızca BEM Asistan ve mevzuat embedding çağrılarını alır;
cloud model etiketleri kullanılmamalıdır. Fişler JPEG, PNG veya PDF olarak saklanır ve yetkili
insan onaylayıcı tarafından incelenir; fiş worker'ı veya görsel model gerekmez.

## Host üzerinde backend geliştirme (opsiyonel)

Python 3.12+ ile test veya hot-reload için:

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
.venv/bin/uvicorn workdesk.main:app --reload --host 127.0.0.1 --port 8000
```

macOS'ta `unixodbc` ve `psqlodbc` kurulmalıdır. `.env` Docker ağına göre dağıtıldığından hostta
çalışan süreç için sekiz DSN'de `SERVER=localhost` kullanılmalıdır. Hostta çalışan Ollama için
`WORKDESK_OLLAMA_URL=http://127.0.0.1:11434` gerekir; Docker Ollama'yı kullanmak yerine önerilen
yöntem API'yi de Docker'da çalıştırmaktır.

Aynı anda modele giden mevzuat sorusu sayısı `WORKDESK_AI_CONCURRENCY` ile sınırlıdır
(**işçi başına**, Compose varsayılanı 4; API 2 işçiyle çalıştığı için en çok 8). `WEB_CONCURRENCY` (varsayılan 2) uvicorn işçi sayısıdır;
yük testinde tek işçi ≈ 350, iki işçi ≈ 460 istek/sn verdi ([yük testi raporu](../docs/proje/YUK_TESTI_RAPORU.md)). Giriş sınırı da işçi başınadır. Fazlası beklemeden "asistan yoğun" yanıtı alır; sınır olmadan yaklaşık
40 eşzamanlı soru bütün API'yi yanıtsız bırakıyordu.

**Mevcut veritabanında** (26 Kasım öncesi kurulum) yemek takvimi indeksini bir kez ekleyin;
indeks yokken büyük veride `/menus` ve ana sayfa yaklaşık 0,7 sn sürer:

```sh
docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X -v ON_ERROR_STOP=1 < ../db/indexes_analytics.sql
```

## API kullanım sırası

1. `POST /auth/token` için form alanları `username`, `password`; sonraki
   çağrılarda `Authorization: Bearer <access_token>`.
2. `POST /requests` taslak + tam bir alt tür kaydını atomik oluşturur.
3. Masrafsa `PUT /requests/{id}/items/{item_no}` ile kalem,
   aynı yolun `/receipt` uzantısına multipart `file` ile fiş eklenir.
4. `POST /requests/{id}/submit` tamlığı ve kurları doğrular; onay zincirini
   aynı transaction'da kurar. Dört tür de PENDING olur; ilk onay adımı hemen açılır.
5. `GET /approvals`; `POST /requests/{id}/decision` gövdesi
   `{"decision":"APPROVED","comment":"Uygun"}`. Son araç onayında
   `vehicle_id` eklenir. Ret için `REJECTED`, gerekçeli düzeltme isteği için `REVISE`
   kullanılır. Onay ve ret yorumu en fazla 500, düzeltme gerekçesi en fazla 480 karakterdir.
6. Finans: `POST /requests/{id}/payment`, `{"bank_ref":"DEMO-001"}`.
   Ödeme tutarı istemciden alınmaz, tarihsel kurla backend'de hesaplanır.

Giriş ucu IP başına 60 saniyede 20 denemeye izin verir; başarılı girişler de sayılır.
Sınırda DB/bcrypt çağrısı yapılmadan 429 ve `Retry-After` döner. Ayarlar:
`WORKDESK_LOGIN_MAX_ATTEMPTS`, `WORKDESK_LOGIN_WINDOW_SECONDS`. Sayaç tek API
sürecinin belleğindedir ve yeniden başlatılınca sıfırlanır; birden fazla worker/replica
kurulumunda ortak gateway sınırı gerekir. Proxy başlıkları uygulamada doğrudan okunmaz;
sunucunun güvenilir proxy yapılandırması istemci IP'si açısından belirleyicidir.

Yazılım taslağı örneği:

```json
{
  "request_type": "SOFTWARE",
  "title": "IDE lisansı",
  "software": {"product_id": 1, "seat_count": 1, "duration_months": 12}
}
```

`project_id` opsiyoneldir; doluysa aktif proje üyeliği gerekir. İstek
gövdesinden requester_id/status/actor/rol kabul edilmez. DRAFT düzenlenebilir;
tür değişmez. Kalem/fiş yüklemeleri ayrı taslak transaction'larıdır; gönderim
başarısızsa taslak korunur. Aynı SHA-256 etkin bir fişte kayıtlıysa ikinci yükleme
geri alınır ve yeni dosya temizlenir. Reddedilen veya iptal edilen masrafın
fişi yeni talepte tekrar kullanılabilir. Aynı `/receipt` PUT çağrısı taslağın
mevcut fişini aynı file_id ile değiştirir. Eski dosya yalnızca başarılı commit
sonrası temizlenir; yinelenen SHA veya DB hatasında eski fiş korunur.
Disk ile DB arasında dağıtık transaction
yoktur; işlem ortasında süreç ölürse yetim dosya kalabilir.
PDF fişleri şifresiz, en az bir sayfalı ve okunabilir olmalıdır; yalnızca `%PDF-`
başlığı bulunan veya kesilmiş dosyalar fiziksel dosya yazılmadan 422 ile reddedilir.

İzin gün sayısı formdan alınır, tarih aralığından büyük olamaz; tatil/iş
günü takvimi belgelerde tanımlanmadığı için otomatik tatil hesabı yapılmaz.
Yıl aşan izin başlangıç yılından düşer. İzin hakları tam sayı JSON değerleriyle
girilir (0–32767); kalan bakiye en düşük −5 olabilir. Bu alt sınırı son onayda
uygulamak Emre’nin DB fonksiyonunun sorumluluğudur. ADMIN araç/lisans yönetimi
yapar ve kendisine atanmış adımda karar verir; finans ödeme veya başka
onay adımlarını aşma yetkisi kazanmaz. Ayrı IT uygulama rolü yoktur.

Onaylı izin başlangıç gününden itibaren çalışan tarafından iptal edilemez.
Karşılaştırma DB'nin `CURRENT_DATE` değerini kullanır (yerel Compose: Europe/Istanbul).
İK, başka bir çalışanın onaylı iznini
`POST /manage/leave-requests/{id}/cancel`, `{"reason":"İzin kullanılmadı; İK doğruladı."}`
ile düzeltebilir. Gerekçe zorunludur; gerçek İK aktörü kaydedilir, bildirim talep
sahibine gider ve günler aynı transaction'da iade edilir. HR kendi başlamış iznini
düzeltemez; başka bir İK çalışanı gerekir. Bu işlem genel talep görüntüleme yetkisini
genişletmez. Talep sahibi ilgili talep numarasını İK'ya iletir, İK işlemi
Yönetim panelindeki İzin düzeltmesi sekmesinden yapar.

`/manage/*` typed OpenAPI modelleri ile organizasyon, çalışan, hesap,
rol ataması, izin hakkı, araç/yazılım, yemek/alerjen/menü, kur ve onay
kurallarını yönetir. Çalışan silme yerine `is_active=false` kullanılır;
geçmiş iş kayıtlarını silen genel bir DELETE endpoint'i yoktur.
Organizasyon değişikliğiyle geçersiz kalan kişisel atamalar için ADMIN
`POST /requests/{id}/reassign` çağırabilir. Bu işlem keyfî bir kişi seçmez;
güncel onay kuralı ve organizasyon zincirini tekrar hesaplar ve loglar.

`GET /dashboard` kendi taleplerinin durum sayılarını, okunmamış bildirim
sayısını, izin bakiyelerini, bugünün menüsünü ve bekleyen onayların ilk
50 kaydını verir. `pending_approvals.next_after` doluysa `/approvals?after=...`
ile devam edilir; sayfa uzunluğu toplam bekleyen onay sayısı değildir.
`GET /approvals/history` yalnızca giriş yapan kişinin verdiği kararları
limit/offset sayfalamasıyla döndürür.

## Menü ve API kapsamı

| Ekran | Uygulamadaki işlev ve erişim |
|---|---|
| Giriş ve Ana sayfa | `POST /auth/token`, `GET /me` ve `GET /dashboard`. Çalışan, talep durumlarını, izin bakiyesini, bugünün menüsünü ve okunmamış bildirim sayısını görür. |
| Yeni talep ve Taleplerim | Sahip, dört türde taslak açar ve düzenler, durum ve türe göre listeler, detayı ve onay zincirini görür. Uygun durumlarda iptal eder veya kapanmış talepten yeni taslak açar. Araç son onayda atanır. |
| Onay kutusu | Atanmış çalışan, geçerli rol üyesi veya vekil bekleyen talebi açar, onaylar, reddeder veya düzeltme ister. Ekran ilk 100 bekleyen talebi ve son 20 kişisel kararı gösterir. |
| Vekâlet | Yetkili çalışan kendisine verilen ve kendisinin verdiği vekâletleri görür, kendi vekâletini oluşturur ve sonlandırabilir. |
| Bildirimler | Çalışan kendi bildirimlerini listeler, okundu işaretler ve ilgili talebe gider. `GET /notifications`, `PUT /notifications/{id}/read`. |
| İzinlerim, Araç takvimi ve Lisanslarım | Çalışan kendi izin bakiyesi ve geçmişini, erişilebilir araç takvimini ve kendi lisanslarını görür. |
| Yemek takvimi | Çalışan öğünleri ve alerjen bilgisini görür, sunulmuş yemekleri puanlar. Yemekhane sorumlusu menü ve yemekhane kataloglarını Yönetim panelinden yönetir. |
| Ödemeler | FINANCE bekleyen onaylı masrafları listeler ve ödemeyi kaydeder. |
| Raporlar | Aylık departman harcaması, son 12 ayın onay süreleri ve en yüksek lisans maliyetli 10 proje. ADMIN ve FINANCE şirket kapsamını, DEPT_HEAD doğrudan başkanı olduğu departmanları görür. İzin kullanımı ve yemek puanı analizleri `db/queries/` altında SQL olarak bulunur. |
| BEM Asistan | Çalışan menü ve mevzuat sorar, kendi geçmişini ve mevzuat kaynak metnini görür. |
| Yönetim paneli | İK çalışan, hesap, izin hakkı ve gerekçeli izin düzeltmesini yönetir. ADMIN roller, projeler, araç/lisans katalogları, onay kuralları, onay yeniden atama ve döviz kurlarıyla çalışır. İK ve ADMIN mevzuat yükler. Katalog uçları listeleme, oluşturma ve güncelleme sunar. |

## Arayüz için okuma uçları

| GET yolu | Yetki ve dönen veri |
|---|---|
| `/me` | Oturum sahibinin `employee_id`, `dept_id`, `roles`, `first_name`, `last_name` ve `department_name` alanları. |
| `/me/projects` | Yeni talepte seçilebilen projelerin `project_id`, `code`, `name` ve `role_in_project` alanları. Proje ACTIVE olmalı ve üyelik bugün geçerli olmalı. Ayrılma günü kapsam dışıdır. |
| `/employees?q=...&limit=20` | Ad, soyad, tam ad veya kullanıcı adının parçasıyla arar. En çok 50 sonuç döner. Vekâlet yetkilisi kendisi dışındaki aktif hesapları görür. İK ve ADMIN hesapsız çalışanları da bulabilir ve `include_inactive=true` ile pasifleri dahil edebilir. Alanlar `employee_id`, `first_name`, `last_name`, `dept_id`, `department_name`, `job_title`, `is_active`. |
| `/employees/{id}` | İK veya rol atama yetkisi gerekir. Çalışan özetine `job_title_id`, `has_account`, `username`, `last_login_at` ve `roles` (rol numarası ve kodu) eklenir. Hesapsız çalışanda iki hesap alanı `null` döner. İletişim ve istihdam ayrıntılarını yalnız İK alır. |
| `/employees/{id}/leave-balances` | İK, seçtiği çalışanın yıllara ve izin türlerine göre bakiyelerini kendi bakiye ekranıyla aynı alanlarda alır. |
| `/projects`, `/projects/{id}/members` | Organizasyon yönetimi yetkisi gerekir. İlk uç departman ve lider adlarıyla tüm proje durumlarını listeler. İkincisi üyelerin adlarını, rollerini, katılma ve ayrılma tarihlerini getirir. Her ikisi de `limit` (1–200, varsayılan 100) ve `offset` kabul eder. |
| `/menus` | Her menü/yemek satırında ortalama `rating` ve oturum sahibinin verdiği `my_rating` (1–5) bulunur. Kullanıcı henüz oy vermediyse `my_rating` değeri `null` olur. |

Liste uçları bir JSON dizisi döndürür. Var olan çalışan veya projede ilişkili kayıt yoksa dizi boştur.
Çalışan detayı, çalışan bakiyesi veya proje üyeleri sorgusunda üst kayıt bulunamazsa yanıt 404 olur.

## Mevzuat ve sohbet

`POST /policies`: HR/ADMIN için multipart `file` (UTF-8 metin veya metin
katmanlı PDF), `title`, `version`, `category`, `effective_date`.
Tüm embedding'ler başarıyla üretildikten sonra doküman/parçalar tek
transaction'da yazılır. Şema gereği embedding boyutu 768'dir.

`examples/` altındaki beş metin sahte şirket içi demo mevzuatıdır;
gerçek şirket politikası veya hukuki tavsiye değildir. Her dosya ayrı
belge olarak yüklenebilir. `POST /chat/sessions`, ardından
`POST /chat/sessions/{id}/messages` (`{"message":"Yurt dışı yemek limiti ne?"}`)
ile sohbet edilir. Vektör aramasında en yakın altı parça aday olarak kullanılır; yanıtta en fazla
beş kaynak gösterilir. Kaynaklarda doc_id/chunk_no/title/version döner;
`GET /policies/{doc_id}` kaynak metnini gösterir. Model SQL üretemez.
Kişisel izin/masraf sorgulama asistan kapsamına eklenmemiştir.

Soru yönlendirmesi Türkçe/ASCII anahtar sözcükleriyle yapılır. Masraf ve iade gibi
politika sözcükleri yemek sözcüklerinden önce değerlendirilir. Bugünün veya yarının
menüsü doğrudan menü view'undan gelir. Kişisel bakiye sorusu İzinlerim ekranına
yönlendirilir. Kapsam dışı soruya açıklayıcı sabit yanıt verilir. Bu üç akışta model
ve vektör araması çağrılmaz. Dolaylı ifadeler kapsam dışı olarak sınıflandırılabilir.

`GET /reports/approval-duration` (talep sahibinin departmanı × tür, son 12 ay) ve
`GET /reports/license-cost` (projeye göre lisans maliyeti) aynı kapsam kurallarıyla çalışır.

Kararda `{"decision":"REVISE","comment":"…"}` düzeltme ister: talep gerekçesiyle kapanır, sahibi
yeni talep açar (reddedilen/iptal edilen fiş yeniden yüklenebilir). `DELETE /delegations/{id}`
vekâleti sonlandırır. `GET /requests/{id}` yanıtındaki `context` karar için TL toplamı, kategori
limiti, lisans maliyeti, ilgili izin bakiyesi ve boş araçları taşır. Zaman damgaları şirket saat
dilimi ofsetiyle döner (`WORKDESK_TIMEZONE`, varsayılan Europe/Istanbul).

Aylık harcama raporu `v_department_monthly_spend`
üzerinden çalışır. DEPT_HEAD yalnızca gerçekten başkanı olduğu departmanı
görür; alt departmanlar otomatik dahil edilmez. Diğer analitik raporların
sorgu/view uygulaması Emre'nin kapsamındadır.

## Doğrulama

18 Kasım 2026 tarihinde 120 yerel test, 9 canlı ODBC testi ve 47 canlı HTTP
kontrolü geçti. Beş mevzuat belgesiyle gerçek Ollama üzerinden “60 EUR” yanıtı,
atıf yapılan masraf politikası parçası ve sohbet geçmişi doğrulandı.
Diğer akışlar ve donanım ölçümleri [teknik raporda](REPORT.md) bulunuyor.

11 Kasım 2026 canlı doğrulaması: **126 backend testi geçti; atlanan test yok**
(117 birim/HTTP testi + 9 gerçek PostgreSQL/ODBC testi). Docker içinde Python 3.12.16,
pyodbc 5.5.0 ve PostgreSQL Unicode sürücüsü kullanıldı. PostgreSQL 16.15 / pgvector
0.8.7 üzerinde **254 SQL kontrolü ve 10 eşzamanlılık kontrolü** başarılı.
`tests/live_e2e.py` ayrıca gerçek ODBC ile **37 HTTP kontrolünü** geçti; sekiz havuz,
izin/iade, masraf/ödeme, lisans, araç çakışması ve yeni gerekçeli İK düzeltmesi dahil.
İK düzeltmesinin audit aktörü ve bakiye iadesi DB'den ayrıca doğrulandı. Ruff temiz;
frontend üretim derlemesi önceki kontrolde başarılıydı. Testler geçici, izole
veritabanlarında yürütüldü; mevcut proje verilerine dokunulmadı. Host macOS'ta
unixODBC eksik olduğundan ODBC testleri dağıtım imajında çalıştırıldı.
Ollama model çağrıları ve `setup_local.py` ile tam Compose kurulumu bu takip
çalışmasında yeniden sınanmadı; aşağıdaki 10 Kasım AI sonuçları tarihsel kayıttır.
Mimari, ortam bilgisi ve teslim sınırları: [REPORT.md](REPORT.md).

```sh
.venv/bin/pytest -q
.venv/bin/ruff check --config pyproject.toml .
# DB sahibi test ortamını hazırladıktan sonra:
WORKDESK_INTEGRATION=1 .venv/bin/pytest -m integration -q
```

Host birim testlerinde kullanılan paket sürümleri `requirements-tested.txt` içindedir.
Canlı Docker kontrolü `pyproject.toml` sürüm aralıklarıyla yeni oluşturulan imajda yapıldı.
Aynı sürümler için önce `pip install -r requirements-tested.txt`, ardından
`pip install --no-deps -e .` kullanılabilir.

Testler JWT imza/algoritma/issuer/audience/süre, güncel rol iptali,
sahiplik, vekâlet, ADMIN/HR sınırları, tekrar karar/ödeme, Decimal kur,
commit/rollback/havuz temizliği ve AI hata davranışını kapsar. Canlı DB
testleri ayrı işaretlidir; çalıştırılmadan PostgreSQL/GRANT/eşzamanlılık
doğrulaması yapılmış sayılmaz.

Geliştirme testleri Python 3.14, dağıtım imajı planla uyumlu Python 3.12 kullanır.
Docker imajı unixODBC ve PostgreSQL ODBC sürücüsünü kurar.

10 Kasım 2026 doğrulaması: **88 birim testi ve 9 canlı PostgreSQL/ODBC entegrasyon
testi geçti**; Ruff temiz. Docker Compose ile API, PostgreSQL ve Ollama başlatıldı;
`/health/ready` üzerinden sekiz Docker ODBC havuzu ve gerekli DB nesneleri doğrulandı.
API konteynerinden Ollama `nomic-embed-text` çağrısıyla gerçek, sıfır olmayan 768 boyutlu
embedding ve `qwen2.5:7b` ile şema doğrulamalı gerçek model yanıtı da doğrulandı. TestClient
bağımlılığında httpx kullanımı için bir deprecation uyarısı var; test
başarısızlığı yok.

`tests/sqlite_support.py` yalnızca testlerde standart kütüphanenin bellek içi
SQLite'ını kullanır; uygulamaya SQLite modu eklemez. Mevcut şema dosyasını
okur, PostgreSQL'e özel exclusion tanımlarını çıkarır ve parametreli SQL
yazma/rollback senaryolarını çalıştırır. Emre'nin kaynak dosyasını değiştirmez.

| Test edilen temel akış | Doğrulanan sonuç |
|---|---|
| Giriş → masraf taslağı → kalem/fiş → gönderim → iki insan onayı → ödeme (AI kapalı) | HTTP, SQL kayıtları, bildirim/karar geçmişi, tek ödeme |
| Eksik onaylayıcı / geçersiz alt tür | Önceden yazılan onay/üst talep kayıtları transaction ile geri alınır |
| Fiş değiştirme / yinelenen SHA | Başarılı değişimde eski dosya kaldırılır; hatada eski kayıt/dosya korunur |
| İzin, yazılım ve araç son onayı | Harici DB fonksiyonu test dublörüyle çağrı parametreleri ve türle uyumlu sonuç denetlenir; yanlış sonuçta karar geri alınır |
| Araç seçimsiz son onay / izin iptali | Araç seçimi zorunlu; izin iptali doğru aktör ve iptal bayrağıyla DB sınırına iletilir |
| Mevzuat → kaynaklı sohbet → geçmiş | Doküman/parça/mesaj/kaynak kayıtları, sahiplik; ikinci parça yazılamazsa doküman dahil rollback |
| Ana sayfa ve onay geçmişi | Başka çalışanın sayıları ve kararları gösterilmez |
| Bozuk asistan/embedding yanıtı | Kontrollü doğrulama hatası; başarısız embedding doküman yazmaz |
| ADMIN araç/yazılım yetkisi ve onay kuralı | Assets havuzu, ADMIN adımı; IT kuralı ve finans ödeme reddedilir |
| İzin hakkı ve avans | Kesirli/sınır dışı giriş reddedilir; −5 kalan bakiye sunulur, bu sınırı bozan hak azaltımı geri alınır |

Birim testlerinde Ollama, pgvector sıralaması, servis view'ları ve kaynak etkisi
fonksiyonu test dublörleriyle temsil edilir. Canlı ODBC bağlantısı, rol kimliği ve
bazı GRANT sınırları ayrı işaretli dokuz entegrasyon testiyle doğrulanır. Gerçek izin
bakiyesi değişimi, araç çakışması, lisans oluşturma ve PostgreSQL satır kilitlerinin
kapsamı için `../db/README.md` altındaki veritabanı testleri esas alınmalıdır.

Uygulama referansları: [FastAPI JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/),
[Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md).


## Raporları yeniden derleme

Repo kökünden (Google Chrome kurulu macOS ortamı):

```sh
backend/.venv/bin/pip install -r docs/diagram/requirements.txt
backend/.venv/bin/python docs/diagram/build_report_pdf.py ARA_RAPOR.md --output output/pdf/ARA_RAPOR.pdf
backend/.venv/bin/python docs/diagram/build_report_pdf.py backend/REPORT.md --output output/pdf/MURAT_TEKNIK_RAPOR.pdf
backend/.venv/bin/python docs/diagram/build_report_pdf.py backend/examples --output output/pdf/DEMO_MEVZUAT.pdf
```

Demo mevzuatı PDF'i beş sayfadır. Kaynak `.txt` dosyaları ayrı ayrı veya birleşik PDF
olarak `/policies` üzerinden yüklenebilir. Ara raporun başvurduğu [tablo kataloğu](../docs/proje/TABLOLAR.md) repodadır.
PDF üretilmesi teslimin veya ortak son okumanın tamamlandığı anlamına gelmez.
