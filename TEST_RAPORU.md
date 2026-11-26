# WorkDesk test raporu (26 Kasım 2026)

Kod: `test/bug-duzeltmeleri` dalı (GitHub `main` 3d83a90 üzerine). **Push yapılmadı.** Testler ayrı bir Docker ortamında yürütüldü; mevcut yerel veritabanına dokunulmadı.

## 1. Sonuç

| Kontrol | Sonuç |
|---|---|
| Backend testleri | 141 geçti (başlangıçta 120). Canlı bağlantı testleri ayrıca 9/9 |
| SQL ve eşzamanlılık testleri | 271 SQL + eşzamanlılık: hepsi geçti |
| Canlı uçtan uca akışlar | 47/47 |
| Kural tabanlı sınır senaryoları | 69/74 (ilk koşuda 54/74). Kalan 5'i ürün kararı, §5 |
| Ajanların bulduğu hatalar için kontroller | 14/14 |
| Büyük veri tutarlılığı (`db/checks.sql`) | 4,76 milyon satır, 18 kuralda 0 ihlal |
| Yük testi | 400 kullanıcıya kadar yavaş %5 sınırı 50 ms'nin altında, hata yok |

## 2. Nasıl test edildi

- **Test şirketi:** A ve B departmanı, her birinde bir müdür ve 3 çalışan. A müdürü, A'dan bir çalışan ve B'den bir çalışan AI ajanıydı (Claude). B müdürü, ikinci onaycı, IT yöneticisi ve finans kural tabanlı bottu.
- **Kural tabanlı senaryolar:** izin, masraf, araç, yazılım, vekâlet, rol yetkileri, bozuk girdi ve eşzamanlı işlemler.
- **Arayüz:** giriş, ana sayfa, izin talebi, taslak düzenleme, İK paneli, bildirimden onay ve asistan tarayıcıda denendi. Diğer ekranlar yalnız kod okunarak incelendi.
- **BEM Asistan:** cevabı belgelerden doğrulanabilen 17 soru, projedeki yerel modelle (qwen2.5:7b, işlemci üzerinde).
- **Yük testi:** `data-gen` verisi, 10–700 sanal kullanıcı, her aşama 60 sn, kullanıcı başına 1–3 sn bekleme.

**Kapsam dışı kalanlar:**
- **Güvenlik sızma testi yapılmadı.** Bu iş için başlatılan ajan, güvenlik filtresine takılıp durdu. Yalnız rol bazlı yetki kontrolleri yapıldı.
- Mobil görünüm, tarayıcıdan dosya yükleme ve `setup_local.py` ile sıfırdan kurulum denenmedi.

## 3. Düzeltilen hatalar

**Demoyu doğrudan etkileyecek olanlar**
1. Veritabanı kuralı hataları arayüze ulaşmıyordu. "Bakiye −5'in altına inemez", "araç dolu", "yinelenen fiş" yerine "Sunucuya ulaşılamıyor" görünüyor ve bağlantı kopuyordu.
2. Bildirimden açılan talepte onay/ret düğmeleri görünmüyordu.
3. İlk kez asistanı kullanan kişi sorusunu ve cevabını göremiyordu.
4. Taslak talep düzenlenemiyordu; fiş yüklemesi başarısız olursa talep tamamlanamıyordu.
5. Onaylayan, talebi kimin açtığını göremiyordu.
6. Bakiyesi tanımsız izin (ücretsiz izin, 2027 yılı) son onayda takılıyordu.
7. Aynı güne iki izin onaylanıp bakiye iki kez düşebiliyordu (eşzamanlı gönderimde de).

**Yetki**
- İK, ADMIN veya FINANCE hesabının parolasını değiştirip o hesaba girebiliyordu.
- ADMIN kendi rolünü silip kendini kilitleyebiliyordu.

**Diğer**
- Kabul edilen geçersiz girdiler: geçmiş tarihli araç talebi, gelecek tarihli harcama, henüz sunulmamış yemeğe puan, ödenemeyecek büyüklükte tutar.
- 500 hataları: olmayan bildirim, aşırı büyük sayı ve tarih.
- Çok kareli (MPO) JPEG fişleri reddediliyordu.
- Onaylı izin ve araç arayüzden iptal edilemiyordu.
- Vekile bildirim gitmiyordu; bildirim metinleri İngilizce durum kodu içeriyordu.
- Küçük ekran hataları: lisans sayısı, gece rezervasyonları, yıl seçimi, ham numaralar, fiş sekmesinin engellenmesi.
- Asistan "iznim/izni", alerji ve "yarın" sorularını yanlış yönlendiriyordu.

## 4. Yük testi

Makine: Apple M5 Pro, 15 çekirdek; Docker'a 7,7 GB bellek. Yük üreten program aynı makinede çalıştığı için sayılar gösterge niteliğindedir.

| Aynı anda kullanıcı | Önce: istek/sn | Önce: yavaş %5 | Sonra: istek/sn | Sonra: yavaş %5 |
|---:|---:|---:|---:|---:|
| 10 | 4,6 | 0,75 sn | 5,0 | 0,04 sn |
| 50 | 16 | 2,2 sn | 24 | 0,04 sn |
| 100 | 16 | 6,7 sn | 47 | 0,04 sn |
| 200 | – | – | 93 | 0,05 sn |
| 400 | – | – | 188 | 0,05 sn |
| 700 | – | – | 301 | 0,46 sn |

