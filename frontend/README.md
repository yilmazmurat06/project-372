# WorkDesk frontend

React + Vite + TypeScript. Backend: `../backend` (FastAPI). Giriş ekranı backend'in `/auth/token` uç noktasını kullanır.

## Çalıştırma

Node.js 22.12+ (veya Vite'ın desteklediği Node.js 20.19+) gerekir. Önce backend'i Docker ile başlat:

```sh
cd ../backend
docker compose --profile local-db up --build -d
```

Ardından frontend'i host üzerinde çalıştır:

```sh
cd ../frontend
npm ci
npm run dev        # http://localhost:5173 (backend CORS yalnızca bu adrese izin verir)
```

Backend adresi varsayılan `http://127.0.0.1:8000`'dir ve Docker API'nin host portuna gider. Değiştirmek için
`.env.example` dosyasını `.env` olarak kopyalayıp `VITE_API_URL` değerini düzenle.

**BEM Asistan için Ollama:** asistan ve mevzuat araması bilgisayarda çalışan Ollama'ya bağlanır
(`qwen3.5:4b` + `nomic-embed-text`, ayrıntılar `../backend/README.md`). Ollama kapalıysa diğer ekranlar çalışır,
yalnızca asistan cevap veremez.

**İsteğe bağlı `/api` yönlendirmesi:** Vite geliştirme sunucusu `/api/*` isteklerini `http://127.0.0.1:8000`'e iletir.
Tarayıcı başka porta istek atamıyorsa (ör. gömülü tarayıcılar) `.env.local` içine
`VITE_API_URL=http://localhost:5173/api` yaz. Dosya git'e girmez; normal kullanımda gerekmez.

`npm run build` tip denetimi yapar (`tsc -b`) ve `dist/` üretir. `npm audit` bağımlılık güvenliğini denetler.

## Ekranlar

| Yol | Ekran |
|---|---|
| `/giris` | Giriş (demo hesaplar listelenir) |
| `/` | Ana sayfa: talep durumları, onay bekleyen, okunmamış sayısı ve son 5 bildirim, izin bakiyesi, günün menüsü |
| `/talepler` | Taleplerim (durum/tür filtresi, sayfalama) |
| `/talepler/yeni` | Yeni talep: izin, masraf (kalemler + fiş), araç, yazılım |
| `/talepler/:id` | Talep detayı, onay adımları, fiş görüntüleme, gönder/iptal; `?karar=1` ile karar paneli (onayla, reddet, düzeltme iste; masrafta TL karşılıkları, izinde kalan bakiye, yazılımda maliyet, araçta boş araçlar). Düzeltme istenen talepte "Düzeltip yeniden başvur"; ödenen masrafta ödeme bilgisi (tutar, tarih, banka referansı) |
| `/talepler/:id/duzenle` | Taslak talebi düzenleme; kaydet veya onaya gönder |
| `/onaylar` | Onay kutusu ve son kararlar; yalnızca onay rolü veya bekleyen vekâlet ataması olan kullanıcıların menüsünde gösterilir |
| `/yemekhane` | Seçilen haftanın öğle/akşam yemek takvimi; alerjen filtresi (seçilen alerjeni içeren yemekleri gizler) |
| `/asistan` | BEM Asistan: sohbetler, menü soruları, kaynaklı mevzuat yanıtları ve kaynak metin görüntüleme |
| `/izinler` | İzin bakiyeleri (bu yıl ve geçmiş yıllar), son izin talepleri |
| `/lisanslar` | Üzerime atanmış yazılım lisansları, aktif lisansların aylık maliyeti |
| `/araclar` | Araç seçimi ve haftalık doluluk takvimi (07:00–21:00) |
| `/bildirimler` | Bildirim listesi, okundu işaretleme |
| `/odemeler` | Finans: ödeme bekleyen masraflar ve ödeme kaydı (talep detayında da var) |
| `/raporlar` | Yönetici/finans/departman başkanı: aylık masraf grafiği, departman karşılaştırması, onay süreleri (son 12 ay), en yüksek lisans maliyetli projeler |
| `/vekalet` | İsimle vekil arama, tarih aralığı ve talep türüyle vekâlet verme; verilen ve alınan vekâletler, aktif vekâleti sonlandırma |
| `/yonetim` | Yönetim paneli (sekmeler izne göre görünür): çalışanlar (bilgi, hesap, roller, izin hakları), gerekçeli izin düzeltmesi, projeler ve üyeler, onay yeniden atama (bekleyen adımı başka çalışana devretme), kataloglar (departman, unvan, izin türü, araç, yazılım, onay kuralı, masraf kategorisi, yemekhane, yemek, alerjen, menü), döviz kurları, mevzuat yükleme |

Dar ekranlarda (≤ 760 px) yan menü, üst çubuktaki menü düğmesiyle açılır.

Yemek takviminde geçmiş ve bugünkü yemekler 1–5 arası puanlanabilir; verilen puan `my_rating` ile geri gelir.

## Arayüz bileşenleri ve tema

- `src/components/bits/`: [React Bits](https://reactbits.dev) bileşenleri (MIT + Commons Clause, telif satırı dosyalarda).
  TS + düz CSS varyantı kopyalandı; Tailwind/shadcn gerekmez. MagicBento'nun demo görselleri ve `@hugeicons` bağımlılığı çıkarıldı.
  - `MagicBento` → ana sayfa (`components/Bento.tsx` sarmalayıcısıyla), `CountUp` → sayılar, `SoftAurora` + `ShinyText` → giriş ekranı.
  - `SpotlightCard` → bütün sayfalardaki ortak kart (`Card`, `components/ui.tsx`), `LatticeLoader` → yükleniyor göstergesi,
    `RubberSegment` → talep türü seçici, `HoldButton` → iptal/ret için basılı tutarak onay, `SwipeToast` → başarı/hata bildirimi (`toast.tsx`).
- Tema: `src/theme.tsx` + `styles.css` jetonları. Açık ve koyu tema aynı yapıyı ve vurgu tonunu paylaşır; menüdeki
  güneş/ay düğmesi açık ve koyu arasında geçiş yapar (seçim yapılmamışsa sistem teması kullanılır). Hareket azaltma (`prefers-reduced-motion`) ayarına uyulur.
