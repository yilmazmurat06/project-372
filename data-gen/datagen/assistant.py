"""Katman 5b: BEM Asistan (mevzuat dokümanları, parçaları, sohbetler).

- Mevzuat metinleri projedeki kurallarla tutarlıdır (onay kuralları, −5 avans izin, fiş biçimi, vekâlet).
  Masraf politikasının eski sürümü (1.0) pasiftir; o tarihlerdeki sohbetler eski sürümü kaynak gösterir.
- Embedding'ler 768 boyutlu, birim uzunlukta, seed'li rastgele vektörlerdir. Gerçek embedding'i
  BEM Asistan (Murat'ın ai modülü) doküman yüklenirken üretir; burada yalnızca kolon ve HNSW indeksi doludur.
- Sohbetler son ~700 güne yayılır; her oturumda 1-4 soru-cevap çifti vardır (USER, ASSISTANT sırasıyla).
"""

import math
import random
from datetime import date, datetime, time, timedelta

from .config import Settings
from .db import Loader
from .org import Org
from .requests import TR

EMBEDDING_DIM = 768
N_SESSIONS = 68_000

# (başlık, kategori, sürüm, yürürlük, aktif mi, paragraflar)
POLICIES = [
    ("İzin Politikası", "İK", "1.0", date(2022, 11, 1), True, [
        "Yıllık izin hakkı ilk beş yıl için 14 iş günüdür. Her beş yıllık kıdem için hak 3 gün artar ve en fazla 26 güne ulaşır.",
        "Çalışan, bakiyesi yetmediğinde en fazla 5 gün avans izin kullanabilir. Kalan bakiye hiçbir durumda −5 günün altına inemez.",
        "Mazeret izni yılda 3 gündür. Ücretsiz izin bakiye kuralına tabidir ve yönetici onayı gerektirir.",
        "İzin talepleri önce proje liderine, sonra departman başkanına gider. Yıl aşan izinler başlangıç yılının bakiyesinden düşer.",
        "Onaylanmış bir izin iptal edilirse kullanılan günler bakiyeye iade edilir.",
    ]),
    ("Masraf Politikası", "Finans", "1.0", date(2022, 11, 1), False, [
        "Şirket dışı görevlerde yapılan harcamalar fiş karşılığında iade edilir. Her kalem için fiş görseli yüklenmelidir.",
        "Kalem başına üst sınırlar: yemek 2.000 TL, ulaşım 4.000 TL, konaklama 8.000 TL.",
        "Masraf talepleri proje liderine ve finans ekibine gider. Toplamı 5.000 TL'yi aşan talepler ayrıca departman başkanının onayına sunulur.",
    ]),
    ("Masraf Politikası", "Finans", "1.1", date(2025, 1, 1), True, [
        "Şirket dışı görevlerde yapılan harcamalar fiş karşılığında iade edilir. Her kalem için JPEG, PNG veya PDF biçiminde en fazla 10 MiB boyutunda fiş yüklenmelidir. Aynı fiş ikinci kez yüklenemez.",
        "Kalem başına üst sınırlar: yemek 2.500 TL, ulaşım 5.000 TL, konaklama 10.000 TL, eğitim 15.000 TL, temsil 4.000 TL.",
        "Yurt dışı harcamalar döviz cinsinden girilir. TL karşılığı harcama günündeki, o gün kur yoksa önceki iş günündeki kurla hesaplanır.",
        "Masraf talepleri proje liderine ve finans ekibine gider. Toplamı 5.000 TL'yi aşan talepler ayrıca departman başkanının onayına sunulur.",
        "Onaylanan masraflar finans ekibi tarafından banka havalesiyle ödenir; ödeme kaydedildiğinde talep tamamlanmış sayılır.",
    ]),
    ("Araç Kullanım Politikası", "İdari İşler", "1.0", date(2022, 11, 1), True, [
        "Şirket araçları müşteri ziyareti, saha kurulumu ve teslimat gibi iş amaçlı görevlerde kullanılır.",
        "Araç talebi en az iki iş günü önceden açılmalıdır. Talep proje liderine, sonra sistem yöneticisine gider.",
        "Son onayda boşta olan bir araç atanır. Aynı araç çakışan saatlere iki kez atanamaz; bakımdaki araçlar atanmaz.",
        "Talep reddedilir ya da iptal edilirse araç ataması serbest bırakılır.",
    ]),
    ("Yazılım ve Lisans Politikası", "Bilgi Teknolojileri", "1.0", date(2022, 11, 1), True, [
        "Yazılım ve abonelik talepleri katalogdaki ürünlerden yapılır. Katalog dışı ürünler için sistem yöneticisine başvurulur.",
        "Talep önce proje liderine, sonra sistem yöneticisine gider. Aylık toplam maliyeti 1.000 TL'yi aşan talepler departman başkanının onayına da sunulur.",
        "Onaylanan talep için koltuk sayısı kadar lisans açılır. Lisans süresi başlangıçtan itibaren talep edilen ay sayısı kadardır.",
    ]),
    ("Onay ve Vekâlet Esasları", "Yönetim", "1.0", date(2022, 11, 1), True, [
        "Hiçbir çalışan kendi talebini onaylayamaz. Onaylayıcı talep sahibiyse adım bir üst yöneticiye yönlendirilir.",
        "İzne çıkan onaylayıcı belirli bir tarih aralığı için vekil atayabilir. Vekil, asıl onaylayıcı adına karar verir; kararı kimin verdiği kayıt altına alınır.",
        "Finans ve sistem yöneticisi adımları role atanır; o role sahip ve talep sahibi olmayan herhangi bir çalışan karar verebilir.",
        "Uygun onaylayıcı bulunamazsa adım sistem yöneticisi (ADMIN) rolüne düşer; talep hiçbir zaman sahipsiz kalmaz.",
    ]),
]

