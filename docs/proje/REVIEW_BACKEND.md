# WorkDesk — Backend Commit İncelemesi (Murat)

**Tarih:** 30 Ekim 2026
**İncelenen commit'ler:** `853e0ff` (feat: WorkDesk API ve yerel AI akışları), `4c35645` (fix: akış ve izinlerin güncel tasarımla hizalanması)
**Yöntem:** `backend/` kodu okundu (tüm `workdesk/*.py`, `DB_CONTRACT.md`, `README.md`, `compose.yaml`, `Dockerfile`). Veritabanı sınırı gerçek PostgreSQL 16 + pgvector üzerinde
`db/tests/` ile sınandı: backend'in her havuzda çalıştırdığı SQL ifadeleri ilgili rolle çalıştırıldı.
**Çalıştırıldı:** `pytest` (Python 3.14, `requirements-tested.txt`): başlangıçta 79 geçti / 9 atlandı (README ile aynı); `ruff` 6 import sıralama hatası verdi (README "temiz" diyordu). **Çalıştırılmadı:** canlı ODBC (`unixodbc` kurulu değil), Ollama, Docker build.

> **Düzeltildi (aynı değişiklik kümesinde):** bulgular 1, 2, 3, 4, 5 ve ruff hataları giderildi; her biri için regresyon testi eklendi (87 geçti / 9 atlandı). Düzeltmeler olmadan 6 yeni test düşüyor.

> **10 Kasım 2026 çalışma zamanı doğrulaması:** Bu incelemede çalıştırılamayan dokuz canlı ODBC testi artık geçiyor. API Docker imajı kuruldu; Compose ağındaki PostgreSQL ve Ollama ile servis bağlantısı, sekiz havuz ve giriş akışı doğrulandı. Güncel kurulum adımları `backend/README.md` içindedir.

Etiketler: **[DB]** = gerçek PostgreSQL'de doğrulandı, **[Kod]** = kod okunarak tespit edildi.

> **11 Kasım 2026 güncellemesi:** 6 (giriş denemesi sınırı), 7 (PDF fiş yapısı) ve 8 (başlangıç gününden itibaren çalışan iptalinin engellenmesi, gerekçeli İK düzeltmesi) uygulandı. Kurulum için `backend/setup_local.py`, kapsam dışı sohbet için OTHER yanıtı eklendi. Docker başlatıldıktan sonra 126 test (9 canlı ODBC dahil), 254 SQL kontrolü, 10 eşzamanlılık kontrolü ve 37 gerçek ODBC/HTTP kontrolü geçti. Yeni İK düzeltmesinin aktörü ve bakiye iadesi DB üzerinde doğrulandı; uygulama hatası bulunmadı. Ruff ve önceki frontend üretim derlemesi başarılı. Tarihsel bulgular aşağıda korunmuştur.

## Genel değerlendirme

Mimari tasarım belgeleriyle uyumlu ve sağlam: ham SQL tamamen parametreli, her istekte kullanıcı/rol veritabanından yeniden okunuyor, havuzlar kimlikle
doğrulanıyor (`current_user`, `rolsuper`, `rolbypassrls`), her iş tek transaction'da ve hata durumunda bağlantı temizleniyor, kilit sırası
(talep → adım → bakiye) tutarlı, vekâlet asıl onaylayıcıyı koruyor. Hata işleyicisi bağlantı bilgisi ve SQL sızdırmıyor. Aşağıdaki bulgular tasarımı
bozmuyor; çoğu uygulama ayrıntısı veya DB ile sınır uyumsuzluğu.

`backend/DB_CONTRACT.md` içinde "canlı ortamda doğrulanmamış" denen maddelerin DB tarafı artık doğrulandı (`db/tests/run.sh`, 241 SQL kontrolü + 10 eşzamanlılık kontrolü):
eşzamanlı iki izin onayında −5 sınırı (ikinci işlem kilitte bekleyip reddediliyor), gerçek araç exclusion ihlali, son onay fonksiyonu ve lisans etkileri, tüm GRANT sınırları.

## Bulgular

### 1. [Orta] [DB] HR hesap/parola ucu `excluded.password_hash` ile en az yetkiyle çalışmıyor
`backend/workdesk/admin.py:202-208` — `INSERT ... ON CONFLICT (employee_id) DO UPDATE SET username = excluded.username, password_hash = excluded.password_hash`.
PostgreSQL, `excluded.<kolon>` okumalarında o kolonda **SELECT** yetkisi ister. `workdesk_hr` yetkilendirme modeli gereği parola özetlerini okuyamaz
(`docs/proje/YETKILENDIRME_MODELI.md` §3.1), bu yüzden ifade `42501` ile reddedilir ve uç 503 verir.
Sınama: `db/tests/03_role_grants.sql` ("hr: excluded.password_hash biçimi reddedilir"). Değerleri parametre olarak bağlayan biçim
(`DO UPDATE SET username = ?, password_hash = ?`) en az yetkiyle çalışır ve testlidir.
**Öneri:** `excluded.*` yerine parametreleri iki kez bağlayın. DB'yi gevşetmek (HR'ye özet okuma) önerilmez: tüm çalışanların bcrypt özetlerine çevrimdışı saldırıya kapı açar.

