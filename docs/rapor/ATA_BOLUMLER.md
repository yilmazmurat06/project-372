# Ata'nın bölümleri: veri üretimi ve arayüz

> Son rapora aktarılmak üzere hazırlandı (Bekir Ata Yıldırım, 1 Aralık 2026). Başlık numaraları birleştirmede
> ortak rapora göre verilir. Görseller `docs/ekran/` altındadır.

## Sentetik veri üretimi

### Amaç

Ders, analitik sorguların ve indekslerin anlamlı ölçülebilmesi için en az 250.000 satırlık veri istiyor. WorkDesk'te
gerçek şirket verisi kullanılamayacağı için bütün veri sentetik olarak üretildi. Hedef yalnızca hacim değil: verinin
iş kurallarına uyması (her kısıt sağlanmalı) ve analitik sorguların (Q1–Q8) gösterdiği örüntüleri gerçekten
içermesi gerekiyordu. Dağılım ve kural şartnamesini veritabanı tarafı ([`db/perf/DISTRIBUTIONS.md`](../../db/perf/DISTRIBUTIONS.md))
verdi; üretici bu şartnameye göre yazıldı.

### Yöntem

Üretici [`data-gen/`](../../data-gen/README.md) altında bir Python paketidir (Python 3, Faker `tr_TR`, psycopg 3).

| Katman | Modül | Ürettiği tablolar |
|---|---|---|
| 1. Kataloglar | `catalog.py` | rol, unvan, departman, izin türü, masraf kategorisi, para birimi, döviz kuru, araç, yazılım ürünü, onay kuralı, yemekhane, alerjen, yemek |
| 2. Organizasyon | `org.py` | çalışan, kullanıcı hesabı, çalışan rolü, proje, proje üyeliği |
| 3–4. Talepler ve yan etkiler | `requests.py` | vekâlet, talep + 4 alt tür, masraf kalemi, fiş dosyası, onay adımı, izin bakiyesi, yazılım lisansı, masraf ödemesi |
| 5a. Yemekhane | `cafeteria.py` | günlük menü, menü kalemi, yemek puanı |
| 5b. BEM Asistan | `assistant.py` | mevzuat dokümanı ve parçaları, sohbet, mesaj, mesaj kaynağı |
| 5c. İzleme | `events.py` | bildirim, denetim kaydı |

Tasarım kararları ve gerekçeleri:

- **Toplu yükleme `COPY ... FROM STDIN` ile.** Satırlar bellekte liste olarak tutulmaz, üreteçten doğrudan
  PostgreSQL'e akar. Tek tek `INSERT`'e göre çok daha hızlıdır; tam yükleme (≈ 4,75 milyon satır) yaklaşık
  1,5 dakika sürer.
- **Tek transaction.** Bütün yükleme tek transaction'dır. Bir hata olursa hiçbir satır kalmaz; `--dry` seçeneği
  her şeyi üretip yükledikten sonra `ROLLBACK` yapar (deneme için).
- **Kısıtlar açık kalır.** FK, CHECK, UNIQUE ve EXCLUDE kısıtları yükleme sırasında da denetlenir; yani üretilen
  her satır şemanın kabul ettiği bir satırdır. Yalnızca `integrity.sql`'deki satır tetikleyicileri
  (ör. durum geçişi denetimleri) yükleme boyunca kapatılır ve sonda açılır, çünkü geçmiş tarihli
  tamamlanmış talepler tetikleyicinin beklediği adım adım akışla değil, son halleriyle yüklenir.
- **Talepler zaman sırasıyla simüle edilir.** Her talep oluşturulma anından itibaren onay zincirinden geçirilir;
  yan etkiler son onay anı sırasıyla uygulanır. Böylece izin bakiyesi onaylı izinlerin toplamına eşit olur ve
  −5 sınırını aşacak son onay `functions.sql`'deki kuralla aynı şekilde reddedilir; araçlar çakışmasız atanır;
  onaylayıcının izinli olduğu günlerde kişisel adımlara vekili karar verir (≈ %5); talepler yalnızca o gün üyesi
  olunan, kapanmamış projelere bağlanır.
- **Türetilen tablolar uydurulmaz.** Bildirimler ve denetim kayıtları simülasyondaki olaylardan türetilir;
  lisanslar ve ödemeler tamamlanmış taleplerden çıkar. Denetim kaydı `created_at` sırasıyla yüklenir
  (BRIN indeksinin işe yaraması için).
