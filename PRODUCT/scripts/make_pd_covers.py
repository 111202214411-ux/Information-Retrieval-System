"""Sampul buatan sendiri untuk buku domain publik (bukan salinan sampul edisi mana pun).

Gaya: kertas krem bergaya cetakan lama, bingkai ornamen sederhana, motif kecil
yang mewakili cerita. Jalankan: python scripts/make_pd_covers.py
"""
from pathlib import Path
import math, random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "data" / "demo" / "sampul"
W, H = 600, 900
SERIF = "/usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf"
SERIF_I = "/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf"


def font(path, size, bold=False):
    f = ImageFont.truetype(path, size)
    try:
        f.set_variation_by_name("Bold" if bold else "Regular")
    except Exception:
        pass
    return f


def paper(base, seed):
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), base)
    px = img.load()
    for _ in range(26000):
        x, y = rnd.randrange(W), rnd.randrange(H)
        d = rnd.randint(-10, 8)
        r, g, b = px[x, y]
        px[x, y] = (max(0, r + d), max(0, g + d), max(0, b + d))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    # pinggir sedikit gelap
    vig = Image.new("L", (W, H), 0)
    dv = ImageDraw.Draw(vig)
    for i in range(40):
        dv.rectangle([i, i, W - i, H - i], outline=int(70 * (1 - i / 40)))
    dark = Image.new("RGB", (W, H), (90, 70, 40))
    return Image.composite(dark, img, vig.filter(ImageFilter.GaussianBlur(12)))


def frame(d, ink):
    d.rectangle([28, 28, W - 28, H - 28], outline=ink, width=3)
    d.rectangle([38, 38, W - 38, H - 38], outline=ink, width=1)
    for cx, cy in [(38, 38), (W - 38, 38), (38, H - 38), (W - 38, H - 38)]:
        d.regular_polygon((cx, cy, 9), 4, rotation=45, fill=ink)


def centered(d, y, text, f, fill):
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill)


def rule(d, y, ink, half=110):
    d.line([W / 2 - half, y, W / 2 - 14, y], fill=ink, width=2)
    d.line([W / 2 + 14, y, W / 2 + half, y], fill=ink, width=2)
    d.regular_polygon((W / 2, y, 7), 4, rotation=45, fill=ink)


def azab():
    ink, accent = (62, 38, 22), (128, 40, 30)
    img = paper((233, 220, 190), 1)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    centered(d, 92, "AZAB", font(SERIF, 92, True), accent)
    centered(d, 196, "dan", font(SERIF_I, 40), ink)
    centered(d, 246, "SENGSARA", font(SERIF, 70, True), accent)
    rule(d, 350, ink)
    centered(d, 372, "kisah kehidupan seorang anak gadis", font(SERIF_I, 22), ink)
    # motif: bukit Sipirok, rumah panggung beratap gonjong, bulan sabit
    cx, base = W / 2, 690
    d.polygon([(70, base), (190, 520), (300, base)], fill=(150, 128, 92))
    d.polygon([(250, base), (400, 480), (530, base)], fill=(124, 104, 74))
    d.rectangle([70, base, 530, base + 6], fill=ink)
    hx = cx - 60
    d.rectangle([hx, 610, hx + 120, 660], fill=(96, 62, 38))
    d.polygon([(hx - 22, 612), (hx + 60, 556), (hx + 142, 612), (hx + 120, 600), (hx + 60, 572), (hx, 600)], fill=ink)
    for px_ in (hx + 8, hx + 52, hx + 104):
        d.line([px_, 660, px_, base], fill=ink, width=4)
    d.rectangle([hx + 46, 624, hx + 74, 660], fill=(40, 26, 16))
    d.ellipse([430, 470, 482, 522], fill=(240, 228, 196))
    d.ellipse([446, 462, 498, 514], fill=(233, 220, 190))
    rule(d, 745, ink)
    centered(d, 770, "MERARI SIREGAR", font(SERIF, 32, True), ink)
    centered(d, 816, "1920 · domain publik", font(SERIF_I, 20), ink)
    img.save(OUT / "azab-dan-sengsara.jpg", quality=90)