"Yavaş %5": isteklerin %95'i bu süreden kısa sürdü. Hiçbir aşamada hata alınmadı. "Sonra" sütununda 10–200 satırları indeks eklendikten sonra, 400–700 satırları giriş düzeltmesinden sonra ölçüldü.

| Darboğaz | Düzeltme | Etki |
|---|---|---|
| Yemek puanı ortalaması her menü satırında 297 bin satırı tarıyordu | `idx_meal_rating_menu_dish` indeksi | Sorgu 761 ms → 1,3 ms; veritabanı işlemcisi %548 → %86 |
| Parola doğrulaması veritabanı bağlantısını tutuyordu | Doğrulama bağlantı dışına alındı | 150 eşzamanlı girişte diğer istekler 5,2 sn → 47 ms |
| 45 eşzamanlı mevzuat sorusu bütün sistemi yanıtsız bırakabiliyordu | Aynı anda en fazla 4 soru modele gider | Başka kullanıcının isteği: 12 denemede 3 zaman aşımı → 59 denemede hata yok, en fazla 66 ms |

İndeks bulgusu, demodaki "indeks etkisi" adımında ve performans bölümünde kullanılabilir.

**Not:** Testte giriş sınırı yükseltildi. Varsayılan, aynı IP'den dakikada 20 giriştir; herkes aynı ağ adresinden bağlanırsa 21. kişi bir dakika bekler.

## 5. Açık kalanlar (ekip kararı gerekiyor)

**Demodan önce karar verilmesi önerilenler**

| # | Konu |
|---|---|
| 1 | Asistan yavaş: mevzuat cevabı 35–56 sn, makine meşgulken 100 sn'den fazla (§6) |
| 2 | Demo senaryosu 4'teki "düzeltme ister" seçeneği yok; yalnız onay ve ret var |
| 3 | Reddedilen veya iptal edilen masrafın fişi bir daha yüklenemiyor; çalışan aynı fişle yeniden başvuramıyor (politika belgesiyle uyumlu) |
| 4 | Raporlar ekranında yalnız departman harcaması var. İki aya yayılan masraf "talep sayısı"nda iki kez sayılabiliyor |

**Eksik özellik veya ürün kuralı**
- Vekâlet iptal edilemiyor. Geçmiş tarihli vekâlet ve geçmiş tarihli izin kabul ediliyor.
- Masraf kategorisi üst limiti uygulanmıyor. Tek kişiye yüzlerce lisans istenebiliyor.
- Bakiyeyi aşan izin gönderilebiliyor, son onayda reddediliyor (demo adım 8 buna dayanıyor).
- Aynı kişi aynı saat için iki araç alabiliyor.
- Karar ekranında izin bakiyesi, TL toplamı, maliyet ve araç müsaitliği yok.
- Asıl onaylayan vekilin kararını görmüyor; iptal edilen talep onaylayana bildirilmiyor.
- Takılan onayı yeniden atama arayüzde yok.
- İK, ADMIN ve FINANCE dışındaki hesapların (onaylayanlar dahil) parolasını değiştirebiliyor.
- Sistem yöneticisi rolündeki aynı kişi bir talebin iki adımını onaylayabiliyor.
- Sunucu saatleri saat dilimi bilgisi olmadan döndürüyor; Türkiye dışındaki tarayıcıda saatler kayar.
- "İzinlerim" ekranındaki toplam, yıllık izinle mazeret iznini birleştiriyor.
- İzin çakışması yalnız gönderimde denetleniyor. Son onayda veritabanı kontrolü istenirse `db/functions.sql`'e eklenmeli.

## 6. BEM Asistan

- **Doğru çalışanlar:** menü soruları (anında), yurt dışı yemek limiti (60 EUR), −5 gün sınırı, fiş boyutu, araç devir saati, vekil ödeme yetkisi.
- **Yanlış veya eksik kalanlar:**
  - "Otel parasını geri alabilir miyim?" sorusuna belgede olmayan bir "Hayır" cevabı verdi.
  - "Yazılım lisansını kim onaylar?" cevabında ADMIN adımı eksikti.
  - Bazen ilgisiz belgeyi kaynak gösterdi.
  - "Kaç gün iznim kaldı?" sorusunu cevaplamıyor (kişisel veri kapsam dışı).
- **Hızlandırma seçeneği:** Bilgisayarda kurulu `qwen3.5:4b`, ekran kartıyla dört örnek soruyu **1–6 sn'de ve doğru** cevapladı. Bu yaklaşık bir karşılaştırmadır: parçalar gerçek aramayla seçilmedi. Geçiş için gerekenler: modeli bilgisayarda çalıştırmak, `nomic-embed-text` indirmek (274 MB), koda `think: false` eklemek ve 17 soruyu yeniden ölçmek.

## 7. Ekibin yapması gerekenler

1. Dalı inceleyip `main`'e almak (backend: Murat, arayüz: Ata, indeks: Emre).
2. Arayüz paketlerini güncellemek (`frontend` içinde `npm ci`). Eski kurulumda `motion` paketi eksik olduğu için arayüz derlenmiyordu.
3. Mevcut veritabanına yeni indeksi eklemek ([komut](backend/README.md)) ve API imajını yeniden kurmak.
4. Teslim belgeleri: `EKIP_GOREV_DURUMU.md` güncel değil (Ata'nın ekranları `main`'de). Son rapor, ekran görüntüleri ve demo provası hâlâ açık (teslim 3 Aralık).
