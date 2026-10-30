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
iş endpoint'leri kullanılamaz; uçtan uca canlı entegrasyon henüz çalıştırılmadı. Ollama yalnızca asistan/embedding
için gereklidir; masraf akışı AI çağrısı yapmaz. Ayrıntılı arayüz
ve kabul sınırları: [DB_CONTRACT.md](DB_CONTRACT.md).

## Yerel çalıştırma

Python 3.12+ gerekir. Komutlar bu dizinde çalıştırılır:

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
cp .env.example .env
python3 -c 'import secrets; print(secrets.token_urlsafe(48))'
# Üretilen değeri .env içinde WORKDESK_JWT_SECRET olarak yazın.
.venv/bin/uvicorn workdesk.main:app --reload --host 127.0.0.1 --port 8000
```

- Swagger: http://127.0.0.1:8000/docs
- Süreç kontrolü: `GET /health/live` (DB olmadan 200)
- DB hazırlık kontrolü: `GET /health/ready` (sekiz havuz + nesneler; eksikte 503)
- OpenAPI: `GET /openapi.json`

macOS'ta canlı ODBC için `unixodbc` ve `psqlodbc` kurulmalı; driver adı
`odbcinst -q -d` ile doğrulanıp bağlantı metnine yazılmalı. Linux Dockerfile
bu sürücüleri kurar. `.env` içine her servis için ayrı sınırlı bağlantı
metni yazılır. Parola/token/DSN git'e eklenmez. Veritabanı şeması, roller
ve örnek hesaplar ilgili ekip üyeleri tarafından hazırlanmalıdır.

## Backend + yerel AI konteynerleri

Aşağıdaki komutlar ileride kurulum yapılacağı zaman içindir; bu güncellemede
kurulum, model indirme veya servis başlatma yapılmadı.

```sh
docker compose up --build -d
docker compose exec ollama ollama pull qwen2.5:7b
docker compose exec ollama ollama pull nomic-embed-text
```

Varsayılan Compose API ve Ollama içerir; harici DB adresi `.env` ile belirlenir.
İsteğe bağlı `local-db` profili PostgreSQL 16 + pgvector içerir. Kullanmak için
önce `.db-password` dosyasına yalnızca DB kurulum parolası yazılmalıdır.
Bu dosya git ve Docker build kapsamı dışındadır; secret yalnızca DB'ye bağlanır,
API'ye aktarılmaz. Ardından `docker compose --profile local-db up --build -d`
kullanılır. API'nin servis DSN'lerinde `SERVER=db` ve her havuzun ayrı runtime
hesabı belirtilmelidir. Yerel imaj TLS yapılandırmaz; TLS zorunlu DSN kullanımı
ayrıca sertifika yapılandırması gerektirir.

Profil `../db/` altındaki `schema`, `integrity`, `functions`, `views`, `indexes_analytics` ve
`roles` SQL dosyalarını salt okunur bağlar ve **yalnızca boş DB volume'unun ilk açılışında**
sırayla çalıştırır. Mevcut DB'yi migrate etmez ve seed üretmez. Roller parolasız oluşur;
`/health/ready` için `../db/set-role-passwords.sh` ile parolalar atanmalı ve `.env`
içindeki sekiz bağlantı metni bu parolalarla doldurulmalıdır.
Docker yapılandırması statik test edilir; canlı container kurulumu doğrulanmadı.

Fişler JPEG, PNG veya PDF olarak saklanır ve yetkili insan onaylayıcı tarafından
incelenir. Fiş worker'ı veya görsel model gerekmiyor. Ollama yalnızca yerel
BEM Asistan ve mevzuat embedding çağrılarını alır; model/URL sunucu ayarıdır.
Cloud model etiketleri kullanılmamalıdır.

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
ile sohbet edilir. Kaynaklarda doc_id/chunk_no/title/version döner;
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

Geliştirme ortamında Python 3.14 üzerinde test edildi; dağıtım Dockerfile'ı
planla uyumlu Python 3.12 kullanır. Docker daemon ve unixODBC bu makinede
hazır olmadığından Docker build, gerçek ODBC ve model inference bu çalışmada
doğrulanamamıştır. Canlı bağlantı bilgileri sağlanmamıştır.

30 Ekim 2026 son doğrulaması: **79 test geçti, 9 canlı DB testi atlandı**;
Ruff temiz. Bu tamamlamada paket/sürücü/model kurulumu veya servis başlatma
yapılmadı; mevcut sanal ortam kullanıldı. TestClient bağımlılığında httpx
kullanımı için bir deprecation uyarısı var; test başarısızlığı yok.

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

Ollama, pgvector sıralaması, servis view'ları ve kaynak etkisi fonksiyonu
bu senaryolarda test dublörleriyle temsil edilir. Gerçek izin bakiyesi
değişimi, araç çakışması, lisans oluşturma, PostgreSQL satır kilitleri,
ODBC ve GRANT sınırları doğrulanmış **değildir**. Bu sınırlar yalnızca
canlı PostgreSQL entegrasyonu tamamlandığında doğrulanabilir.

Uygulama referansları: [FastAPI JWT](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/),
[Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md).
