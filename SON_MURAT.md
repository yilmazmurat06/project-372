# SON_MURAT: Murat'ın bitirmesi gerekenler (son rapor ve teslim)

**2 Aralık durumu.** Ata'nın `a930564` değişikliği ve Emre'nin son backend değişiklikleri incelendi. [Birleşik son rapor](docs/rapor/SON_RAPOR.md), [PDF](output/pdf/SON_RAPOR.pdf) ve [teknik rapor](backend/REPORT.md) hazır. Ders sistemi teslimi **3 Aralık Perşembe 23:59**.

Elinde hazır olan parçalar:

| Parça | Dosya | Durum |
|---|---|---|
| Mimari, backend, AI, transaction, ortam | [backend/REPORT.md](backend/REPORT.md) | güncellendi |
| Veritabanı: tasarım, kısıtlar, indeksler, roller, view, Q1–Q8, performans, ara rapordan farklar | [docs/rapor/EMRE_BOLUMLER.md](docs/rapor/EMRE_BOLUMLER.md) | hazır |
| Normalizasyon (41 tablo) | [docs/rapor/EMRE_NORMALIZASYON.md](docs/rapor/EMRE_NORMALIZASYON.md) | incelendi |
| Arayüz, veri üretimi, ekran görüntüleri | [docs/rapor/ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md) | son rapora aktarıldı |
| Test, yük, ajan, yerel model | [YUK_TESTI_RAPORU.md](YUK_TESTI_RAPORU.md) | hazır |
| Proje tanımı, gereksinimler, EER, tablo listesi | [SON_RAPOR.md](docs/rapor/SON_RAPOR.md) §1–3 | güncel EER ve şemaya uyarlandı |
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

- [x] `pytest` 154 geçti, varsayılan koşuda 9 canlı test atlandı. Ruff temiz.
- [x] Canlı PostgreSQL'de 9 ODBC ve 47 HTTP kontrolü geçti. Yıl değişimine denk gelen izin testi düzeltildi.
- [x] `db/tests/run.sh` ile 279 SQL ve 14 eşzamanlılık kontrolü geçti.
- [x] Taze izole toplu veride [fonksiyonel paket](loadtest/README.md) 289/289 geçti. Kaynak metninin açılması ayrıca doğrulandı.
- [x] Ollama 0.40.18 ile 31/31 model kontrolü ve 11/11 asistan sorusu geçti.
- [x] Mevcut yerel yığın yeniden derlendi. API hazır, 19 kontrolde sıfır ihlal, beş aktif mevzuat ve 60 EUR kaynaklı yanıt doğrulandı.

## 2. Teknik raporunu güncelle: [backend/REPORT.md](backend/REPORT.md) (M2/M4, 1 saat)

