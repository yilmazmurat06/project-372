# SON_ATA: Ata'nın bitirmesi gerekenler

**Sıra:** Emre her şeyi `main`'e birleştirdi → **sen (Ata)** işlerini bitirip **kendin `main`'e birleştirirsin** → sonra Murat `main`'i çekip kendi işlerini yapar ve teslim eder ([SON_MURAT.md](SON_MURAT.md)).
Murat senin birleştirmeni bekliyor; bu yüzden hedef **3 Aralık Perşembe 12:00**. Teslim 3 Aralık 23:59. İşi bitirince kutuları işaretle, `main`'e birleştir ve Murat'a yaz.

Bütün iş **frontend, veri üretimi ve kendi rapor bölümün** ile sınırlı. Backend'e dokunma (Murat son inceleme yapıyor).

---

## 0. Önce kendi bilgisayarını güncelle (15 dk)

```bash
git fetch origin && git switch main && git pull
```

API 2 uvicorn işçisiyle çalışacak şekilde değişti ve backend'de düzeltmeler var; yeniden kur:

```bash
cd backend && docker compose --profile local-db up --build -d
```

```bash
cd ../frontend && npm ci && npm run build
```

`npm run build` hatasız bitmeli. Ollama açık olmalı (`qwen3.5:4b`, `nomic-embed-text`).

## 1. Yeni arayüz değişikliğini dene (10 dk)

Emre'nin değişikliği: talep detayında, masraf ödendikten sonra **"Ödeme"** satırı görünür (tutar · tarih · banka referansı).
- `mert.kaya` ile masraf aç → `kerem.aydin` → finans → (5.000 TL üstüyse başkan) → `selin.ozturk` öde → `mert.kaya` olarak talep detayını aç; satır görünmeli.
- Küçük bir sorun görürsen `frontend/src/pages/RequestDetail.tsx` içindeki tek satırı düzelt.

## 2. K1: eksik özellikler (en çok 1,5 saat; isteğe bağlı ama önerilir)

Karar (Emre): backend gerektirmeyen **iki** küçük özellik eklensin, kalanı raporda "arayüzde yoktur" diye açıklansın (rapor cümlen zaten hazır).

- [x] **Yemekhane: alerjen filtresi.** Veri zaten geliyor (`/menus` satırlarında `allergens`). Bir alerjen seçildiğinde o alerjeni içeren yemekleri gizle ya da işaretle.
- [x] **Ana sayfada "son bildirimler" listesi.** Uç hazır: `GET /notifications?limit=5`. Okunmamış sayısı kartının altına en son 5 bildirim.
- Eklenmeyecekler (raporda açıklandı): Taleplerim'de tarih filtresi (API'de parametre yok), Admin'in lisans atamaları ekranı, raporlarda izin kullanımı ve yemek puanı tabloları (demoda SQL ile gösterilir: `db/queries`).
- Eklemeyi **yapmazsan** bu iki hücreyi [docs/rapor/ATA_BOLUMLER.md](../rapor/ATA_BOLUMLER.md) ve [docs/MENU_KARSILASTIRMA.md](../MENU_KARSILASTIRMA.md) içinde "arayüzde yoktur" listesine ekle.
- Yaparsan: [frontend/README.md](../../frontend/README.md) ekran tablosuna ve menü tablosuna ("Ana Sayfa", "Yemekhane" satırları) işle. Yeni ekran görüntüsü gerekmez.

## 3. A7: demo veritabanını yenile ve doğrula (30 dk, demo makinesinde)

Demo makinesi kimin bilgisayarıysa (K3) o makinede. Neden: "son 4 haftada puanı düşen yemekler" (Q5) ve 12 aylık pencereli sorgular verinin **üretildiği güne** göre çalışır. 7 Kasım'da üretilen veriyle Q5 boş döner.

1. Veriyi yeniden üret (1,5 dk, bütün tabloları boşaltır):
   ```bash
   cd data-gen && python -m datagen --reset
   ```
