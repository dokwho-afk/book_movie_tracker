# convert_icon.py
# Рисует иконку для Book & Movie Tracker: книга + кинохлопушка + звезда.
# Сохраняет icon.png (256x256) и icon.ico (мультиразмерный).
# Требует Pillow:  python -m pip install Pillow

import math
from PIL import Image, ImageDraw, ImageFont

SIZE = 256
SCALE = 4  # рисуем в 4x и уменьшаем для сглаживания


def draw_icon(size=1024):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    s = size / 256.0  # масштаб от 256-базовой сетки

    def P(x, y):
        return (x * s, y * s)

    def R(x1, y1, x2, y2, radius=0, fill=None, outline=None, width=1):
        box = [x1 * s, y1 * s, x2 * s, y2 * s]
        d.rounded_rectangle(box, radius=radius * s, fill=fill,
                            outline=outline, width=max(1, int(width * s)))

    # ---------- Фон (скруглённый квадрат, сине-фиолетовый градиент) ----------
    bg_top = (74, 85, 162, 255)
    bg_bot = (46, 54, 110, 255)
    # рисуем градиент полосами
    for y in range(size):
        t = y / max(1, size - 1)
        r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
        d.line([(0, y), (size, y)], fill=(r, g, b, 255))

    # маска скругления
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([8 * s, 8 * s, 248 * s, 248 * s],
                         radius=52 * s, fill=255)
    bg = img
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(bg, (0, 0), mask)
    d = ImageDraw.Draw(img)

    # ---------- Книга (слева) ----------
    # тень
    R(44, 58, 176, 214, radius=10, fill=(20, 24, 48, 90))
    # обложка
    R(40, 54, 172, 210, radius=10, fill=(250, 251, 255, 255),
      outline=(195, 202, 224, 255), width=2)
    # корешок
    R(40, 54, 68, 210, radius=10, fill=(226, 230, 240, 255))
    d.rectangle([52 * s, 54 * s, 68 * s, 210 * s],
                fill=(226, 230, 240, 255))
    d.line([(68 * s, 56 * s), (68 * s, 208 * s)],
           fill=(185, 193, 219, 255), width=max(1, int(2 * s)))
    # строки текста
    for i, y in enumerate(range(82, 190, 20)):
        x_end = 152 if i % 2 == 0 else 138
        d.line([(84 * s, y * s), (x_end * s, y * s)],
               fill=(142, 153, 190, 255),
               width=max(1, int(4 * s)))

    # закладка
    d.polygon([
        P(134, 54), P(154, 54), P(154, 106),
        P(144, 94), P(134, 106),
    ], fill=(239, 83, 80, 255))

    # ---------- Кинохлопушка (справа, поверх книги) ----------
    clap_x1, clap_y1, clap_x2, clap_y2 = 150, 96, 228, 206
    # тень
    R(clap_x1 + 4, clap_y1 + 6, clap_x2 + 4, clap_y2 + 6,
      radius=8, fill=(20, 24, 48, 80))
    # корпус
    R(clap_x1, clap_y1 + 26, clap_x2, clap_y2, radius=8,
      fill=(29, 35, 54, 255), outline=(74, 85, 120, 255), width=2)
    # верхняя планка
    R(clap_x1 - 2, clap_y1, clap_x2 + 2, clap_y1 + 26, radius=6,
      fill=(61, 70, 102, 255), outline=(30, 34, 52, 255), width=2)
    # полосы на планке
    x = clap_x1 + 4
    while x < clap_x2 - 6:
        d.rectangle([x * s, (clap_y1 + 5) * s,
                     (x + 7) * s, (clap_y1 + 21) * s],
                    fill=(232, 236, 248, 255))
        x += 13
    # экран / play
    cx, cy = 194, 150
    r = 20
    d.ellipse([(cx - r) * s, (cy - r) * s,
               (cx + r) * s, (cy + r) * s],
              fill=(92, 107, 192, 255))
    d.polygon([
        P(cx - 7, cy - 10), P(cx + 11, cy), P(cx - 7, cy + 10),
    ], fill=(255, 255, 255, 255))

    # ---------- Звезда (внизу справа) ----------
    star_cx, star_cy = 214, 214
    star_r = 20
    pts = []
    for i in range(10):
        angle = math.pi / 5 * i - math.pi / 2
        rr = star_r if i % 2 == 0 else star_r * 0.45
        pts.append((star_cx + rr * math.cos(angle),
                    star_cy + rr * math.sin(angle)))
    d.polygon([(x * s, y * s) for x, y in pts],
              fill=(255, 202, 40, 255),
              outline=(230, 170, 20, 255))

    return img


def main():
    big = draw_icon(SIZE * SCALE)
    icon_png = big.resize((SIZE, SIZE), Image.LANCZOS)
    icon_png.save("icon.png", "PNG")

    sizes = [(16, 16), (24, 24), (32, 32), (48, 48),
             (64, 64), (128, 128), (256, 256)]
    icon_png.save("icon.ico", format="ICO", sizes=sizes)
    print("OK: icon.png и icon.ico созданы")


if __name__ == "__main__":
    main()