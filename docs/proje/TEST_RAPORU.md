# WorkDesk test raporu (26 Kasım 2026)

Kod: `test/bug-duzeltmeleri` dalı (`main` 3d83a90 üzerine; 27 Kasım'da `main`'e alındı). Testler ayrı Docker ortamlarında yürütüldü; mevcut yerel veritabanınıza dokunulmadı.

## 1. Sonuç

| Kontrol | Sonuç |
|---|---|
| Backend testleri | 150 geçti (başlangıçta 120). Canlı bağlantı testleri ayrıca 9/9 |
| SQL ve eşzamanlılık testleri | 278 SQL + eşzamanlılık: hepsi geçti |
| Canlı uçtan uca akışlar | 47/47 (temiz test ortamı ve `setup_local.py` ile sıfır kurulum) |
| Yeni özellik kontrolleri | 25/25 |
| Ajanların bulduğu hatalar için kontroller | 14/14 |
| Sınır senaryoları | 72/74 (ilk koşuda 54/74). Kalan 2'si bilinçli olarak engellenmiyor (§6) |
| BEM Asistan | Mevzuat cevabı ortalama 1,9 sn (önce ~45 sn); kaynak belge 17/17 doğru |
| Büyük veri | 4,76 milyon satır, `db/checks.sql` 18 kuralda 0 ihlal |
| Yük testi | 400 kullanıcıda yavaş %5 sınırı 0,06 sn, hata yok |
| Mobil görünüm | 17 sayfada yatay taşma yok |

## 2. Nasıl test edildi

- **Test şirketi:** A ve B departmanı, her birinde bir müdür ve 3 çalışan. A müdürü, A'dan bir çalışan ve B'den bir çalışan AI ajanıydı (Claude). B müdürü, ikinci onaycı, IT yöneticisi ve finans kural tabanlı bottu.
- **Kural tabanlı senaryolar:** izin, masraf, araç, yazılım, vekâlet, rol yetkileri, bozuk girdi ve eşzamanlı işlemler.
- **Arayüz (tarayıcıda):** giriş, taslak düzenleme, fiş yükleme, düzeltme isteme ve yeniden başvuru, bildirimden onay, asistan, İK paneli, raporlar, mobil görünüm.
- **Yük testi:** `data-gen` verisi, 10–700 sanal kullanıcı, her aşama 60 sn. Makine: Apple M5 Pro, 15 çekirdek; Docker'a 7,7 GB. Yük üreten program aynı makinede çalıştığı için sayılar gösterge niteliğindedir.

**Kapsam dışı:** Güvenlik sızma testi yapılmadı. Bu iş için başlatılan ajan güvenlik filtresine takılıp durdu; yalnız rol bazlı yetki kontrolleri yapıldı.

## 3. Düzeltilen hatalar

**Demoyu doğrudan etkileyecek olanlar**
1. Veritabanı kuralı hataları arayüze ulaşmıyordu; "bakiye yetersiz", "araç dolu", "yinelenen fiş" yerine "Sunucuya ulaşılamıyor" görünüyordu.
2. Bildirimden açılan talepte onay/ret düğmeleri görünmüyordu.
3. İlk kez asistanı kullanan kişi sorusunu ve cevabını göremiyordu.
4. Taslak talep düzenlenemiyordu.
5. Onaylayan, talebi kimin açtığını göremiyordu.
6. Bakiyesi tanımsız izin son onayda takılıyordu; seed verisinde 2027 ve ücretsiz izin bakiyesi yoktu.
7. Aynı güne iki izin onaylanabiliyordu.

**Yetki:** İK, ADMIN veya FINANCE hesabının parolasını değiştirip o hesaba girebiliyordu. ADMIN kendini kilitleyebiliyordu.

**Diğer:** geçersiz girdilerin kabulü, 500 hataları, bazı JPEG fişlerin reddi, İngilizce bildirim metinleri, saat dilimsiz zaman damgaları, mobilde taşma ve menü, çeşitli ekran hataları, asistanın "iznim/izni" sorularını tanımaması.

## 4. Eklenen eksikler

| Eklenen | Not |
|---|---|
| "Düzeltme iste" (demo adım 4) | Talep gerekçesiyle kapanır, sahibi alanları dolu yeni talep açar. Kayıtlarda rettir; analitik sorgularda da ret sayılır |
| Reddedilen/iptal fişin yeniden kullanımı | **Şema değişikliği:** `receipt_file.is_active` + kısmi UNIQUE indeks + tetikleyici. Onaylı, ödenmiş veya bekleyen fiş yine ikinci kez kullanılamaz (demo adım 5 aynı) |
| Vekâlet sonlandırma | Geçmiş tarihli vekâlet de artık reddediliyor |
| Karar ekranı bilgileri | TL toplamı, kategori limiti aşımı, ilgili izin bakiyesi, lisans maliyeti, boş araçlar |
| Raporlar | Onay süreleri ve lisans maliyeti (2 yeni view) |
| Bildirimler | Vekile, asıl onaylayana ve iptalde onaylayanlara |
| Onay yeniden atama ekranı | Yönetim panelinde |
| İzin çakışması | Son onayda veritabanında da denetleniyor (`functions.sql`) |
| Lisans koltuk sınırı | En fazla 100 |
| Demo hazırlığı | `db/demo_refresh.sql`: eksik menü ve döviz kurlarını tamamlar |

