# WorkDesk — projeyi bitirme listesi

**Hazırlanma:** 27 Kasım 2026 Cuma · **Son rapor ve kod teslimi:** 3 Aralık 2026 Perşembe 23:59

Bu dosya Emre, Murat ve Ata'nın projeyi bitirmek için yapması gerekenleri tek yerde toplar.
Kaynaklar: [proje planı](PROJE_PLANI.md), [ekip görev durumu](EKIP_GOREV_DURUMU.md),
[test raporu](TEST_RAPORU.md) ve 27 Kasım'daki belge–kod karşılaştırması.

**Nasıl kullanılır:** İşi bitiren kutuyu `[x]` yapar, aynı commit'e ekler ve pushlar. Her maddede
"**Bitti sayılır:**" ölçütü yazar. Güncel kod `main`'dedir; yeni işinizi `main`'den açtığınız bir dalda yapın.

**Son plan (2 Aralık akşamı):** Emre kendi işlerini bitirip doğrudan `main`'e birleştirdi (PR yok). Sıra: **önce Ata** ([SON_ATA.md](SON_ATA.md)), işini bitirince kendisi `main`'e birleştirir; sonra **Murat** `main`'i çekip kendi işlerini yapar ([SON_MURAT.md](SON_MURAT.md)), son raporu birleştirip teslim eder.

**Sınır:** Dersin özgün yönergesi repoda yok. Bu liste proje planındaki yönerge özetine dayanır;
teslimden önce biriniz özgün PDF ile karşılaştırmalı (O2).

---

## 0. Önce herkes: kendi bilgisayarını güncelle

- [ ] Emre
- [x] Murat. Mevcut yerel DB yedeklendi ve güncellendi. 19 tutarlılık kontrolü sıfır ihlal verdi.
      API ve arayüz çalışıyor. Ollama modelleri hazır, 1.1 dahil beş mevzuat belgesi etkin.
- [ ] Ata

1. Güncel `main`'i çek:

   ```bash
   git fetch origin && git switch main && git pull
   ```

