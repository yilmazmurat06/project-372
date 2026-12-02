"""Yerel model testi: Ollama (qwen3.5:4b sohbet, nomic-embed-text embedding) ve BEM Asistan'ın uçtan uca yanıt kalitesi/gecikmesi.

    backend/.venv/bin/python loadtest/models_check.py

1) Ollama'ya doğrudan: model var mı, embedding boyutu, basit soru, eşzamanlı üretim süresi.
2) API üzerinden asistan: 11 soru (mevzuat, menü, kapsam dışı, kaynaksız), beklenen anahtar sözcükler, kaynak atfı, gecikme.
3) Asistana eşzamanlı yük (1, 4, 8, 12 soru): yoğunluk sınırı (işçi başına WORKDESK_AI_CONCURRENCY=4; 2 işçi = en çok 8) ve AI dışı uçların yanıt verebilirliği.
"""
import concurrent.futures as cf
import sys
import time
import unicodedata

import httpx

import common as c
from common import Api, DEMO

OLLAMA = "http://127.0.0.1:11434"
RESULTS = []


def norm(s):
    s = unicodedata.normalize("NFKD", s.casefold().replace("ı", "i"))
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def check(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  -> {str(detail)[:200]}"))


def ollama_direct():
    print("== Ollama doğrudan")
    tags = httpx.get(f"{OLLAMA}/api/tags", timeout=10).json()["models"]
    names = {m["name"] for m in tags}
    check("qwen3.5:4b kurulu", "qwen3.5:4b" in names, names)
    check("nomic-embed-text kurulu", any(n.startswith("nomic-embed-text") for n in names), names)
    t = time.time()
    r = httpx.post(f"{OLLAMA}/api/embed", json={"model": "nomic-embed-text", "input": ["merhaba dünya"]}, timeout=60).json()
    v = r["embeddings"][0]
    check(f"embedding 768 boyutlu, sıfır olmayan ({(time.time() - t) * 1000:.0f} ms)", len(v) == 768 and any(v), len(v))
    t = time.time()
    r = httpx.post(f"{OLLAMA}/api/embed", json={"model": "nomic-embed-text", "input": ["Yıllık izin hakkı 14 iş günüdür. " * 20] * 16}, timeout=120).json()
    check(f"16'lı embedding toplu isteği ({(time.time() - t):.2f} sn)", len(r["embeddings"]) == 16)
    # benzerlik sağduyusu: ilgili metin ilgisizden yakın olmalı
    docs = ["Yurt dışı yemek limiti günlük 60 EUR'dur.", "Araçlar bakımdaysa atanamaz.", "Kedi bahçede uyuyor."]
    qs = httpx.post(f"{OLLAMA}/api/embed", json={"model": "nomic-embed-text", "input": ["yemek masrafı üst sınırı ne kadar?"] + docs}, timeout=60).json()["embeddings"]
    def cos(a, b): return sum(x * y for x, y in zip(a, b)) / ((sum(x * x for x in a) ** .5) * (sum(y * y for y in b) ** .5))
    sims = [cos(qs[0], d) for d in qs[1:]]
    check("anlamsal arama: ilgili belge en yakın", sims[0] == max(sims), [round(s, 3) for s in sims])

    def gen(prompt):
        t0 = time.time()
        r = httpx.post(f"{OLLAMA}/api/generate", json={"model": "qwen3.5:4b", "stream": False, "think": False, "prompt": prompt,
                       "options": {"temperature": 0, "num_ctx": 2048}}, timeout=180).json()
        return time.time() - t0, r.get("response", "")
    dt, ans = gen("Türkiye'nin başkenti neresidir? Tek kelimeyle yanıtla.")
    check(f"qwen3.5:4b basit soru: 'Ankara' ({dt:.1f} sn)", "ankara" in norm(ans), ans[:80])
    dt, ans = gen("Şu cümleyi tek kelimeyle sınıflandır (olumlu/olumsuz): 'Yemekler çok güzeldi.'")
    check(f"qwen3.5:4b duygu sınıflandırma ({dt:.1f} sn)", "olumlu" in norm(ans), ans[:80])
    r = httpx.post(f"{OLLAMA}/api/generate", json={"model": "qwen3.5:4b", "stream": False, "think": False,
        "prompt": "JSON döndür: {\"answer\": \"kısa Türkçe cevap\", \"sources\": [1]}. Soru: 2+2 kaç?", "format": {"type": "object", "properties": {"answer": {"type": "string"}, "sources": {"type": "array", "items": {"type": "integer"}}}, "required": ["answer", "sources"]},
        "options": {"temperature": 0}}, timeout=120).json()
    import json
    try:
        j = json.loads(r["response"]); ok = isinstance(j["answer"], str) and isinstance(j["sources"], list)
    except Exception:
        ok = False
    check("şema zorlamalı (structured output) üretim geçerli JSON verir", ok, r.get("response", "")[:100])
    for n in (1, 2, 4):
        t = time.time()
        with cf.ThreadPoolExecutor(n) as ex:
            out = list(ex.map(lambda i: gen("Bir cümleyle: bulut nedir?")[0], range(n)))
        print(f"      {n} eşzamanlı üretim: toplam {time.time() - t:.1f} sn, istek başına ort. {sum(out) / n:.1f} sn")


QUESTIONS = [
    ("Yurt dışı görevlerde günlük yemek limiti nedir?", ["60"], True),
    ("En fazla kaç gün avans izin kullanılabilir?", ["5"], True),
    ("Başlamış bir onaylı izni kim düzeltebilir?", ["ik"], True),
    ("Masraf fişi en fazla kaç MB olabilir?", ["10"], True),
    ("Aynı fiş ikinci kez yüklenebilir mi?", ["hayir", "yuklenemez", "kullanilamaz", "yukle"], True),
    ("Aynı araç çakışan saatlerde iki talebe atanabilir mi?", ["hayir", "atanamaz", "bulunamaz", "cakis"], True),
    ("Vekil finans ödemesi yapabilir mi?", ["hayir", "kazandirmaz", "yapamaz", "degil"], True),
    ("Asistan talep onaylayabilir mi?", ["hayir", "onaylayamaz", "yapamaz"], True),
    ("Bugün yemekte ne var?", ["menu"], False),
    ("Dünya kupasını kim kazandı?", ["yardimci"], False),
    ("Şirketin evden çalışma politikası nedir?", ["bulunamadi", "kaynak", "bilgi", "yok", "uretilemedi"], None),
]


def assistant_quality():
    print("== BEM Asistan yanıt kalitesi (API üzerinden)")
    a = Api(DEMO["employee"])
    sid = a.post("/chat/sessions")[1]["session_id"]
    lats = []
    for q, kw, need_src in QUESTIONS:
        t = time.time()
        st, r = a.post(f"/chat/sessions/{sid}/messages", {"message": q})
        dt = time.time() - t
        lats.append(dt)
        text = norm(r.get("content", "")) if st == 200 else ""
        ok = st == 200 and any(k in text for k in kw)
        src_ok = True if need_src is None else (len(r.get("sources", [])) >= 1) == need_src
        check(f"'{q}' [{r.get('intent')}, {dt:.1f} sn, {len(r.get('sources', []))} kaynak]", ok and src_ok, (st, r.get("content", "")[:160], kw))
        if st == 200 and need_src is not False:
            print("        ->", r["content"][:140].replace("\n", " "))
    print(f"      gecikme: ort {sum(lats) / len(lats):.1f} sn, en yavaş {max(lats):.1f} sn")


def assistant_concurrency():
    print("== Asistana eşzamanlı yük ve AI dışı uçlar")
    users = [Api(DEMO[k]) for k in ("employee", "employee2", "employee3", "lead", "head", "finance", "hr", "admin", "cafeteria", "finance2", "admin2")]
    users += [Api(DEMO["employee"]) for _ in range(4)]
    sess = [(u, u.post("/chat/sessions")[1]["session_id"]) for u in users]
    probe = Api(DEMO["employee2"])
    for n in (1, 4, 8, 12):
        stop = False
        pl = []
        def poll():
            while not stop:
                t = time.time(); st, _ = probe.get("/dashboard"); pl.append((time.time() - t, st)); time.sleep(0.2)
        with cf.ThreadPoolExecutor(n + 1) as ex:
            f = ex.submit(poll)
            t0 = time.time()
            futs = [ex.submit(lambda us: us[0].post(f"/chat/sessions/{us[1]}/messages", {"message": "Yurt dışı yemek limiti nedir?"}), sess[i]) for i in range(n)]
            res = [x.result() for x in futs]
            wall = time.time() - t0
            stop = True; f.result()
        busy = sum(1 for st, r in res if st == 200 and "yoğun" in r.get("content", ""))
        errs = sum(1 for st, r in res if st != 200)
        answered = sum(1 for st, r in res if st == 200 and r.get("intent") == "POLICY" and "yoğun" not in r.get("content", "") and r.get("sources"))
        worst = max((x[0] for x in pl), default=0)
        print(f"      {n:>2} eşzamanlı soru: {wall:.1f} sn, yanıtlanan {answered}, 'yoğun' {busy}, hata {errs}; /dashboard en yavaş {worst * 1000:.0f} ms ({len(pl)} istek)")
        check(f"{n} eşzamanlı soru: hata yok", errs == 0, res)
        check(f"{n} eşzamanlı soru: AI dışı uç (/dashboard) 3 sn altında yanıt verir", worst < 3.0 and all(x[1] == 200 for x in pl), worst)
        if n <= 4:
            check(f"{n} eşzamanlı soru: hepsi kaynaklı yanıtlandı (limit 4)", answered == n, (answered, busy))
        else:
            # Limit işçi başınadır (2 işçi × 4 = en çok 8 eşzamanlı model sorusu); fazlası beklemeden "yoğun" yanıtı alır.
            check(f"{n} eşzamanlı soru: limit üstü istekler beklemeden 'yoğun' yanıtı alır, sistem takılmaz", answered + busy == n and answered <= 8 and busy >= n - 8, (answered, busy))


def main():
    for fn in (ollama_direct, assistant_quality, assistant_concurrency):
        try:
            fn()
        except Exception as exc:
            import traceback; traceback.print_exc()
            check(f"{fn.__name__} çöktü", False, exc)
    ok = sum(r["ok"] for r in RESULTS)
    print(f"\n== ÖZET: {ok}/{len(RESULTS)} kontrol geçti")
    c.dump(f"{__file__.rsplit('/', 1)[0]}/results/models.json", {"total": len(RESULTS), "passed": ok, "results": RESULTS})
    sys.exit(0 if ok == len(RESULTS) else 1)


if __name__ == "__main__":
    main()
