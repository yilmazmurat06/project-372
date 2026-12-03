# WorkDesk yük ve işlevsellik testi

Tekrar çalıştırılabilir test paketi. Geliştirme yığınına dokunmaz: ayrı Compose projesi (`workdesk-lt`), ayrı portlar, ayrı volume'lar.
Sonuçlar ve yorum: [YUK_TESTI_RAPORU.md](../docs/proje/YUK_TESTI_RAPORU.md).

| Dosya | Ne yapar |
|---|---|
| `stack.py` | İzole yığını kurar (`up`), `data-gen` ile ≈ 4,76 M satır yükler (`data`), DB'ye psql (`psql`), kapatır (`down`) |
| `compose.yaml` | PostgreSQL 16 + pgvector (`pg_stat_statements` açık), API (güncel koddan yeni imaj), Ollama bilgisayardan |
| `functional.py` | **Kural tabanlı** fonksiyonel paket: ara raporun FR1–FR12'si, yetki matrisi, eşzamanlılık, yönetim (≈ 290 kontrol, 15 sn) |
| `models_check.py` | **Yerel model testi**: Ollama (qwen3.5:4b + nomic-embed-text) doğrudan ve BEM Asistan uçtan uca (11 soru, eşzamanlı yük) |
| `load.py` | **Yük simülatörü**: rol karışımlı sanal kullanıcılar (çalışan, onaylayıcı, finans, yönetim), basamaklı 10→400 SK, çok süreçli üretici |
| `AGENT_BRIEF.md` | **AI ajan** görev tanımı: 7 rol (çalışan, proje lideri, departman başkanı, finans, İK, yemekhane, ADMIN) |
| `common.py` | API istemcisi, fiş üretici, DB sorgu yardımcıları |
| `results/` | Her koşunun JSON çıktısı (git'e girmez) |

## Çalıştırma

```bash
python3 loadtest/stack.py up        # ~30 sn; Ollama bilgisayarda açık olmalı (qwen3.5:4b, nomic-embed-text)
python3 loadtest/stack.py data      # ~40 sn (data-gen venv'i ilk seferde kurulur)

backend/.venv/bin/python loadtest/functional.py     # kural tabanlı fonksiyonel paket
backend/.venv/bin/python loadtest/models_check.py   # yerel modeller
backend/.venv/bin/python -u loadtest/load.py 10 50 100 200 400 --secs 60   # yük (6 dk)

WEB_CONCURRENCY=4 docker compose -f loadtest/compose.yaml up -d --wait api   # uvicorn işçi sayısını değiştirip yeniden ölç
python3 loadtest/stack.py down --volumes
```

`functional.py` önce İK ile beş demo mevzuatı yükler (embedding üretimi; asistan testleri için gerekir). Yük testinde yöneticilerin altındaki 340'a kadar çalışan gerçek hesapla giriş yapar;
parola data-gen ortak demo parolasıdır (yalnızca yerel). İzole yığında giriş sınırı (`WORKDESK_LOGIN_MAX_ATTEMPTS`) 1000'e çıkarılmıştır, çünkü tüm sanal kullanıcılar tek IP'den gelir.

## Notlar
- **Üretici darboğazı:** tek süreçli bir asyncio üreticisi yaklaşık 500 istek/sn'de kendi tavanına dayanır (konteyner içinden bile). `load.py` bu yüzden birkaç süreç kullanır
  (süreç başına ≤ 70 SK). Yük sonuçlarını yorumlarken üretici tavanını ayırın: `health/live` gibi boş bir uçla ölçülebilir.
- **İş çakışmaları** (409: izin çakışması, bakiye −5, araç dolu, yinelenen fiş) hata sayılmaz; 5xx, zaman aşımı ve beklenmeyen 4xx hatadır.
- Ajan testi: `AGENT_BRIEF.md` her ajana verilir; ajanlar yük çalışırken (ör. `load.py 100 --secs 900 --tag ajan`) aynı yığında serbestçe gezer.