- **Tekrarlanabilirlik.** Sabit seed (372) ile her çalıştırma aynı veriyi üretir; tarihler bugüne göre
  hesaplandığı için yalnızca çalıştırılan gün değişince sayılar küçük farklar gösterir.
- **Sonda `ANALYZE`.** Yeni yüklenen tabloların istatistikleri hemen toplanır; aksi halde planlayıcı yanlış
  plan seçer ve ölçümler bozulur.

### Üretilen hacimler

Tarih aralığı 1 Kasım 2022 – bugün (4 yıl), 1.500 çalışan.

Sayılar 1 Aralık 2026'da yerel veritabanından `count(*)` ile alındı. Bu veritabanı 7 Kasım'da üretildi; sonradan
menü takvimini ileri taşıyan demo yenilemesi ve arayüz testlerinde açılan 2 talep eklendi. Bütün tablolardaki toplam
satır sayısı ≈ 4,76 milyondur.

| Tablo | Satır | Şartname hedefi |
|---|---:|---:|
| request | 300.002 | 300.000 |
| ↳ leave / expense / vehicle / software_request | 54.156 / 137.644 / 36.150 / 72.052 | %18 / %46 / %12 / %24 |
| approval_step | 611.297 | ≈ 630.000 |
| expense_item / receipt_file | 265.594 / 258.893 | ≥ 250.000 |
| meal_rating | 292.360 | ≈ 300.000 |
| chat_message | 298.436 | 300.000 |
| notification | 954.840 | 800.000 |
| audit_log | 1.071.788 | ≈ 970.000 |
| software_license / reimbursement_payment | 97.355 / 106.029 | ≈ 95.000 / ≈ 103.000 |
| daily_menu / menu_item | 5.920 / 29.600 | 5.840 / ≈ 29.000 |
| leave_balance | 25.821 | |
| employee / project | 1.500 / 80 | 1.500 |
| exchange_rate | 3.207 | ≈ 3.100 |

Talep türlerinin oranı şartnameyle aynıdır (%18,1 / %45,9 / %12,0 / %24,0). Masraf kalemi sayısı fiş sayısından
fazladır, çünkü taslak masraflarda fiş zorunlu değildir.

Bildirim ve denetim kaydı sayıları hedefin üstündedir: olaylardan türetildikleri için sayıyı tutturmak amacıyla
keyfi olarak kırpılmadı.

### Analitik sorgular için yerleştirilen örüntüler

Rastgele veri, analitik sorguların "bir şey bulmasını" sağlamaz. Bu yüzden şartnamedeki örüntüler veriye
bilinçli olarak yerleştirildi; sorgular bunları bulduğunda hem sorgunun hem verinin doğru olduğu görülür.

| Örüntü | Veride nasıl | Sorgu |
|---|---|---|
| Departman masraf seviyesi | Satış 1,7×, İK 0,8×, Finans 0,7× gibi çarpanlar | Q1 |
| Yavaş onaylayıcılar | `id % 7 = 0` kişiler ortalama ≈ 3,2 gün, diğerleri ≈ 0,6 gün | Q2 |
| Lisans fiyat artışı | Atama anındaki birim fiyat yılda %12 artar | Q3 |
| İzin kullanımı | Hak kıdemle 14 → 26 gün; kullanım hakkın %70–135'i | Q4 |
| Yemek puanı düşüşü | `dish_id % 9 = 0` yemeklerin puanı son 4 haftada ≈ 1,8 puan düşer | Q5 |
| Araç doluluğu | Hafta içi slotlara çakışmasız dağılım, ≈ %14 doluluk | Q6 |
| Yavaş / hiç reddetmeyen projeler | `project_id % 10 = 0` 1,8× yavaş; `% 5 = 0` izin ve araç reddetmez | Q7 |
| Döviz | Masraf kalemlerinin ≈ %25'i EUR/USD/GBP; her harcama günü için kur var | Q1, Q8 |
| Haftalık ritim ve büyüme | Pazartesi 1,8×, hafta sonu 0,08×; şirket büyüdükçe talep sayısı artar | genel |
| Durum dağılımı | Eski taleplerin %80'i tamamlanmış, %8 red, %5 iptal; son 10 günün %55'i bekliyor | genel, Q7 |

### Doğrulama

