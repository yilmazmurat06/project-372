# Ara rapor §6 menü listesi ve uygulama karşılaştırması (A3)

28 Kasım 2026, Ata. [Ara rapor §6](../ARA_RAPOR.md) tablosu `frontend/src` koduyla satır satır karşılaştırıldı;
ekranlar A1 testinde (28 Kasım) uygulamada da denendi. Son rapordaki menü tablosu için kaynak budur.

## 1. Satır satır sonuç

| Ara rapordaki menü | Durum | Fark |
|---|---|---|
| Giriş | ✅ | — |
| Ana Sayfa | ⚠️ küçük fark | "Son bildirimler" listesi yok; okunmamış bildirim **sayısı** var, karta tıklayınca `/bildirimler` açılıyor. Ayrıca yeni talep kısayolları var |
| Yeni Talep | ⚠️ | Araçta **müsaitlik kontrolü yok** (araç onayda atanıyor; onaylayıcı karar ekranında boş araçları görüyor). Gerisi var |
| Taleplerim | ⚠️ | **Tarih filtresi yok** (API'de de parametre yok). Durum/tür filtresi, detay, onay adımları, iptal var. Ek: taslak düzenleme, "Düzeltip yeniden başvur" |
| Onay Kutusu | ✅ | Ek: "Düzeltme iste" kararı, izinde kalan bakiye, yazılımda maliyet, araçta boş araçlar |
| Vekâlet | ✅ | Ek: aktif vekâleti sonlandırma. Görünürlük `delegation.manage` (İK, Admin, Finans, Proje Lideri, Departman Başkanı) |
| BEM Asistan | ✅ | Kaynak tıklanınca belge metni açılıyor, alıntılanan paragraf vurgulanıyor |
| İzinlerim | ✅ | Bu yıl + geçmiş yıllar |
| Araçlar | ✅ | Filo listesi seçici olarak; haftalık takvim. Araç yönetimi Yönetim → Kataloglar'da |
| Yazılım | ⚠️ | Ekran adı **"Lisanslarım"**. Katalog yalnız yeni talep formundaki ürün listesi olarak görünüyor; **Admin'in lisans atamalarını görme ekranı yok**. Ürün kataloğu yönetimi Yönetim → Kataloglar'da |
| Masraf Ödemeleri | ✅ | Ekran adı "Ödemeler"; talep detayından da ödeme girilebiliyor |
| Yemekhane | ⚠️ | **Alerjen filtresi yok** (alerjenler yazı olarak gösteriliyor). Görünüm haftalık (gün gün öğle/akşam); günlük menü ana sayfada. Menü/yemek girişi Yönetim → Kataloglar'da |
| Raporlar | ⚠️ | Departman harcaması, onay süreleri, lisans maliyeti var; **izin kullanımı ve yemek puanları ekranda yok** (sorguları `db/queries` altında) |
| Yönetim | ✅ | Departman, unvan, proje (+üyeler), çalışan (+hesap, rol, izin hakkı), onay kuralı, izin türü, masraf kategorisi, araç, yazılım, yemekhane, yemek, alerjen, menü, para birimi ve kur, mevzuat. Ek: gerekçeli izin düzeltmesi, onay yeniden atama |

Raporda olmayıp uygulamada olan ekranlar: **Bildirimler** (`/bildirimler`), **Lisanslarım**, taslak düzenleme,
onay yeniden atama, izin düzeltmesi, karar ekranındaki "Düzeltme iste".

## 2. Eksikler (K1 kararı için)

| Eksik | Ekleme maliyeti | Ekleme yoksa rapora yazılacak |
|---|---|---|
| Taleplerim tarih filtresi | Küçük; Murat `GET /requests`'e tarih parametresi (M8) + Ata filtre alanı | Satırdan "tarih" çıkarılır |
| Yemekhane alerjen filtresi | Küçük; yalnız frontend (veri zaten geliyor) | Satırdan "alerjen filtresi" çıkarılır, "alerjen bilgisi" kalır |
| Araç talebinde müsaitlik | Küçük-orta; takvim ucu var (`/vehicles/{id}/calendar`), formda seçilen saatlerde boş araçlar gösterilebilir | "Müsaitlik Araçlar takviminden ve onay ekranından görülür; çakışma onayda DB kısıtıyla engellenir" |
| Admin lisans atamaları | Orta; yeni uç (M8) + ekran | "Lisans atamaları Admin tarafından SQL/rapor view'ı ile izlenir" veya satırdan çıkarılır |
| Raporlarda izin kullanımı, yemek puanları | Orta; uç + iki tablo | "Bu iki rapor demoda SQL sorgusu olarak gösterilir (`db/queries`)" |
| Ana sayfada son bildirimler | Küçük; frontend (uç var) | "okunmamış bildirim sayısı" |

## 3. Son rapor için menü tablosu (uygulamanın bugünkü hali)

K1'de bir özellik eklenirse ilgili hücreye geri yazılır.

| Menü | Fonksiyonlar | Kim görür |
|------|--------------|-----------|
| **Giriş** | Kullanıcı adı ve şifre ile giriş | Herkes |
| **Ana Sayfa** | Talep durumlarım (sayılar), onayımı bekleyenler, okunmamış bildirim sayısı, izin bakiyem, bugünün menüsü, yeni talep kısayolları | Herkes (onay kartı onay rolü veya bekleyen işi olana) |
| **Yeni Talep** | Tür seçimi, isteğe bağlı proje. İzin: tür, tarih aralığı. Masraf: fiş kalemi ekleme/çıkarma, para birimi, fiş görseli yükleme/kaldırma. Araç: tarih-saat, varış yeri, amaç. Yazılım: katalogdan ürün, koltuk, süre. Taslak kaydetme ve taslağı düzenleme | Herkes |
| **Taleplerim** | Listeleme, durum/tür filtresi, sayfalama, detay, onay adımları, fiş görüntüleme, iptal; düzeltme istenen/reddedilen talebi düzeltip yeniden başvurma | Herkes |
| **Onay Kutusu** | Bekleyen talepler (vekâleten gelenler dahil), detay, fiş görseli, TL karşılıkları, izinde kalan bakiye, yazılımda maliyet, araçta boş araçlar; onayla / reddet / düzeltme iste ve yorum; son kararlar | Atanmış kişiler, atanmış role sahip çalışanlar ve geçerli vekiller |
| **Vekâlet** | İsimle vekil arama, tarih aralığı ve talep türüyle vekâlet verme; verilen/alınan vekâletler; aktif vekâleti sonlandırma | Onaylayıcı rolleri (İK, Admin, Finans, Proje Lideri, Departman Başkanı) |
| **BEM Asistan** | Sohbet ekranı, konuşma geçmişi, menü soruları, kaynaklı mevzuat yanıtları ve kaynak metni görüntüleme | Herkes |
| **İzinlerim** | Türe göre bakiye (bu yıl ve geçmiş yıllar), son izin talepleri | Herkes |
| **Araçlar** | Araç seçimi, haftalık doluluk takvimi | Herkes |
| **Lisanslarım** | Üzerime atanmış lisanslar, aktif lisansların aylık maliyeti | Herkes |
| **Bildirimler** | Bildirim listesi, okundu işaretleme | Herkes |
| **Ödemeler** | Ödeme bekleyen onaylı masraflar, ödeme kaydı girme | Finans |
| **Yemekhane** | Haftalık menü (öğle/akşam), alerjen bilgisi, 1–5 puanlama | Herkes |
| **Raporlar** | Aylık departman harcamaları, departman karşılaştırması, onay süreleri, lisans maliyetleri | Departman Başkanı, Finans, Admin |
| **Yönetim** | Çalışan (bilgi, hesap, rol, izin hakkı), gerekçeli izin düzeltmesi, proje ve üyeler, onay yeniden atama; departman, unvan, izin türü, onay kuralı, masraf kategorisi, araç, yazılım ürünü, yemekhane, yemek, alerjen, menü kataloğu; para birimi ve kur; mevzuat yükleme | Sekmeler izne göre: Admin organizasyon/rol/yapılandırma/araç-lisans; İK çalışan/izin; Yemekhane Sorumlusu menü; Admin ve İK mevzuat |
