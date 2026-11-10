# WorkDesk backend — Murat Yılmaz

Bu dizin `PROJE_PLANI.md` Faz 3, Faz 4b ve Murat’a atanmış Docker ortamı kapsamındadır. Mevcut tasarım
belgeleri, `db/`, frontend, diyagramlar ve sentetik veri üretimi değiştirilmedi.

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
docker compose --profile local-db up --build -d
docker compose exec ollama ollama pull qwen2.5:7b
docker compose exec ollama ollama pull nomic-embed-text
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
   `vehicle_id` eklenir. Red için `REJECTED` kullanılır.
6. Finans: `POST /requests/{id}/payment`, `{"bank_ref":"DEMO-001"}`.
   Ödeme tutarı istemciden alınmaz, tarihsel kurla backend'de hesaplanır.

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
başarısızsa taslak korunur. Aynı SHA-256 ikinci fiş metadata kaydını rollback
ettirir, yeni fiziksel dosya temizlenir. Aynı `/receipt` PUT çağrısı taslağın
mevcut fişini aynı file_id ile değiştirir. Eski dosya yalnızca başarılı commit
sonrası temizlenir; yinelenen SHA veya DB hatasında eski fiş korunur.
Disk ile DB arasında dağıtık transaction
yoktur; işlem ortasında süreç ölürse yetim dosya kalabilir.

İzin gün sayısı formdan alınır, tarih aralığından büyük olamaz; tatil/iş
günü takvimi belgelerde tanımlanmadığı için otomatik tatil hesabı yapılmaz.
Yıl aşan izin başlangıç yılından düşer. İzin hakları tam sayı JSON değerleriyle
girilir (0–32767); kalan bakiye en düşük −5 olabilir. Bu alt sınırı son onayda
uygulamak Emre’nin DB fonksiyonunun sorumluluğudur. ADMIN araç/lisans yönetimi
yapar ve kendisine atanmış adımda karar verir; finans ödeme veya başka
onay adımlarını aşma yetkisi kazanmaz. Ayrı IT uygulama rolü yoktur.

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

Raporlama şu anda belgelerde adı tanımlı `v_department_monthly_spend`
üzerinden çalışır. DEPT_HEAD yalnızca gerçekten başkanı olduğu departmanı
görür; alt departmanlar otomatik dahil edilmez. Diğer analitik raporların
sorgu/view uygulaması Emre'nin kapsamındadır.

## Doğrulama

```sh
.venv/bin/pytest -q
.venv/bin/ruff check --config pyproject.toml .
# DB sahibi test ortamını hazırladıktan sonra:
WORKDESK_INTEGRATION=1 .venv/bin/pytest -m integration -q
```

Testte kullanılan paket sürümleri `requirements-tested.txt` içindedir.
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