2. [Ollama](https://ollama.com)'yı bilgisayarına kur, aç ve modelleri indir:

   ```bash
   ollama pull qwen3.5:4b && ollama pull nomic-embed-text
   ```

3. Eski `backend/.env` dosyan varsa şu iki satırı güncelle:
   `WORKDESK_OLLAMA_URL=http://host.docker.internal:11434` ve `WORKDESK_CHAT_MODEL=qwen3.5:4b`.
4. Veritabanı:
   - **Mevcut veritabanın varsa** önce yedek al, sonra [güncelleme komutunu](db/README.md#mevcut-veritabanını-güncelleme)
     çalıştır. Güncellemeden yeni API sağlıklı açılmaz. Windows'ta komutu Git Bash ya da WSL'de çalıştır
     (PowerShell'de boru ile göndermek Türkçe karakterleri bozabilir).
   - Eski seed ile kurulduysa eksik izin bakiyelerini de DB sahibiyle (`postgres`) bir kez ekle; yoksa
     bakiyesi olmayan çalışan izin talebi gönderemez. Mevcut kayıtlar değişmez:

     ```sql
     INSERT INTO leave_balance (employee_id, leave_type_id, year, entitled_days, used_days)
     SELECT e.employee_id, t.leave_type_id, EXTRACT(YEAR FROM CURRENT_DATE)::int + y.delta, t.annual_quota, 0
     FROM employee e CROSS JOIN leave_type t CROSS JOIN (VALUES (0), (1)) AS y(delta)
     ON CONFLICT DO NOTHING;
     ```
   - **Sıfırdan kuracaksan** [backend kılavuzundaki](backend/README.md) `setup_local.py --with-models` yolunu izle.
5. API'yi yeniden kur (`backend/` içinde):

   ```bash
   docker compose --profile local-db up --build -d
   ```

6. Arayüz (`frontend/` içinde): `npm ci`, ardından `npm run dev`.
7. [Demo yenileme komutunu](db/README.md#demo-gününden-önce) çalıştır (menü ve döviz kurları).
8. İK hesabıyla Yönetim → Mevzuat'tan [`backend/examples`](backend/examples) altındaki beş belgenin yüklü
   olduğunu kontrol et. Masraf politikasının metni değişti: eski metin yüklüyse yeni sürüm (1.1) yükle,
   eskisini DB sahibiyle pasife al.

8000 portu boş olmalı. `docker compose down -v` kullanma; verileri siler.

---

## 1. Bugünkü toplantıda karar verilecekler

- [ ] **K1. Eksik menü özellikleri** (§5'teki tablo): eklenecek mi, rapordaki menü listesinden mi çıkarılacak?
      Öneri (2 Aralık, sıra Ata→Murat olduğu için backend gerektirmeyenler): yalnız **alerjen filtresi** ve **ana sayfada son bildirimler**
      (ikisi de yalnız frontend) eklensin, kalanı raporda açıklansın. Tarih filtresi, yönetici lisans ekranı ve izin/puan raporları eklenmez.
- [ ] **K2. Demo veritabanı:** küçük seed mi, toplu veri mi ([data-gen](data-gen/README.md), ≈4,75M satır)?
      Öneri: toplu veri; ders 250.000 satır istiyor. Provayı da aynı veriyle yapın.
      Dikkat: `datagen --reset` bütün tabloları boşaltır; sonrasında mevzuat belgeleri yeniden kontrol edilmeli.
- [ ] **K3. Demo makinesi:** kimin bilgisayarı? Ollama ve modeller o makinede hazır olmalı.
- [x] **K4. Düzeltmelerin `main`'e alınması:** 27 Kasım'da tek commit olarak alındı. Ekip incelemesi
      sonradan yapılacak (M1, A1).
- [ ] **K5. Son rapor:** format, her bölümün teslim günü ve proje tanımı / gereksinim / EER bölümlerinin sahibi.
- [ ] **K6. Hocaya soru:** B2E ürün kapsamı kabul mü; 250.000 satır koşulu hangi tablolar için? Kim soracak?

---

## 2. Murat (backend, AI)

- [x] **M1. 27 Kasım backend incelemesi.** Vekâlet geçmişi, aynı çalışanın eşzamanlı izin onayı,
      karar yorumu ve bildirimi, toplu yüklemede fiş etkinliği düzeltildi. [Doğrulama](backend/REPORT.md#6-ölçümler-ve-doğrulama).
- [x] **M2. [Teknik raporu](backend/REPORT.md) güncelle.** Güncel model, API davranışları, 12 view,
      test kanıtları ve yük ölçümü işlendi. [Teknik rapor PDF'i](output/pdf/MURAT_TEKNIK_RAPOR.pdf) yeniden üretildi.
      Sunum makinesinin bilgileri K3 ve ortak provada kesinleşecek.
- [x] **M3. Demo mevzuatını yeniden üret.** [Demo PDF'inde](output/pdf/DEMO_MEVZUAT.pdf) masraf
      politikası 1.1 ve reddedilen veya iptal edilen talebin fişini yeniden kullanma kuralı var.
- [ ] **M4. Son raporun mimari, backend ve AI bölümleri.** [Teknik rapor §2–5](backend/REPORT.md#2-mimari-ve-odbc-veri-erişimi)
      ortak rapora aktarılmaya hazır. ODBC ve transaction örnekleri eklendi. Ortak metne aktarım M9'da yapılacak.
- [ ] **M5. Emre'nin normalizasyon analizini gözden geçir** (E1). [Murat'ın ön incelemesi](backend/REPORT.md#7-ortak-rapora-aktarım) hazır.
- [ ] **M6. Menü ve fonksiyon listesinde son okuma.** [API tarafı tamamlandı](backend/README.md#menü-ve-api-kapsamı).
      Ata'nın ekran okuması ve ortak metne aktarım A3'te bekliyor.
- [ ] **M7. Ara raporun ders sistemine yüklendiğini doğrula** (20 Ekim teslimi; planda hâlâ işaretsiz).
- [ ] **M8. K1'de ekleme kararı çıkarsa:** `GET /requests` için tarih aralığı parametreleri; gerekirse
      yöneticinin tüm lisans atamalarını okuyacağı uç. Test ekle.
- [ ] **M9. Son raporu birleştir ve PDF'i derle** (Emre ve Ata bölümlerini verince).
      **Bitti sayılır:** tek PDF, yönergedeki 8 başlık eksiksiz.

---

## 3. Ata (frontend, veri üretimi)

- [x] **A1. 27 Kasım'da `main`'e alınan arayüz değişikliklerini incele** (`frontend/src`): taslak düzenleme, "Düzeltme iste",
      vekâlet sonlandırma, onay yeniden atama, yeni rapor tabloları, mobil menü.
      **Bitti sayılır:** her ekran kendi bilgisayarında bir kez denendi, `npm run build` başarılı.
- [x] **A2. [Frontend kılavuzuna](frontend/README.md) yeni ekranları ekle** (`/talepler/:id/duzenle`,
      yeniden atama sekmesi, onay süresi ve lisans maliyeti tabloları, Ollama gereksinimi).
- [x] **A3. Ara rapordaki menü listesini ([§6](ARA_RAPOR.md)) gerçek ekranlarla karşılaştır** (§5 tablosu
      başlangıç noktası).
      **Bitti sayılır:** son rapordaki menü listesi uygulamayla birebir aynı.
- [x] **A4. K1'de ekleme kararı çıkarsa** eksik ekran özelliklerini ekle. (2 Aralık: yemekhanede alerjen filtresi ve ana sayfada son 5 bildirim eklendi; kalanlar raporda "arayüzde yoktur" olarak açıklandı.)
- [x] **A5. Uygulama ekran görüntüleri** (repoda henüz yok): her rol için temel ekranlar ve demo akışı.
      Gerçek kişisel veri içermesin.
- [ ] **A6. Son raporun arayüz ve veri üretimi bölümleri** (taslak [docs/rapor/ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md) teslim edildi; kalan `TODO`'lar [SON_ATA.md](SON_ATA.md)'de): kullanılan veri hacimleri, yükleme yöntemi
      (`COPY`), örnek kullanım ve ekran görüntüleri.
- [ ] **A7. Toplu veriyi demo makinesine yükle ve doğrula** (K2 toplu veri ise): `python -m datagen --reset`,
      ardından `db/checks.sql` → 0 ihlal.

---

## 4. Emre (veritabanı)

- [x] **E1. Tablo bazında normalizasyon** (41 tablo; [docs/rapor/EMRE_NORMALIZASYON.md](docs/rapor/EMRE_NORMALIZASYON.md), Murat'ın gözden geçirmesi M5'te): aday anahtarlar, iş kurallarından fonksiyonel
      bağımlılıklar, ulaşılan normal form. Ayrıca: `software_product`'ın iki aday anahtarı (`product_id`,
      `(vendor, name)`), dört talep alt tablosundaki sabit `request_type` ve bileşik FK gerekçesi,
      `used_days` güncelleme tutarlılığı. [Ara rapor §4.7](ARA_RAPOR.md)'deki genel BCNF iddiası buna göre düzeltilmeli.
- [x] **E2. Şema diyagramını güncelle** (2 Aralık: `docs/sema.png` ve `docs/eer.png` yeniden üretildi): `receipt_file.is_active` sütunu
      [`build_schema.py`](docs/diagram/build_schema.py) içinde yok; `sha256` artık yalnız aktif kayıtlarda tekil.
      `docs/sema.png`'yi yeniden üret, EER'deki "sha256 (UQ)" ifadesine not düş.
- [x] **E3. View sayısını düzelt** (TABLOLAR.md ve PROJE_PLANI.md güncellendi): [TABLOLAR.md](TABLOLAR.md) ve proje planında "10 view" yazıyor, artık 12.
      Son rapordaki view listesine `v_department_approval_duration` ve `v_project_license_cost` eklenmeli.
- [x] **E4. Son raporun veritabanı bölümleri** ([docs/rapor/EMRE_BOLUMLER.md](docs/rapor/EMRE_BOLUMLER.md) §1–6): tasarım, kısıtlar (ON DELETE / ON UPDATE dahil), indeksler,
      roller (GRANT/REVOKE), view'lar, 8 analitik sorgu.
- [x] **E5. Ara rapordan farkları son raporda belirt** (EMRE_BOLUMLER.md §9): fiş tekilliği artık kısmi UNIQUE indeks + tetikleyici
      (reddedilen/iptal talebin fişi yeniden kullanılabilir); iki yeni view; yeni indeks
      `idx_meal_rating_menu_dish`.
- [x] **E6. Performans bölümü** (EMRE_BOLUMLER.md §7; plan örneği metin olarak, ekran görüntüsü gerekirse demo makinesinde alınır): Q1–Q8 süre ve plan tabloları ([RESULTS](db/perf/RESULTS.md),
      [yorum](db/perf/ANALYSIS.md)), örnek plan ekran görüntüleri, ölçüm ortamı. Eski ölçüm PostgreSQL 16.14
      ve ≈300 bin talep içindir; demo ortamıyla karıştırılmasın.
- [ ] **E7. DB demo komutlarını hazırla** (komutlar [db/demo_db.sql](db/demo_db.sql) içinde, 2 Aralık'ta 300 bin talepli test veritabanında denendi; demo makinesinde denenmesi kaldı) (demo 9–11): araç çakışması, `workdesk_reporting` ve
      `workdesk_chatbot` ile `permission denied`, indeksli/indekssiz `EXPLAIN ANALYZE`.
      **Bitti sayılır:** komutlar tek dosyada ve demo makinesinde denendi.

---

## 5. Ara raporda söz verilip ekranda bulunamayanlar

28 Kasım'da ekranlarda doğrulandı (A3). Satır satır karşılaştırma ve son rapor için menü tablosu:
[docs/MENU_KARSILASTIRMA.md](docs/MENU_KARSILASTIRMA.md). K1'de karar verin.

| Eksik | Not | Sahibi |
|---|---|---|
| Taleplerim'de tarih filtresi | API'de de tarih parametresi yok | Murat (M8) + Ata |
| Yemekhanede alerjen filtresi | Alerjen yalnız yazı olarak gösteriliyor | Ata |
| Yeni araç talebinde müsaitlik kontrolü | Araç zaten onayda atanıyor; takvim Araçlar ekranında. Rapor metnini düzeltmek yeterli olabilir | Ata |
| Yöneticinin lisans atamalarını görmesi | Yalnız "Lisanslarım" var | Murat + Ata |
| Ana sayfada "son bildirimler" listesi | Yalnız okunmamış sayısı var; uç hazır, küçük iş | Ata |
| Raporlarda izin kullanımı ve yemek puanları | Sorguları [db/queries](db/queries) altında; ekranda yok. Demoda SQL ile gösterileceği raporda yazılmalı | Ata + Emre |

---

## 6. Ortak işler

- [x] **O1. Düzeltmeleri `main`'e al** (27 Kasım).
- [ ] **O2. Dersin özgün yönergesini aç**, son rapordaki 8 zorunlu başlığı buraya yazın ve her birine sahip atayın.
      Proje planındaki [14 gereksinimi](PROJE_PLANI.md#1-ders-yönergesinden-çıkan-zorunlu-maddeler) de tek tek işaretleyin.
- [ ] **O3. Yapay zekâ kullanım beyanını güncelle.** [Ara rapor §8](ARA_RAPOR.md#8-yapay-zekâ-kullanım-beyanı)
      yalnız tasarım aşamasını anlatıyor. Sonradan Claude Code test, hata düzeltme, kod ekleme ve belge
      yazımında, Codex de backend çalışmasında kullanıldı. [Murat'ın beyanı](backend/REPORT.md#7-ortak-rapora-aktarım)
      hazır. Emre ve Ata'nın beyanları ortak rapora eklenirken birleştirilecek.
- [ ] **O4. Demo provası** (en az iki kez, demo makinesinde; §7).
- [ ] **O5. Son okuma** (üçünüz de bütün raporu okuyun).
- [ ] **O6. Teslim öncesi kontrol** (§9).
- [ ] **O7. Son rapor ve kodu teslim et:** 3 Aralık 23:59. Teslim kaydının ekran görüntüsünü saklayın.

---

## 7. Demo senaryosu

[Proje planı §11](PROJE_PLANI.md#11-demo-senaryosu-taslağı). Hesaplar ve ortak yerel demo parolası
[db/README.md](db/README.md) içinde.

| Adım | İş | Hesap | Sunan | Dikkat |
|---:|---|---|---|---|
| 1 | IntelliJ IDEA Ultimate talebi | `mert.kaya` | Murat/Ata | 1 koltuk |
| 2 | Proje lideri onayı | `kerem.aydin` | Murat/Ata | |
| 3 | IT onayı, lisans oluşur | `can.ozkan` | Murat/Ata | |
| 4 | 3 kalemli masraf (biri EUR), düzeltme iste/ret, doğru talep, ödeme | `mert.kaya`, onaylayanlar, `selin.ozturk` | Murat/Ata | 5.000 TL üstünde departman başkanı adımı da açılır: **küçük seed'de `ayse.demir`, toplu veride (data-gen) Mert'in başkanı `derya.tevetoglu`** (`ayse.demir` yalnız Engineering'i yönetir) |
| 5 | Aynı fişi ikinci kez yükleme | `mert.kaya` | Murat/Ata | **Onaylı, ödenmiş veya bekleyen** talebin fişini kullanın; reddedilen/iptal talebin fişi artık kabul edilir |
| 6 | Vekil atama, talebin vekile düşmesi | `kerem.aydin` + vekil | Murat/Ata | Önceki provadan kalan vekâleti sonlandırın |
| 7 | Asistana menü ve yurt dışı yemek limiti sorusu | herhangi | Murat/Ata | Hazır soruları kullanın; küçük model serbest sorularda bulanık cevap verebiliyor |
| 8 | Bakiyeyi −5'in altına indiren izin onayı → ROLLBACK | çalışan + onaylayan | Murat/Ata | Gönderim geçer, **son onayda** reddedilir |
| 9 | Çakışan araç rezervasyonu → exclusion hatası | 2 talep + `can.ozkan` | Emre | İki talebe aynı aracı atayın (SQL yedeği: [db/demo_db.sql](db/demo_db.sql)) |
| 10 | Sınırlı rollerle ham tablo erişimi → `permission denied` | psql | Emre | |
| 11 | Raporlar ekranı ve `EXPLAIN ANALYZE` | `ayse.demir` + psql | Emre | Komutlar [db/demo_db.sql](db/demo_db.sql). Toplu veri şart; Q5 için veri **demo günü** üretilmiş olmalı |

Provadan sonra veriler değişir; demo gününden önce veritabanını K2'deki yolla temiz hale getirin ya da
prova taleplerinin demo adımlarını bozmadığını kontrol edin.

Hoca sorarsa bilinçli olarak bırakılan davranışlar: [test raporu §6](TEST_RAPORU.md).

---

## 8. Önerilen takvim

Öneridir; toplantıda değiştirebilirsiniz.

| Gün | Hedef |
|---|---|
| 27–28 Kasım | §0 kurulum, §1 kararlar, M1 ve A1 incelemeleri |
| 29–30 Kasım | Eksik özellikler (M8, A4), ekran görüntüleri, normalizasyon taslağı |
| 1 Aralık | Herkes rapor bölümünü Murat'a verir; ilk demo provası |
| 2 Aralık | Birleşik PDF, son okuma, ikinci prova |
| 3 Aralık | Yalnız küçük düzeltme ve teslim. Son saate bırakmayın |

---

## 9. Teslim öncesi kontrol

- [ ] Backend: `backend/` içinde `.venv/bin/pytest -q` ve `.venv/bin/ruff check --config pyproject.toml .`
- [ ] Veritabanı: `db/tests/run.sh` (hepsi geçmeli)
- [ ] Frontend: `frontend/` içinde `npm run build`
- [ ] Sıfırdan kurulum bir kez, ekipten başka birinin bilgisayarında denendi
- [ ] Repoda `.env`, parola dosyası veya veritabanı yedeği yok
- [ ] Proje planındaki faz kutuları ve [ekip görev durumu](EKIP_GOREV_DURUMU.md) güncel
- [ ] PDF'ler güncel: son rapor, teknik rapor, demo mevzuatı
- [ ] Teslim edilen kod `main` ile aynı