2. Tutarlılık denetimi: **19 kuralın hepsi 0 ihlal** vermeli ([komut](../../data-gen/README.md)). Emre `checks.sql`'deki iki kuralı düzeltti (taslakken iptal edilen masraf artık ihlal sayılmıyor), eski "#299192" ihlali bu yüzden kalmamalı.
3. **Mevzuat belgeleri:** `data-gen` kendi belgelerini rastgele vektörlerle yükler; asistanı yanıltır. Önce pasife al (`backend/` içinden):
   ```bash
   docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X -c "UPDATE policy_document SET is_active = FALSE;"
   ```
   Sonra İK hesabıyla (`zeynep.koc`) Yönetim → Mevzuat'tan [`backend/examples`](../../backend/examples) altındaki **5 dosyayı** yükle. Başlık, sürüm, kategori her dosyanın ilk iki satırında yazıyor (ör. "İzin Politikası (DEMO)", sürüm 1.1, kategori İK; yürürlük tarihi 2026-01-01). Her yükleme birkaç saniye sürer (embedding).
4. Asistanı dene: "Yurt dışı görevlerde günlük yemek limiti nedir?" → **60 EUR** ve kaynak belge.
5. Demo adımlarının hesap eşlemesini bir kez yürüt (özellikle adım 4): toplu veride Mert'in departman başkanı **`derya.tevetoglu`**'dur (`ayse.demir` değil). Zincir: `mert.kaya` → `kerem.aydin` → finans (`burak.yildiz` ya da `selin.ozturk`) → (5.000 TL üstü) `derya.tevetoglu` → `selin.ozturk` öder.
6. Raporlar ekranı (`ayse.demir`, `selin.ozturk`) dolu geliyor mu? Q5 için: Emre'nin [db/queries/q5_dishes_rating_drop.sql](../../db/queries/q5_dishes_rating_drop.sql) dosyasını çalıştır, satır dönmeli.

## 4. Rapor bölümün: [docs/rapor/ATA_BOLUMLER.md](../rapor/ATA_BOLUMLER.md)

Dosyada 4 `TODO` yorumu var; hepsini kapat ve yorumları sil:

- [x] **`checks.sql` paragrafı** ("19 kontrolden 18'i 0 ihlal … #299192"): neden bulundu ve nasıl çözüldü yaz. Özet: #299192 taslakken iptal edilen bir masraftı; durum makinesi `DRAFT → CANCELLED`'a izin verir, kural ise gönderilmiş taleplerde her kalemin fişini arıyordu. Kural daraltıldı. Demo makinesinde yenilenen verinin **19/19, 0 ihlal** sonucunu yaz.
- [ ] **Hacim tablosu:** §3'te yenilediysen sayıları ve tarihi güncelle (ya da "1 Aralık" tablosu kalsın ve altına demo makinesinin yeni sayılarını ekle).
- [x] **K1 hücreleri** (iki `TODO(K1)`): §2'deki karara göre menü tablosunu ve "ara rapordan farklar" paragrafını düzelt.
- [ ] **Yapay zekâ kullanım beyanı** (`TODO(Ata): kendi kullanımına göre düzelt`): taslak metin Claude (uygulama ve Claude Code) için yazılmış. **Sen gerçekte neyi kullandıysan** onu yaz; yanlış beyan olmasın.
- [x] Ekran görüntüleri yerinde mi (`docs/ekran/*.png`, 24 dosya)? Yeniden çekmek gerekmez; yalnızca demo makinesinde ekranlar farklıysa (ör. toplu veride ana sayfa) güncelle.

## 5. Kutular ve bildirim (10 dk)

- [YAPILACAKLAR.md](YAPILACAKLAR.md): **A6, A7** (ve yaparsan **A4**) kutularını `[x]` yap. A1, A3, A5 Emre tarafından zaten işaretlendi.
- [EKIP_GOREV_DURUMU.md](EKIP_GOREV_DURUMU.md): Ata bölümüne 3 Aralık güncellemesi (bir iki cümle).
- Commit et ve **doğrudan `main`'e birleştir** (PR gerekmez; ekip kararı): `git switch main && git pull && git merge <dalın> && git push origin main` (ya da doğrudan `main`'de çalıştıysan `git push origin main`). Push'tan sonra `git log origin/main -1` ile commit'in göründüğünü kontrol et. Sonra Murat'a "main hazır" de.

## Bitti sayılır

`npm run build` geçti · demo makinesinde `checks.sql` 0 ihlal · 5 mevzuat belgesi yüklü ve asistan 60 EUR'u kaynakla yanıtlıyor · `ATA_BOLUMLER.md`'de `TODO` kalmadı · kutular işaretli · **`main`'e birleştirildi ve push edildi**.