### 2. [Orta] [Kod] FINANCE ve ADMIN başkalarının taslak talep ve fişlerini okuyabiliyor
`backend/workdesk/workflow.py:111-119` (`can_read`) — `expense.pay` yetkisi olan herkes **her** masraf talebini, `asset.manage` yetkisi olan herkes **her** araç/yazılım talebini
durumundan bağımsız okuyabiliyor. `download_receipt` (`main.py:281`) aynı kontrolü kullandığı için FINANCE, başka çalışanların **DRAFT** masraflarının fiş görsellerini de indirebilir.
`docs/proje/YETKILENDIRME_MODELI.md` §5 "ilgili işlem için yetkili servis kullanıcısı" der; ödeme/atama için ilgili durum APPROVED/FULFILLED'dır.
**Öneri:** finans için `status IN ('APPROVED','FULFILLED')`, varlık yönetimi için `status <> 'DRAFT'` koşulu ekleyin; `GET /requests/{id}` ve `/receipts/{id}` için "başka çalışanın taslağı" testi yazın.

### 3. [Düşük] [DB] Taslak güncellemesi `request_type` kolonunu da SET ediyor
`workflow.py:145-161` — `common` içinde `request_type` var ve `UPDATE request SET request_type=?, ...` ile değişmeyen tür yeniden yazılıyor. Bu yüzden `workdesk_app`'e
`UPDATE (request_type)` yetkisi vermek zorunda kalındı (`db/roles.sql`; test ilk koşuda `permission denied` verdi). Tür zaten bileşik FK ile korunuyor, ama gereksiz yetki.
**Öneri:** UPDATE'ten `request_type` çıkarılırsa bu yetki geri alınabilir.

### 4. [Orta] [Kod]+[DB] DB iş kuralı hataları kullanıcıya genel 409 olarak dönüyor
`main.py:46-66` — `23*`, `40001`, `40P01`, `P0001` durumları tek bir genel mesaja çevriliyor. `workdesk_apply_request_effect` kullanıcıya yönelik, Türkçe anlamlı mesajlarla hata verir
(ör. "kalan bakiye -5 günün altına inemez", "bakımdaki araç atanamaz", "araç talebi aktif değil"). Kullanıcı bakiyesinin neden yetmediğini göremez.
**Öneri:** `P0001` (ve fonksiyonun `23514` bakiye hatası) için `exc.args[1]` içindeki mesajın sonuna kadar ilk satırını döndürün; `23505` (UNIQUE) için yalnızca genel mesaj kalsın (özet/SHA sızdırmamak için).