QUESTIONS = {
    "MENU": [
        ("Bugün öğle yemeğinde ne var?", "Merkez Yemekhane'de bugün öğle menüsünde {dish} ve {dish2} var."),
        ("Akşam menüsünde vejetaryen seçenek var mı?", "Evet, akşam menüsünde vejetaryen seçenek olarak {dish} var."),
        ("Yarın yemekte ne çıkacak?", "Yarınki öğle menüsü: {dish}, {dish2} ve tatlı olarak sütlaç."),
        ("Bugünkü yemeklerde gluten var mı?", "{dish} gluten içeriyor; {dish2} glutensiz."),
    ],
    "POLICY": [  # (soru, politika başlığı, cevabın bulunduğu paragrafı seçen anahtar kelimeler; ilk eşleşen)
        ("Yurt dışında yemek masrafının üst limiti ne kadar?", "Masraf Politikası", ["üst sınır"]),
        ("Kaç gün avans izin kullanabilirim?", "İzin Politikası", ["avans"]),
        ("5.000 TL'yi aşan masrafı kim onaylıyor?", "Masraf Politikası", ["5.000"]),
        ("Fişi hangi formatta yüklemeliyim?", "Masraf Politikası", ["JPEG", "fiş"]),
        ("Araç talebini ne kadar önceden açmalıyım?", "Araç Kullanım Politikası", ["iki iş günü"]),
        ("Vekil atarsam onaylarımı kim verir?", "Onay ve Vekâlet Esasları", ["vekil"]),
        ("Lisans talebim kaç onaydan geçiyor?", "Yazılım ve Lisans Politikası", ["1.000 TL"]),
        ("Döviz cinsinden harcama nasıl hesaplanıyor?", "Masraf Politikası", ["döviz", "üst sınır"]),
    ],
    "LEAVE_BALANCE": [
        ("Kaç gün yıllık iznim kaldı?", "Bu yıl için {left} gün yıllık izniniz kaldı."),
        ("Mazeret iznim bitti mi?", "Bu yıl {left} gün mazeret izniniz kaldı."),
    ],
    "OTHER": [
        ("Bordro günü ne zaman?", "Bu konuda bilgim yok; İnsan Kaynakları ile iletişime geçebilirsiniz."),
        ("Wi-Fi şifresi nedir?", "Ağ bilgileri için IT ekibine başvurabilirsiniz."),
        ("Merhaba", "Merhaba! Yemek menüsü, izin ve şirket politikalarıyla ilgili sorularınızda yardımcı olabilirim."),
    ],
}
INTENT_WEIGHTS = {"MENU": 30, "POLICY": 40, "LEAVE_BALANCE": 15, "OTHER": 15}


