# WorkDesk kullanıcı kabul testi (UAT) rehberi

## Hazırlık

Depo kökünde:

```bash
python3 baslat.py --sifirla
```

`--sifirla` mevcut veritabanını ve fişleri `.uat/yedek/` altına yedekler, siler ve temiz demo verisi yükler (onay için `SIL`
yazılır). Veriyi koruyarak başlatmak için seçeneği çıkarın; ancak aşağıdaki beklenen sonuçlar temiz veriye göredir.
Script'i test günü çalıştırın: menü ve döviz kurları o güne göre tamamlanır.

| Komut | İş |
|---|---|
| `python3 baslat.py` | Her şeyi başlatır ve duman testini çalıştırır |
| `python3 baslat.py test` | Çalışan sistemde duman testi |
| `python3 baslat.py durum` | Servis durumu |
| `python3 baslat.py durdur` | Arayüzü ve konteynerleri durdurur (veri silinmez) |

Arayüz: <http://localhost:5173/giris> · Parola (bütün hesaplar): `workdesk-demo-2026`

Oturum tarayıcıda ortak tutulur: iki kullanıcıyı aynı anda açmak için gizli pencere kullanın ya da çıkış yapıp girin.
Oturum 30 dakika sürer. Dakikada çok sayıda giriş denemesi geçici olarak engellenir.

## Demo fişleri

[`docs/demo_fisler/`](../demo_fisler/) altındaki fişler kurgusaldır. Formdaki harcama tarihi olarak fişin üzerindeki
tarihi girin.

| Kalem | Kategori | İşletme | Tutar | Dosya |
|---:|---|---|---:|---|
| 1 | Yemek | Örnek Lokanta | 900 TRY | `fis-1-yemek-900-TRY.png` |
| 2 | Ulaşım | Sample Airport Taxi | 40 EUR | `fis-2-ulasim-40-EUR.png` |
| 3 | Konaklama | Örnek Otel | 4000 TRY | `fis-3-konaklama-4000-TRY.png` |

Uygulama aynı dosyayı ikinci kez kabul etmez (reddedilen ya da iptal edilen talebin fişi hariç). Senaryoları veriyi
sıfırlamadan tekrarlarken yeni kopyalar üretin; tarih, üretildiği günden bir önceki gün olur:

```bash
backend/.venv/bin/python docs/demo_fisler/uret.py .uat/yeni-fisler
```

## Senaryolar

Sırayla uygulayın. Sonuç sütununu **Geçti / Kaldı** olarak doldurun.

| # | Hesap ve adımlar | Beklenen sonuç | Sonuç |
|---:|---|---|---|
| 1 | `mert.kaya` → Yeni talep → Yazılım: IntelliJ IDEA Ultimate, 1 koltuk, proje PAY-API → onaya gönder | Talep onay bekliyor | |
| 2 | `kerem.aydin` → Onay kutusu → onayla; sonra `can.ozkan` → onayla | Talep tamamlanır; `mert.kaya` → Lisanslarım'da lisans görünür | |
| 3 | `mert.kaya` → Yeni talep → Masraf (PAY-API), 3 kalem, her birine kendi [demo fişi](#demo-fişleri) → gönder. `kerem.aydin` → düzeltme iste (açıklama yazarak) | Talep gerekçesiyle kapanır, `mert.kaya` bildirim alır | |
| 4 | `mert.kaya` → talep detayında "Düzeltip yeniden başvur" → aynı kalem ve fişlerle gönder. Onay: `kerem.aydin` → `selin.ozturk` → `ayse.demir` | Toplam 5.000 TL'yi aştığı için üçüncü adım açılır; talep onaylanır | |
| 5 | `selin.ozturk` → Ödemeler → banka referansı `UAT-001` ile öde | TL tutarı kurla hesaplanır; talep ikinci kez ödenemez | |
| 6 | `mert.kaya` → yeni masraf taslağı, 4. adımda kullanılan bir fişi tekrar yükle | "Bu fiş dosyası daha önce yüklenmiş" hatası | |
| 7 | `kerem.aydin` → Vekâlet: vekil Deniz Arslan, bugünden 3 gün. `mert.kaya` → yeni yazılım talebi (PAY-API). `deniz.arslan` → Onay kutusu | Talep vekilin kutusunda görünür. Sonra `kerem.aydin` vekâleti sonlandırır | |
| 8 | `deniz.arslan` → Yıllık izin, 14–21 Aralık 2026, 8 gün → gönder. `ayse.demir` onaylar, sonra `can.ozkan` onaylar | İlk onay geçer; son onay "kalan bakiye -5 günün altına inemez" hatasıyla reddedilir, talep beklemede kalır | |
| 9 | `mert.kaya` ve `aylin.celik` → aynı tarih ve saatlerde birer araç talebi (PAY-API). İkisini de `kerem.aydin` onaylar. `can.ozkan` ilkinde `06 BEM 101` atar, sonra ikinci talebi açar | İkinci talepte `06 BEM 101` boş araç listesinde yoktur; Araç takviminde ilk rezervasyon görünür | |
| 10 | `mert.kaya` → BEM Asistan: "Bugün yemekte ne var?" | Bugünün menüsü ve alerjenler listelenir | |
| 11 | BEM Asistan: "Yurt dışı yemek masrafında üst limit ne?" ve "İzin bakiyem en fazla kaç gün eksiye düşebilir?" | 60 EUR / 5 gün; yanıtta kaynak belge görünür ve açılabilir | |
| 12 | `mert.kaya` → Yemek takvimi: bugünkü bir yemeği puanla, alerjen filtresini dene | Puan kaydedilir; filtre ilgili yemekleri gizler | |
| 13 | `selin.ozturk` → Raporlar | Aylık harcama, onay süresi ve lisans maliyeti, 1–8. adımların verisiyle dolu | |
| 14 | `zeynep.koc` ve `can.ozkan` → Yönetim paneli | Her rol yalnız kendi yetkisindeki sekmeleri görür | |
| 15 | `mert.kaya` → Bildirimler, koyu/açık tema, dar (mobil) pencere | Bildirim okundu işaretlenir; düzen bozulmaz | |

Veritabanı gösterimi (araç çakışması kısıtı ve sınırlı rollerde `permission denied`; kalıcı veri bırakmaz), `backend/` içinden:

```bash
docker compose --profile local-db exec -T db psql -U postgres -d workdesk -X < ../db/demo_db.sql
```

## Bilinen sınırlar

- Küçük demo verisinde `ayse.demir` yalnız Engineering'in doğrudan başkanı olduğu için raporlarının bir kısmı boştur;
  dolu görünüm için `selin.ozturk` ya da `can.ozkan` kullanın.
- İndeks performans farkı (`EXPLAIN ANALYZE`) küçük veride görünmez; toplu veri gerekir ([data-gen](../../data-gen/README.md)).
  `baslat.py` toplu veri yüklemez.
- Asistan yalnız menü ve şirket mevzuatı sorularını yanıtlar; küçük yerel model serbest sorularda bulanık cevap verebilir.

## Sorun giderme

- Arayüz günlüğü: `.uat/frontend.log` · API günlüğü: `cd backend && docker compose logs --tail 100 api`
- Yedekten geri dönme (`backend/` içinden, dosya adını değiştirin):

```bash
docker compose --profile local-db exec -T db pg_restore -U postgres -d workdesk --clean --if-exists < ../.uat/yedek/DOSYA.dump
```