- [x] Test sayıları [teknik raporda](backend/REPORT.md#6-ölçümler-ve-doğrulama) güncellendi.
- [x] Mimari bölümü iki Uvicorn işçisini, işçi başına sınırları ve onay kutusu sorgusunu açıklıyor.
- [ ] Donanım tablosu **demo makinesiyle** aynı olsun (K3). Farklıysa Apple M5 / 24 GB değerlerini güncelle.
- [x] Murat'ın Codex kullanımı ve ekipteki Claude Code rol ajanları son rapora işlendi. Emre'nin kişisel beyan onayı O3'te açık.
- [x] [Teknik rapor PDF'i](output/pdf/MURAT_TEKNIK_RAPOR.pdf) yeniden üretildi.

## 3. Emre'nin normalizasyonunu incele (M5, 30 dk)

[docs/rapor/EMRE_NORMALIZASYON.md](docs/rapor/EMRE_NORMALIZASYON.md): 41 tablonun aday anahtarı, bağımlılığı, normal formu. Özellikle şunlara bak (kendi ön incelemen [REPORT.md §7](backend/REPORT.md)'de):

- [x] Dört alt tablodaki sabit `request_type` ve bileşik FK doğrulandı.
- [x] Vekâletli karar bağımlılığının koşulu `decide()` ve DB tetikleyicisiyle karşılaştırıldı.
- [x] Koltuk satırları, fiş özeti ve izin bakiyesi backend ve DDL ile karşılaştırıldı.
- Yanlış ya da eksik gördüğün yeri Emre'ye söyle ya da dosyada düzelt; "Murat inceledi" notunu bölüm sonuna ekle. YAPILACAKLAR **M5** kutusunu işaretle.

## 4. Bağımsız işler (bugün/yarın sabah)

- [ ] **O2: Dersin özgün yönergesini aç.** Son rapordaki **8 zorunlu başlığı** [YAPILACAKLAR.md](YAPILACAKLAR.md) O2'ye yaz; her başlığın hangi dosyadan geleceğini tabloya çevir. Proje planındaki [14 gereksinimi](PROJE_PLANI.md) de tek tek işaretle. (Yönerge repoda yok; bu iş yalnızca sende ya da Emre'de.)
- [ ] **K6: Hocaya soru** (Emre ile kararlaştırın, kim yazar): B2E ürün kapsamı kabul mü; 250.000 satır koşulu hangi tablolar için? Cevap geldiyse rapora, gelmediyse "varsayım" olarak yaz ([PROJE_PLANI §1 notu](PROJE_PLANI.md)).
- [ ] **M7: Ara raporun ders sisteminde yüklü olduğunu doğrula** (20 Ekim). Teslim kaydının ekran görüntüsünü al.
- [x] **K5: Rapor biçimi ve iskeleti.** [Sekiz bölümlü rapor](docs/rapor/SON_RAPOR.md) ve [kaynak eşlemesi](YAPILACAKLAR.md#6-ortak-işler) hazır. Özgün yönerge teyidi O2'de açık.
  - Proje tanımı, gereksinimler, kullanıcı rolleri → [ARA_RAPOR.md](ARA_RAPOR.md) §1–2 (uyarla; hâlâ geçerli, tek fark yük/test bölümleri)
  - Kavramsal tasarım (EER) → ARA_RAPOR §3 + [docs/eer.png](docs/eer.png) (**Emre'nin yeni diyagramı**, `receipt_file.is_active` var)
  - Mantıksal tasarım, normalizasyon → [EMRE_NORMALIZASYON.md](docs/rapor/EMRE_NORMALIZASYON.md); ARA_RAPOR §4.7'nin BCNF cümlesi yerine onun §6 metni
  - Kısıtlar, indeksler, roller, view'lar, sorgular, performans, ara rapordan farklar → [EMRE_BOLUMLER.md](docs/rapor/EMRE_BOLUMLER.md)
  - Mimari, backend, AI, transaction → [backend/REPORT.md](backend/REPORT.md)
  - Arayüz, veri üretimi, ekranlar → [ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md)
  - Test ve yük → [YUK_TESTI_RAPORU.md](YUK_TESTI_RAPORU.md) (özet + §7 bilinen sınırlar)
  - Demo senaryosu → [YAPILACAKLAR §7](YAPILACAKLAR.md)
- [x] PDF'de 24 ekran, EER ve ilişkisel şema doğrulandı.

## 5. Birleştir ve PDF'i derle (M9, Ata push ettikten sonra, 2 saat)

- [x] Yerel ve uzak `main` Ata'nın `a930564` commit'inde eşleşti. Ata bölümü alındı ve sunum makinesi doğrulaması A7'de izlendi.
- [ ] **Yapay zekâ beyanı (O3):** üç beyanı tek bölümde birleştir: Murat (Codex + Claude), Ata ([ATA_BOLUMLER.md](docs/rapor/ATA_BOLUMLER.md) sonu), Emre ([EMRE_BOLUMLER.md §11](docs/rapor/EMRE_BOLUMLER.md)). Emre'nin metninde `TODO(Emre)` yorumu var: Emre'den onay iste, yorumu sil. Bu yük testi ajanları da (Claude alt ajanları) beyana dahil.
- [x] Şema sayıları ve son test sonuçları doğrulandı. Önceki ölçümler kaynakları ve ortamlarıyla belirtildi.
- [x] Bilinen sınırlar [son rapor §7.3'e](docs/rapor/SON_RAPOR.md) aktarıldı.
- [x] [Son rapor PDF'i](output/pdf/SON_RAPOR.pdf) derlendi ve görsel doğrulaması yapıldı. Resmî sekiz başlığın teyidi O2'de açık.
- [x] [Demo mevzuatı](output/pdf/DEMO_MEVZUAT.pdf) beş sayfa. Masraf politikası 1.1 ve 60 EUR metni doğrulandı.

## 6. Demo ve son okuma (2 saat)

- [ ] **Demo provası (O4).** Murat'ın makinesindeki iki otomatik akış ve SQL demo tekrarları tamamlandı. Üç üyeli sunum provası ve seçilecek sunum makinesinde aynı gün veri hazırlığı açık. [Demo senaryosu](YAPILACAKLAR.md#7-demo-senaryosu)
- [ ] **Son okuma (O5).** Murat'ın son okuması tamamlandı. Emre ve Ata'nın ortak okuması bekleniyor.

## 7. Teslim öncesi kontrol (YAPILACAKLAR §9) ve teslim (1 saat)

- [x] `pytest`, `ruff`, `db/tests/run.sh`, `npm run build` geçti.
- [x] Ayrı temiz klasörde `backend/setup_local.py --with-models` ve API hazırlığı doğrulandı. İki modelin sıfırdan indirilmesi güncel Ollama ile boş model dizininde ayrıca denendi.
- [x] İzlenen dosyalar incelendi. Gerçek `.env`, parola ve DB yedek dosyaları depoda izlenmiyor.
- [x] [Proje planı](PROJE_PLANI.md), [ekip durumu](EKIP_GOREV_DURUMU.md) ve [kapanış listesi](YAPILACAKLAR.md) güncellendi.
- [x] Son rapor, teknik rapor ve demo mevzuatı PDF'leri güncel.
- [ ] Teslim edilen kod `main` ile aynı (`git status` temiz, `git log origin/main` son commit'in). Son rapor ve PDF'ler de `main`'e push edilmiş olsun.
- [ ] **O7: 3 Aralık 23:59'dan önce teslim et.** Teslim kaydının ekran görüntüsünü sakla.