Yüklemeden sonra [`db/checks.sql`](../../db/checks.sql) çalıştırılır ve bütün kontrollerin 0 ihlal vermesi beklenir.
Kontroller şemanın tek başına ifade edemediği kuralları sınar: her talebin türüne uygun tek alt kaydı olması,
gönderilmiş masrafta her kalemin fişi olması, talep sahibinin kendi talebine karar verememesi, vekâleten kararlarda
geçerli bir vekâlet bulunması, durum ile onay adımlarının tutarlılığı, ödeme tutarının kalemlerin TL toplamına
eşit olması, izin bakiyesinin −5'in altına düşmemesi, aynı aracın aktif rezervasyonlarının çakışmaması ve
hiyerarşilerde döngü olmaması.

Kontroller bir kural hatasını da ortaya çıkardı. 1 Aralık'ta yerel veritabanında 19 kontrolden 18'i 0 ihlal verdi;
kalan 1 ihlal #299192 numaralı masraf talebiydi (3 kalem, 1 fiş). Talep hiç onaya gönderilmeden, taslakken iptal
edilmişti. Durum makinesi `DRAFT → CANCELLED` geçişine izin verir ve taslakta fiş zorunlu değildir; kural ise
"taslak olmayan" her masrafta her kalemin fişini arıyordu. Yani veri değil kural hatalıydı. Kural, onay adımı hiç
açılmamış (gönderilmemiş) iptal taslaklarını kapsam dışı bırakacak şekilde daraltıldı; aynı düzeltme döviz kuru
kuralına da uygulandı. Düzeltilmiş kurallarla aynı veritabanında 2 Aralık'taki sonuç: 19 kontrol, 0 ihlal.

Murat 2 Aralık'ta ayrı, boş bir doğrulama veritabanında `datagen --reset` ile 4.762.559 satır ve 300.000 talep üretti. Yeni yükleme 19 denetimde sıfır ihlal verdi. Q5 on satır döndürdü. Ekip sunum makinesindeki yenileme A7 kapsamında izleniyor.

### Örnek kullanım

```powershell
cd data-gen
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m datagen --reset --dry   # üret, yükle, ROLLBACK (deneme)
python -m datagen --reset         # bütün tabloları boşalt, üret, yükle, COMMIT
```

Demo için 11 hesap sabit kullanıcı adıyla üretilir (bölüm, takım lideri, çalışan, finans, IT, İK ve yemekhane
rolleri); diğer çalışanların kullanıcı adı `ad.soyad` biçimindedir.

## Kullanıcı arayüzü

### Teknoloji ve yapı

Arayüz React 18 + TypeScript ile yazılmış tek sayfalı bir uygulamadır (Vite ile derlenir, yönlendirme React Router 7).
Backend'e REST/JSON ile bağlanır; veritabanına doğrudan erişmez.