def hidjo():
    ink, accent = (30, 52, 40), (34, 104, 66)
    img = paper((228, 222, 198), 2)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    centered(d, 100, "STUDENT", font(SERIF, 64, True), ink)
    centered(d, 172, "HIDJO", font(SERIF, 112, True), accent)
    rule(d, 320, ink)
    centered(d, 342, "seorang pelajar Solo di Negeri Belanda", font(SERIF_I, 21), ink)
    # motif: kincir angin Belanda + kapal di laut
    cx, base = W / 2, 690
    d.rectangle([70, base, 530, base + 6], fill=ink)
    d.polygon([(cx - 34, base), (cx - 22, 520), (cx + 22, 520), (cx + 34, base)], fill=(70, 92, 76))
    d.polygon([(cx - 30, 524), (cx, 492), (cx + 30, 524)], fill=ink)
    hub = (cx, 520)
    for k in range(4):
        a = math.radians(30 + 90 * k)
        ex, ey = hub[0] + 120 * math.cos(a), hub[1] + 120 * math.sin(a)
        nx, ny = -math.sin(a) * 14, math.cos(a) * 14
        mx, my = hub[0] + 30 * math.cos(a), hub[1] + 30 * math.sin(a)
        d.polygon([(mx, my), (ex, ey), (ex + nx, ey + ny), (mx + nx, my + ny)], fill=accent)
        d.line([hub, (ex, ey)], fill=ink, width=3)
    d.ellipse([hub[0] - 7, hub[1] - 7, hub[0] + 7, hub[1] + 7], fill=ink)
    d.rectangle([cx - 10, 650, cx + 10, base], fill=(40, 30, 20))
    for i, x in enumerate(range(90, 520, 36)):
        d.arc([x, base + 18 + (i % 2) * 6, x + 30, base + 34 + (i % 2) * 6], 200, 340, fill=ink, width=2)
    rule(d, 745, ink)
    centered(d, 770, "MAS MARCO KARTODIKROMO", font(SERIF, 28, True), ink)
    centered(d, 816, "1919 · domain publik", font(SERIF_I, 20), ink)
    img.save(OUT / "student-hidjo.jpg", quality=90)


def judul_baris(d, y, baris, ink, accent):
    """baris: [(teks, ukuran, tebal/miring/biasa, warna 'aksen'|'tinta'), ...]; kembalikan y akhir."""
    for teks, size, gaya, warna in baris:
        f = font(SERIF_I if gaya == "miring" else SERIF, size, gaya == "tebal")
        centered(d, y, teks, f, accent if warna == "aksen" else ink)
        y += int(size * 1.18)
    return y


def kaki(d, ink, pengarang, tahun, size=30):
    rule(d, 745, ink)
    centered(d, 770, pengarang, font(SERIF, size, True), ink)
    centered(d, 816, f"{tahun} · domain publik", font(SERIF_I, 20), ink)


def memutuskan():
    ink, accent = (58, 30, 22), (140, 46, 34)
    img = paper((234, 218, 186), 3)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    y = judul_baris(d, 92, [("MEMUTUSKAN", 62, "tebal", "aksen"), ("PERTALIAN", 70, "tebal", "aksen")], ink, accent)
    rule(d, y + 22, ink)
    centered(d, y + 44, "kisah perceraian bapak dengan anak", font(SERIF_I, 22), ink)
    # motif: rumah gadang bergonjong di kiri, kapal meninggalkan pelabuhan di kanan
    base = 690
    d.rectangle([70, base, 530, base + 6], fill=ink)
    rx = 92
    d.rectangle([rx, 600, rx + 210, 650], fill=(110, 60, 36))
    atap = [(rx - 18, 606), (rx - 6, 548), (rx + 40, 590), (rx + 70, 560), (rx + 105, 588),
            (rx + 140, 560), (rx + 170, 590), (rx + 216, 548), (rx + 228, 606)]
    d.polygon(atap, fill=ink)
    for x in range(rx + 10, rx + 210, 34):
        d.rectangle([x, 612, x + 18, 640], fill=(200, 150, 90))
    for x in (rx + 14, rx + 104, rx + 196):
        d.line([x, 650, x, base], fill=ink, width=5)
    for i, x in enumerate(range(330, 520, 26)):
        d.arc([x, base + 14 + (i % 2) * 6, x + 22, base + 28 + (i % 2) * 6], 200, 340, fill=ink, width=2)
    kx = 400
    d.polygon([(kx - 50, 650), (kx + 70, 650), (kx + 52, 676), (kx - 36, 676)], fill=(70, 40, 28))
    d.rectangle([kx - 20, 622, kx + 30, 650], fill=(150, 110, 70))
    d.rectangle([kx + 4, 594, kx + 16, 622], fill=ink)
    for i, (ox, oy) in enumerate([(30, -10), (60, -24), (92, -34)]):
        d.ellipse([kx + ox - 8 - i * 2, 586 + oy - 6, kx + ox + 8 + i * 2, 586 + oy + 6], fill=(205, 190, 160))
    kaki(d, ink, "TULIS SUTAN SATI", 1932)
    img.save(OUT / "memutuskan-pertalian.jpg", quality=90)