## 5. Yük testi ve asistan

| Aynı anda kullanıcı | Önce: istek/sn · yavaş %5 | Sonra: istek/sn · yavaş %5 |
|---:|---:|---:|
| 10 | 4,6 · 0,75 sn | 5,0 · 0,04 sn |
| 50 | 16 · 2,2 sn | 24 · 0,03 sn |
| 100 | 16 · 6,7 sn | 47 · 0,04 sn |
| 200 | – | 94 · 0,03 sn |
| 400 | – | 187 · 0,06 sn |
| 700 | – | 301 · 0,46 sn |

"Yavaş %5": isteklerin %95'i bu süreden kısa sürdü. Hiçbir aşamada hata yok. 700 satırı ikinci tur eklemelerinden önce ölçüldü.

| Darboğaz | Düzeltme | Etki |
|---|---|---|
| Yemek puanı ortalaması her satırda 297 bin satır tarıyordu | `idx_meal_rating_menu_dish` | Sorgu 761 ms → 1,3 ms; demodaki "indeks etkisi" için de kullanılabilir |
| Parola doğrulaması veritabanı bağlantısını tutuyordu | Bağlantı dışına alındı | 150 eşzamanlı girişte diğer istekler 5,2 sn → 47 ms |
| 45 eşzamanlı mevzuat sorusu sistemi yanıtsız bırakabiliyordu | En fazla 4 soru modele gider | Diğer istekler en fazla 66 ms |

**Asistan artık bilgisayarın GPU'sunda** çalışıyor (`qwen3.5:4b`, bilgisayardaki Ollama). Docker içindeki CPU modeli `docker-ai` profiliyle yedek olarak duruyor ([backend kılavuzu](../../backend/README.md)).

**Asistanın sınırı:** Küçük model bazen cevabı bulanıklaştırıyor. "Yazılım lisansını kim onaylar?" cevabında ADMIN adımının her zaman gerektiği net değil. Otel sorusunda doğru "Evet" derken yemek limitini karıştırabiliyor. Demoda hazır soruları kullanmak güvenli.

## 6. Bilinçli olarak değiştirilmeyenler

- **Aylar öncesine ait izin** kabul ediliyor (geriye dönük rapor izni gibi durumlar için).
- **Kategori üst limiti** engellemiyor, onaylayana uyarı gösteriyor (politika belgesi otomatik ret istemiyor).
- **Bakiyeyi aşan izin** gönderilebiliyor, onaylayan uyarı görüyor, son onayda reddediliyor (demo adım 8).
- **Aynı kişinin aynı saate iki araç istemesi** engellenmiyor (demo adım 9 bunu kullanıyor).
- İK, ADMIN ve FINANCE dışındaki hesapların parolasını değiştirebiliyor.
- Sistem yöneticisi rolündeki aynı kişi bir talebin iki adımını onaylayabiliyor.

## 7. Yapmanız gerekenler

1. **Mevcut veritabanınızı güncelleyin** ([komut](../../db/README.md#mevcut-veritabanını-güncelleme)). Güncellemeden yeni API sağlıklı açılmaz.
2. API'yi yeniden kurun: `backend/` içinde `docker compose --profile local-db up --build -d`.
3. Bilgisayarda Ollama açık olsun. `nomic-embed-text` indirildi; `backend/.env` içindeki Ollama adresi ve model adı güncellendi.
4. Demo gününde [demo yenileme komutunu](../../db/README.md#demo-gününden-önce) çalıştırın; mevzuat belgelerini yükleyin (masraf politikası metni güncellendi).
5. **8000 portu boş olmalı.** Test sırasında bu portu başka bir program kullanıyordu; port doluyken proje başlamaz.
6. Arayüz için `frontend` içinde `npm ci` (ekip üyeleri de).
7. `main`'e alınan değişiklikleri ekiple inceleyin. Şema değişikliği, ara rapordaki fiş kısıtından farklıdır; son raporda belirtilmeli.
8. Teslim 3 Aralık: normalizasyon analizi, rapor bölümleri, ekran görüntüleri ve demo provası hâlâ açık.
