"""UAT masraf senaryosu için üç kurgusal demo fişi üretir (PNG).

    backend/.venv/bin/python docs/demo_fisler/uret.py              # bu klasöre yazar
    backend/.venv/bin/python docs/demo_fisler/uret.py /baska/yol   # yeni kopyalar için

Her çalıştırmada fiş numarası değişir, dolayısıyla dosya özeti (SHA-256) de değişir: uygulama aynı dosyayı ikinci kez
kabul etmediği için tekrar denemelerde yeni kopya üretin. Fişlerdeki tarih, çalıştırıldığı günden bir önceki gündür.
"""

import secrets
import sys
from datetime import date, timedelta
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    raise SystemExit("Pillow gerekli: backend/.venv/bin/python ile çalıştırın ya da 'pip install pillow'.") from None

WIDTH, HEIGHT = 720, 1040
INK, GREY, RED = (30, 30, 30), (110, 110, 110), (190, 30, 30)
FONTS = {
    False: ("/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/arial.ttf"),
    True: ("/System/Library/Fonts/Supplemental/Arial Bold.ttf",
           "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"),
}
# İşletmeler ve tutarlar kurgusaldır; kategori ve toplamlar docs/proje/UAT_REHBERI.md 3. senaryosuyla aynıdır.
RECEIPTS = (
    ("fis-1-yemek-900-TRY.png", "ÖRNEK LOKANTA", "Yemek", "TRY",
     (("Öğle yemeği (2 kişi)", "640,00"), ("İçecek (2 adet)", "110,00"), ("Tatlı (2 adet)", "150,00")), "900,00"),
    ("fis-2-ulasim-40-EUR.png", "SAMPLE AIRPORT TAXI", "Ulaşım", "EUR",
     (("Airport transfer", "36,00"), ("Baggage fee", "4,00")), "40,00"),
    ("fis-3-konaklama-4000-TRY.png", "ÖRNEK OTEL", "Konaklama", "TRY",
     (("Tek kişilik oda (2 gece)", "3.500,00"), ("Kahvaltı (2 gün)", "500,00")), "4.000,00"),
)


def font(size, bold=False):
    for path in FONTS[bold]:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    raise SystemExit("Türkçe karakterli bir yazı tipi bulunamadı (Arial veya DejaVu Sans).")


def draw_receipt(merchant, category, currency, lines, total, day):
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    draw = ImageDraw.Draw(image)

    def center(y, text, size, bold=False, fill=INK):
        draw.text((WIDTH / 2, y), text, font=font(size, bold), fill=fill, anchor="ma")

    def row(y, left, right, size=28, bold=False):
        draw.text((60, y), left, font=font(size, bold), fill=INK, anchor="la")
        draw.text((WIDTH - 60, y), right, font=font(size, bold), fill=INK, anchor="ra")

    def rule(y):
        for x in range(60, WIDTH - 60, 18):
            draw.line((x, y, x + 9, y), fill=GREY, width=2)

    def banner(y):
        draw.rectangle((0, y, WIDTH, y + 64), fill=RED)
        center(y + 16, "DEMO FİŞİ — GERÇEK DEĞİLDİR", 30, True, "white")

    banner(0)
    center(110, merchant, 44, True)
    center(172, "Kurgusal işletme · WorkDesk test verisi", 22, fill=GREY)
    rule(230)
    row(260, "Tarih", day.strftime("%d.%m.%Y"))
    row(305, "Fiş no", f"DEMO-{secrets.token_hex(4).upper()}")
    row(350, "Kategori", category)
    rule(410)
    y = 445
    for name, amount in lines:
        row(y, name, f"{amount} {currency}")
        y += 52
    rule(y + 15)
    row(y + 45, "TOPLAM", f"{total} {currency}", 42, True)
    center(870, "Mali değeri yoktur. Yalnızca uygulama testi içindir.", 22, fill=GREY)
    banner(HEIGHT - 64)

    mark = Image.new("RGBA", (WIDTH, 200), (0, 0, 0, 0))
    ImageDraw.Draw(mark).text((WIDTH / 2, 100), "ÖRNEK / DEMO", font=font(78, True), fill=(*RED, 55), anchor="mm")
    mark = mark.rotate(25, expand=True, resample=Image.Resampling.BICUBIC)
    image.paste(mark, ((WIDTH - mark.width) // 2, 760 - mark.height // 2), mark)
    return image


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    target.mkdir(parents=True, exist_ok=True)
    day = date.today() - timedelta(days=1)
    for filename, merchant, category, currency, lines, total in RECEIPTS:
        draw_receipt(merchant, category, currency, lines, total, day).save(target / filename, "PNG", optimize=True)
        print(f"{target / filename}  ({category}, {total} {currency}, {day:%d.%m.%Y})")


if __name__ == "__main__":
    main()
