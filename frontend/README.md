# WorkDesk frontend

React + Vite + TypeScript. Backend: `../backend` (FastAPI). Giriş ekranı backend'in `/auth/token` uç noktasını kullanır.

## Çalıştırma

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173  (backend CORS yalnızca bu adrese izin verir)
```

Backend adresi varsayılan `http://127.0.0.1:8000`. Değiştirmek için `.env.example` dosyasını `.env` olarak kopyala ve `VITE_API_URL` değerini düzenle.

`npm run build` tip denetimi yapar (`tsc -b`) ve `dist/` üretir.

## Ekranlar

| Yol | Ekran |
|---|---|
| `/giris` | Giriş (demo hesaplar listelenir) |
| `/` | Ana sayfa: talep durumları, onay bekleyen, izin bakiyesi, günün menüsü |
| `/talepler` | Taleplerim (durum/tür filtresi, sayfalama) |
| `/talepler/yeni` | Yeni talep: izin, masraf (kalemler + fiş), araç, yazılım |
| `/talepler/:id` | Talep detayı, onay adımları, fiş görüntüleme, gönder/iptal; `?karar=1` ile karar paneli |
| `/onaylar` | Onay kutusu ve son kararlar |

Sıradaki: izinlerim, araç takvimi, lisanslar, yemekhane, vekâlet, BEM Asistan, raporlar, finans/yönetim.
