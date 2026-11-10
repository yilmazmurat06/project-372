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

`npm run build` tip denetimi yapar (`tsc -b`) ve `dist/` üretir. `npm audit` bağımlılık güvenliğini denetler.

## Ekranlar

| Yol | Ekran |
|---|---|
| `/giris` | Giriş (demo hesaplar listelenir) |
| `/` | Ana sayfa: talep durumları, onay bekleyen, izin bakiyesi, günün menüsü |
| `/talepler` | Taleplerim (durum/tür filtresi, sayfalama) |
| `/talepler/yeni` | Yeni talep: izin, masraf (kalemler + fiş), araç, yazılım |
| `/talepler/:id` | Talep detayı, onay adımları, fiş görüntüleme, gönder/iptal; `?karar=1` ile karar paneli |
| `/onaylar` | Onay kutusu ve son kararlar; yalnızca onay rolü veya bekleyen vekâlet ataması olan kullanıcıların menüsünde gösterilir |
| `/yemekhane` | Seçilen haftanın öğle/akşam yemek takvimi |
| `/asistan` | BEM Asistan: sohbetler, menü soruları, kaynaklı mevzuat yanıtları ve kaynak metin görüntüleme |

Sıradaki: izinlerim, araç takvimi, lisanslar, vekâlet, raporlar, finans/yönetim.
