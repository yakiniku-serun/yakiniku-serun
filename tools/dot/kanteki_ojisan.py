import math
from PIL import Image, ImageDraw
W_, H_ = 38, 45
OX = 6
K, Wh = (0, 0, 0, 255), (255, 255, 255, 255)
def R(x0, y0, x1, y1, c): d.rectangle([x0, y0, x1, y1], fill=c)
def box(x0, y0, x1, y1): R(x0, y0, x1, y1, K); R(x0 + 1, y0 + 1, x1 - 1, y1 - 1, Wh)
def P(pts, c=K):
    for x, y in pts: im.putpixel((x, y), c)

def leg(pts):
    for (x, y) in pts: R(x, y, x + 2, y, K)
def shoe(x, y, back=False):
    R(x, y, x + 5, y + 1, K); R(x + 1, y + 2, x + 5, y + 2, Wh); P([(x, y + 2), (x + 6, y + 2)]) if False else None
    R(x, y + 2, x + 6, y + 2, K); R(x + 1, y + 2, x + 5, y + 2, Wh)
GAZE = [(-1, 0), (0, -1), (1, 0), (0, 1)]   # 左・上・右・下
from random import Random
rng = Random(5)
SMOKE = []
GLYPH = [
 [".#...",
  "#####",
  ".#..#",
  ".#...",
  "..###"],
 ["#..#.",
  "#..#.",
  "#..#.",
  "#..##",
  "#.##."],
 ["#....",
  ".#..#",
  "....#",
  "...#.",
  "###.."],
]
def rng2(a, b, c):
    import hashlib
    return int(hashlib.md5(f'{a}{b}{c}'.encode()).hexdigest()[:4], 16) / 65535
frames = []
for f in range(32):
    im = Image.new('RGBA', (W_, H_), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    ph = math.sin((f % 8) / 8 * 2 * math.pi)            # -1..1 歩幅
    bob = 0 if abs(ph) > 0.7 else -1                # 足がそろう時に少し上がる
    # 脚：前の脚と後ろの脚を左右に振る
    for sgn in (1, -1):
        sw = ph * sgn                               # +で前（左）へ
        hip_x = 17 if sgn > 0 else 19
        for i in range(10):
            yy = 29 + i + bob * (i < 1)
            x = round(hip_x - sw * i * 0.5)
            R(x - 1, 29 + i, x + 1, 29 + i, K)
        fx = round(hip_x - sw * 5)
        if sw > 0: R(fx - 5, 38, fx + 1, 39, K); R(fx - 5, 40, fx + 1, 40, K); R(fx - 4, 40, fx, 40, Wh)
        else:      R(fx - 2, 38, fx + 4, 39, K); R(fx - 2, 40, fx + 4, 40, K); R(fx - 1, 40, fx + 3, 40, Wh)
    top = Image.new('RGBA', (W_, H_), (0, 0, 0, 0))
    im_legs = im
    im = top; d = ImageDraw.Draw(im)
    # --- 胴（白Tシャツ）
    box(13, 15, 24, 29)
    # 袖
    box(20, 15, 25, 20)
    # --- エプロン（黒）
    R(14, 17, 18, 21, K)           # 胸当て
    R(12, 21, 20, 32, K)           # 腰から下
    P([(15, 16), (16, 15), (19, 16)])   # 首ひも
    R(21, 22, 23, 22, K); P([(24, 23), (24, 24)])           # 腰ひも
    # --- 腕（白・黒ふち）
    R(21, 20, 24, 24, K); R(22, 20, 23, 23, Wh)     # 上腕
    R(11, 23, 24, 26, K); R(11, 24, 23, 25, Wh)     # 前腕（前へ）
    # --- 七輪（かんてき）
    for y in range(22, 31):                            # 胴（小さめ・下が少し細い）
        k = 1 if y >= 28 else 0
        R(2 + k, y, 9 - k, y, K)
        if y < 30: R(3 + k, y, 8 - k, y, Wh)
    R(1, 21, 10, 21, K)                              # 上のふち
    R(4, 26, 6, 27, K)                               # 空気口
    # 手（七輪をつかむ）
    box(8, 23, 11, 25)
    body_l = im
    # 煙
    # --- 頭（別レイヤー・顔を縦に大きく）
    hd = Image.new('RGBA', (W_, H_), (0, 0, 0, 0)); im = hd; d = ImageDraw.Draw(im)
    R(17, 15, 20, 17, K); R(18, 15, 19, 17, Wh)                   # 首
    box(13, 1, 24, 15)
    R(13, 0, 24, 4, K); P([(16, 1), (17, 1), (18, 2)], Wh)        # 髪（黒）
    gx, gy = GAZE[(f // 8) % 4]
    smile = (f // 8) % 2 == 1
    for lx in (13, 19):                                            # メガネ（両方）
        box(lx, 5, lx + 4, 9)
        P([(lx + 2 + gx, 7 + gy)])                                 # 黒目（視線）
    R(18, 7, 18, 7, K)                                             # ブリッジ
    if smile:                                                      # 口：にっこり（‿）
        P([(15, 11), (20, 11)]); R(16, 12, 19, 12, K)
    else:                                                          # 口：ふつう
        R(16, 12, 19, 12, K)
    P([(25, 7), (25, 8), (25, 9)])                                 # 耳
    frame = Image.new('RGBA', (W_, H_), (0, 0, 0, 0))
    frame.alpha_composite(im_legs, (OX, 3))
    frame.alpha_composite(body_l, (OX, bob + 3))
    frame.alpha_composite(hd, (OX, bob + 1))
    # 煙が「セルン」の文字になって立ちのぼり、消えていく
    for li, gl in enumerate(GLYPH):              # セ → ル → ン の順に1文字ずつ
        t_ = (f - li * 9) % 32
        LIFE = 22
        if t_ >= LIFE: continue
        age = t_ / LIFE
        dx = [-3, 0, 3][li]
        cx = 9 + int(round(dx * age + math.sin(age * 6 + li) * 1.3 * age))
        by = 23 + bob - int(age * 16)
        for yy, row in enumerate(gl):
            for xx, ch in enumerate(row):
                if ch != '#': continue
                if rng2(li, xx, yy) <= age ** 1.5 * 1.15: continue   # だんだん抜けていく
                g = int(100 + 150 * age)
                px, py = cx + xx, by - 5 + yy
                if 0 <= px < W_ and 0 <= py < H_:
                    frame.putpixel((px, py), (g, g, g, 255))
    frames.append(frame)
im = frames[0]
im.save('kanteki_ojisan_dot.png')
big = im.resize((W_ * 16, H_ * 16), Image.NEAREST); big.save('kanteki_ojisan_dot_x16.png')
bg = Image.new('RGB', big.size, (215, 215, 215)); bg.paste(big, (0, 0), big); bg.save('preview.png')

big = [fr.resize((W_ * 8, H_ * 8), Image.NEAREST) for fr in frames]
def flat(fr):
    bg = Image.new('RGB', fr.size, (255, 255, 255)); bg.paste(fr, (0, 0), fr); return bg
bf = [flat(b) for b in big]
bf[0].save('kanteki_ojisan_walk.gif', save_all=True, append_images=bf[1:], duration=110, loop=0)
sf = [flat(fr) for fr in frames]
sf[0].save('kanteki_ojisan_walk_small.gif', save_all=True, append_images=sf[1:], duration=110, loop=0)
strip = Image.new('RGB', (W_ * 8 * 4, H_ * 8), (215, 215, 215))
for i in range(4): strip.paste(big[i * 2], (i * W_ * 8, 0), big[i * 2])
strip.save('walk_strip.png')
