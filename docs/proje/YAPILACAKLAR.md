# WorkDesk — projeyi bitirme listesi

**Hazırlanma:** 27 Kasım 2026 Cuma · **Son rapor ve kod teslimi:** 3 Aralık 2026 Perşembe 23:59

Bu dosya Emre, Murat ve Ata'nın projeyi bitirmek için yapması gerekenleri tek yerde toplar.
Kaynaklar: [proje planı](PROJE_PLANI.md), [ekip görev durumu](EKIP_GOREV_DURUMU.md),
[test raporu](TEST_RAPORU.md) ve 27 Kasım'daki belge–kod karşılaştırması.

**Nasıl kullanılır:** İşi bitiren kutuyu `[x]` yapar, aynı commit'e ekler ve pushlar. Her maddede
"**Bitti sayılır:**" ölçütü yazar. Güncel kod `main`'dedir; yeni işinizi `main`'den açtığınız bir dalda yapın.

**Son durum (2 Aralık akşamı).** Emre ve Ata'nın değişiklikleri `main`'de incelendi. Murat'ın teslim takibi [SON_MURAT.md](SON_MURAT.md), birleşik metin [SON_RAPOR.md](../rapor/SON_RAPOR.md) ve [son rapor PDF'i](../../output/pdf/SON_RAPOR.pdf) üzerinden yürütülür.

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
   - **Mevcut veritabanın varsa** önce yedek al, sonra [güncelleme komutunu](../../db/README.md#mevcut-veritabanını-güncelleme)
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
   - **Sıfırdan kuracaksan** [backend kılavuzundaki](../../backend/README.md) `setup_local.py --with-models` yolunu izle.
5. API'yi yeniden kur (`backend/` içinde):

   ```bash
   docker compose --profile local-db up --build -d
   ```

6. Arayüz (`frontend/` içinde): `npm ci`, ardından `npm run dev`.
7. [Demo yenileme komutunu](../../db/README.md#demo-gününden-önce) çalıştır (menü ve döviz kurları).
8. İK hesabıyla Yönetim → Mevzuat'tan [`backend/examples`](../../backend/examples) altındaki beş belgenin yüklü
   olduğunu kontrol et. Masraf politikasının metni değişti: eski metin yüklüyse yeni sürüm (1.1) yükle,
   eskisini DB sahibiyle pasife al.

8000 portu boş olmalı. `docker compose down -v` kullanma; verileri siler.

---

## 1. Bugünkü toplantıda karar verilecekler

- [x] **K1. Menü kapsamı.** Ata yemekhaneye alerjen filtresi ve ana sayfaya son beş bildirimi ekledi. Tarih filtresi ve tüm lisans atamalarını listeleyen yönetim ekranı kapsam dışında. İzin kullanımı ve yemek puanı Q4–Q5 ile gösterilir. Araç müsaitliği araç takvimi ve onay ekranından izlenir.
- [ ] **K2. Demo veritabanı:** küçük seed mi, toplu veri mi ([data-gen](../../data-gen/README.md), ≈4,75M satır)?
      Öneri: toplu veri; ders 250.000 satır istiyor. Provayı da aynı veriyle yapın.
      Dikkat: `datagen --reset` bütün tabloları boşaltır; sonrasında mevzuat belgeleri yeniden kontrol edilmeli.
- [ ] **K3. Demo makinesi:** kimin bilgisayarı? Ollama ve modeller o makinede hazır olmalı.
- [x] **K4. Düzeltmelerin `main`'e alınması:** 27 Kasım'da tek commit olarak alındı. Ekip incelemesi
      sonradan yapılacak (M1, A1).
- [x] **K5. Son rapor iskeleti.** Murat proje tanımı ve gereksinimleri ara rapordan uyarladı, Emre'nin EER ve şemasını ekledi ve ekip bölümlerini birleştirdi. Başlıklar için O2 teyidi açık.
- [ ] **K6. Ders kapsamı teyidi.** Rapor, çalışanları hedefleyen müşteri başına kurulum modelini startup ürünü varsayımı olarak açıklar. 250.000 satır koşulunun hangi tablolara uygulandığına dair öğretim elemanı teyidi bekleniyor.

---

## 2. Murat (backend, AI)

- [x] **M1. 27 Kasım backend incelemesi.** Vekâlet geçmişi, aynı çalışanın eşzamanlı izin onayı,
      karar yorumu ve bildirimi, toplu yüklemede fiş etkinliği düzeltildi. [Doğrulama](../../backend/REPORT.md#6-ölçümler-ve-doğrulama).
- [x] **M2. [Teknik raporu](../../backend/REPORT.md) güncelle.** Güncel model, API davranışları, 12 view,
      test kanıtları ve yük ölçümü işlendi. [Teknik rapor PDF'i](../../output/pdf/MURAT_TEKNIK_RAPOR.pdf) yeniden üretildi.
      Sunum makinesinin bilgileri K3 ve ortak provada kesinleşecek.
- [x] **M3. Demo mevzuatını yeniden üret.** [Demo PDF'inde](../../output/pdf/DEMO_MEVZUAT.pdf) masraf
      politikası 1.1 ve reddedilen veya iptal edilen talebin fişini yeniden kullanma kuralı var.
- [x] **M4. Son raporun mimari, backend ve AI bölümleri.** Mimari, ODBC ve transaction örnekleri [son rapor §5'e](../rapor/SON_RAPOR.md) aktarıldı.
- [x] **M5. Emre'nin normalizasyon analizinin incelemesi.** Aday anahtarlar, koşullu bağımlılıklar, fiş ve lisans notları DDL ve iş akışlarıyla karşılaştırıldı. [İnceleme](../rapor/EMRE_NORMALIZASYON.md)
- [x] **M6. Menü ve fonksiyon listesinin son okuması.** Ata'nın [ekran karşılaştırması](../MENU_KARSILASTIRMA.md) ve [API kapsamı](../../backend/README.md#menü-ve-api-kapsamı) ortak metne işlendi.
- [ ] **M7. Ara raporun ders sistemine yüklendiğini doğrula** (20 Ekim teslimi; planda hâlâ işaretsiz).
- [x] **M8. K1 kararı uygulandı.** Tarih aralığı ve tüm lisans atamalarını listeleme uçları bu sürümün kapsamı dışında.
- [ ] **M9. Son raporu birleştir ve PDF'i derle.** [Tek PDF](../../output/pdf/SON_RAPOR.pdf) ve sekiz bölümlü [kaynak](../rapor/SON_RAPOR.md) hazır. Dersin özgün sekiz başlığıyla karşılaştırma O2'de açık.

---

## 3. Ata (frontend, veri üretimi)

- [x] **A1. 27 Kasım'da `main`'e alınan arayüz değişikliklerini incele** (`frontend/src`): taslak düzenleme, "Düzeltme iste",
      vekâlet sonlandırma, onay yeniden atama, yeni rapor tabloları, mobil menü.
      **Bitti sayılır:** her ekran kendi bilgisayarında bir kez denendi, `npm run build` başarılı.
- [x] **A2. [Frontend kılavuzuna](../../frontend/README.md) yeni ekranları ekle** (`/talepler/:id/duzenle`,
      yeniden atama sekmesi, onay süresi ve lisans maliyeti tabloları, Ollama gereksinimi).
- [x] **A3. Ara rapordaki menü listesini ([§6](ARA_RAPOR.md)) gerçek ekranlarla karşılaştır** (§5 tablosu
      başlangıç noktası).
      **Bitti sayılır:** son rapordaki menü listesi uygulamayla birebir aynı.
- [x] **A4. K1'de ekleme kararı çıkarsa** eksik ekran özelliklerini ekle. (2 Aralık: yemekhanede alerjen filtresi ve ana sayfada son 5 bildirim eklendi; kalanlar raporda "arayüzde yoktur" olarak açıklandı.)
- [x] **A5. Uygulama ekran görüntüleri.** Sentetik hesaplarla alınmış 24 ekran görüntüsü [raporda](../rapor/SON_RAPOR.md) yer alır.
- [x] **A6. Son raporun arayüz ve veri üretimi bölümleri.** [Ata'nın metni](../rapor/ATA_BOLUMLER.md) son rapora aktarıldı. Sunum makinesindeki veri kontrolü A7'de izleniyor.
- [ ] **A7. Toplu veriyi demo makinesine yükle ve doğrula** (K2 toplu veri ise): `python -m datagen --reset`,
      ardından `db/checks.sql` → 0 ihlal.

---

## 4. Emre (veritabanı)

- [x] **E1. Tablo bazında normalizasyon** (41 tablo; [docs/rapor/EMRE_NORMALIZASYON.md](../rapor/EMRE_NORMALIZASYON.md), Murat'ın gözden geçirmesi M5'te): aday anahtarlar, iş kurallarından fonksiyonel
      bağımlılıklar, ulaşılan normal form. Ayrıca: `software_product`'ın iki aday anahtarı (`product_id`,
      `(vendor, name)`), dört talep alt tablosundaki sabit `request_type` ve bileşik FK gerekçesi,
      `used_days` güncelleme tutarlılığı. [Ara rapor §4.7](ARA_RAPOR.md)'deki genel BCNF iddiası buna göre düzeltilmeli.
- [x] **E2. Şema diyagramını güncelle** (2 Aralık: `docs/sema.png` ve `docs/eer.png` yeniden üretildi): `receipt_file.is_active` sütunu
      [`build_schema.py`](../diagram/build_schema.py) içinde yok; `sha256` artık yalnız aktif kayıtlarda tekil.
      `docs/sema.png`'yi yeniden üret, EER'deki "sha256 (UQ)" ifadesine not düş.
- [x] **E3. View sayısını düzelt** (TABLOLAR.md ve PROJE_PLANI.md güncellendi): [TABLOLAR.md](TABLOLAR.md) ve proje planında "10 view" yazıyor, artık 12.
      Son rapordaki view listesine `v_department_approval_duration` ve `v_project_license_cost` eklenmeli.
- [x] **E4. Son raporun veritabanı bölümleri** ([docs/rapor/EMRE_BOLUMLER.md](../rapor/EMRE_BOLUMLER.md) §1–6): tasarım, kısıtlar (ON DELETE / ON UPDATE dahil), indeksler,
      roller (GRANT/REVOKE), view'lar, 8 analitik sorgu.
- [x] **E5. Ara rapordan farkları son raporda belirt** (EMRE_BOLUMLER.md §9): fiş tekilliği artık kısmi UNIQUE indeks + tetikleyici
      (reddedilen/iptal talebin fişi yeniden kullanılabilir); iki yeni view; yeni indeks
      `idx_meal_rating_menu_dish`.
- [x] **E6. Performans bölümü** (EMRE_BOLUMLER.md §7; plan örneği metin olarak, ekran görüntüsü gerekirse demo makinesinde alınır): Q1–Q8 süre ve plan tabloları ([RESULTS](../../db/perf/RESULTS.md),
      [yorum](../../db/perf/ANALYSIS.md)), örnek plan ekran görüntüleri, ölçüm ortamı. Eski ölçüm PostgreSQL 16.14
      ve ≈300 bin talep içindir; demo ortamıyla karıştırılmasın.
- [ ] **E7. DB demo komutlarını hazırla** (komutlar [db/demo_db.sql](../../db/demo_db.sql) içinde, 2 Aralık'ta 300 bin talepli test veritabanında denendi; demo makinesinde denenmesi kaldı) (demo 9–11): araç çakışması, `workdesk_reporting` ve
      `workdesk_chatbot` ile `permission denied`, indeksli/indekssiz `EXPLAIN ANALYZE`.
      **Bitti sayılır:** komutlar tek dosyada ve demo makinesinde denendi.

---

## 5. Ara rapor ve güncel ekran kapsamı

28 Kasım ekran karşılaştırması 2 Aralık K1 kararıyla güncellendi. [Tam ekran karşılaştırması](../MENU_KARSILASTIRMA.md)

| Özellik | Güncel kapsam | Sahibi |
|---|---|---|
| Taleplerim'de tarih filtresi | Bu sürümde durum ve tür filtreleri var | Murat + Ata |
| Yemekhanede alerjen filtresi | Seçilen alerjenlerden herhangi birini içeren yemekler gizlenir | Ata |
| Yeni araç talebinde müsaitlik kontrolü | Araç takvimde görünür ve onay sırasında atanır | Ata |
| Yöneticinin lisans atamalarını görmesi | Kişisel atamalar Lisanslarım ekranında | Murat + Ata |
| Ana sayfada son bildirimler | Kullanıcıya ait son beş bildirim, tarih ve okunmamış sayısı görünür | Ata |
| İzin kullanımı ve yemek puanları | Q4 ve Q5 [SQL sorguları](../../db/queries) üzerinden sunulur | Ata + Emre |

---

## 6. Ortak işler

- [x] **O1. Düzeltmeleri `main`'e al** (27 Kasım).
- [ ] **O2. Dersin özgün yönergesini aç**, son rapordaki 8 zorunlu başlığı buraya yazın ve her birine sahip atayın.
      Depodaki 14 koşul tek tek [proje planında](PROJE_PLANI.md#1-ders-yönergesinden-çıkan-zorunlu-maddeler) eşlendi. Özgün PDF ile karşılaştırma açık.
- [x] **O3. Yapay zekâ kullanım beyanı.** Üç metin ve yük testi ajanları [son rapor §6.4’te](../rapor/SON_RAPOR.md) birleştirildi.
- [ ] **O4. Ekip demo provası.** Murat'ın makinesinde iki otomatik akış ve SQL prova tekrarları geçti. Ekip sunum makinesi ve ortak sunum provası teyit edilecek.
- [ ] **O5. Son okuma.** Murat'ın son okuması tamamlandı. Emre ve Ata'nın kontrolü bekleniyor.
- [ ] **O6. Teslim öncesi kontrol** (§9).
- [ ] **O7. Son rapor ve kodu teslim et:** 3 Aralık 23:59. Teslim kaydının ekran görüntüsünü saklayın.

| Son rapor bölümü | İçerik sahibi | Kaynak |
|---|---|---|
| 1. Proje tanımı ve gereksinimler | Murat | [Ara rapor §1–2](ARA_RAPOR.md) |
| 2. Kavramsal tasarım (EER) | Emre · aktarım Murat | [Ara rapor §3](ARA_RAPOR.md) ve [EER](../eer.png) |
| 3. Mantıksal tasarım ve normalizasyon | Emre · inceleme Murat | [Normalizasyon](../rapor/EMRE_NORMALIZASYON.md) ve [şema](../sema.png) |
| 4. Veritabanı uygulaması, sorgular ve performans | Emre | [Veritabanı raporu](../rapor/EMRE_BOLUMLER.md) |
| 5. Uygulama mimarisi, backend ve arayüz | Murat ve Ata | [Teknik rapor](../../backend/REPORT.md) ve [Ata'nın bölümleri](../rapor/ATA_BOLUMLER.md) |
| 6. Sentetik veri ve toplu yükleme | Ata | [Ata'nın bölümleri](../rapor/ATA_BOLUMLER.md) |
| 7. Doğrulama ve bilinen sınırlar | Emre ve Murat | [Yük testi](YUK_TESTI_RAPORU.md) ve [test raporu](TEST_RAPORU.md) |
| 8. Demo ve yapay zekâ kullanım beyanı | Ekip · derleme Murat | [Demo senaryosu](#7-demo-senaryosu) ve üye beyanları |

---

## 7. Demo senaryosu

[Proje planı §11](PROJE_PLANI.md#11-demo-senaryosu-taslağı). Hesaplar ve ortak yerel demo parolası
[db/README.md](../../db/README.md) içinde.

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
| 9 | Çakışan araç rezervasyonu → exclusion hatası | 2 talep + `can.ozkan` | Emre | İki talebe aynı aracı atayın (SQL yedeği: [db/demo_db.sql](../../db/demo_db.sql)) |
| 10 | Sınırlı rollerle ham tablo erişimi → `permission denied` | psql | Emre | |
| 11 | Raporlar ekranı ve `EXPLAIN ANALYZE` | `ayse.demir` + psql | Emre | Komutlar [db/demo_db.sql](../../db/demo_db.sql). Toplu veri şart; Q5 için veri **demo günü** üretilmiş olmalı |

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

- [x] Backend: 154 otomatik test, Ruff ve ayrı koşuda 9 ODBC ile 47 HTTP kontrolü geçti.
- [x] Veritabanı: `db/tests/run.sh` ile 279 SQL ve 14 eşzamanlılık kontrolü geçti.
- [x] Frontend: `npm run build` geçti.
- [x] Sıfırdan kurulum ayrı temiz klasörde doğrulandı.
- [x] Gerçek `.env`, parola ve veritabanı yedek dosyaları sürüm kontrolünde bulunmuyor.
- [x] Proje planındaki faz kutuları ve [ekip görev durumu](EKIP_GOREV_DURUMU.md) güncel.
- [x] [Son rapor](../../output/pdf/SON_RAPOR.pdf), [teknik rapor](../../output/pdf/MURAT_TEKNIK_RAPOR.pdf) ve [demo mevzuatı](../../output/pdf/DEMO_MEVZUAT.pdf) güncel.
- [ ] Teslim edilen kod `main` ile aynı
