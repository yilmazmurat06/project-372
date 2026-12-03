# WorkDesk

WorkDesk, BIL372 Veritabanı Sistemleri dersi için geliştirilen şirket içi talep ve onay uygulamasıdır. Çalışanlar izin, masraf, araç ve yazılım taleplerini açar. Yetkili kullanıcılar onay, tahsis ve ödeme işlemlerini yürütür. [Proje son raporu (PDF)](output/pdf/SON_RAPOR.pdf)

## Tek komutla başlatma

Docker Desktop, Node.js ve Ollama kuruluyken depo kökünde `python3 baslat.py` veritabanını, API'yi, modelleri, mevzuat
belgelerini ve arayüzü hazırlayıp duman testini çalıştırır. Test senaryoları: [UAT rehberi](docs/proje/UAT_REHBERI.md).

## Yerel kurulum

Python 3.12+, çalışan bir Docker Compose ortamı ve Node.js 22.12+ gerekir. Aşağıdaki komutlara depo kökünden başlayın.

```sh
cd backend
python3 setup_local.py
cd ../frontend
npm ci
npm run dev
```

Kurulum PostgreSQL ve API servislerini başlatır, boş veritabanına başlangıç verisini yükler. Arayüzü [localhost:5173/giris](http://localhost:5173/giris) adresinde açın. Çalışan için `mert.kaya`, yönetici için `can.ozkan`, finans için `selin.ozturk` hesabını seçebilirsiniz. Giriş ekranındaki demo hesabı düğmeleri kullanıcı adını ve parolayı doldurur. [API dokümantasyonu](http://127.0.0.1:8000/docs)

BEM Asistan için yerel Ollama’yı açın ve `backend/` dizininde `python3 setup_local.py --with-models` çalıştırın. Kurulum `qwen3.5:4b` ve `nomic-embed-text` modellerini hazırlar. Sentetik veri üreticisinin tam hacimli yüklemesi ayrı bir işlemdir. [Backend kurulumu](backend/README.md) · [Toplu veri yükleme](data-gen/README.md)

## Projenin yapısı

| Dizin | İçerik |
|---|---|
| [frontend](frontend/README.md) | React, TypeScript ve Vite arayüzü |
| [backend](backend/README.md) | FastAPI, Uvicorn, ODBC bağlantıları ve Docker Compose yapılandırması |
| [db](db/README.md) | PostgreSQL şeması, SQL views, roller, kısıtlar ve sorgular |
| [db/queries](db/queries/) · [db/perf](db/perf/RESULTS.md) | Sekiz analitik sorgu ve indeks performans ölçümleri |
| [data-gen](data-gen/README.md) · [loadtest](loadtest/README.md) | Sentetik veri üretimi, toplu yükleme ve uygulama yük testleri |
| [docs/proje](docs/proje/) | Proje planı, ara rapor, tablo kataloğu, yetki modeli, incelemeler ve ekip belgeleri |
| [docs/rapor](docs/rapor/SON_RAPOR.md) · [output/pdf](output/pdf/SON_RAPOR.pdf) | Düzenlenebilir son rapor ve teslim PDF’i |