| Parça | Görevi |
|---|---|
| `src/api.ts` | Bütün API çağrıları, oturum belirteci, hata yanıtlarının Türkçe ve alan adlı mesajlara çevrilmesi |
| `src/auth.tsx` | Oturum, kullanıcının rolleri ve `can(izin)` denetimi (backend'deki izin tablosuyla aynı) |
| `src/pages/` | 25 ekran bileşeni (yönetim paneli sekmeleri dahil) |
| `src/components/` | Ortak bileşenler: kart, form alanı, çalışan arama, basılı tutarak onay, bildirim (toast) |
| `src/theme.tsx`, `styles.css` | Açık/koyu tema, ortak renk ve boşluk jetonları |

Görsel bileşenlerin bir kısmı açık kaynak React Bits kütüphanesinden uyarlandı (ana sayfa ızgarası, kartlar,
yükleniyor göstergesi, basılı tutma düğmesi, bildirimler). Bağımlılık sayısı bilinçli olarak az tutuldu:
çalışma zamanında yalnızca React, React Router ve animasyon için `motion` kullanılır.

### Yetki ve menü görünürlüğü

Menüde bir bağlantının görünmesi yetki değildir. Arayüz, kullanıcının rollerinden gelen izinlere (`can("leave.manage")`
gibi) göre yalnızca kullanabileceği menüleri ve yönetim sekmelerini gösterir; asıl denetim her uç noktada backend'de
yapılır. Rol gerektiren bir sayfanın adresine (ör. `/odemeler`) doğrudan gidilirse ana sayfaya yönlendirilir; arayüz atlatılsa bile backend 403 döndürür.

### Menüler ve fonksiyonlar

Ara rapordaki menü listesi uygulamayla tek tek karşılaştırıldı ([karşılaştırma](../MENU_KARSILASTIRMA.md)).
Aşağıdaki tablo uygulamanın son halidir.

| Menü | Fonksiyonlar | Kim görür |
|------|--------------|-----------|
| **Giriş** | Kullanıcı adı ve şifre ile giriş | Herkes |
| **Ana Sayfa** | Talep durumlarım (sayılar), onayımı bekleyenler, okunmamış bildirim sayısı ve son 5 bildirim, izin bakiyem, bugünün menüsü, yeni talep kısayolları | Herkes (onay kartı onay rolü veya bekleyen işi olana) |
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
| **Yemekhane** | Haftalık menü (öğle/akşam), alerjen bilgisi ve alerjen filtresi (seçilen alerjeni içeren yemekleri gizler), 1–5 puanlama | Herkes |
| **Raporlar** | Aylık departman harcamaları, departman karşılaştırması, onay süreleri, lisans maliyetleri | Departman Başkanı, Finans, Admin |
| **Yönetim** | Çalışan (bilgi, hesap, rol, izin hakkı), gerekçeli izin düzeltmesi, proje ve üyeler, onay yeniden atama; departman, unvan, izin türü, onay kuralı, masraf kategorisi, araç, yazılım ürünü, yemekhane, yemek, alerjen, menü kataloğu; para birimi ve kur; mevzuat yükleme | Sekmeler izne göre: Admin organizasyon/rol/yapılandırma/araç-lisans; İK çalışan/izin; Yemekhane Sorumlusu menü; Admin ve İK mevzuat |

Ara rapordan farklar: Bildirimler ve Lisanslarım ayrı ekran oldu; taslak düzenleme, "düzeltme iste" kararı, vekâlet
sonlandırma, onay yeniden atama, gerekçeli izin düzeltmesi ve ödenen masrafta ödeme bilgisi eklendi. Taleplerim'deki
tarih filtresi (API'de tarih parametresi yok), araç talebinde müsaitlik kontrolü (müsaitlik Araçlar takviminden ve
onay ekranından görülür; çakışma onayda veritabanı kısıtıyla engellenir), Admin'in bütün lisans atamalarını gördüğü
ekran ve raporlardaki izin kullanımı ile yemek puanı tabloları arayüzde yoktur; bu iki rapor demoda SQL sorgusu
(`db/queries`) olarak gösterilir.

### Kullanılabilirlik kararları

- **Anlamlı hata mesajları.** Backend'in doğrulama hataları (`422`) alan adlarıyla Türkçeye çevrilir
  (ör. teknik `String should have at least 1 character` yerine "Başlık boş bırakılamaz." gösterilir).
- **Geri alınamaz işlemler basılı tutularak onaylanır.** Talep iptali ve reddetme tek tıkla değil, düğmeyi
  basılı tutarak yapılır; yanlışlıkla tıklama ile karar verilmesi önlenir.
- **Karar için gereken bilgi karar ekranında.** Onaylayıcı masrafta kalemlerin TL karşılığını, izinde onaydan
  sonra kalacak bakiyeyi, yazılımda toplam maliyeti, araçta o saatlerde boş araçları görür.
- **Açık ve koyu tema** aynı yapı ve vurgu rengiyle; seçim yapılmamışsa sistem teması kullanılır.
  Hareket azaltma tercihine uyulur.
- **Dar ekran desteği.** 760 px altında yan menü üst çubuktaki düğmeyle açılır; 375 px genişlikte yatay taşma yoktur.

### Ekran görüntüleri

Görüntüler yerel demo veritabanından alındı (sentetik veri; gerçek kişi bilgisi yok). Masaüstü görüntüleri 1120 px genişlikte çekildi.

#### Çalışan

![Şekil 1. Giriş ekranı](../ekran/01-giris.png)

*Şekil 1. Giriş ekranı*

![Şekil 2. Ana sayfa: talep durumları, okunmamış bildirimler, izin bakiyesi (avans izinle −5), bugünün menüsü](../ekran/02-ana-sayfa.png)

*Şekil 2. Ana sayfa: talep durumları, okunmamış bildirimler, izin bakiyesi (avans izinle −5), bugünün menüsü*

![Şekil 3. Yeni masraf talebi: kalem, para birimi ve fiş](../ekran/04b-yeni-talep-masraf-kalem.png)

*Şekil 3. Yeni masraf talebi: kalem, para birimi ve fiş*

![Şekil 4. Taleplerim: tür filtresiyle masraf talepleri](../ekran/03-taleplerim.png)

*Şekil 4. Taleplerim: tür filtresiyle masraf talepleri*

![Şekil 5. Talep detayı: kalemler, TL toplamı ve onay adımları](../ekran/05-talep-detayi.png)

*Şekil 5. Talep detayı: kalemler, TL toplamı ve onay adımları*

![Şekil 6. İzinlerim: bu yıl ve geçmiş yıllar](../ekran/06-izinlerim.png)

*Şekil 6. İzinlerim: bu yıl ve geçmiş yıllar*

![Şekil 7. Lisanslarım: koltuklar ve aylık maliyet](../ekran/07-lisanslarim.png)

*Şekil 7. Lisanslarım: koltuklar ve aylık maliyet*

![Şekil 8. Araç takvimi: haftalık doluluk](../ekran/08-arac-takvimi.png)

*Şekil 8. Araç takvimi: haftalık doluluk*

![Şekil 9. Yemek takvimi: alerjen bilgisi ve puanlama](../ekran/09-yemek-takvimi.png)

*Şekil 9. Yemek takvimi: alerjen bilgisi ve puanlama*

![Şekil 10. Bildirimler](../ekran/10-bildirimler.png)

*Şekil 10. Bildirimler*

![Şekil 11. BEM Asistan: kaynaklı mevzuat yanıtı](../ekran/11a-asistan.png)

*Şekil 11. BEM Asistan: kaynaklı mevzuat yanıtı*

![Şekil 12. BEM Asistan: kaynağa tıklanınca açılan belge metni](../ekran/11b-asistan-kaynak.png)

*Şekil 12. BEM Asistan: kaynağa tıklanınca açılan belge metni*

#### Onaylayıcı (proje lideri)

![Şekil 13. Onay kutusu](../ekran/12-onay-kutusu.png)

*Şekil 13. Onay kutusu*

![Şekil 14. Karar ekranı: döviz kalemin TL karşılığı; onayla, düzeltme iste, basılı tutarak reddet](../ekran/13-karar-ekrani.png)

*Şekil 14. Karar ekranı: döviz kalemin TL karşılığı; onayla, düzeltme iste, basılı tutarak reddet*

![Şekil 15. Vekâlet verme ve verilen vekâletler](../ekran/14-vekalet.png)

*Şekil 15. Vekâlet verme ve verilen vekâletler*

#### Finans

![Şekil 16. Ödeme bekleyen masraflar](../ekran/15-odemeler.png)

*Şekil 16. Ödeme bekleyen masraflar*

![Şekil 17. Raporlar: aylık masraf grafiği](../ekran/16a-raporlar.png)

*Şekil 17. Raporlar: aylık masraf grafiği*

![Şekil 18. Raporlar: onay süreleri ve en yüksek lisans maliyetli projeler](../ekran/16b-raporlar-tablolar.png)

*Şekil 18. Raporlar: onay süreleri ve en yüksek lisans maliyetli projeler*

#### Sistem yöneticisi ve İK

![Şekil 19. Yönetim paneli (Admin): çalışanın rolleri](../ekran/17a-yonetim-roller.png)

*Şekil 19. Yönetim paneli (Admin): çalışanın rolleri*

![Şekil 20. Yönetim paneli (Admin): kataloglar](../ekran/17b-yonetim-kataloglar.png)

*Şekil 20. Yönetim paneli (Admin): kataloglar*

![Şekil 21. Yönetim paneli (İK): mevzuat yükleme](../ekran/18-mevzuat-yukleme.png)

*Şekil 21. Yönetim paneli (İK): mevzuat yükleme*

#### Tema ve dar ekran

![Şekil 22. Koyu tema](../ekran/19-koyu-tema.png)

*Şekil 22. Koyu tema*

![Şekil 23. 375 px genişlikte talep detayı](../ekran/20-mobil.png)

*Şekil 23. 375 px genişlikte talep detayı*


## Yapay zekâ kullanım beyanı (Ata)

Veri üretici (`data-gen/`) ve arayüz (`frontend/`) yazılırken Anthropic'in Claude aracı
kullanıldı: kodun yazılması ve düzenlenmesi, hata ayıklama, arayüzün tarayıcıda denenmesi, ekran
görüntülerinin alınması ve bu bölümlerin taslağının hazırlanması. Veri dağılımları ve kurallar ekibin
şartnamesinden ([`DISTRIBUTIONS.md`](../../db/perf/DISTRIBUTIONS.md)) gelir; ekran ve işlev kararları Ata'ya aittir.
Üretilen kod ve metin Ata tarafından incelendi, çalıştırılarak denendi ve gerektiğinde düzeltildi.
