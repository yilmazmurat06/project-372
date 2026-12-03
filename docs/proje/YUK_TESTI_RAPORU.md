# WorkDesk yük ve işlevsellik testi (2 Aralık 2026)

Kod: `emre/db-teslim` dalı (`main` ede1234 üzerine). Test paketi: [`loadtest/`](../../loadtest/README.md). Her şey ayrı bir Docker yığınında (API 18000, DB 15432) çalıştı; geliştirme veritabanına dokunulmadı.

## 1. Sonuç

| Katman | Sonuç |
|---|---|
| **Kural tabanlı fonksiyonel paket** (ara raporun FR1–FR12'si, yetki, eşzamanlılık, yönetim) | **288/288 kontrol geçti** (12 sn). İlk koşuda 286/288; iki başarısız kontrol bir hata ve bir beklenti düzeltmesiydi |
| **Yerel modeller** (qwen3.5:4b, nomic-embed-text, BEM Asistan) | **31/31 geçti**. Asistan 11 sorunun 11'ini beklenen anahtar sözcük ve kaynakla yanıtladı, ortalama 1,5 sn |
| **Yük** (rol karışımlı, 10→400 eşzamanlı sanal kullanıcı) | 200 SK'ya kadar **p95 ≤ 245 ms**, 400 SK'da p95 ≈ 1 sn. **5xx 0, kilitlenme 0**, 25 dakikalık dayanıklılık koşusunda 451.599 istekte **hata 0** |
| **Sonradan tutarlılık** (4,76 M satır + ≈ 140 bin yük talebi) | `db/checks.sql` 19/19, çift fiş 0, çift ödeme 0, bakiye < −5 yok, adımsız bekleyen talep 0 |
| **7 rol ajanı** (çalışan, proje lideri, departman başkanı, finans, İK, yemekhane, ADMIN) | ≈ 70 gözlem; **16 kod düzeltmesi** yapıldı (§6), kalanlar bilinçli davranış ya da ürün kararı (§7) |

Yük testi iki şey buldu ve ikisi de düzeltildi: ana sayfa ve onay kutusu her açılışta **tüm bekleyen adımları taratıyordu** (sorgu yeniden yazıldı, 5× hızlandı) ve API **tek işçiyle** ≈ 350 istek/sn'de doyuyordu (varsayılan 2 işçi oldu).

## 2. Ortam ve yöntem

- **Makine:** Apple M5 Pro, 15 çekirdek, Docker Desktop'a 7,7 GB. Üretici, API, PostgreSQL ve Ollama aynı makinede çalıştı; mutlak sayılar gösterge niteliğindedir, **oranlar ve basamaklar arası değişim** anlamlıdır.
- **Veri:** `data-gen` ile 4.762.467 satır (300.000 talep, 611 bin onay adımı, 1,07 M denetim kaydı, 1.500 çalışan). Yük sırasında talep sayısı ≈ 440 bine çıktı.
- **API:** güncel koddan yeni imaj; PostgreSQL 16 + pgvector, `pg_stat_statements` açık. Model bilgisayardaki Ollama'da (GPU).
- **Giriş sınırı:** üretimde IP başına 20 deneme/dk. Tüm sanal kullanıcılar tek IP'den geldiği için test yığınında 1000'e yükseltildi (sınır `backend/tests`'te ayrıca sınanıyor).

| Betik | Ne yapar |
|---|---|
| [`functional.py`](../../loadtest/functional.py) | 14 bölüm, 288 kontrol: izin (bakiye, −5 sınırı, iptal, İK düzeltmesi), masraf (3 para birimi, JPEG/PNG/PDF fiş, TL karşılığı, ödeme), fiş kuralları, araç çakışması, yazılım lisansı, vekâlet, yemekhane, asistan ve mevzuat yükleme, raporlar, yönetim, yetki matrisi, eşzamanlı yarışlar, sağlık ucu |
| [`models_check.py`](../../loadtest/models_check.py) | Ollama doğrudan (embedding 768 boyut, anlamsal benzerlik, yapılandırılmış çıktı) ve BEM Asistan (11 soru; 1/4/8/12 eşzamanlı soru) |
| [`load.py`](../../loadtest/load.py) | Gerçek hesapla giriş yapan sanal kullanıcılar: **çalışan ≈ %85** (gezinme, izin/masraf+fiş/araç/yazılım talebi, puan, bildirim, asistan, iptal), **onaylayıcı ≈ %10** (gelen kutusu → ayrıntı → karar, ADMIN/FINANCE rol adımları dahil), **finans** (ödeme), **yönetim** (rapor, arama, katalog). Çok süreçli üretici |
| [`AGENT_BRIEF.md`](../../loadtest/AGENT_BRIEF.md) | Her rol için görev ve kurallar. Ajanlar yük çalışırken (100 SK, 25 dk) aynı yığında serbestçe gezdi |

## 3. Fonksiyonel kapsam

| Gereksinim | Kontroller |
|---|---|
| FR1 dört talep türü, geçersiz girişler | izin, masraf, araç, yazılım oluşturma/gönderme; tarih, tutar, gelecek tarih, bozuk para birimi, 101. kalem, koltuk 101, NUL karakter |
| FR2 / FR2b masraf, fiş, döviz | 3 kalemli EUR/TRY/USD masraf; kalem kalem TL karşılığı view ile aynı; aynı fiş ikinci kalemde 409; ROLLBACK; sahte PDF, metin, boş, 10 MB üstü 422; reddedilen talebin fişi yeniden kullanılır; kuru olmayan tarih gönderimde reddedilir |
| FR3 / FR4 onay zinciri | eşik (5.000 TL) ile 2 ya da 3 adım; sıra; red → sonraki adımlar SKIPPED; "düzeltme iste"; talep sahibi kendi talebini onaylayamaz; rol adımı yalnız rol üyesine |
| FR4a vekâlet | verme, vekilin kutusunda görme ve karar verme, atanan değişmez / karar veren ve vekâlet kaydı, çakışan/geçmiş/kendine vekâlet reddi |
| FR5 izin bakiyesi | onayda düşme, iptalde iade, −5 sınırında ROLLBACK, tam −5 onaylanır, İK gerekçeli düzeltme, başlamış izin iptali |
| FR6 araç | aynı araç çakışan saatlerde 409, ROLLBACK, bakımdaki araç, iptalde serbest kalma, takvim |
| FR7 yazılım | koltuk kadar lisans, atama anı fiyatı, 3 adımlı zincir, başkasının lisansı görünmez |
| FR8 ödeme | tek ödeme (yarışta bile), ödenen tutar = kalem toplamı (kuruş) |
| FR9 bildirim | her geçişte doğru bildirim, okundu, sayaç |
| FR10 / FR10a / FR10b | yemekhane (yemek, alerjen, menü, 1–5 puan, ortalama, `my_rating`, gelecek menü), asistan (menü/mevzuat/kapsam dışı/kişisel izin, kaynak, sohbet saklama, başkasının sohbeti 404), mevzuat yükleme (İK) |
| FR11 raporlar | kapsam: çalışan 403, başkan yalnız kendi departmanı, ADMIN/FINANCE hepsi |
| FR12 denetim | onay, bakiye ve yönetim işlemleri `audit_log`'a yazılır |
| RBAC | token yok/bozuk/imzası değişik, başkasının talebi/fişi, finans/İK/ADMIN sınırları, rol geri alınınca **aynı token** anında 403, pasif çalışanın token'ı 401, SQL enjeksiyon denemesi |

## 4. Yerel modeller

| Ölçüm | Sonuç |
|---|---|
| Embedding (nomic-embed-text) | 768 boyut, tek istek 20 ms, 16'lı toplu 0,2 sn; ilgili belge ilgisizden yakın |
| qwen3.5:4b doğrudan | basit soru 1,8 sn; yapılandırılmış (şema zorlamalı) çıktı geçerli JSON |
| BEM Asistan (11 soru) | 8 mevzuat sorusu doğru ve kaynaklı (ör. "Yurt dışı yemek limiti?" → 60 EUR), menü 2 ms, kapsam dışı soru modele gitmeden yanıtlanır, kaynağı olmayan soruda "kaynaklı yanıt oluşturulamadı" (uydurma yok). Ortalama 1,5–1,7 sn |
| Eşzamanlı soru | 4 soru: hepsi kaynaklı yanıtlandı (2,3 sn); 8 soru: 5 yanıt + 3 "yoğun"; 12 soru: 8 + 4. Sırada bekleyen soru yoktur; AI dışı uçlar (`/dashboard`) tüm koşularda ≤ 136 ms |

## 5. Yük sonuçları

Sanal kullanıcı (SK) = bir hesapla giriş yapmış, düşünme süresiyle (ort. 1 sn) sürekli iş yapan kullanıcı. Basamak başına 60 sn. Son yapılandırma: **2 uvicorn işçisi**, işçi başına 4 model sorusu.

| SK | istek/sn | p50 | p95 | p99 | 5xx | hata/kopma | kilitlenme |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 30,6 | 7,3 ms | 18,5 ms | 35 ms | 0 | 0 | 0 |
| 50 | 148 | 6,3 ms | 16,0 ms | 50 ms | 0 | 0 | 0 |
| 100 | 290 | 7,8 ms | 23,2 ms | 63 ms | 0 | 0 | 0 |
| 200 | 433 | 90 ms | 245 ms | 360 ms | 0 | 0 | 0 |
| 400 | 376 | 663 ms | 969 ms | 1.137 ms | 0 | 0 | 0 |

400 SK'da sistem doygundur (API ve DB CPU'su ≈ 3–4 çekirdek, üretici ve Ollama aynı makinede): istekler kuyruklanır, ama hata, zaman aşımı ya da kilitlenme yoktur. Gecikmenin kuyruğu rapor uçlarında ve fiş yüklemede uzar (p95 ≈ 1,1–1,3 sn).

**Dayanıklılık (soak):** 100 SK, **25 dk**, ajanlar aynı anda çalışırken: **451.599 istek, 301 istek/sn, p50 7,8 ms, p95 28,8 ms, p99 75 ms; hata 0**. İş akışları: 18.871 masraf, 9.851 izin, 8.424 yazılım, 5.934 araç talebi gönderildi; 17.040 onay, 1.166 ret, 869 "düzeltme iste", 2.526 ödeme; 9.450 yemek puanı; 5.931 menü ve 1.045 mevzuat sorusu (54'ü "yoğun" yanıtı). Sonrasında `db/checks.sql` 19/19, tek PENDING adım kuralı, çift fiş/ödeme ve bakiye sınırı ihlali **sıfır**.

### İşçi sayısı karşılaştırması

| SK | 1 işçi | 2 işçi | 4 işçi |
|---:|---|---|---|
| 100 | 299 istek/sn · p95 27 ms | 290 · 23 ms | 271 · 16 ms |
| 200 | 335 · 451 ms | **433 · 245 ms** | 473 · 114 ms |
| 400 | 355 · 1.087 ms | **376 · 969 ms** | 501 · 1.788 ms (DB CPU ≈ %440) |

(1 ve 2 işçi: aynı büyüklükteki veritabanında, 4 işçi: bir saat önceki daha küçük veritabanında; aynı koşuda kıyaslanan satırlar 1 ve 2 işçidir.) İki işçi verimi %30 artırır ve 200 SK'da p95'i yarıya indirir; dört işçi 400 SK'da DB'yi doyurup kuyruğu uzattığından varsayılan **2** seçildi.

### Üretici tavanı (yöntem notu)

Tek süreçli bir asyncio üreticisi (httpx) boş `/health/live` ucunda bile ≈ 500 istek/sn'de tıkanır; üç üretici paralel çalışınca aynı API ≈ 1.650 istek/sn verir. İlk yük koşuları bu yüzden yanıltıcı bir "200 SK'da çöküş" gösterdi; `load.py` süreç başına ≤ 70 SK ile çok süreçli çalışacak şekilde yeniden yazıldı. 26 Kasım'daki 301 istek/sn'lik tavanın bir kısmı da üretici kaynaklı olabilir.

## 6. Düzeltmeler

Yük testi:
1. **Onay kutusu / ana sayfa sorgusu** ([main.py](../../backend/workdesk/main.py)): `OR`/`EXISTS` bileşimi 27.600 bekleyen adımın hepsini tarıyordu (117 bin tampon, sıradan çalışan için bile). Üç indeks dostu dala bölündü (kişiye atanan, role atanan, vekâletten gelen); 5 hesapta sonuç kümesi **birebir aynı**, sıradan kullanıcı için 26,8 → 4,7 ms. Çağrı başına ortalama 23,7 → 9,6 ms.
2. **API işçi sayısı** ([backend/compose.yaml](../../backend/compose.yaml)): `WEB_CONCURRENCY=2`; model sınırı işçi başına 4; `UVICORN_TIMEOUT_KEEP_ALIVE=30` (varsayılan 5 sn'de boşta kalan bağlantı kapanırken istemci yeniden kullanınca 20 binde 4 istek "Server disconnected" alıyordu; düzeltmeden sonra 0).
3. **Ödeme bekleyenler** artık en yeni önce (toplu veride 3.381 eski bekleyen vardı; yeni onaylanan masraf 68. sayfadaydı, demo adım 4'ü bozardı).

Ajan bulguları:
4. Bir İK/ADMIN **kendini pasife alamaz** (İK ajanı hesabını kilitledi; tek İK hesabında kurtarma imkânsızdı).
5. Yönetim PUT'u **yalnız gönderilen alanları** günceller (kısmi gövde yemeğin kalorisini ve vejetaryen bilgisini siliyordu).
6. Doğrulamalar: işe giriş tarihi ≤ +1 yıl, izin hakkı yılı ±5, menü tarihi ±1 yıl, TRY için kur girilmez, kur tarihi ≤ +7 gün.
7. Olmayan ilişki/rol silme artık **404** (200 dönüyordu).
8. **409 mesajları** anlaşılır: yinelenen yemek/alerjen/menü, puanlanmış yemeği çıkarma, olmayan departman/yönetici/izin türü/yemekhane/yemek/alerjen; genel yabancı anahtar ve tekillik mesajları (iç ad sızdırmadan).
9. Menüde olmayan yemeği puanlama → 404 "Bu yemek bu menüde yok" (yanıltıcı "henüz sunulmamış" mesajı yerine).
10. Adımı zaten işlenmiş onaylayıcı tekrar karar verince **409** "adımınız zaten işlendi" (403 "yetkiniz yok" yanıltıcıydı).
11. Ret gerekçesi talep sahibine bildirimde de gider.
12. `GET /requests/{id}`: talep sahibi **ödeme bilgisini** (tutar, tarih, banka referansı) görür (+ arayüzde satır). Karar bağlamında kalem kuru (`rate_to_try`).
13. Ödeme 409 mesajları ayrıldı ("zaten ödenmiş", "onay zinciri tamamlanmadan").
14. `/requests?status=` ve `request_type=` geçersiz değerde 422 (sessizce boş dönüyordu).
15. Asistan menü yanıtı öğüne göre süzülür ("akşam yemeği" yalnız akşamı listeler).
16. `db/checks.sql`: hiç gönderilmemiş (taslakken iptal edilen) masraf iki kuralı ihlal saymıyordu; kurallar daraltıldı (300 bin ve 440 bin talepte 0 ihlal).

Testler: backend 153 geçti / 9 canlı ODBC atlandı, ruff temiz, frontend derlemesi geçti; iki mevcut test yeni (daha doğru) mesajlara göre güncellendi.

## 7. Açık bulgular ve ürün kararları

Aşağıdakilere dokunulmadı; çoğu bilinçli tasarım ([test raporu §6](TEST_RAPORU.md)) ya da ürün kararı.

| Gözlem | Durum |
|---|---|
| **"Düzeltme iste" kayıtlarda ret** (durum `REJECTED`, yorum "Düzeltme istendi: …"); düzeltip yeniden başvuru yeni talep açar | Tasarım (3 ajan "orta/yüksek" olarak işaretledi). Karar: ayrı durum eklemek mi, bildirimi "yeni talep açın" yapmak mı? |
| Gün sayısı formdan gelir (tatil takvimi yok); hafta sonu dahil takvim günü kabul edilir | Tasarım; ara rapor ve izin politikasında yazılı |
| −5 bakiye sınırı yalnız **son onayda** denetlenir; gönderimde ve lider adımında yalnız karar bağlamında uyarı var | Tasarım (demo adım 8); gönderimde ön uyarı eklenebilir |
| Ücretsiz izin (hak 0) de −5 sınırına tabidir | Politika metni "bakiye kuralına tabidir" diyor; ürün kararı |
| `422` doğrulama mesajları ve `401 Not authenticated` İngilizce (arayüz çeviriyor, API ham) | Düşük |
| Yönetim uçlarında doğrulama yetkiden önce çalışır (yetkisize 403 yerine 422) | Düşük risk; yetki yine uygulanır |
| Raporlarda varsayılan `limit=100` sessizce keser (arayüz sayfalar) | Belgelenebilir |
| Gelen kutuları en eski önce; toplu veride yüzlerce eski bekleyen var | Veri kaynaklı (data-gen %0,5 bekleyen bırakır); "en yeni önce" seçeneği önerilir |
| ADMIN/FINANCE rol adımlarında her üyeye bildirim → binlerce okunmamış | Tasarım; toplulaştırma önerilir |
| LEAVE 2. adım, başkan zaten 1. adımı onayladıysa ADMIN'e düşer | Spesifikasyon kuralı 4 |
| Alerjen/plaka adı büyük-küçük harfe duyarlı tekil; yemekhane adı tekil değil | Şema; düşük |
| Vekilin kararları vekâlet verenin "son kararlarım"ında görünmez; kullanılmış vekâlet aynı gün sonlandırılamaz | Düşük; tasarım |
| Küçük model "başlamış izni iptal edebilir miyim" sorusunu yanlış yanıtladı | Bilinen sınır ([test raporu §5](TEST_RAPORU.md)); demoda hazır sorular |
| Yönetim kayıtları (yemek, araç, kategori…) silinemez | Tasarım (silme yok) |

**Güvenlik sınırları tuttu:** ajanlar rol dışı hesap kullanmaya çalıştığında otomatik sınıflandırıcı engelledi; hiçbir rol yetkisinin dışında işlem yapamadı (ödeme: yalnız FINANCE, rol atama: yalnız ADMIN, İK: rol atayamaz).

**Test verisi notu:** İK ajanı kendi hesabını pasife aldığında test yığınındaki hesabı doğrudan veritabanından yeniden etkinleştirdim (test düzeneğinin onarımı). Ajanların bıraktığı `AJAN-*` kayıtları ve yük verisi yalnızca izole test veritabanındadır.

## 8. Tekrar çalıştırma

```bash
python3 loadtest/stack.py up && python3 loadtest/stack.py data
backend/.venv/bin/python loadtest/functional.py
backend/.venv/bin/python loadtest/models_check.py
backend/.venv/bin/python -u loadtest/load.py 10 50 100 200 400 --secs 60
```

Geliştirme yığınında 2 işçi için API'yi yeniden oluşturun: `cd backend && docker compose --profile local-db up -d`. Giriş sınırı ve model sınırı işçi başınadır (toplam ≈ 2×).