def unit_vector(rng: random.Random) -> str:
    v = [rng.gauss(0, 1) for _ in range(EMBEDDING_DIM)]
    norm = math.sqrt(sum(x * x for x in v))
    return "[" + ",".join(f"{x / norm:.6f}" for x in v) + "]"


def load(loader: Loader, settings: Settings, rng: random.Random, org: Org) -> None:
    print("== Katman 5b: BEM Asistan")
    hr = sorted(org.roles["HR"])[0]
    docs, chunks = [], []
    for doc_id, (title, category, version, effective, active, paragraphs) in enumerate(POLICIES, 1):
        docs.append((doc_id, title, category, version, effective, f"policies/{doc_id}-{version}.pdf", hr, active))
        chunks.extend((doc_id, no, text, unit_vector(rng)) for no, text in enumerate(paragraphs, 1))
    loader.copy("policy_document", ["doc_id", "title", "category", "version", "effective_date", "storage_path",
                                    "uploaded_by", "is_active"], docs)
    loader.copy("policy_chunk", ["doc_id", "chunk_no", "content", "embedding"], chunks)

    def doc_for(title: str, day: date) -> int:
        """O gün yürürlükte olan sürüm: yeni sürüm yürürlüğe girene kadar eski sürüm kaynak gösterilir."""
        valid = [i for i, d in enumerate(POLICIES, 1) if d[0] == title and d[3] <= day]
        return max(valid, key=lambda i: POLICIES[i - 1][3])

    from .catalog import DISHES
    dish_names = [d[0] for d in DISHES]
    people = [e for e in org.employees.values() if e.is_active]
    now = datetime.now(TR).replace(microsecond=0)
    first_day = settings.end - timedelta(days=700)

    sessions, messages, sources = [], [], []
    message_id = 0
    for session_id in range(1, N_SESSIONS + 1):
        emp = rng.choice(people)
        day = max(first_day, emp.hire_date) + timedelta(days=rng.randint(0, 700))
        started = datetime.combine(min(day, settings.end - timedelta(days=1)), time(8), TR) \
            + timedelta(seconds=rng.randint(0, 10 * 3600))
        t = started
        for _ in range(rng.choices([1, 2, 3, 4], [30, 35, 20, 15])[0]):
            intent = rng.choices(list(INTENT_WEIGHTS), list(INTENT_WEIGHTS.values()))[0]
            q = rng.randrange(len(QUESTIONS[intent]))
            cited: list[tuple[int, int]] = []
            if intent == "POLICY":
                question, topic, keywords = QUESTIONS[intent][q]
                doc = doc_for(topic, t.date())
                paragraphs = POLICIES[doc - 1][5]
                no = next((i for kw in keywords for i, text in enumerate(paragraphs, 1) if kw.lower() in text.lower()), 1)
                answer = paragraphs[no - 1]  # cevap, kaynak gösterilen paragraftır
                cited = [(doc, no)]
            else:
                question, answer = QUESTIONS[intent][q]
                answer = answer.format(dish=rng.choice(dish_names), dish2=rng.choice(dish_names), left=rng.randint(0, 20))
            message_id += 1
            messages.append((message_id, session_id, "USER", question, None, None, t))
            latency = rng.randint(400, 4000) if intent == "POLICY" else rng.randint(150, 1500)
            t += timedelta(milliseconds=latency)
            message_id += 1
            messages.append((message_id, session_id, "ASSISTANT", answer, intent, latency, t))
            sources.extend((message_id, d, n) for d, n in cited)
            t += timedelta(seconds=rng.randint(20, 300))
        sessions.append((session_id, emp.employee_id, started, min(messages[-1][6], now)))

    loader.copy("chat_session", ["session_id", "employee_id", "started_at", "last_message_at"], sessions)
    loader.copy("chat_message", ["message_id", "session_id", "sender", "content", "intent", "latency_ms", "created_at"],
                messages)
    loader.copy("chat_message_source", ["message_id", "doc_id", "chunk_no"], sources)
