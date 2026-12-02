# SON_MURAT: Murat'ın bitirmesi gerekenler (son rapor ve teslim)

**Sıra:** Emre her şeyi `main`'e birleştirdi → Ata işlerini bitirip kendisi `main`'e birleştirir ([SON_ATA.md](SON_ATA.md), hedef 3 Aralık 12:00) → **sen `main`'i çekip** kendi işlerini yapar ve teslim edersin. Teslim **3 Aralık Perşembe 23:59**; hedefin 22:00 (son saate bırakma).

**Ata'yı bekleme (isteğe bağlı):** §1–§4'ü Emre'nin birleştirmesinden hemen sonra, Ata'dan bağımsız başlayabilirsin (`main`'i çekince). Yalnızca §5 (birleştirme) Ata'nın `main`'e birleştirmesini ister; Ata bitirince tekrar `git pull`.

Elinde hazır olan parçalar:

| Parça | Dosya | Durum |
|---|---|---|
| Mimari, backend, AI, transaction, ortam | [backend/REPORT.md](backend/REPORT.md) | senin; güncellenecek (§2) |
| Veritabanı: tasarım, kısıtlar, indeksler, roller, view, Q1–Q8, performans, ara rapordan farklar | [docs/rapor/EMRE_BOLUMLER.md](docs/rapor/EMRE_BOLUMLER.md) | hazır |
| Normalizasyon (41 tablo) | [docs/rapor/EMRE_NORMALIZASYON.md](docs/rapor/EMRE_NORMALIZASYON.md) | hazır, **senin incelemeni bekliyor** (§3) |
| Arayüz, veri üretimi, ekran görüntüleri | [docs/rapor/ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md) | Ata kapatacak |
| Test, yük, ajan, yerel model | [YUK_TESTI_RAPORU.md](YUK_TESTI_RAPORU.md) | hazır |
| Proje tanımı, gereksinimler, EER, tablo listesi | [ARA_RAPOR.md](ARA_RAPOR.md) §1–4 | **uyarlanacak**, kimseye atanmamıştı |
| Demo senaryosu | [YAPILACAKLAR.md](YAPILACAKLAR.md) §7 | hazır |

---

## 1. Önce: `main`'i çek, Emre'nin değişikliklerini incele ve kendi bilgisayarını güncelle (1 saat)

```bash
git fetch origin && git switch main && git pull
cd backend && docker compose --profile local-db up --build -d
```

Emre yük testinde backend'de şunları değiştirdi. **Backend senin alanın**, demoda sorulabilir; gözden geçir ve itirazın varsa düzelt:

| Dosya | Değişiklik |
|---|---|
| [main.py](backend/workdesk/main.py) | `/approvals` sorgusu üç indeks dostu dala bölündü (eski `OR/EXISTS` her seferinde 27 bin bekleyen adımı tarıyordu; sonuç kümesi birebir aynı). `/payments/pending` en yeni önce. `/requests?status=&request_type=` geçersiz değerde 422. Yemek puanı: menüde olmayan yemek 404. Talep detayında `payment` alanı. 409 mesaj haritası genişledi (yinelenen yemek/alerjen/menü, yabancı anahtar, tekillik) |
| [workflow.py](backend/workdesk/workflow.py) | Adımı işlenmiş onaylayıcı tekrar karar verirse 409 "adımınız zaten işlendi" (eskiden 403). Ret gerekçesi bildirimde. Ödeme 409 mesajları ayrıldı. Karar bağlamında `rate_to_try` |
| [admin.py](backend/workdesk/admin.py) | Kendini pasife alma yasak. PUT yalnız gönderilen alanları günceller. İşe giriş tarihi ≤ +1 yıl, izin hakkı yılı ±5, menü tarihi ±1 yıl, TRY kuru girilmez, kur tarihi ≤ +7 gün. Olmayan ilişki/rol silme 404 |
| [ai.py](backend/workdesk/ai.py) | Menü yanıtı öğüne göre süzülür ("akşam yemeği") |
| [compose.yaml](backend/compose.yaml) | `WEB_CONCURRENCY=2`, işçi başına `WORKDESK_AI_CONCURRENCY=4`, `UVICORN_TIMEOUT_KEEP_ALIVE=30` |

- [ ] `cd backend && .venv/bin/pytest -q && .venv/bin/ruff check --config pyproject.toml .` (**153 geçti, 9 atlandı** beklenir).
- [ ] **Canlı ODBC testleri** (9 test, Emre bu oturumda koşamadı): [README](backend/README.md) "Doğrulama" bölümündeki `WORKDESK_INTEGRATION=1 .venv/bin/pytest -m integration -q`, ve `backend/tests/live_e2e.py` (47 kontrol). İkisi de geçmeli.
- [ ] `db/tests/run.sh` (279 SQL + 14 eşzamanlılık) geçmeli.
- [ ] İsteğe bağlı: [loadtest/](loadtest/README.md) ile kendi makinende yük testini bir kez çalıştır (`stack.py up/data`, `functional.py`); 288 kontrol geçmeli.

## 2. Teknik raporunu güncelle: [backend/REPORT.md](backend/REPORT.md) (M2/M4, 1 saat)

- [ ] Test sayıları: **153 backend testi + 9 canlı ODBC**, **279 SQL + 14 eşzamanlılık**, canlı HTTP 47, fonksiyonel paket 288 (eski 150/278/10 yazıyor).
- [ ] Mimari bölümüne: API **2 uvicorn işçisi** (yük testi: tek işçi ≈ 350, iki işçi ≈ 430 istek/sn), giriş sınırı ve model sınırı **işçi başına**, onay kutusu sorgusu ([YUK_TESTI_RAPORU §6](YUK_TESTI_RAPORU.md)). Bir paragraf ve [YUK_TESTI_RAPORU.md](YUK_TESTI_RAPORU.md)'ye atıf yeter.
- [ ] Donanım tablosu **demo makinesiyle** aynı olsun (K3). Farklıysa Apple M5 / 24 GB değerlerini güncelle.
- [ ] Yapay zekâ beyanın (Claude Code ve Codex kullanımın) duruyor; güncel kullanımla uyumlu mu kontrol et.
- [ ] PDF'i yeniden üret: `backend/.venv/bin/python docs/diagram/build_report_pdf.py backend/REPORT.md --output output/pdf/MURAT_TEKNIK_RAPOR.pdf` (komut dosyanın başında).

## 3. Emre'nin normalizasyonunu incele (M5, 30 dk)

[docs/rapor/EMRE_NORMALIZASYON.md](docs/rapor/EMRE_NORMALIZASYON.md): 41 tablonun aday anahtarı, bağımlılığı, normal formu. Özellikle şunlara bak (kendi ön incelemen [REPORT.md §7](backend/REPORT.md)'de):

- [ ] `request_type` sütunu dört alt tabloda sabit (∅ → request_type) ve bileşik FK gerekçesi mantıklı mı?
- [ ] `approval_step`'te `delegation_id → approver_id, decided_by_id` (vekâletli satırlar) tespiti doğru mu? Backend bu iki alanı gerçekten böyle yazıyor (`decide()`).
- [ ] `software_license` için "koltuk başına satır" notu, `receipt_file.sha256`, `leave_balance.used_days`: backend davranışıyla uyumlu mu?
- Yanlış ya da eksik gördüğün yeri Emre'ye söyle ya da dosyada düzelt; "Murat inceledi" notunu bölüm sonuna ekle. YAPILACAKLAR **M5** kutusunu işaretle.

## 4. Bağımsız işler (bugün/yarın sabah)

- [ ] **O2: Dersin özgün yönergesini aç.** Son rapordaki **8 zorunlu başlığı** [YAPILACAKLAR.md](YAPILACAKLAR.md) O2'ye yaz; her başlığın hangi dosyadan geleceğini tabloya çevir. Proje planındaki [14 gereksinimi](PROJE_PLANI.md) de tek tek işaretle. (Yönerge repoda yok; bu iş yalnızca sende ya da Emre'de.)
- [ ] **K6: Hocaya soru** (Emre ile kararlaştırın, kim yazar): B2E ürün kapsamı kabul mü; 250.000 satır koşulu hangi tablolar için? Cevap geldiyse rapora, gelmediyse "varsayım" olarak yaz ([PROJE_PLANI §1 notu](PROJE_PLANI.md)).
- [ ] **M7: Ara raporun ders sisteminde yüklü olduğunu doğrula** (20 Ekim). Teslim kaydının ekran görüntüsünü al.
- [ ] **K5: Rapor biçimi ve iskeleti.** `docs/rapor/SON_RAPOR.md` aç; başlıkları O2'deki 8 başlığa göre kur ve her başlığın altına kaynak dosyayı yaz. Öneri eşleme:
  - Proje tanımı, gereksinimler, kullanıcı rolleri → [ARA_RAPOR.md](ARA_RAPOR.md) §1–2 (uyarla; hâlâ geçerli, tek fark yük/test bölümleri)
  - Kavramsal tasarım (EER) → ARA_RAPOR §3 + [docs/eer.png](docs/eer.png) (**Emre'nin yeni diyagramı**, `receipt_file.is_active` var)
  - Mantıksal tasarım, normalizasyon → [EMRE_NORMALIZASYON.md](docs/rapor/EMRE_NORMALIZASYON.md); ARA_RAPOR §4.7'nin BCNF cümlesi yerine onun §6 metni
  - Kısıtlar, indeksler, roller, view'lar, sorgular, performans, ara rapordan farklar → [EMRE_BOLUMLER.md](docs/rapor/EMRE_BOLUMLER.md)
  - Mimari, backend, AI, transaction → [backend/REPORT.md](backend/REPORT.md)
  - Arayüz, veri üretimi, ekranlar → [ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md)
  - Test ve yük → [YUK_TESTI_RAPORU.md](YUK_TESTI_RAPORU.md) (özet + §7 bilinen sınırlar)
  - Demo senaryosu → [YAPILACAKLAR §7](YAPILACAKLAR.md)
- [ ] **Resim yolları:** `docs/rapor/` içindeki dosyalar `../ekran/…`, `../eer.png` gibi göreli yollar kullanıyor. Tek dosyada birleştirirsen aynı klasörde (`docs/rapor/`) tut ve PDF'te resimlerin geldiğini kontrol et.

## 5. Birleştir ve PDF'i derle (M9, Ata push ettikten sonra, 2 saat)

- [ ] Ata `main`'e birleştirdikten sonra tekrar `git pull`; [ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md)'de `TODO` kalmadığını doğrula (`grep -rn TODO docs/rapor`).
- [ ] **Yapay zekâ beyanı (O3):** üç beyanı tek bölümde birleştir: Murat (Codex + Claude), Ata ([ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md) sonu), Emre ([EMRE_BOLUMLER.md §11](docs/rapor/EMRE_BOLUMLER.md)). Emre'nin metninde `TODO(Emre)` yorumu var: Emre'den onay iste, yorumu sil. Bu yük testi ajanları da (Claude alt ajanları) beyana dahil.
- [ ] Rapordaki **sayılar tek yerde tutarlı** olsun: 41 tablo, **12 view**, 9 DB rolü, **18 indeks**, 8 sorgu, 153 + 9 backend testi, 279 SQL + 14 eşzamanlılık, 288 fonksiyonel kontrol.
- [ ] **Bilinen sınırlar** bölümü: [YUK_TESTI_RAPORU §7](YUK_TESTI_RAPORU.md) (REVISE = ret, −5 yalnız son onayda, gün sayısı formdan, vb.) ve [TEST_RAPORU §6](TEST_RAPORU.md).
- [ ] PDF: `backend/.venv/bin/python docs/diagram/build_report_pdf.py docs/rapor/SON_RAPOR.md --output output/pdf/SON_RAPOR.pdf`. PDF'i aç: sayfa kırılmaları, resimler, tablolar, Türkçe karakterler. **8 başlık eksiksiz** olmalı.
- [ ] [output/pdf/DEMO_MEVZUAT.pdf](output/pdf/DEMO_MEVZUAT.pdf) güncel mi (masraf politikası 1.1 var; `backend/examples` değişmediyse tamam).

## 6. Demo ve son okuma (2 saat)

- [ ] **Demo provası (O4)** en az iki kez, demo makinesinde, [YAPILACAKLAR §7](YAPILACAKLAR.md) tablosuyla. Toplu veri (`datagen --reset` aynı gün) ve gerçek embedding'li 5 mevzuat yüklü olmalı. Dikkat: toplu veride 5.000 TL üstü masrafın başkanı `derya.tevetoglu`'dur. Adım 8'de izin son onayda reddedilir; adım 9–11 Emre'nin ([db/demo_db.sql](db/demo_db.sql)).
- [ ] **Son okuma (O5):** raporu baştan sona oku, üçünüz de. Tutarsız sayı, eski ifade ("10 view", "tüm tablolar BCNF", "120 test") kalmasın.

## 7. Teslim öncesi kontrol (YAPILACAKLAR §9) ve teslim (1 saat)

- [ ] `pytest`, `ruff`, `db/tests/run.sh`, `npm run build` hepsi geçiyor.
- [ ] **Sıfırdan kurulum** bir kez, ekipten başka birinin bilgisayarında ya da temiz bir klasörde (`backend/setup_local.py --with-models` yolu).
- [ ] Repoda **`.env`, parola dosyası, veritabanı yedeği yok** (`git ls-files | grep -E '\.env|password|\.sql\.gz'`; `loadtest/.stack` `.gitignore`'da).
- [ ] [PROJE_PLANI.md](PROJE_PLANI.md) faz kutuları (Faz 1 teslim, Faz 6 prova/rapor/teslim) ve [EKIP_GOREV_DURUMU.md](EKIP_GOREV_DURUMU.md) güncel; [YAPILACAKLAR.md](YAPILACAKLAR.md)'deki kutular işaretli.
- [ ] PDF'ler güncel: `SON_RAPOR.pdf`, `MURAT_TEKNIK_RAPOR.pdf`, `DEMO_MEVZUAT.pdf`.
- [ ] Teslim edilen kod `main` ile aynı (`git status` temiz, `git log origin/main` son commit'in). Son rapor ve PDF'ler de `main`'e push edilmiş olsun.
- [ ] **O7: 3 Aralık 23:59'dan önce teslim et.** Teslim kaydının ekran görüntüsünü sakla.

## Önerilen saatler (3 Aralık)

| Saat | İş |
|---|---|
| Bugün | §1, §2, §3, §4 (O2, K6, M7, iskelet) |
| 12:00 | Ata'nın `main`'e birleştirmesi (SON_ATA); sonra `git pull` |
| 12:00–15:00 | §5 birleştirme, PDF |
| 15:00–18:00 | §6 prova ×2, son okuma |
| 18:00–21:00 | düzeltmeler, §7 kontrol |
| 22:00 | teslim |