def umbut():
    ink, accent = (28, 50, 34), (58, 110, 62)
    img = paper((230, 224, 196), 4)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    y = judul_baris(d, 96, [("TJERITA", 40, "biasa", "tinta"), ("SI UMBUT", 78, "tebal", "aksen"),
                            ("MUDA", 78, "tebal", "aksen")], ink, accent)
    rule(d, y + 18, ink)
    centered(d, y + 40, "kaba dari ranah Minangkabau", font(SERIF_I, 22), ink)
    # motif: dua bukit berhadapan, bulan, dan seruling bambu (talang perindu)
    base = 690
    d.polygon([(60, base), (175, 540), (300, base)], fill=(120, 140, 100))
    d.polygon([(300, base), (425, 540), (540, base)], fill=(98, 118, 82))
    d.rectangle([60, base, 540, base + 6], fill=ink)
    d.ellipse([272, 500, 328, 556], fill=(244, 236, 206))
    for (bx, by) in ((250, 470), (330, 448)):       # dua burung terbang
        d.arc([bx - 16, by - 8, bx, by + 8], 200, 340, fill=ink, width=3)
        d.arc([bx, by - 8, bx + 16, by + 8], 200, 340, fill=ink, width=3)
    # seruling bambu melintang di bawah
    d.rounded_rectangle([150, 716, 450, 728], 6, fill=(170, 140, 70))
    for x in range(190, 440, 40):
        d.ellipse([x - 4, 718, x + 4, 726], fill=ink)
    kaki(d, ink, "DIINDONESIAKAN TULIS SUTAN SATI", "Balai Pustaka", size=24)
    img.save(OUT / "tjerita-si-umbut-muda.jpg", quality=90)


def djamin():
    ink, accent = (30, 38, 58), (52, 82, 128)
    img = paper((226, 222, 204), 5)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    y = judul_baris(d, 92, [("SI DJAMIN", 70, "tebal", "aksen"), ("dan", 36, "miring", "tinta"),
                            ("SI DJOHAN", 70, "tebal", "aksen")], ink, accent)
    rule(d, y + 16, ink)
    centered(d, y + 38, "doewa orang saudara jang malang", font(SERIF_I, 22), ink)
    # motif: lentera gas di tepi jalan Betawi, dua anak, hujan
    base = 690
    d.rectangle([70, base, 530, base + 6], fill=ink)
    lx = 380
    d.rectangle([lx - 4, 520, lx + 4, base], fill=ink)
    d.polygon([(lx - 22, 500), (lx + 22, 500), (lx + 14, 530), (lx - 14, 530)], fill=(240, 214, 140))
    d.polygon([(lx - 26, 500), (lx, 484), (lx + 26, 500)], fill=ink)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([lx - 90, 430, lx + 90, 610], fill=90)
    img.paste(Image.new("RGB", (W, H), (250, 230, 170)), (0, 0), glow.filter(ImageFilter.GaussianBlur(30)))
    d = ImageDraw.Draw(img)
    for (x, h) in ((230, 96), (290, 78)):          # dua anak
        d.ellipse([x - 13, base - h - 26, x + 13, base - h], fill=ink)
        d.polygon([(x - 16, base - h + 2), (x + 16, base - h + 2), (x + 12, base - 30), (x - 12, base - 30)], fill=ink)
        d.rectangle([x - 10, base - 30, x - 3, base], fill=ink)
        d.rectangle([x + 3, base - 30, x + 10, base], fill=ink)
    d.line([243, 620, 277, 640], fill=ink, width=5)
    rnd = random.Random(9)
    for _ in range(70):
        x, y0 = rnd.randrange(60, 540), rnd.randrange(470, 680)
        d.line([x, y0, x - 5, y0 + 16], fill=(120, 130, 150), width=1)
    kaki(d, ink, "MERARI SIREGAR", 1918)
    img.save(OUT / "si-djamin-dan-si-djohan.jpg", quality=90)


