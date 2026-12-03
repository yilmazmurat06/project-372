# WorkDesk — Tasarım İncelemesi

**Tarih:** 17 Ekim 2026  
**İncelenen dosyalar:** `docs/proje/PROJE_PLANI.md`, `docs/proje/ARA_RAPOR.md`, `docs/proje/TABLOLAR.md` ve `docs/diagram/build_schema.py`

> **19 Ekim 2026 güncellemesi:** Yetkilendirme kararları [YETKILENDIRME_MODELI.md](YETKILENDIRME_MODELI.md) belgesine taşındı ve proje belgeleri buna göre güncellendi. Aşağıdaki bulgular 17 Ekim tarihli tasarım incelemesini korur. Özellikle vekâletin asıl onaylayıcıyı koruması ve kayıt bazlı onay kontrolü artık tasarım kararıdır; Uzaktan alınan güncellemeler ayrıca DDL taslağı (`db/schema.sql`), EER diyagramı ve tasarım düzeltmeleri içerir. Bu not eski bulguların tamamının yeniden test edildiği anlamına gelmez; backend yetkilendirmesi, SQL roller ve yetki testleri henüz tamamlanmış değildir.

> **30 Ekim 2026 güncellemesi (veritabanı uygulaması):** Aşağıdaki bulguların veritabanı tarafı `db/` altında uygulandı ve PostgreSQL 16 + pgvector üzerinde `db/tests/run.sh` ile sınandı.
> Backend davranışı için bkz. [REVIEW_BACKEND.md](REVIEW_BACKEND.md).
>
> | # | Bulgu | Durum |
> |---|-------|-------|
> | 1 | Talebin tam bir alt türe ait olması | Kapandı: bileşik FK (yanlış tür / çift alt kayıt) + `integrity.sql` ertelenebilir constraint trigger (alt kaydı olmayan talep COMMIT'te reddedilir). DRAFT da kurala tabidir. |
> | 2 | Onaylayıcı seçimi | Backend'de (`workflow.resolve_person`, `role_target`); DB ikinci güvence: talep sahibi onaylayıcı/karar veren olamaz, role atanan adımda karar veren role sahip olmalı. |
> | 3 | Vekâlet kaydı | Kapandı: `approver_id` korunur, `decided_by_id` + `delegation_id` kaydedilir; tetikleyici vekâletin gerçekten geçerli (kişi, tarih, tür) olduğunu doğrular. |
> | 4 | İptal edilen araç rezervasyonu | Kapandı: kısmi EXCLUDE (`WHERE is_active AND vehicle_id IS NOT NULL`); iptal/red `is_active = FALSE` ile aracı serbest bırakır, geçmiş atama korunur. Test: `01_integrity`, `02_workflow_function`. |
> | 5 | Q2/Q3 için eksik veri | Kapandı: `approval_step.activated_at`, `software_license.unit_monthly_cost`; Q2 ve Q3 bu alanları kullanır. |
> | 6 | Kardinalite/katılım | Kapandı: `head_employee_id` UNIQUE; fiş UNIQUE + gönderimde tamlık (backend) ve `db/checks.sql` kuralı. |
> | 7 | NOT NULL ve izin bakiyesi yaşam döngüsü | Kapandı: NOT NULL'lar; −5 sınırı, yıl aşan izin, iade ve çift işleme koruması `workdesk_apply_request_effect` içinde; eşzamanlı onay `FOR UPDATE` ile sıralanır (`db/tests/concurrency.sh`). |

## Genel değerlendirme

Proje fikri mantıklı ve veritabanı dersi için oldukça uygun. Ortak talep modeli, alt türler, çok adımlı onay, kaynak yönetimi ve raporlama birbirini destekliyor. Ancak mevcut tasarım henüz tamamen tutarlı değil: uygulamaya geçmeden önce bütünlük açıkları, belirsiz iş kuralları ve kapsam riski giderilmeli.

Repoda henüz çalıştırılabilir SQL şeması bulunmadığından bu inceleme bir **tasarım incelemesidir**; çalışan veritabanının veya kısıtların test edildiği anlamına gelmez. Ders uygunluğu değerlendirmesi, hocanın asıl yönergesi yerine proje planındaki yönerge özetine dayanır.

Öncelikler: **P1**, temel veri bütünlüğünü veya ana iş akışını etkileyen; **P2**, tasarım tamamlanırken çözülmesi gereken bulguları belirtir.

## Öncelikli bulgular

### 1. [P1] Talebin tam olarak bir alt türe ait olması garanti edilmiyor

**Kaynak:** `docs/proje/ARA_RAPOR.md`, §3.2 ve §4.2.

EER tasarımında `Request` özelleştirmesi disjoint ve total olarak tanımlanmış. Alt tablolarda yalnızca `request_id` üzerinden PK/FK bulunması, aynı talebin hem `leave_request` hem `expense_request` içinde bulunmasını engellemez. Hiçbir alt tabloya bağlı olmayan bir talep de oluşabilir. Üst tablodaki `request_type` CHECK kısıtı, alt tabloyla eşleşmeyi tek başına sağlamaz.

**Öneri:** Alt tür ile `request_type` eşleşmesini ve transaction sonunda tam olarak bir alt kayıt bulunmasını ayrıca doğrulayın. Ertelenebilir bir constraint trigger bu kuralların veritabanında gösterilmesi için değerlendirilebilir. DRAFT durumunun da bu kurala tabi olup olmadığını açıkça belirleyin.

### 2. [P1] Bazı senaryolarda onaylayıcı seçimi belirsiz

**Kaynak:** `docs/proje/ARA_RAPOR.md`, §4.2 ve §6.2; `docs/proje/TABLOLAR.md`, §1.7 ve §2.1.

`request.project_id` boş olabilir ama varsayılan ilk onaylayıcı proje lideridir. Projeye bağlı olmayan bir çalışanın talebinin kime gideceği tanımlanmamış. Birden fazla FINANCE veya ADMIN çalışanı varsa hangisinin seçileceği de belirsizdir.

Kendi talebini onaylama durumu örneklerde de ortaya çıkıyor: 500004 numaralı araç talebini oluşturan 205, talebin bağlı olduğu 11 numaralı projenin lideridir.

**Öneri:** Proje yoksa yöneticiye yönlendirme, kendi talebini onaylayamama ve rol içinden sorumlu seçme kurallarını tanımlayın. Uygun onaylayıcı bulunamadığında sistemin davranışını da belirtin.

### 3. [P2] Vekâletin kaydedilme biçimi belgeler arasında çelişiyor

**Kaynak:** `docs/proje/PROJE_PLANI.md`, §8.3; `docs/proje/TABLOLAR.md`, §2.8–2.9.

Plan, aktif vekâlet varsa onay adımının vekile atanacağını söylüyor. Tablo örneğinde ise asıl onaylayıcı `approver_id=101` olarak korunmuş ve vekil yalnızca `decided_by_id=233` olarak kaydedilmiş.

Doğrudan vekile atama asıl yetki sahibinin bilgisini kaybettirebilir. Asıl kişiyi koruma yaklaşımı ise vekilin onay kutusunda aktif vekâletlerin de sorgulanmasını gerektirir.

**Öneri:** Asıl onaylayıcıyı koruyun, fiilen karar vereni ayrı kaydedin ve kullanılan vekâleti izlenebilir kılın. Aynı tarih ve talep türü için çakışan vekâletleri ve karar anındaki vekâlet geçerliliğini nasıl ele alacağınızı belirleyin.

### 4. [P2] İptal edilen araç rezervasyonu aracı meşgul tutabilir

**Kaynak:** `docs/proje/ARA_RAPOR.md`, §4.2; `docs/proje/PROJE_PLANI.md`, §5.4.

Tanımlanan exclusion constraint aynı araçtaki bütün zaman aralıklarını kapsıyor. Talep `CANCELLED` veya `REJECTED` olduğunda araç ve tarih alanları korunursa kayıt yeni rezervasyonları engellemeyi sürdürür.

**Öneri:** Rezervasyonun hangi durumlarda aktif sayıldığını ve iptalde nasıl serbest bırakılacağını modelleyin. Geçmiş araç atamasını koruyan bir çözüm seçin; kısıtın yalnızca aktif rezervasyonları kapsaması için gerekli veriyi uygun tabloda tutun.

### 5. [P2] Bazı analitik raporlar için gerekli veri eksik

**Kaynak:** `docs/proje/PROJE_PLANI.md`, §9.1; `docs/proje/ARA_RAPOR.md`, §4.2–4.5.

| Rapor | Sorun | Öneri |
|---|---|---|
| Q2: Onaylayıcının karar süresi | `decided_at` var, adımın ne zaman `PENDING` olduğu yok. Talebin açılışından ölçmek sonraki onaylayıcıya önceki beklemeyi de yükler. | `activated_at` gibi bir başlangıç zamanı tutun. |
| Q3: Tarihsel lisans maliyeti | Yalnızca ürünün güncel `monthly_cost` değeri var. Fiyat değişince eski maliyetler yeniden hesaplanır. | Lisans/edinim anındaki fiyatı tutun veya raporu güncel fiyatla maliyet olarak adlandırın. |

### 6. [P2] Bazı kardinaliteler ilişkisel kısıtlarla örtüşmüyor

**Kaynak:** `docs/proje/ARA_RAPOR.md`, §3.3, §4.1 ve §4.5.

- `Department headed_by Employee` 1:1 olarak tanımlanmış ama `head_employee_id` üzerinde UNIQUE yok. Mevcut tanım bir çalışanın birden fazla departmanı yönetmesine izin verir. Bu isteniyorsa kardinalite değişmelidir; istenmiyorsa UNIQUE eklenmelidir.
- `ExpenseItem–ReceiptFile` ilişkisinde iki tarafın katılımı zorunlu denmiş. Fiş üzerindeki FK + UNIQUE, her kalemin mutlaka fişi olmasını sağlamaz; yalnızca kalem başına en fazla bir fişi sınırlar. FK kolonlarının zorunluluğu da açıkça tanımlanmalıdır.
- Masraf talebinin en az bir kalemi olması, yalnızca çocuk tablodaki FK ile garanti edilmez.

**Öneri:** Diyagramdaki her katılım ve kardinalite kuralının nasıl uygulanacağını yazın. DRAFT kayıtlarında eksik kalem/fişe izin veriliyorsa tamlık kontrolünü gönderim aşamasında yapın ve kavramsal açıklamayı buna göre düzeltin.

### 7. [P2] Zorunlu alanlar ve izin bakiyesi yaşam döngüsü tamamlanmamış

**Kaynak:** `docs/proje/ARA_RAPOR.md`, §4.2–4.3; `docs/proje/PROJE_PLANI.md`, §8.3.

Ayrıntılı tabloda `expense_item.amount`, `request.request_type` ve `request.status` için CHECK bulunuyor ama NOT NULL yazmıyor. CHECK tek başına NULL değerleri engellemez.

İzin tarafında yalnızca `used_days <= entitled_days` yeterli değildir. Negatif değerler, yıl aşan izinlerin hangi bakiyeden düşeceği, onaylı izin iptalinde iade ve aynı onayın tekrar işlenmesi tanımlanmamış. İki ayrı izin talebinin eşzamanlı onayında yalnızca onay adımını kilitlemek yetmez; ortak bakiye satırı da korunmalıdır.

**Öneri:** Zorunlu alanların NOT NULL kısıtlarını tamamlayın. Bakiye değerleri için alt sınırları, yıllara dağıtımı, iptal/iade davranışını ve tekrar işleme korumasını belirleyin. Eşzamanlı bakiye değişikliklerini satır kilidi veya uygun koşullu atomik güncelleme ile güvenceye alın.

## Güçlü tasarım kararları

| Karar | Değerlendirme |
|---|---|
| Ortak `request` ve dört alt tür | Ortak alanları tekrar etmeden farklı süreçleri modellemek için uygun. |
| `expense_item(request_id, item_no)` | Zayıf varlık ve birleşik anahtar için doğal örnek. |
| Para biriminin kalem düzeyinde olması | Aynı seyahatte farklı para birimleri kullanılmasını doğru karşılıyor. |
| `meal_rating` → `menu_item` birleşik FK | Menüde bulunmayan bir yemeğe o menü üzerinden puan verilmesini engelliyor. |
| `project_member` anahtarında katılım tarihi | Ayrılıp yeniden katılmayı temsil ediyor; dönem çakışması kuralı da eklenmeli. |
| Müşteri başına ayrı veritabanı | Belirtilen single-tenant kapsamda `company_id` bulunmaması tutarlı. |

## Belgeler arası küçük tutarsızlıklar

1. `docs/proje/TABLOLAR.md`, örnek satırların birbiriyle tutarlı olduğunu söylüyor. Ancak referans verilen 412, 233 ve 150 çalışanları ile 498870 ve 497120 talepleri örneklerde bulunmuyor. Kısmi örnekler olduğu açıkça belirtilmeli; seed veri olarak kullanılacaksa eksik kayıtlar tamamlanmalı.
2. `docs/proje/PROJE_PLANI.md` §5.3 içinde ödeme alanı `amount`, diğer belgelerde `amount_try`. İsimler eşitlenmeli.
3. Plan ve katalogda 11 view var; `docs/proje/ARA_RAPOR.md` §5 listesinden `v_active_delegations` eksik.
4. `docs/proje/ARA_RAPOR.md` §4.7 içindeki tüm tabloların BCNF olduğu iddiası henüz tablo bazında kanıtlanmış değil. Fonksiyonel bağımlılıklar ve aday anahtarlar gösterilmeli. Başka tablolardan hesaplanabilen her alan otomatik olarak BCNF ihlali değildir; `used_days` için asıl konu güncelleme tutarlılığıdır.

## Veritabanı dersi için uygunluk ve kapsam

**İçerik açısından çok uygun; teslim kapsamı açısından fazla iddialı.** Proje doğal biçimde EER, normalizasyon, birleşik anahtar, FK, transaction, eşzamanlılık, yetkilendirme, analitik SQL ve indeks ölçümü sunuyor. Tabloların büyük bölümü gerçek iş gereksinimlerine karşılık geliyor.

Üç kişilik ekip için 41 tablo, React arayüzü, backend, RAG/chatbot ve milyonlarca satır veri ciddi uygulama yükü oluşturur. Yemekhane şirket içi portal fikrine uyuyor; AI modülleri de ürün değerini artırabilir. Ancak AI özelliklerinin uygulama maliyeti, dersin temel veritabanı kazanımlarına göre yüksektir.

### Önerilen öncelik sırası

1. Dört talep türü, organizasyon, onay akışı ve kaynak işlemlerini sağlamlaştırın.
2. Çalıştırılabilir DDL, bütünlük ihlali örnekleri, transaction/rollback demoları ve en az beş doğru analitik sorguyu tamamlayın.
3. Yemekhane modülünü birleşik FK ve puan analizi örneği olarak koruyabilirsiniz.
4. Chatbot/RAG bölümünü süreye bağlı son aşama olarak ele alın.

### Ders yönergesi açısından teyit edilmesi gerekenler

**Kaynak:** `docs/proje/PROJE_PLANI.md`, §1 ve §7.4.

- Yönerge özetindeki B2C/startup kapsamına B2E ürünün kabul edilip edilmediği teyit edilmeli. Ürünü startup olarak sunmak tek başına kabul garantisi değildir.
- 250.000 satır şartının hangi tablolar için geçerli olduğu netleştirilmeli. Toplam 300.000 talep, dört alt tür tablosunun her birinde 250.000 satır olduğu anlamına gelmez.
- Asıl yönerge PDF'i repoda bulunmadığından, bu iki konuda kesin uygunluk kararı verilemez.

## Önerilen sonraki adım

Proje fikrini değiştirmeden önce yukarıdaki bütünlük açıklarını kapatın ve kapsamı sabitleyin. Ara raporda **EER → ilişkisel tablo → uygulanan kısıt → örnek işlem** bağlantısını somutlaştırın. Özellikle yanlış alt tür, eksik fiş, kendi talebini onaylama, iptal edilmiş araç rezervasyonu ve eşzamanlı izin onayı senaryoları tasarımın doğrulanması için kullanılabilir.
