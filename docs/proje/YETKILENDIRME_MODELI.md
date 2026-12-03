# WorkDesk — Yetkilendirme Modeli

**Karar tarihi:** 19 Ekim 2026

**Durum:** 9 DB rolü ve GRANT matrisi `db/roles.sql` içinde uygulandı; iş akışı fonksiyonu `db/functions.sql`, bütünlük kuralları `db/integrity.sql` içindedir. Rol sınırları PostgreSQL 16 üzerinde `db/tests/` ile doğrulandı (§9'daki DB düzeyi maddeler). Backend'in canlı ODBC entegrasyon testleri 10 Kasım 2026'dan beri geçiyor (`backend/tests`, `WORKDESK_INTEGRATION=1`; ayrıca `backend/tests/live_e2e.py`).

**19 Kasım 2026 güncellemesi:** Vekâlet ve yönetim ekranlarının okuma uçları (`GET /employees`, `/employees/{id}`, `/employees/{id}/leave-balances`, `/projects`, `/projects/{id}/members`, `/me`, `/me/projects`) için sütun düzeyindeki ek izinler §3, §5 ve §9'a işlendi. `db/tests/03_role_grants.sql` bu okumaları ilgili rollerle çalıştırır ve İK verisinin yönetim rolüne kapalı kaldığını doğrular.

Bu belge uygulama rolleri, PostgreSQL rolleri ve backend kontrolleri için esas kaynaktır. [Proje planı](PROJE_PLANI.md), [ara rapor](ARA_RAPOR.md) ve [tablo kataloğu](TABLOLAR.md) bu modelin özetini içerir.

## 1. Temel kararlar

- Eşleme kullanıcıya göre bire bir değil, yapılan işleme göre yapılır. FINANCE rolündeki bir çalışan kendi izin talebini normal çalışan yetkisiyle oluşturur.
- Uygulama rolleri kişinin iş yetkilerini; PostgreSQL rolleri ilgili servis işleminin veri erişimini belirler.
- Her istekte kimlik, işlem izni, kayıt kapsamı ve iş akışının mevcut durumu doğrulanır. Tanımlanmamış izinler reddedilir.
- Uygulamadaki ADMIN, PostgreSQL'deki `workdesk_admin` değildir. Uygulama yöneticisi DDL veya süper kullanıcı yetkisi kazanmaz; otomatik olarak finans veya bütün onay adımlarına erişim de kazanmaz. Yalnızca ADMIN rolüne yönlendirilmiş onay adımlarında (araç/yazılım onayı ve yedek onaylayıcı) karar verebilir.
- İlk sürümde ayrı DB rolleriyle ayrı bağlantı havuzları kullanılır. Havuzu istemci değil, backend servis kodu seçer.
- Bir iş işlemi tek bağlantı ve tek transaction içinde tamamlanır. Aynı işlem sırasında farklı havuzlara geçilmez.
- İlk sürümde kayıt kapsamını backend uygular. RLS, ayrıca tasarlanıp test edilirse eklenebilecek ikinci koruma katmanıdır; mevcut tasarımda uygulanmış kabul edilmez.

## 2. Uygulama rolleri ve izinler

`app_role` ve `employee_role` tabloları korunur. Bir çalışan birden fazla role sahip olabilir. Yeni bir izin tablosu gerekmiyor; ilk sürümde rol–izin eşlemesi backend'de merkezi ve sabit bir sözlükte tutulur.

| Rol | İşlem izinleri | Kapsam |
|---|---|---|
| EMPLOYEE | Kendi talebini oluşturma/izleme, izin bakiyesini görme, menü okuma, puan verme, kendi sohbetini kullanma | Kendi kayıtları; ortak menü/katalog verileri |
| PROJECT_LEAD | Atanmış onay adımında karar verme | Yalnızca atanmış adımlar; rol tek başına tüm taleplere erişim sağlamaz |
| DEPT_HEAD | Atanmış onay adımında karar verme, departman raporu | Yönettiği departmanlar; alt departmanlar ilk sürümde otomatik dahil değildir |
| HR | Çalışan, izin türü ve hak/bakiye yönetimi; mevzuat yükleme | İK işlemleri; rol atama veya masraf ödeme yetkisi yok |
| FINANCE | Masraf ödeme, finans raporları; atanmış finans onayı | Şirket genelindeki ilgili finans verileri; ödeme için talep ayrıca onaylı olmalı |
| CAFETERIA | Yemek, alerjen ve menü yönetimi | Yemekhane verileri |
| ADMIN | Sistem yöneticisi (şirket IT ekibi). Organizasyon, proje, uygulama rolü, onay kuralı ve ortak yapılandırma yönetimi; araç/lisans kataloğu ve atama işlemleri; mevzuat yükleme, rapor okuma; ADMIN rolüne yönlendirilmiş adımlarda (araç/yazılım onayı ve yedek onay) karar verme | İzin verilen yönetim işlemleri; tüm iş kurallarını aşan bir yetki değil |

Aktif kullanıcı hesabı ve aktif çalışan kaydı olan herkes temel çalışan işlemlerini yapabilir; bunun için EMPLOYEE kaydının ayrıca atanmış olması zorunlu değildir. Özel izinler `employee_role` üzerinden gelir. Rol birleşimi izinleri birleştirir fakat kayıt kapsamı ve kendi talebini onaylayamama gibi kuralları kaldırmaz.

Onay yetkisi kişiye atanmış adımdan, adımın atandığı role güncel üyelikten veya kişisel atama için geçerli vekâletten gelir. `approver_id` ve `approver_role_id` alanlarından tam biri doludur. HR/FINANCE/ADMIN (araç/yazılım onayı ve yedek) adımlarında ilgili role sahip, talep sahibi olmayan aktif çalışanlardan ilk karar veren adımı kapatır. Role atanan adımlar için kişisel vekâlet rol üyeliğinin yerine geçmez. Vekil, asıl kişinin HR/FINANCE gibi diğer izinlerini kazanmaz. Asıl onaylayıcının rolü ve kapsamı adım oluşturulurken doğrulanır; karar anında aktiflik ve yetkinin devam ettiği de kontrol edilir.

## 3. İşlem → PostgreSQL rolü eşlemesi

Toplam **9 PostgreSQL rolü** planlanır. Aşağıdaki tablo yetki kapsamını tanımlar; ayrıntılı tablo/kolon/fonksiyon GRANT listesi `db/roles.sql` içinde uygulanacaktır.

| İşlem / servis | DB rolü | Planlanan erişim sınırı |
|---|---|---|
| Kimlik doğrulama, temel çalışan ve talep akışı | `workdesk_app` | Kimlik/rol sorguları, gerekli katalog okumaları, talep/alt tür/kalem/fiş/onay/vekâlet işlemleri, kendi sohbet geçmişini sunma ve puanlama; çalışan aramasında ad, departman ve unvan adı (`job_title(job_title_id, name)`); rol atama, ödeme veya katalog yönetimi yok. Hesap tablosunda yalnız `employee_id, username, password_hash` okunur, `last_login_at` yalnız güncellenir |
| İK yönetimi | `workdesk_hr` | Çalışan ve izin yönetimi, mevzuat yükleme; çalışan detayı (iletişim ve istihdam bilgileri dahil), hesap özeti (`employee_id, username, last_login_at`) ve başka çalışanın izin bakiyesi okuması; parola özeti okunamaz; uygulama rolü atama yok |
| Ödeme | `workdesk_finance` | Onaylı masrafı okuma, ödeme ekleme ve aynı transaction içindeki sınırlı talep durum güncellemesi |
| Araç ve lisans yönetimi | `workdesk_assets` | Araç/yazılım katalogları ve atamalar; gerekli ilgili talep okumaları ve durum güncellemeleri |
| Yemekhane yönetimi | `workdesk_cafeteria` | Yemek, alerjen, menü ve ilişki tablolarının yönetimi |
| Uygulama yönetimi | `workdesk_management` | Departman, unvan, proje/üyelik, uygulama rolü/ataması, onay kuralı, masraf kategorisi, para birimi/kur ve mevzuat yönetimi. Rol atama ve üyelik ekranları için çalışanda yalnız `employee_id, first_name, last_name, dept_id, job_title_id, is_active`; hesapta yalnız `employee_id, username, last_login_at` okunur. E-posta, telefon, işe giriş, yönetici, istihdam türü, izin bakiyesi ve parola özeti kapalıdır |
| Raporlama | `workdesk_reporting` | Yalnızca açıkça izin verilen rapor view'larında SELECT; bütün `v_*` view'larına toplu izin verilmez |
| Asistan veri okuması ve cevap kaydı | `workdesk_chatbot` | `v_chatbot_menu`, `v_chatbot_policy` üzerinde SELECT; gerekli sohbet/kaynak kayıtlarını ekleme; masraf/çalışan tablolarını okuma yok |
| Kurulum / migration | `workdesk_admin` | Şema ve GRANT yönetimi; normal uygulama trafiğinde kullanılmaz |

Onay işlemleri, onaylayıcının uygulama rolünden bağımsız olarak `workdesk_app` ile yürür. FINANCE kullanıcısının onayı `workdesk_app`, ödeme işlemi `workdesk_finance` kullanır. Mevzuat yükleme HR için `workdesk_hr`, ADMIN için `workdesk_management` havuzuna yönlenir; ADMIN'in araç/lisans işlemleri `workdesk_assets` havuzunu kullanır; seçim sunucuda doğrulanmış izne göre yapılır.

### 3.1 Ortak yan etkiler ve kısıtlı iş akışları

- Yazma yapan servis rollerine ihtiyaçları kadar `audit_log` INSERT ve bildirim oluşturma izni verilir. Runtime rollerine audit kayıtlarını değiştirme veya silme izni verilmez.
- `workdesk_app` bütün tablolara genel yazma yetkisi almaz. Kimlik doğrulama için gereken parola özeti yalnızca sunucuda kullanılır; API yanıtlarına veya rapor view'larına konmaz.
- İzin son onayı gibi işlemler farklı alanlara dokunur. `workdesk_app` üzerinden genel bakiye/lisans yönetimi açmak yerine, son onay ve kaynak yan etkilerini aynı transaction içinde yapan dar kapsamlı DB fonksiyonları planlanır. Bunlar geçerli durum, bakiye ve tekrar işleme kontrollerini uygular.
- Ayrıcalıklı fonksiyon gerekirse sabit ve güvenli `search_path`, şema adıyla nesne referansları, sınırlı sahip yetkileri ve yalnızca gerekli role EXECUTE kullanılır; PUBLIC EXECUTE kaldırılır. Bu fonksiyonlar backend kimlik doğrulamasının yerini almaz.
- `workdesk_chatbot` rolüne masraf verisi yazma izni verilmez.
- Menü kalemi kaldırma ve rol atamasını geri alma gibi işlemler için gerekli ilişki tablolarında hedefli DELETE verilebilir. Bu, bütün tablolara DELETE yetkisi anlamına gelmez.

## 4. Backend istek akışı

1. **Kimlik doğrulama:** JWT imzası, izin verilen algoritma, süre ve beklenen issuer/audience doğrulanır. Token öznesinden kullanıcı bulunur; kullanıcı hesabı ve `employee.is_active` kontrol edilir.
2. **Güncel izinler:** Roller veritabanından okunur. İlk sürümde eski JWT rol iddiaları yetki kaynağı sayılmaz. Rol kaldırılması sonraki istekte etkili olur.
3. **İşlem izni:** Endpoint'in sabit izin kodu merkezi yetki katmanında kontrol edilir. Örnekler: `request.create`, `expense.pay`, `employee.manage`, `role.assign`.
4. **Kayıt kapsamı:** Talep sahipliği, departman, atama, vekâlet ve ilgili kaynağa erişim doğrulanır. İzin kontrolü liste, detay, dosya indirme ve rapor/export işlemlerinin tamamına uygulanır.
5. **Durum ve güncelleme:** Yazma işlemlerinde değişebilir koşullar transaction içinde ilgili satırlar kilitlendikten sonra yeniden kontrol edilir. Geçersiz durum geçişi reddedilir.
6. **Denetim:** `audit_log.actor_id` doğrulanmış kullanıcıdan gelir. İstemcinin gönderdiği aktör, rol, talep sahibi veya karar veren alanları kimlik kaynağı değildir.

Frontend'deki menü/buton görünürlüğü yalnızca kullanıcı deneyimidir. İstek gövdesi alanları işlem bazında izin listesiyle kabul edilir; kullanıcı `status`, `requester_id` veya rol alanlarını göndererek yetki kazanamaz. Başkası adına çalışan/atama işlemleri yalnızca ilgili yönetim endpoint'lerinde yapılır. SQL sorguları parametreli yazılır.

FastAPI tarafında sorumluluklar:

- `get_current_user`: kimlik ve aktiflik doğrulaması.
- `require_permission`: merkezi işlem izni kontrolü.
- Servis/policy katmanı: kayıt kapsamı, vekâlet ve iş kuralları.
- Repository katmanı: parametreli SQL ve zorunlu kapsam filtreleri.
- Transaction yardımcısı: tek bağlantıda commit/rollback; bağlantı havuza dönmeden açık transaction temizlenir.

## 5. Kayıt bazlı kurallar

| İşlem | Zorunlu kontrol |
|---|---|
| Talep görüntüleme / fiş indirme | Sahibi, atanmış onaylayıcı/geçerli vekil veya ilgili işlem için yetkili servis kullanıcısı olması |
| Karar bilgisi (talep detayı) | TL toplamı, kategori limiti ve lisans maliyeti talebi görebilene; talep sahibinin **ilgili** izin bakiyesi ve boş araç listesi yalnız talep sahibine veya o anda karar verebilene |
| Talep düzenleme | Sahibi olması ve ilk sürümde DRAFT durumunda bulunması |
| Onaylı izin iptali | Talep sahibi yalnızca başlangıç gününden önce iptal eder; tarih DB `CURRENT_DATE` ile karşılaştırılır |
| İK izin düzeltmesi | Ayrı yönetim ucu, güncel HR rolü, başka çalışana ait APPROVED izin ve zorunlu gerekçe; gerçek aktör audit'e, bildirim talep sahibine yazılır |
| Onay verme | Adımın PENDING olması; atanmış kişi, atanmış rolün güncel üyesi veya kişisel atama için geçerli vekil olması; kendi talebi olmaması |
| Departman raporu | DEPT_HEAD için `department.head_employee_id` ile doğrulanan departman filtresi; istemcinin serbest departman seçimine güvenilmez |
| Ödeme | FINANCE izni; EXPENSE türü, APPROVED durum, henüz ödeme bulunmaması |
| Rol atama | ADMIN izni; rol değişikliği denetim kaydı; HR rolü tek başına yeterli değil |
| Sohbet geçmişi | `chat_session.employee_id` doğrulanmış kullanıcıyla eşleşmeli |
| Vekâlet | Asıl onaylayıcı korunur; vekâlet tarih/tür kapsamı karar anında geçerli olmalı; aynı asıl onaylayıcının tarihleri çakışan vekâletleri türden bağımsız reddedilir. Tamamen geçmişte kalan vekâlet verilemez. Yalnız veren sonlandırabilir: kullanılmamışsa silinir, kullanılmışsa bitişi düne çekilir (`workdesk_app`: `approval_delegation` DELETE ve yalnız `end_date` UPDATE) |
| Parola belirleme | İK, ADMIN veya FINANCE rolündeki başka bir hesabın parolasını değiştiremez; ADMIN kendi ADMIN rolünü kaldıramaz |
| Rapor | `workdesk_reporting` yalnız `v_department_monthly_spend`, `v_department_approval_duration`, `v_project_license_cost` view'larını okur; DEPT_HEAD başkanı olduğu departmanla sınırlıdır |
| Çalışan arama (`GET /employees`) | `delegation.manage` (PROJECT_LEAD, DEPT_HEAD, HR, FINANCE, ADMIN) yalnız hesabı olan, aktif ve kendisi dışındaki çalışanları görür. `employee.manage` (HR) veya `role.assign` (ADMIN) hesapsız çalışanları da görür, `include_inactive=true` ile pasifleri ekleyebilir. Yanıt yalnız ad, soyad, departman, unvan ve aktiflik içerir; en çok 50 satır |
| Çalışan detayı (`GET /employees/{id}`) | HR veya ADMIN. HR `workdesk_hr` ile iletişim/istihdam ayrıntılarını da alır; yalnız ADMIN olan kullanıcı `workdesk_management` ile çalışan özeti, hesap özeti ve rollerle sınırlıdır |
| Başka çalışanın izin bakiyesi | Yalnız `leave.manage` (HR), `workdesk_hr` havuzu |
| Proje listesi ve üyeleri | Yalnız `organization.manage` (ADMIN), `workdesk_management` havuzu |
| Profil ve proje seçimi (`/me`, `/me/projects`) | Yalnız oturum sahibinin kaydı; projeler talep açmadaki aktif üyelik kuralıyla (`validate_project`) aynı koşulla listelenir |

Kişisel atamada `approval_step.approver_id` asıl onaylayıcıyı, rol atamasında `approver_role_id` yetkili rolü tutar. `decided_by_id` gerçek karar vereni, `delegation_id` kullanılan kişisel vekâleti kaydeder. Vekilin onay kutusu aktif kişisel vekâletleri de sorgular.

Güncel proje belgelerindeki yönlendirme korunur: PROJECT_LEAD adımı projeli taleplerde liderine, projesiz taleplerde yöneticisine gider. Kendi talebini onaylayacak kişi yerine yöneticiye yönlendirilir. DEPT_HEAD için departman hiyerarşisinde uygun başkan aranır. HR/FINANCE/ADMIN adımları ilgili role atanır; uygun onaylayıcı bulunamazsa ADMIN rolüne yönlendirilir. Bu yedek atama ADMIN'e başka adımları veya kendi talebini onaylama hakkı vermez. Uygun aktif admin de yoksa işlem açık hata/bildirimle müdahale bekler; kendiliğinden onaylanmaz.

Karar anında aktiflik ve üyelik tekrar kontrol edilir. Kişisel atamadaki kişinin pasife alınması veya yetkisini kaybetmesi durumunda yetkili yeniden atama gerekir. Rol adımlarında kalan uygun üyeler karar verebilir.

## 6. Onay transaction örneği

```text
POST /requests/{id}/approve
  Kimliği ve işlem erişimini doğrula
  workdesk_app bağlantısı al, transaction başlat
  Talebi ve ilgili onay adımını kilitle
  Aktiflik, kişi/rol ataması veya kişisel vekâlet, sahiplik ve PENDING durumunu doğrula
  Kararı ve gerçek karar vereni kaydet
  Sonraki adımı aç veya talebi sonuçlandır
  Son onaysa ilgili kaynak yan etkisini uygula
    İzin için ortak bakiye satırını da kilitle
    Tekrar işleme ve bakiye kontrolü yap (onay sonrası kalan bakiye −5'in altına inemez)
  Bildirim ve audit log ekle
  COMMIT; hata varsa ROLLBACK
```

Ödeme transaction'ında da talep kilitlenir; ödeme ekleme, durum güncelleme ve log aynı finans bağlantısında yapılır. `reimbursement_payment.request_id` UNIQUE kısıtı ikinci ödemeye karşı ek güvence sağlar. Transaction içinde başka servis havuzuna geçilmez veya uzun AI çağrısı yapılmaz.

## 7. Bağlantı havuzları ve güven sınırı

| Havuz | Rol |
|---|---|
| `app_pool` | `workdesk_app` |
| `hr_pool` | `workdesk_hr` |
| `finance_pool` | `workdesk_finance` |
| `assets_pool` | `workdesk_assets` |
| `cafeteria_pool` | `workdesk_cafeteria` |
| `management_pool` | `workdesk_management` |
| `reporting_pool` | `workdesk_reporting` |
| `chatbot_pool` | `workdesk_chatbot` |

Bu roller backend'in servis bağlantılarıdır; her çalışan için PostgreSQL hesabı açılmaz. Runtime rolleri tablo sahibi, süper kullanıcı veya BYPASSRLS sahibi olmaz ve birbirlerinin ayrıcalıklarını miras almaz. Migration kimlik bilgisi normal backend havuzlarına verilmez. Parolalar kaynak kodda tutulmaz.

Ayrı havuzlar yanlış servis işlemlerinin erişimini sınırlar; tüm havuz kimlik bilgilerini taşıyan backend sürecinin tamamen ele geçirilmesine karşı bağımsız izolasyon sağlamaz. Güvenilir backend, son kullanıcı kimliğini ve kayıt kapsamını uygulamakla yükümlüdür.

`SET LOCAL ROLE` tek bağlantı kimliğiyle alternatif olabilir, ancak ilk sürümün seçimi değildir. Kullanılırsa rol adı sabit sunucu eşlemesinden gelir, rol üyeliği sınırlandırılır ve transaction dışında rol durumu bırakılmaz. İstemcinin rol adı göndermesine izin verilmez.

## 8. Raporlar, asistan ve RLS

GRANT, tablo/view erişimini sınırlar; aynı nesnedeki çalışan veya departman satırlarını kendiliğinden ayırmaz. İlk sürümde backend kapsamı SQL sorgusuna zorunlu filtre olarak ekler. Rapor view'ları yalnızca gereken kolonları sunar; kimlik bilgileri ve sohbet içerikleri raporlama rolüne açılmaz.

Asistan menü/mevzuat okuması için sabit, izinli araç sorguları kullanır. Modelin ürettiği serbest SQL çalıştırılmaz. Sohbet geçmişini kullanıcıya sunma işi `app_pool` üzerinden sahiplik kontrolüyle yürür. Cevap/kaynak ekleme işlemleri güvenilir backend tarafından doğru oturumla ilişkilendirilir; oturum açma ve zaman alanlarını güncelleme için gereken dar izinler DDL aşamasında açıkça verilir.

RLS sonradan eklenirse doğrulanmış kullanıcı bağlamı transaction kapsamında iletilmeli, eksik bağlam erişimi reddetmeli, SELECT ve yazma politikaları birlikte tasarlanmalıdır. Tablo sahibi/süper kullanıcı/BYPASSRLS istisnaları ve view üzerinden erişim ayrıca test edilmelidir. Backend'in belirlediği kullanıcı bağlamı bağımsız bir kimlik doğrulama mekanizması değildir.

## 9. Kabul ve yetki testleri

- Çalışan A, çalışan B'nin talebini, fişini veya sohbetini ID değiştirerek okuyamaz.
- PROJECT_LEAD rolü bulunan ama adıma atanmayan kişi onay veremez.
- Role atanan adımda güncel üye karar verebilir; üye olmayan veya kendi talebinin sahibi veremez. ADMIN yalnızca ADMIN rolüne atanmış adımda karar verebilir.
- Geçerli vekil onay verebilir; süresi dolmuş/yanlış türde vekâlet veya kendi talebi için veremez.
- FINANCE rolü kaldırılan kullanıcı eski JWT ile yeni ödeme yapamaz.
- HR uygulama rolü atayamaz; ADMIN doğrudan finans ödemesi veya kendine onay veremez.
- Aynı onay/ödeme iki kez işlendiğinde ikinci işlem kaynakları yeniden değiştirmez.
- İki ayrı izin onayı kalan bakiyeyi −5'in altına indirdiğinde işlemlerden biri reddedilir.
- `workdesk_app` ile doğrudan rol ataması, ödeme ve genel bakiye yönetimi reddedilir; izinli son onay fonksiyonu gerekli yan etkileri atomik uygular.
- Reporting ve chatbot rolleri yetkisiz ham tabloları okuyamaz; runtime rolleri DDL ve audit UPDATE/DELETE yapamaz.
- Departman filtreleri liste, rapor ve export yollarında çalışır.
- Yönetim rolü rol atama ve proje ekranları için çalışan adını, unvan numarasını ve hesap özetini okuyabilir; e-posta, telefon, işe giriş, yönetici, istihdam türü, izin bakiyesi ve parola özetini okuyamaz. İK rolü hesap özetini okuyabilir, parola özetini okuyamaz. `workdesk_app` unvanın yalnız numarasını ve adını okur.
- Transaction hatasında bütün değişiklikler geri alınır; havuzdan yeniden alınan bağlantıda önceki işlemin durumu kalmaz.

## 10. Uygulama işleri ve kaynaklar

Uygulananlar: `db/roles.sql` izin matrisi, dar kapsamlı iş akışı fonksiyonu, DB düzeyi yetki testleri (`db/tests/`, 19 Kasım 2026: 271 SQL + 10 eşzamanlılık kontrolü) ve canlı ODBC üzerinden backend entegrasyon testleri (`WORKDESK_INTEGRATION=1`). Bu belge yeni iş tablosu eklemez; tablo sayısı 41, uygulama rolü sayısı 7 olarak kalır (`docs/proje/TABLOLAR.md`, `db/schema.sql`, `db/seed_minimal.sql`).

- [PostgreSQL 16 — SET ROLE](https://www.postgresql.org/docs/16/sql-set-role.html): rol geçişi, üyelik ve LOCAL kapsamı.
- [PostgreSQL 16 — Row Security Policies](https://www.postgresql.org/docs/16/ddl-rowsecurity.html): satır politikaları ve bypass istisnaları.