def zonder():
    ink, accent = (34, 46, 44), (196, 120, 28)
    img = paper((236, 226, 192), 6)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    y = judul_baris(d, 104, [("ZONDER", 84, "tebal", "tinta"), ("LENTERA", 84, "tebal", "aksen")], ink, accent)
    rule(d, y + 18, ink)
    centered(d, y + 40, "tjerita loetjoe", font(SERIF_I, 24), ink)
    # motif: sepeda tanpa lampu dibonceng berdua di bawah hujan, peluit polisi
    base = 690
    d.rectangle([70, base, 530, base + 6], fill=ink)
    cx = 300
    for wx in (cx - 80, cx + 80):
        d.ellipse([wx - 48, base - 96, wx + 48, base], outline=ink, width=6)
        d.ellipse([wx - 5, base - 53, wx + 5, base - 43], fill=ink)
    fr = [(cx - 80, base - 48), (cx - 20, base - 120), (cx + 60, base - 120), (cx + 80, base - 48), (cx, base - 48)]
    d.line(fr + [(cx - 20, base - 120)], fill=accent, width=6, joint="curve")
    d.line([cx + 60, base - 120, cx + 66, base - 146], fill=ink, width=5)
    d.line([cx + 50, base - 146, cx + 84, base - 146], fill=ink, width=5)
    d.line([cx - 24, base - 120, cx - 30, base - 136], fill=ink, width=5)
    d.line([cx - 44, base - 136, cx - 14, base - 136], fill=ink, width=6)
    # tanda tanya kecil di tempat lampu
    centered_q = font(SERIF, 40, True)
    d.text((cx + 88, base - 196), "?", font=centered_q, fill=accent)
    rnd = random.Random(11)
    for _ in range(80):
        x, y0 = rnd.randrange(60, 540), rnd.randrange(470, 680)
        d.line([x, y0, x - 6, y0 + 18], fill=(120, 130, 128), width=1)
    kaki(d, ink, "KWEE TEK HOAY", 1930)
    img.save(OUT / "zonder-lentera.jpg", quality=90)


def pembalesan():
    ink, accent = (40, 20, 20), (160, 28, 36)
    img = paper((232, 216, 188), 7)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    y = judul_baris(d, 104, [("PEMBALESAN", 66, "tebal", "aksen"), ("KEDJI", 96, "tebal", "tinta")], ink, accent)
    rule(d, y + 18, ink)
    centered(d, y + 40, "satoe tjerita di Betawi", font(SERIF_I, 22), ink)
    # motif: dua lentera merah tergantung dan ranting bunga mei
    base = 690
    d.line([70, 470, 530, 470], fill=ink, width=3)
    for lx in (200, 400):
        d.line([lx, 470, lx, 520], fill=ink, width=2)
        d.rectangle([lx - 18, 516, lx + 18, 524], fill=ink)
        d.ellipse([lx - 48, 520, lx + 48, 640], fill=accent)
        for k in (-24, 0, 24):
            d.arc([lx - 48 + abs(k), 520, lx + 48 - abs(k), 640], 270, 90, fill=(110, 18, 24), width=2) if k else None
        d.line([lx, 520, lx, 640], fill=(110, 18, 24), width=2)
        d.rectangle([lx - 18, 636, lx + 18, 644], fill=ink)
        for t in (-8, 0, 8):
            d.line([lx + t, 644, lx + t, 676], fill=(200, 160, 60), width=2)
    d.line([70, base, 530, base], fill=ink, width=4)
    d.line([110, 720, 260, 700], fill=ink, width=4)
    d.line([200, 708, 230, 690], fill=ink, width=3)
    for (bx, by) in ((150, 712), (232, 688), (258, 698), (180, 716)):
        for a in range(5):
            ang = math.radians(a * 72)
            d.ellipse([bx + 7 * math.cos(ang) - 5, by + 7 * math.sin(ang) - 5,
                       bx + 7 * math.cos(ang) + 5, by + 7 * math.sin(ang) + 5], fill=(236, 170, 180))
        d.ellipse([bx - 3, by - 3, bx + 3, by + 3], fill=accent)
    kaki(d, ink, "HAUW SAN LIANG", "Tjoe Bou San")
    img.save(OUT / "pembalesan-kedji.jpg", quality=90)


# ---- sampul pengganti untuk edisi Standard Ebooks yang lukisan sampulnya belum domain publik ----
OUT_PD = OUT.parent.parent / "domain-publik" / "sampul"