### 5. [Orta] [Kod] `compose.yaml` yalnızca `schema.sql` yüklüyor; `/health/ready` hiç yeşil olmaz
`backend/compose.yaml` — `local-db` profili yalnızca `../db/schema.sql` bağlıyor (`10-schema.sql`). `README.md` bunu belgeliyor, ancak roller/view'lar/fonksiyon artık hazır.
**Öneri (Emre'nin dosyaları hazır):** `integrity.sql`, `functions.sql`, `views.sql`, `roles.sql` sırayla `20-…`, `30-…`, `40-…`, `50-…` olarak `docker-entrypoint-initdb.d`'ye eklenmeli;
rol parolaları için `db/set-role-passwords.sh` ayrıca çalıştırılmalı (parola dosyada tutulmaz). Bu değişiklik Murat'ın dosyasında olduğu için yapılmadı.

### 6. [Düşük] [Kod] Giriş ucunda deneme sınırı yok
`main.py:98-115` — başarısız girişler için gecikme/kilit yok. bcrypt maliyeti saldırıyı yavaşlatır ama sınırlama yok; ders kapsamında kabul edilebilir, belgelenmesi yeterli.

### 7. [Düşük] [Kod] Fiş PDF'i yalnızca başlık baytlarıyla doğrulanıyor
`storage.py:28-31` — `%PDF-` ile başlayan her içerik `application/pdf` olarak kaydedilir. `pypdf` zaten bağımlılık; yüklemede `PdfReader` ile ilk sayfanın okunabilirliği kontrol edilebilir.

### 8. [Düşük] [Kod] Onaylı iznin iptali tarih kontrolsüz
`workflow.py:339-340` — talep sahibi APPROVED izni, izin günleri geçmiş olsa bile iptal edip günleri iade ettirebilir. DB fonksiyonu bunu kısıtlamaz (iş kuralı belirsiz).
**Öneri:** ürün kuralı belirleyin (ör. başlangıç tarihinden sonra iptal yalnızca İK).

### 9. [Bilgi] Mükerrer mantık
`v_my_pending_approvals` (DB) ve `main.py:317-339` + `workflow.step_authority` aynı yetki mantığını iki yerde tutuyor. Fark çıkarsa Onay Kutusu ile `decide` çelişir. Backend'in karar anındaki
kontrolü esas olduğu için sorun yok; view yalnızca raporlama/ikinci güvence içindir.

### 10. [Bilgi] Test altyapısı
`tests/sqlite_support.py` SQLite ile mantığı sınıyor (kilit, exclusion, GRANT, pgvector sınanamaz — dosyada da yazıyor). `db/tests/` bu açığı kapatıyor; `WORKDESK_INTEGRATION=1` testleri canlı ODBC ile hâlâ çalıştırılmadı.

## Uyum doğrulaması (olumlu)

Aşağıdaki backend ifadeleri gerçek PostgreSQL'de ilgili rolle **hatasız çalıştı** (`db/tests/03_role_grants.sql`): giriş, `load_user`, talep+alt tür oluşturma (`RETURNING` ve sequence),
masraf kalemi upsert, fiş ekleme/değiştirme/CASCADE silme, onay adımı oluşturma/aktivasyon/karar, red sonrası araç serbest bırakma, vekâlet, onay kutusu sorgusu,
menü + puan upsert, sohbet kaydı, finans ödeme transaction'ı, assets/cafeteria/management yönetim ifadeleri, reporting ve chatbot view sorguları (pgvector `<=>` dahil).
Durum geçişleri (`submit`, `decide`, `cancel`, `pay`) ve yeniden atama dizileri bütünlük tetikleyicileri açıkken baştan sona yeniden oynatıldı (`db/tests/04_backend_flows.sql`) ve çalışıyor.

## Frontend'den istekler (Ata, 17 Kasım 2026)

**18 Kasım güncellemesi.** Aşağıdaki 11–15 numaralı istekler bu dalda uygulandı.
Yetkiler, yanıt alanları ve eski veritabanlarında uygulanacak izin güncellemesi
[backend kullanım kılavuzunda](../../backend/README.md#arayüz-için-okuma-uçları) yer alıyor.
Arayüzdeki bağlantı işleri [ekip görev durumunda](EKIP_GOREV_DURUMU.md) listeleniyor.

Frontend'de iki ekran kaldı: **Vekâlet** ve **Yönetim**. İkisinin de yazma uçları hazır (`POST /delegations`, `admin.py` içindeki `PUT`/`DELETE` uçları), ama kayıtları **okuyan/listeleyen** uç yok. Bu yüzden kullanıcı vekili veya üzerinde işlem yapacağı çalışanı ancak numarasını elle yazarak seçebiliyor. Aşağıdakiler eklenirse iki ekran da tamamlanır. Öncelik sırasıyla:

### 11. [Yüksek] Çalışan arama: `GET /employees?q=&limit=`
- **Kim kullanır:** vekâlet ekranında vekil seçimi (`delegation.manage` olan herkes), yönetim ekranında çalışan seçimi.
- **Dönüş:** `employee_id`, `first_name`, `last_name`, `dept_id`, departman adı, unvan, `is_active`. Yalnızca bu alanlar yeterli (e-posta/telefon gerekmez).
- **Davranış:** `q` ad, soyad veya kullanıcı adında arama (ILIKE), varsayılan yalnızca aktif çalışanlar, `limit` en çok 50.

### 12. [Yüksek] `/me` yanıtına ad soyad
- Şu an `{employee_id, dept_id, roles}` dönüyor; menüde ve başlıkta "Çalışan #121" yazıyor. `first_name`, `last_name` (varsa departman adı) eklenmesi yeterli.

### 13. [Orta] Kullanıcının projeleri: `GET /me/projects`
- **Kim kullanır:** Yeni talep formundaki "Proje" alanı (şu an elle sayı giriliyor). `validate_project` ile aynı kural: bugün üyesi olunan ve kapanmamış projeler.
- **Dönüş:** `project_id`, `code`, `name`, `role_in_project`.

### 14. [Orta] Yönetim ekranı için okuma uçları
- `GET /employees/{id}`: çalışan bilgisi + hesabı var mı / kullanıcı adı / `last_login_at` + mevcut rolleri (`role_id`, `code`). Rol ver/al ve hesap aç/kapat ekranı mevcut durumu göstermek için buna ihtiyaç duyuyor.
- `GET /employees/{id}/leave-balances`: İK'nın bakiye düzeltmesinden önce mevcut bakiyeyi görmesi için (`PUT /leave-balances/...` var, okuma yok).
- `GET /projects` ve `GET /projects/{id}/members`: proje üyeliği ekleme ekranı için.
- Bu uçlar `admin.py`'deki mevcut izin kontrolleriyle (`employee.manage`, `role.assign`, `organization.manage`) korunabilir.

### 15. [Düşük] Kullanıcının kendi yemek puanı
- `GET /menus` yanıtına kullanıcının kendi puanı (`my_rating`) eklenirse yemek takviminde verilen yıldızlar sayfa yenilenince de görünür. Şu an yalnızca ortalama dönüyor.

> Not: Döviz kuru yönetimi ekranı için ek uca gerek yok (`/catalogs/currency` + `PUT /currencies/...` yeterli); frontend tarafında yapılacak.