def gatsby():
    """The Great Gatsby: lampu hijau di ujung dermaga, diseberangi teluk pada malam hari."""
    ink, accent = (24, 34, 44), (46, 138, 92)
    img = paper((226, 222, 204), 21)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    y = judul_baris(d, 100, [("THE GREAT", 54, "biasa", "tinta"), ("GATSBY", 104, "tebal", "aksen")], ink, accent)
    rule(d, y + 20, ink)
    centered(d, y + 42, "pesta, teluk, dan lampu hijau", font(SERIF_I, 22), ink)
    base = 690
    # langit malam dan teluk
    d.rectangle([60, 470, 540, base], fill=(38, 52, 70))
    for i, x in enumerate(range(70, 530, 23)):
        d.arc([x, 600 + (i % 3) * 14, x + 20, 612 + (i % 3) * 14], 200, 340, fill=(90, 110, 130), width=2)
    # rumah besar di kiri, jendela menyala
    d.rectangle([84, 520, 228, 590], fill=ink)
    d.polygon([(76, 522), (156, 486), (236, 522)], fill=ink)
    for x in range(96, 220, 22):
        for yy in (532, 558):
            d.rectangle([x, yy, x + 10, yy + 14], fill=(236, 206, 120))
    # dermaga di kanan dengan lampu hijau
    d.rectangle([360, 590, 530, 598], fill=(70, 56, 40))
    for x in (380, 430, 480, 520):
        d.line([x, 598, x, 620], fill=(70, 56, 40), width=4)
    lx, ly = 500, 560
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([lx - 60, ly - 60, lx + 60, ly + 60], fill=140)
    glow = glow.filter(ImageFilter.GaussianBlur(22))
    kotak = Image.new("L", (W, H), 0)
    ImageDraw.Draw(kotak).rectangle([60, 470, 540, base], fill=255)   # cahaya tidak keluar dari langit malam
    img.paste(Image.new("RGB", (W, H), (120, 230, 150)), (0, 0), ImageChops.multiply(glow, kotak))
    d = ImageDraw.Draw(img)
    d.line([lx, ly + 6, lx, 590], fill=ink, width=4)
    d.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=(150, 255, 170))
    for x, yy in ((300, 490), (340, 500), (420, 484), (250, 478), (470, 500)):
        d.ellipse([x - 2, yy - 2, x + 2, yy + 2], fill=(240, 236, 210))
    d.rectangle([60, base, 540, base + 6], fill=ink)
    kaki(d, ink, "F. SCOTT FITZGERALD", 1925)
    img.save(OUT_PD / "the-great-gatsby.jpg", quality=90)


def monte_cristo():
    """The Count of Monte Cristo: benteng Château d'If di pulau karang, laut, dan bulan."""
    ink, accent = (30, 34, 48), (40, 76, 128)
    img = paper((230, 222, 200), 22)
    d = ImageDraw.Draw(img)
    frame(d, ink)
    y = judul_baris(d, 92, [("THE COUNT OF", 46, "biasa", "tinta"), ("MONTE", 92, "tebal", "aksen"),
                            ("CRISTO", 92, "tebal", "aksen")], ink, accent)
    rule(d, y + 14, ink)
    centered(d, y + 36, "dipenjara, melarikan diri, membalas", font(SERIF_I, 22), ink)
    base = 700
    d.ellipse([400, 520, 452, 572], fill=(244, 236, 206))
    # pulau karang dan benteng
    d.polygon([(130, base - 20), (190, 620), (300, 600), (420, 626), (470, base - 20)], fill=(110, 98, 80))
    d.rectangle([210, 560, 380, 612], fill=(150, 136, 110))
    for x in range(210, 382, 20):
        d.rectangle([x, 550, x + 10, 560], fill=(150, 136, 110))
    d.rectangle([262, 520, 322, 560], fill=(132, 118, 94))
    for x in range(262, 324, 15):
        d.rectangle([x, 512, x + 8, 520], fill=(132, 118, 94))
    d.rectangle([286, 536, 298, 550], fill=ink)
    for x in (232, 352):
        d.rectangle([x, 578, x + 8, 594], fill=ink)
    # laut bergelombang
    d.rectangle([60, base - 20, 540, base], fill=(60, 84, 112))
    for i, x in enumerate(range(66, 530, 26)):
        d.arc([x, base - 16 + (i % 2) * 5, x + 22, base - 4 + (i % 2) * 5], 200, 340, fill=(200, 210, 220), width=2)
    d.rectangle([60, base, 540, base + 4], fill=ink)
    kaki(d, ink, "ALEXANDRE DUMAS", 1844)
    img.save(OUT_PD / "the-count-of-monte-cristo.jpg", quality=90)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for buat in (azab, hidjo, memutuskan, umbut, djamin, zonder, pembalesan):
        buat()
    print("ok:", sorted(p.name for p in OUT.glob("*.jpg")))
    OUT_PD.mkdir(parents=True, exist_ok=True)
    for buat in (gatsby, monte_cristo):
        buat()
    print("ok (domain publik):", "the-great-gatsby.jpg", "the-count-of-monte-cristo.jpg")
