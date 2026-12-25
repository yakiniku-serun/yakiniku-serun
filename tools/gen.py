"""
セルン 店休日お知らせ動画ジェネレーター（v2: 期間指定・BGM内蔵）
使い方: python3 gen.py config.json out.mp4
config.json 例:
{
  "year": 2026, "month": 12, "mode": "announce",        # announce=前月25日 / reminder=当月1日
  "closed": [7, 8, 14, 21, 31],                          # その月の休み
  "open_notes": [{"day": 28, "text": "28日(月)は\\n年末営業します！"}],
  "extra": "年始：1/1(金)・1/2(土)はお休み／1/3(日)から営業"   # 任意
}
"""
import calendar as cal_mod, datetime as dt, json, math, os, random, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, 'assets')
W, H, FPS, SEC = 1080, 1920, 30, 15
FB = '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
FR = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
FY = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'YuseiMagic-Regular.ttf')   # お店の字体
USE_Y = [False]
_fc = {}
def font(sz, black=True):
    k = (sz, black, USE_Y[0])
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FY, sz) if USE_Y[0] else ImageFont.truetype(FB if black else FR, sz, index=0)
    return _fc[k]
INK, RED, BLUE, BG = (34, 34, 34), (214, 51, 51), (42, 111, 209), (255, 255, 255)
WK = ['月', '火', '水', '木', '金', '土', '日']   # date.weekday() 順
WK_SUN = ['日', '月', '火', '水', '木', '金', '土']

# ---------- 季節テーマ（月×モードで24種類） ----------
# accent: タイトル下の線や飾りの色 / fx: 背景の動き
THEMES = {
    # 2027年1月：初日の出＋干支の羊・紅白幕・琴のBGM
    (1, 'announce'): dict(accent=(196, 45, 45), fx='confetti', cols=[(212, 175, 55), (220, 70, 70)], tag='迎春', yusei=True,
                          bg=((255, 240, 226), (255, 251, 246)), deco=['kohaku', 'hinode'], greet='〜 謹賀新年 今年もよろしく 〜',
                          costume='hitsuji', bgm='koto'),
    (1, 'reminder'): dict(accent=(212, 160, 40), fx='plum', cols=[(225, 90, 120)], tag='新春'),
    (2, 'announce'): dict(accent=(90, 140, 200), fx='snow', cols=[(170, 200, 230)], tag='冬'),
    (2, 'reminder'): dict(accent=(220, 90, 130), fx='heart', cols=[(235, 120, 150)], tag='バレンタイン'),
    (3, 'announce'): dict(accent=(220, 110, 150), fx='plum', cols=[(235, 140, 170)], tag='春'),
    (3, 'reminder'): dict(accent=(150, 190, 90), fx='petal', cols=[(250, 190, 205)], tag='春'),
    (4, 'announce'): dict(accent=(230, 130, 160), fx='petal', cols=[(250, 185, 200)], tag='桜'),
    (4, 'reminder'): dict(accent=(230, 130, 160), fx='petal', cols=[(255, 205, 215), (250, 170, 190)], tag='桜'),
    (5, 'announce'): dict(accent=(70, 160, 90), fx='leaf', cols=[(110, 185, 110)], tag='新緑'),
    (5, 'reminder'): dict(accent=(60, 120, 200), fx='leaf', cols=[(150, 205, 120)], tag='新緑'),
    (6, 'announce'): dict(accent=(80, 120, 200), fx='rain', cols=[(150, 180, 225)], tag='梅雨'),
    (6, 'reminder'): dict(accent=(140, 100, 190), fx='rain', cols=[(175, 150, 220)], tag='あじさい'),
    (7, 'announce'): dict(accent=(40, 90, 180), fx='star', cols=[(240, 200, 60)], tag='七夕'),
    (7, 'reminder'): dict(accent=(30, 150, 200), fx='sparkle', cols=[(80, 180, 230)], tag='夏'),
    (8, 'announce'): dict(accent=(220, 70, 60), fx='firework', cols=[(235, 90, 70), (240, 190, 50), (70, 140, 230)], tag='夏祭り'),
    (8, 'reminder'): dict(accent=(30, 150, 200), fx='sparkle', cols=[(90, 190, 235)], tag='真夏'),
    (9, 'announce'): dict(accent=(200, 160, 40), fx='moon', cols=[(240, 210, 90)], tag='お月見'),
    (9, 'reminder'): dict(accent=(200, 120, 50), fx='leaf', cols=[(225, 165, 70)], tag='初秋'),
    (10, 'announce'): dict(accent=(220, 110, 40), fx='leaf', cols=[(230, 130, 50), (210, 90, 40)], tag='秋'),
    (10, 'reminder'): dict(accent=(150, 90, 50), fx='leaf', cols=[(200, 140, 60)], tag='秋'),
    (11, 'announce'): dict(accent=(200, 60, 40), fx='maple', cols=[(215, 70, 45), (235, 150, 40)], tag='紅葉'),
    (11, 'reminder'): dict(accent=(185, 95, 40), fx='maple', cols=[(205, 70, 45), (230, 175, 40), (220, 120, 40)], tag='晩秋',
                           bg=((250, 236, 214), (255, 251, 244)), deco=['leafgarland', 'imo'], greet='〜 秋の夜長は焼肉で 〜', costume='kuri', bgm='autumn'),
    (12, 'announce'): dict(accent=(40, 105, 160), fx='snow', cols=[(165, 195, 228)], tag='冬', bg=((226, 238, 250), (252, 253, 255)), yusei=True,
                           deco=['snowman', 'snowground'], greet='〜 寒い日は焼肉であったまろう 〜', costume='knit'),
    # クリスマスの夜テーマ（お菓子プレゼント告知 xmas_short.py で使用。店休日動画とかぶらないよう12月店休日は冬テーマ）
    (12, 'reminder'): dict(accent=(200, 50, 50), fx='star', cols=[(225, 180, 50)], tag='年の瀬', bg=((252, 238, 228), (255, 252, 248)),
                           deco=['mizuhiki', 'kadomatsu', 'kagami'], greet='〜 よいお年を ・ 謹賀新年 〜', costume='mochi'),
}

def ease(x): x = max(0, min(1, x)); return 1 - (1 - x) ** 3
def pop(x):
    x = max(0, min(1, x)); return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2

def ctext(d, y, s, f, fill=INK, cx=W / 2):
    w = d.textlength(s, font=f); d.text((cx - w / 2, y), s, font=f, fill=fill)

# ---------- 背景の動き ----------
class FX:
    def __init__(self, kind, cols, seed=7):
        self.kind, self.cols = kind, cols
        r = random.Random(seed)
        n = {'snow': 34, 'petal': 26, 'plum': 22, 'leaf': 20, 'maple': 20, 'rain': 40, 'heart': 16,
             'confetti': 40, 'star': 18, 'sparkle': 22, 'firework': 4, 'moon': 18}.get(kind, 20)
        self.p = [dict(x=r.uniform(0, W), y=r.uniform(0, H), s=r.uniform(0.6, 1.3), sp=r.uniform(0.6, 1.4),
                       ph=r.uniform(0, 6.28), c=r.choice(cols)) for _ in range(n)]

    def draw(self, im, t):
        d = ImageDraw.Draw(im)
        k = self.kind
        if k == 'moon':
            cx, cy = W - 170, 240
            d.ellipse([cx - 90, cy - 90, cx + 90, cy + 90], fill=(250, 232, 150))
        for q in self.p:
            fall = {'rain': 900, 'snow': 90, 'petal': 120, 'plum': 110, 'leaf': 130, 'maple': 130, 'heart': 80,
                    'confetti': 150, 'star': 0, 'sparkle': 0, 'firework': 0, 'moon': 40}[k]
            y = (q['y'] + t * fall * q['sp']) % (H + 100) - 50
            x = q['x'] + math.sin(t * 1.2 + q['ph']) * 30 * (0 if k == 'rain' else 1)
            s, c = q['s'], q['c']
            a = t * 2 + q['ph']
            if k == 'snow':
                r = 12 * s
                for i in range(3):
                    ang = a * 0.4 + i * math.pi / 3
                    d.line([x - r * math.cos(ang), y - r * math.sin(ang), x + r * math.cos(ang), y + r * math.sin(ang)], fill=c, width=3)
            elif k in ('petal', 'plum'):
                r = 13 * s
                if k == 'plum':
                    for i in range(5):
                        ang = a * 0.3 + i * 2 * math.pi / 5
                        px, py = x + r * 0.8 * math.cos(ang), y + r * 0.8 * math.sin(ang)
                        d.ellipse([px - r * 0.55, py - r * 0.55, px + r * 0.55, py + r * 0.55], fill=c)
                    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(240, 200, 80))
                else:
                    sq = abs(math.cos(a * 0.7))
                    d.ellipse([x - r, y - r * 0.55 * (0.3 + sq), x + r, y + r * 0.55 * (0.3 + sq)], fill=c)
            elif k in ('leaf', 'maple'):
                r = 18 * s
                pts = []
                npt = 10 if k == 'maple' else 2
                if k == 'maple':
                    for i in range(npt):
                        ang = a * 0.3 + i * 2 * math.pi / npt
                        rr = r if i % 2 == 0 else r * 0.45
                        pts.append((x + rr * math.cos(ang), y + rr * math.sin(ang)))
                    d.polygon(pts, fill=c)
                else:
                    ang = a * 0.3
                    ux, uy = math.cos(ang), math.sin(ang)
                    vx, vy = -uy, ux
                    d.polygon([(x - ux * r, y - uy * r), (x + vx * r * 0.45, y + vy * r * 0.45),
                               (x + ux * r, y + uy * r), (x - vx * r * 0.45, y - vy * r * 0.45)], fill=c)
            elif k == 'rain':
                d.line([x, y, x - 6, y + 34 * s], fill=c, width=3)
            elif k == 'heart':
                r = 11 * s * (1 + 0.1 * math.sin(a * 2))
                d.ellipse([x - r * 2, y - r, x, y + r], fill=c); d.ellipse([x, y - r, x + r * 2, y + r], fill=c)
                d.polygon([(x - r * 2 + 1, y + 2), (x + r * 2 - 1, y + 2), (x, y + r * 2.4)], fill=c)
            elif k == 'confetti':
                r = 9 * s; sq = abs(math.cos(a))
                d.rectangle([x - r, y - r * sq * 0.5, x + r, y + r * sq * 0.5], fill=c)
            elif k in ('star', 'sparkle'):
                tw = (math.sin(a * 1.5) + 1) / 2
                r = (14 if k == 'star' else 10) * s * (0.4 + 0.6 * tw)
                if k == 'star':
                    pts = [(x + (r if i % 2 == 0 else r * 0.42) * math.cos(-math.pi / 2 + i * math.pi / 5),
                            y + (r if i % 2 == 0 else r * 0.42) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
                    d.polygon(pts, fill=c)
                else:
                    d.line([x - r, y, x + r, y], fill=c, width=4); d.line([x, y - r, x, y + r], fill=c, width=4)
            elif k == 'firework':
                per = 2.4
                lt = ((t + q['ph']) % per) / per
                rr = 140 * s * ease(lt / 0.6)
                if lt < 0.85:
                    for i in range(14):
                        ang = i * 2 * math.pi / 14
                        x1, y1 = q['x'] + rr * 0.7 * math.cos(ang), (q['y'] % 900) + 150 + rr * 0.7 * math.sin(ang)
                        x2, y2 = q['x'] + rr * math.cos(ang), (q['y'] % 900) + 150 + rr * math.sin(ang)
                        d.line([x1, y1, x2, y2], fill=c, width=5)
            elif k == 'moon':  # すすき代わりの光の粒
                r = 4 * s
                d.ellipse([x - r, y - r, x + r, y + r], fill=c)


# ---------- 季節の飾り ----------
def bg_grad(im, top, bot):
    d = ImageDraw.Draw(im)
    for y in range(0, H, 8):
        k = y / H
        c = tuple(int(top[i] * (1 - k) + bot[i] * k) for i in range(3))
        d.rectangle([0, y, W, y + 8], fill=c)

def deco_holly(d, t):
    # 上のガーランド（ヒイラギ）
    for i in range(-1, 13):
        x = i * 92 + 20; y = 70 + 22 * math.sin(i * 0.9)
        d.line([x - 46, 70 + 22 * math.sin((i - 0.5) * 0.9), x, y], fill=(60, 120, 70), width=6)
        for sgn in (-1, 1):
            pts = [(x, y), (x + sgn * 34, y - 18), (x + sgn * 52, y - 4), (x + sgn * 30, y + 10)]
            d.polygon(pts, fill=(50, 140, 80))
        for dx, dy in ((-7, 6), (6, 8), (0, -2)):
            d.ellipse([x + dx - 8, y + dy - 8, x + dx + 8, y + dy + 8], fill=(210, 40, 40))

def deco_tree(d, t):
    cx, by = 970, 470
    sw = math.sin(t * 1.5) * 3
    for i, (w, h) in enumerate(((170, 120), (135, 110), (95, 95))):
        y0 = by - 60 - i * 85
        d.polygon([(cx - w / 2 + sw * i, y0), (cx + w / 2 + sw * i, y0), (cx + sw * (i + 1), y0 - h)], fill=(45, 130, 75), outline=(30, 90, 50))
    d.rectangle([cx - 16, by - 60, cx + 16, by - 20], fill=(130, 85, 50))
    sx, sy = cx + sw * 3, by - 60 - 2 * 85 - 95
    r = 22 + 3 * math.sin(t * 4)
    pts = [(sx + (r if j % 2 == 0 else r * 0.42) * math.cos(-math.pi / 2 + j * math.pi / 5),
            sy + (r if j % 2 == 0 else r * 0.42) * math.sin(-math.pi / 2 + j * math.pi / 5)) for j in range(10)]
    d.polygon(pts, fill=(240, 200, 50))
    for j, (ox, oy, c) in enumerate(((-45, -80, (210, 40, 40)), (30, -95, (240, 200, 50)), (-20, -160, (60, 110, 210)),
                                     (25, -185, (210, 40, 40)), (-5, -245, (240, 200, 50)), (55, -40, (60, 110, 210)), (-60, -30, (240, 200, 50)))):
        on = (math.sin(t * 3 + j) + 1) / 2 > 0.3
        rr = 9
        d.ellipse([cx + ox - rr, by + oy - rr, cx + ox + rr, by + oy + rr], fill=c if on else (250, 250, 250))

def deco_snowground(d, t):
    for i in range(-1, 9):
        x = i * 150
        d.ellipse([x - 40, H - 120 + (i % 2) * 20, x + 200, H + 80], fill=(255, 255, 255), outline=(200, 220, 240), width=4)

def deco_mizuhiki(d, t):
    # 上の紅白の帯と水引
    d.rectangle([0, 0, W, 34], fill=(200, 40, 40)); d.rectangle([0, 34, W, 52], fill=(255, 255, 255))
    d.rectangle([0, 52, W, 60], fill=(210, 170, 60))
    for i in range(6):
        x = 90 + i * 180
        d.arc([x - 40, 40, x + 40, 110], 0, 180, fill=(200, 40, 40), width=6)
        d.arc([x - 28, 46, x + 28, 100], 0, 180, fill=(210, 170, 60), width=5)

def deco_kadomatsu(d, t):
    cx, by = 1000, 470
    for dx, h in ((-38, 230), (0, 290), (38, 200)):
        x = cx + dx
        top = by - h
        d.polygon([(x - 18, by), (x + 18, by), (x + 18, top + 18), (x - 18, top)], fill=(90, 160, 80), outline=(50, 110, 50))
        d.line([x - 18, top + h * 0.45, x + 18, top + h * 0.45], fill=(50, 110, 50), width=4)
    for j in range(7):   # 松
        ang = -math.pi / 2 + (j - 3) * 0.45
        x2, y2 = cx + 95 * math.cos(ang), by - 120 + 70 * math.sin(ang)
        d.line([cx, by - 110, x2, y2], fill=(40, 100, 50), width=8)
        d.ellipse([x2 - 16, y2 - 10, x2 + 16, y2 + 10], fill=(40, 120, 60))
    d.rounded_rectangle([cx - 80, by - 70, cx + 80, by + 10], radius=14, fill=(215, 185, 120), outline=(160, 120, 60), width=4)
    for k in range(5):
        d.line([cx - 80, by - 60 + k * 16, cx + 80, by - 60 + k * 16], fill=(170, 135, 70), width=2)

def deco_kagami(d, t):
    cx, by, k = 918, 482, 0.62
    P = lambda x, y: (cx + x * k, by + y * k)
    E = lambda x0, y0, x1, y1: [cx + x0 * k, by + y0 * k, cx + x1 * k, by + y1 * k]
    d.polygon([P(-80, 0), P(80, 0), P(66, -40), P(-66, -40)], fill=(240, 240, 240), outline=(180, 180, 180))
    d.rectangle(E(-60, -44, 60, -36), fill=(200, 40, 40))
    d.ellipse(E(-75, -110, 75, -40), fill=(255, 255, 255), outline=(200, 200, 200), width=3)
    d.ellipse(E(-55, -160, 55, -95), fill=(255, 255, 255), outline=(200, 200, 200), width=3)
    d.ellipse(E(-26, -196, 26, -146), fill=(245, 150, 40))
    d.polygon([P(-4, -196), P(20, -214), P(10, -190)], fill=(60, 140, 60))

def _leaf(d, x, y, r, ang, kind):
    if kind == 'ginkgo':   # イチョウ（扇形）
        a0 = ang - 0.75; a1 = ang + 0.75
        pts = [(x, y)] + [(x + r * math.cos(a0 + (a1 - a0) * j / 10), y + r * math.sin(a0 + (a1 - a0) * j / 10)) for j in range(11)]
        d.polygon(pts, fill=(235, 185, 40), outline=(190, 140, 20))
        d.line([x, y, x - 0.5 * r * math.cos(ang), y - 0.5 * r * math.sin(ang)], fill=(150, 110, 30), width=4)
    else:                  # もみじ（5枚の先）
        pts = []
        for j in range(10):
            rr = r if j % 2 == 0 else r * 0.45
            a = ang + j * math.pi / 5
            pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
        d.polygon(pts, fill=(210, 65, 45), outline=(160, 40, 30))

def deco_leafgarland(d, t):
    # 上のひもにイチョウともみじが揺れる
    pts = [(x, 60 + 26 * math.sin(x / 160 + 0.6)) for x in range(-20, W + 40, 20)]
    d.line(pts, fill=(140, 95, 55), width=5)
    for i in range(12):
        x = 40 + i * 92; y = 60 + 26 * math.sin(x / 160 + 0.6)
        sw = math.sin(t * 2.0 + i) * 0.25
        _leaf(d, x, y + 22, 30, math.pi / 2 + sw, 'ginkgo' if i % 2 == 0 else 'maple')

def deco_imo(d, t):
    # 右上：ふたつに割った焼き芋から湯気
    cy = 410
    for sgn, cx in ((-1, 930), (1, 1000)):
        tip = (cx + sgn * 62, cy + sgn * 8)
        cut = cx - sgn * 18
        pts = [(cut, cy - 38), (cx + sgn * 22, cy - 36), tip, (cx + sgn * 22, cy + 34), (cut, cy + 36)]
        d.polygon(pts, fill=(150, 55, 95), outline=INK, width=6)
        d.ellipse([cut - 17, cy - 38, cut + 17, cy + 36], fill=(250, 205, 70), outline=INK, width=5)
    for j, ox in enumerate((945, 985)):
        k = (t * 0.7 + j * 0.5) % 1.0
        g = int(150 + 100 * k)
        pts = [(ox + math.sin(n * 0.6 + t * 3 + j) * (5 + n), cy - 50 - n * 10 - k * 50) for n in range(8)]
        d.line(pts, fill=(g, g, g), width=5, joint='curve')

_SNOW = {}
from PIL import ImageFilter
def _snowman_sprite():
    # 雪だるま（3倍で描いて縮小・陰影つき）
    if 'spr' in _SNOW: return _SNOW['spr']
    from PIL import ImageFilter
    K = 3; SW_, SH_ = 300 * K, 420 * K
    im = Image.new('RGBA', (SW_, SH_), (0, 0, 0, 0))
    def S(*v): return [x * K for x in v]
    # 地面の影
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse(S(40, 375, 260, 410), fill=(120, 150, 190, 90))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8 * K)))
    def ball(cx, cy, r):
        m = Image.new('L', im.size, 0); ImageDraw.Draw(m).ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=255)
        layer = Image.new('RGBA', im.size, (255, 255, 255, 255))
        # 右下だけうっすら青い影（三日月）
        sa = Image.new('L', im.size, 0); sd = ImageDraw.Draw(sa)
        sd.ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=150)
        sd.ellipse(S(cx - r * 1.12, cy - r * 1.15, cx + r * 0.78, cy + r * 0.72), fill=0)
        sa = sa.filter(ImageFilter.GaussianBlur(r * 0.22 * K))
        layer.paste((196, 214, 238, 255), (0, 0), sa)
        hi = Image.new('L', im.size, 0)
        ImageDraw.Draw(hi).ellipse(S(cx - r * 0.62, cy - r * 0.7, cx - r * 0.18, cy - r * 0.3), fill=255)
        layer.paste((255, 255, 255, 255), (0, 0), hi.filter(ImageFilter.GaussianBlur(r * 0.1 * K)))
        layer.putalpha(m)
        im.alpha_composite(layer)
        ImageDraw.Draw(im).ellipse(S(cx - r, cy - r, cx + r, cy + r), outline=(160, 185, 215), width=3 * K)
    d = ImageDraw.Draw(im)
    # 腕（枝）
    br = (110, 72, 45)
    for sg in (-1, 1):
        x0, y0 = 150 + sg * 80, 245
        x1, y1 = 150 + sg * 122, 196
        d.line(S(x0, y0, x1, y1), fill=br, width=7 * K)
        d.line(S(x0 + sg * 40, y0 - 22, x0 + sg * 52, y0 - 48), fill=br, width=5 * K)
        d.line(S(x1, y1, x1 + sg * 6, y1 - 22), fill=br, width=4 * K); d.line(S(x1, y1, x1 + sg * 22, y1 - 8), fill=br, width=4 * K)
    ball(150, 300, 95)
    ball(150, 165, 66)
    d = ImageDraw.Draw(im)
    # ボタン
    for yy in (262, 300, 338):
        d.ellipse(S(143, yy - 7, 157, yy + 7), fill=(45, 45, 55)); d.ellipse(S(146, yy - 5, 150, yy - 1), fill=(150, 150, 160))
    # ほっぺ
    ck = Image.new('RGBA', im.size, (0, 0, 0, 0)); cd = ImageDraw.Draw(ck)
    for ex in (-38, 38): cd.ellipse(S(150 + ex - 14, 178, 150 + ex + 14, 194), fill=(255, 150, 160, 150))
    im.alpha_composite(ck.filter(ImageFilter.GaussianBlur(4 * K))); d = ImageDraw.Draw(im)
    # 目
    for ex in (-22, 22):
        d.ellipse(S(150 + ex - 8, 146, 150 + ex + 8, 166), fill=(35, 35, 45))
        d.ellipse(S(150 + ex - 4, 149, 150 + ex, 154), fill=(255, 255, 255))
    # にんじん
    d.polygon(S(146, 170, 146, 186, 200, 182), fill=(245, 140, 40), outline=(200, 100, 30))
    for xx in (160, 175): d.line(S(xx, 173, xx, 180), fill=(200, 100, 30), width=2 * K)
    # 口（石炭の点）
    for k in range(5):
        a_ = math.pi * (0.25 + 0.125 * k)
        d.ellipse(S(150 + 26 * math.cos(a_) - 3.5, 186 + 14 * math.sin(a_) - 3.5, 150 + 26 * math.cos(a_) + 3.5, 186 + 14 * math.sin(a_) + 3.5), fill=(40, 40, 50))
    # マフラー
    RED_, RD2 = (210, 55, 60), (170, 35, 45)
    d.rounded_rectangle(S(92, 216, 208, 244), radius=14 * K, fill=RED_, outline=RD2, width=2 * K)
    d.polygon(S(168, 236, 196, 236, 202, 300, 172, 304), fill=RED_, outline=RD2)
    for yy in (252, 270, 288): d.line(S(170, yy, 199, yy - 1), fill=(240, 240, 240), width=4 * K)
    for k in range(5): d.line(S(174 + k * 6, 303, 173 + k * 6, 316), fill=RD2, width=3 * K)
    # ニット帽
    NAVY, CREAM = (40, 105, 160), (250, 244, 228)
    d.chord(S(96, 70, 204, 190), 180, 360, fill=NAVY, outline=(25, 70, 115), width=2 * K)
    d.line(S(104, 110, 196, 110), fill=CREAM, width=6 * K)
    d.rounded_rectangle(S(92, 122, 208, 144), radius=10 * K, fill=CREAM, outline=(200, 190, 165), width=2 * K)
    for xx in range(100, 204, 9): d.line(S(xx, 126, xx, 140), fill=(215, 205, 180), width=2 * K)
    for k in range(14):
        a_ = k * 2 * math.pi / 14
        d.ellipse(S(150 + 11 * math.cos(a_) - 10, 64 + 11 * math.sin(a_) - 10, 150 + 11 * math.cos(a_) + 10, 64 + 11 * math.sin(a_) + 10), fill=CREAM)
    d.ellipse(S(140, 54, 160, 74), fill=(255, 252, 240))
    spr = im.resize((int(SW_ / K * 0.95), int(SH_ / K * 0.95)), Image.LANCZOS)
    _SNOW['spr'] = spr
    return spr

def deco_snowman(d, t):
    spr = _snowman_sprite()
    ang = math.sin(t * 1.6) * 2.5
    r = spr.rotate(ang, resample=Image.BICUBIC, center=(spr.width / 2, spr.height))
    d._image.paste(r, (int(965 - spr.width / 2), int(525 - spr.height)), r)

def deco_kohaku(d, t):
    # 上の紅白幕（たて縞）＋金の房ひも
    sw = 54
    for i in range(0, W // sw + 1):
        d.rectangle([i * sw, 0, i * sw + sw, 66], fill=(205, 45, 50) if i % 2 == 0 else (255, 255, 255))
    d.rectangle([0, 0, W, 12], fill=(60, 45, 40))
    for k in range(4):                                    # ひものたるみ
        x0 = k * 270; x1 = x0 + 270
        pts = [(x0 + (x1 - x0) * j / 20, 66 + 26 * math.sin(math.pi * j / 20)) for j in range(21)]
        d.line(pts, fill=(212, 170, 60), width=8, joint='curve')
    for k in range(5):                                    # 房（ゆれる）
        x = k * 270; s = math.sin(t * 2.2 + k) * 6
        d.ellipse([x - 13, 58, x + 13, 84], fill=(212, 170, 60), outline=(160, 120, 40), width=3)
        d.polygon([(x - 10, 82), (x + 10, 82), (x + 14 + s, 136), (x - 14 + s, 136)], fill=(200, 45, 50))
        for j in range(-2, 3): d.line([x + j * 5, 90, x + j * 6 + s, 134], fill=(165, 30, 40), width=2)

_SHEEP = {}
def _sheep_sprite():
    # 干支の羊（オリジナル・3倍で描いて縮小）
    if 'spr' in _SHEEP: return _SHEEP['spr']
    K = 3; im = Image.new('RGBA', (240 * K, 220 * K), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    S = lambda *v: [x * K for x in v]
    WOOL, WL = (253, 250, 242), (190, 178, 160)
    for lx in (78, 112, 140, 170):                        # 足
        d.rounded_rectangle(S(lx - 9, 150, lx + 9, 196), radius=8 * K, fill=(90, 70, 60))
    puffs = [(120, 120, 62)] + [(120 + 70 * math.cos(a), 118 + 44 * math.sin(a), 30) for a in [i * 2 * math.pi / 11 for i in range(11)]]
    for (x, y, r) in puffs: d.ellipse(S(x - r, y - r, x + r, y + r), fill=WL)
    for (x, y, r) in puffs: d.ellipse(S(x - r + 4, y - r + 4, x + r - 4, y + r - 4), fill=WOOL)
    # 顔
    d.ellipse(S(18, 70, 96, 150), fill=(250, 225, 205), outline=(150, 110, 90), width=3 * K)
    d.ellipse(S(28, 48, 90, 92), fill=WOOL, outline=WL, width=3 * K)             # 前髪のもこもこ
    for sg, ex in ((-1, 22), (1, 92)):                                            # くるんとした角
        cx_, cy_ = ex, 92
        pts = [(cx_ + sg * (4 + j * 1.4) * math.cos(j * 0.5), cy_ + (4 + j * 1.4) * math.sin(j * 0.5)) for j in range(16)]
        d.line([(x * K, y * K) for x, y in pts], fill=(205, 160, 80), width=7 * K, joint='curve')
    for ex in (44, 72):
        d.ellipse(S(ex - 6, 102, ex + 6, 116), fill=(35, 35, 45)); d.ellipse(S(ex - 3, 104, ex, 108), fill=(255, 255, 255))
    ck = Image.new('RGBA', im.size, (0, 0, 0, 0)); cd = ImageDraw.Draw(ck)
    for ex in (34, 82): cd.ellipse(S(ex - 10, 118, ex + 10, 130), fill=(255, 140, 150, 160))
    im.alpha_composite(ck.filter(ImageFilter.GaussianBlur(3 * K))); d = ImageDraw.Draw(im)
    d.arc(S(48, 120, 58, 132), 0, 180, fill=(120, 70, 60), width=3 * K); d.arc(S(58, 120, 68, 132), 0, 180, fill=(120, 70, 60), width=3 * K)
    # 首の紅白ひもと金の鈴
    d.arc(S(30, 112, 100, 162), 20, 160, fill=(205, 45, 50), width=6 * K)
    d.ellipse(S(55, 150, 75, 170), fill=(230, 185, 60), outline=(160, 120, 40), width=2 * K)
    d.line(S(58, 162, 72, 162), fill=(160, 120, 40), width=2 * K)
    spr = im.resize((int(240 * 0.8), int(220 * 0.8)), Image.LANCZOS)
    _SHEEP['spr'] = spr
    return spr

def _cloud(d, cx, cy, s, fill, line):
    parts = [(-60, 0, 34), (-20, -18, 40), (28, -10, 36), (66, 4, 28), (0, 10, 34)]
    for (x, y, r) in parts: d.ellipse([cx + (x - r) * s, cy + (y - r) * s, cx + (x + r) * s, cy + (y + r) * s], fill=line)
    for (x, y, r) in parts: d.ellipse([cx + (x - r + 5) * s, cy + (y - r + 5) * s, cx + (x + r - 5) * s, cy + (y + r - 5) * s], fill=fill)

def deco_hinode(d, t):
    # 右上：初日の出がのぼり、光がゆっくり回る。金の雲に干支の羊
    cx, cy0 = 985, 250
    rise = ease(t / 1.8)
    cy = cy0 + 110 * (1 - rise)
    rr = 220 * rise
    for i in range(16):                                    # 光（背景にとけるうすい金色）
        a0 = t * 0.25 + i * 2 * math.pi / 16
        c = (255, 228, 178) if i % 2 == 0 else (255, 238, 205)
        d.polygon([(cx, cy), (cx + rr * math.cos(a0), cy + rr * math.sin(a0)), (cx + rr * math.cos(a0 + 0.17), cy + rr * math.sin(a0 + 0.17))], fill=c)
    r = 64
    d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=(250, 190, 150))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(225, 55, 50))
    _cloud(d, cx + 10 + math.sin(t * 0.8) * 8, cy0 + 60, 0.9, (248, 220, 140), (205, 155, 60))
    _cloud(d, 960 + math.sin(t * 0.8 + 2) * 8, 610, 1.0, (250, 230, 165), (205, 155, 60))
    spr = _sheep_sprite()
    hop = abs(math.sin(t * math.pi * 0.9)) * 10 if t > 1.5 else 0
    ap = ease((t - 1.0) / 0.6)
    if ap > 0:
        d._image.paste(spr, (int(965 - spr.width / 2), int(615 - spr.height - hop + 40 * (1 - ap))), spr)

DECO = dict(kohaku=deco_kohaku, hinode=deco_hinode, snowman=deco_snowman,leafgarland=deco_leafgarland, imo=deco_imo, holly=deco_holly, tree=deco_tree, snowground=deco_snowground,
            mizuhiki=deco_mizuhiki, kadomatsu=deco_kadomatsu, kagami=deco_kagami)


# ---------- クリスマスの夜（ランクアップ版） ----------
from PIL import ImageFilter
def _glow(r, col, k=0.55):
    g = Image.new('RGBA', (r * 4, r * 4), col + (0,)); gd = ImageDraw.Draw(g)
    gd.ellipse([r, r, r * 3, r * 3], fill=col + (int(255 * k),))
    return g.filter(ImageFilter.GaussianBlur(r * 0.6))

class Night:
    def __init__(self, seed=1):
        r = random.Random(seed)
        bg = Image.new('RGB', (W, H)); d = ImageDraw.Draw(bg)
        for y in range(0, H, 4):                          # 夜空のグラデーション
            k = y / H
            top, mid, bot = (10, 18, 48), (30, 48, 104), (70, 96, 160)
            c = tuple(int(top[i] + (mid[i] - top[i]) * min(1, k / 0.6) + (bot[i] - mid[i]) * max(0, (k - 0.6) / 0.4)) for i in range(3))
            d.rectangle([0, y, W, y + 4], fill=c)
        bg = bg.convert('RGBA')
        mg = _glow(110, (255, 240, 200), 0.35); bg.alpha_composite(mg, (850 - 220, 105 - 220))   # 月あかり
        d = ImageDraw.Draw(bg)
        d.ellipse([850 - 62, 105 - 62, 850 + 62, 105 + 62], fill=(255, 246, 214))
        for _ in range(4):
            x, y, rr = r.uniform(810, 880), r.uniform(75, 135), r.uniform(6, 12)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(240, 228, 192))
        self.stars = [(r.uniform(0, W), r.uniform(0, 1100), r.uniform(1.5, 4), r.uniform(0, 6.3)) for _ in range(90)]
        # 雪の町なみ（窓に灯り）
        town = Image.new('RGBA', (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(town)
        x = -20; self.windows = []
        while x < W:
            w = r.randint(110, 190); h = r.randint(170, 330); base = H - 150
            td.rectangle([x, base - h, x + w, base], fill=(22, 30, 66))
            td.polygon([(x - 14, base - h), (x + w / 2, base - h - r.randint(60, 110)), (x + w + 14, base - h)], fill=(22, 30, 66))
            td.polygon([(x - 14, base - h), (x + w / 2, base - h - 70), (x + w + 14, base - h), (x + w / 2, base - h - 48)], fill=(235, 242, 255))
            for wy in range(base - h + 30, base - 40, 70):
                for wx in range(x + 22, x + w - 30, 52):
                    if r.random() < 0.7: self.windows.append((wx, wy, r.uniform(0, 6.3)))
            x += w + r.randint(-10, 20)
        self.town = town
        self.bg = bg
        self.flakes = []
        for layer, (n, rad, sp, blur) in enumerate(((70, 3, 40, 1.2), (45, 6, 75, 0), (16, 11, 130, 2.5))):
            spr = _glow(rad, (255, 255, 255), 0.95) if blur else None
            for _ in range(n):
                self.flakes.append(dict(x=r.uniform(0, W), y=r.uniform(0, H), r=rad * r.uniform(0.7, 1.3), sp=sp * r.uniform(0.8, 1.2),
                                        ph=r.uniform(0, 6.3), sw=r.uniform(15, 40), spr=spr, layer=layer))
        self.bokeh = [(r.uniform(0, W), r.uniform(700, 1500), r.randint(26, 60), r.choice([(255, 200, 90), (255, 120, 110), (140, 200, 255), (255, 230, 160)]), r.uniform(0, 6.3))
                      for _ in range(14)]
        self.bokeh_spr = {(rr, c): _glow(rr, c, 0.28) for (_, _, rr, c, _) in self.bokeh}
        self.wglow = _glow(16, (255, 200, 110), 0.7)
        self.sglow = _glow(12, (255, 255, 255), 0.8)
        self.lglow = {c: _glow(18, c, 0.85) for c in ((255, 70, 70), (255, 210, 70), (90, 200, 120), (90, 160, 255))}

    def draw_back(self, im, t):
        im.alpha_composite(self.bg)
        d = ImageDraw.Draw(im)
        for (x, y, rr, ph) in self.stars:
            tw = (math.sin(t * 2.5 + ph) + 1) / 2
            r = rr * (0.4 + 0.6 * tw); c = int(170 + 85 * tw)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(c, c, 255))
        # サンタのソリが月の前を横切る（シルエット）
        k = (t - 0.3) / 5.0
        if 0 <= k <= 1:
            sx = -300 + (W + 560) * k; sy = 150 - math.sin(k * math.pi) * 30
            col = (252, 226, 160)
            for j in range(3):                                   # トナカイ
                rx = sx + 120 + j * 70; ry = sy - 10 + math.sin(t * 9 + j) * 6
                d.ellipse([rx - 26, ry - 12, rx + 26, ry + 12], fill=col)
                d.line([rx + 20, ry - 6, rx + 34, ry - 28], fill=col, width=7)
                d.line([rx + 32, ry - 28, rx + 26, ry - 44], fill=col, width=4); d.line([rx + 32, ry - 28, rx + 44, ry - 42], fill=col, width=4)
                for lx in (-16, 14):
                    d.line([rx + lx, ry + 8, rx + lx + 8 * math.sin(t * 12 + j + lx), ry + 30], fill=col, width=5)
            d.line([sx + 60, sy + 4, sx + 100, sy - 8], fill=col, width=4)
            d.polygon([(sx - 40, sy - 10), (sx + 60, sy - 10), (sx + 70, sy + 18), (sx - 30, sy + 22)], fill=col)
            d.line([sx - 46, sy + 30, sx + 80, sy + 26], fill=col, width=6)
            d.ellipse([sx - 14, sy - 52, sx + 22, sy - 12], fill=col)
            d.polygon([(sx - 40, sy - 30), (sx - 10, sy - 60), (sx - 4, sy - 12)], fill=col)   # プレゼント袋
            for q in range(10):                                  # キラキラの軌跡
                qx = sx - 60 - q * 38; qy = sy + 20 + math.sin(q + t * 6) * 10
                a = 1 - q / 10
                rr = 6 * a + 2
                d.ellipse([qx - rr, qy - rr, qx + rr, qy + rr], fill=(255, int(220 + 30 * a), int(140 + 100 * a)))
        for (x, y, rr, c, ph) in self.bokeh:                     # ぼけた街の灯り
            y2 = y + math.sin(t * 0.6 + ph) * 20
            im.alpha_composite(self.bokeh_spr[(rr, c)], (int(x - rr * 2), int(y2 - rr * 2)))
        im.alpha_composite(self.town)
        for (wx, wy, ph) in self.windows:
            im.alpha_composite(self.wglow, (int(wx + 8 - 32), int(wy + 12 - 32)))
        d = ImageDraw.Draw(im)
        for (wx, wy, ph) in self.windows:
            on = 0.75 + 0.25 * math.sin(t * 1.3 + ph)
            d.rectangle([wx, wy, wx + 18, wy + 26], fill=(255, int(200 * on + 30), int(100 * on)))

    def draw_snow(self, im, t, layers):
        d = ImageDraw.Draw(im)
        for f in self.flakes:
            if f['layer'] not in layers: continue
            y = (f['y'] + t * f['sp']) % (H + 60) - 30
            x = f['x'] + math.sin(t * 1.1 + f['ph']) * f['sw']
            if f['spr'] is not None:
                rr = int(f['r'])
                im.alpha_composite(f['spr'] if rr == int(f['spr'].width / 4) else f['spr'], (int(x - f['spr'].width / 2), int(y - f['spr'].height / 2)))
            else:
                r = f['r']; d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255))

    def draw_ground(self, im, t):
        d = ImageDraw.Draw(im)
        for i in range(-1, 9):
            x = i * 150
            d.ellipse([x - 40, H - 150 + (i % 2) * 24, x + 200, H + 100], fill=(246, 250, 255))
        # 雪の上のプレゼント
        for j, (gx, gw, gh, c, rib) in enumerate(((70, 120, 96, (205, 45, 55), (250, 210, 80)), (200, 92, 120, (40, 120, 80), (250, 250, 250)),
                                                  (305, 104, 80, (60, 110, 200), (250, 210, 80)))):
            by = H - 70 - j % 2 * 6
            hop = max(0, math.sin((t * 1.6 + j * 0.7) * math.pi)) * 6 if t > 9 else 0
            y0 = by - gh - hop
            d.rounded_rectangle([gx, y0, gx + gw, by - hop], radius=8, fill=c, outline=(30, 30, 40), width=5)
            d.rectangle([gx + gw / 2 - 9, y0, gx + gw / 2 + 9, by - hop], fill=rib)
            d.ellipse([gx + gw / 2 - 34, y0 - 26, gx + gw / 2 - 2, y0 + 4], outline=rib, width=8)
            d.ellipse([gx + gw / 2 + 2, y0 - 26, gx + gw / 2 + 34, y0 + 4], outline=rib, width=8)

    def lights(self, im, t, y0=0):
        # 上にきらめく電飾ガーランド
        d = ImageDraw.Draw(im)
        pts = [(x, y0 + 40 + 34 * abs(math.sin(x / 270 * math.pi))) for x in range(-20, W + 40, 12)]
        d.line(pts, fill=(30, 60, 40), width=5)
        cols = list(self.lglow.keys())
        for i in range(19):
            x = 20 + i * 57; y = y0 + 40 + 34 * abs(math.sin(x / 270 * math.pi)) + 14
            c = cols[i % 4]
            on = (math.sin(t * 4 + i * 1.7) + 1) / 2
            if on > 0.35: im.alpha_composite(self.lglow[c], (int(x - 36), int(y - 36)))
            d = ImageDraw.Draw(im)
            k = 0.55 + 0.45 * on
            d.ellipse([x - 10, y - 14, x + 10, y + 14], fill=tuple(int(v * k + 255 * (1 - k) * 0.2) for v in c))
            d.rectangle([x - 6, y - 20, x + 6, y - 12], fill=(60, 60, 60))

    def burst(self, im, cx, cy, k):
        # 日付に丸がつく時のキラキラ
        if not (0 < k < 1): return
        d = ImageDraw.Draw(im)
        for i in range(10):
            a = i * 2 * math.pi / 10 + 0.3
            rr = 40 + 70 * ease(k)
            x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
            s = 12 * (1 - k)
            c = (255, 210, 70) if i % 2 else (255, 255, 255)
            pts = [(x + (s if j % 2 == 0 else s * 0.4) * math.cos(-math.pi / 2 + j * math.pi / 4),
                    y + (s if j % 2 == 0 else s * 0.4) * math.sin(-math.pi / 2 + j * math.pi / 4)) for j in range(8)]
            d.polygon(pts, fill=c)

# ---------- セルン君 ----------
KUN = Image.open(os.path.join(A, 'kun2.png')).convert('RGBA')
EYES = [(332, 392, 398, 442), (482, 392, 538, 440)]
MOUTH = (340, 498, 562, 628)
KCX, KCY = 420, 500

def kun(im, cx, cy, s, mo, blink, t, costume=None):
    spr = KUN.copy(); dd = ImageDraw.Draw(spr)
    if blink:
        for (x0, y0, x1, y1) in EYES:
            spr.paste((0, 0, 0, 0), (x0, y0, x1, y1))
            ym = (y0 + y1) // 2
            dd.line([x0 + 6, ym, x1 - 6, ym], fill=INK + (255,), width=12)
    if mo > 0:
        m = spr.crop(MOUTH); spr.paste((0, 0, 0, 0), MOUTH)
        mw, mh = m.size
        m2 = m.resize((mw, max(1, int(mh * (1.0 - 0.42 * mo)))), Image.LANCZOS)
        spr.alpha_composite(m2, (MOUTH[0], MOUTH[1] + (mh - m2.height) // 2))
    # 体の中を白く塗って背景の飾りが透けないようにする
    body = Image.new('RGBA', spr.size, (0, 0, 0, 0)); bd = ImageDraw.Draw(body)
    bd.rounded_rectangle([238, 290, 600, 690], radius=80, fill=(255, 255, 255, 255))
    bd.polygon([(20, 60), (760, 20), (760, 240), (40, 290)], fill=(255, 255, 255, 255))
    body.alpha_composite(spr); spr = body
    PAD = 240
    if costume:
        big = Image.new('RGBA', (spr.width + 220, spr.height + PAD), (0, 0, 0, 0))
        big.alpha_composite(spr, (0, PAD)); spr = big
        costume_draw(ImageDraw.Draw(spr), costume, t, PAD)
    else:
        PAD = 0
    spr = spr.resize((int(spr.width * s), int(spr.height * s)), Image.LANCZOS)
    ox, oy = int(cx - KCX * s), int(cy - (KCY + PAD) * s)
    oy_body = oy + int(PAD * s)
    im.paste(spr, (ox, oy), spr)
    d = ImageDraw.Draw(im)
    for mx, ph in (() if costume in ('mochi', 'kuri', 'hitsuji') else ((300, 0.0),) if costume in ('santa', 'knit') else ((300, 0.0), (510, 1.7))):
        for j in range(2):
            k = ((t * 0.9 + ph * 0.3 + j * 0.5) % 1.0)
            pts = [(ox + mx * s + math.sin(n * 0.55 + t * 3 + ph) * (6 + n * 1.3), oy_body + 40 * s - n * 9 - k * 60) for n in range(8)]
            g = int(150 + 100 * k)
            d.line(pts, fill=(g, g, g), width=6, joint='curve')


def costume_draw(d, kind, t, P):
    RED_, WHITE_, LW = (210, 40, 45), (255, 255, 255), 10
    if kind == 'santa':
        sw = math.sin(t * 2.2) * 14
        base = [(360, P + 42), (660, P + 20)]               # 網の右上にななめにのせる
        apex = (580 + sw, P - 190)
        tip = (720 + sw * 1.4, P - 130)
        d.polygon([base[0], base[1], tip, apex], fill=RED_, outline=INK, width=LW)
        d.rounded_rectangle([335, P - 2, 685, P + 64], radius=30, fill=WHITE_, outline=INK, width=LW)
        r = 36
        d.ellipse([tip[0] - r, tip[1] - r, tip[0] + r, tip[1] + r], fill=WHITE_, outline=INK, width=LW)
    elif kind == 'knit':
        # 網の上にニット帽（ぼんぼん付き）
        NAVY, CREAM = (40, 105, 160), (250, 244, 228)
        sw = math.sin(t * 2.2) * 8
        d.chord([355, P - 160, 675, P + 180], 180, 360, fill=NAVY, outline=INK, width=LW)
        for k, yy in enumerate((P - 95, P - 45)):
            d.line([410 - k * 30, yy, 620 + k * 30, yy], fill=CREAM, width=12)
        d.rounded_rectangle([335, P - 6, 695, P + 64], radius=24, fill=CREAM, outline=INK, width=LW)
        for x in range(360, 680, 30):
            d.line([x, P + 6, x, P + 52], fill=(205, 195, 170), width=5)
        r = 40
        cx, cy = 515 + sw, P - 170
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CREAM, outline=INK, width=LW)
    elif kind == 'kuri':
        # 網の上で栗が焼けて、順番にぴょんと跳ねる
        for i, (mx, ph) in enumerate(((170, 0.0), (360, 0.9), (550, 1.8))):
            base_y = P + 78 - (mx - 40) * 0.05
            cyc = ((t + ph) % 2.7) / 2.7
            jump = math.sin(cyc / 0.25 * math.pi) * 60 if cyc < 0.25 else 0
            y = base_y - jump
            body = [(mx - 70, y), (mx + 70, y), (mx + 60, y - 58), (mx, y - 104), (mx - 60, y - 58)]
            d.polygon(body, fill=(130, 75, 40), outline=INK, width=8)
            d.chord([mx - 72, y - 40, mx + 72, y + 30], 0, 180, fill=(225, 195, 140), outline=INK, width=8)
            d.line([mx - 20, y - 70, mx - 6, y - 82], fill=(185, 130, 85), width=6)   # つや
    elif kind == 'hitsuji':
        # 干支の羊：網の上にもこもこの羊毛ぼうし＋くるんとした角（ゆらゆら）
        WOOL, WL = (253, 250, 242), (150, 140, 125)
        sw = math.sin(t * 2.0) * 6
        puffs = [(515 + sw, P - 70, 92)] + [(515 + sw * (0.6 + 0.4 * abs(math.cos(a))) + 175 * math.cos(a), P - 40 + 80 * math.sin(a), 52)
                                             for a in [math.pi + i * math.pi / 6 for i in range(7)]]
        for (x, y, r) in puffs: d.ellipse([x - r, y - r, x + r, y + r], fill=INK)
        for (x, y, r) in puffs: d.ellipse([x - r + LW, y - r + LW, x + r - LW, y + r - LW], fill=WOOL)
        for (x, y, r) in puffs[1:]: d.arc([x - r * 0.5, y - r * 0.4, x + r * 0.5, y + r * 0.5], 200, 330, fill=WL, width=5)
        for sg, ex in ((-1, 340), (1, 690)):
            pts = [(ex + sg * (8 + j * 3.2) * math.cos(j * 0.48 + 1.2), P + 10 + (8 + j * 3.2) * math.sin(j * 0.48 + 1.2)) for j in range(17)]
            d.line(pts, fill=INK, width=30, joint='curve'); d.line(pts, fill=(215, 170, 90), width=14, joint='curve')
    elif kind == 'mochi':
        # 網の上でお餅が焼けてぷくーっとふくらむ
        for i, (mx, ph) in enumerate(((190, 0.0), (520, 1.3))):
            base_y = P + 30 - (mx - 40) * 0.03
            d.rounded_rectangle([mx - 70, base_y - 64, mx + 70, base_y + 6], radius=16, fill=WHITE_, outline=INK, width=9)
            d.line([mx - 50, base_y - 10, mx + 50, base_y - 10], fill=(225, 190, 120), width=6)   # 焼き目
            cyc = ((t + ph) % 2.6) / 2.6
            r = 6 + 44 * ease(cyc / 0.75) if cyc < 0.85 else 0
            if r > 0:
                bx, by = mx + 14, base_y - 64 - r * 0.7
                d.ellipse([bx - r, by - r * 0.9, bx + r, by + r * 0.9], fill=WHITE_, outline=INK, width=8)
                d.rectangle([bx - r * 0.6, base_y - 70, bx + r * 0.6, base_y - 58], fill=WHITE_)

def bubble(d, cx, cy, w, h, tail_x, tail_y, sc):
    if sc <= 0.01: return
    w, h = w * sc, h * sc
    rx = cx + w / 2
    d.polygon([(rx - 20, cy - 28 * sc), (rx - 20, cy + 28 * sc), (tail_x, tail_y)], fill=INK)
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=int(50 * sc), fill=BG, outline=INK, width=8)
    d.polygon([(rx - 12, cy - 18 * sc), (rx - 12, cy + 18 * sc), (tail_x - 14, tail_y - 2)], fill=BG)


D = dt.date
def iso(x): return D.fromisoformat(x)

CELLS = {}
def calendar(d, top, start, end, shown, opens, final, accent, compact, holis):
    cw = 132
    g0 = start - dt.timedelta(days=(start.weekday() + 1) % 7)          # 直前の日曜
    g1 = end + dt.timedelta(days=(5 - end.weekday()) % 7)              # 直後の土曜
    rows = ((g1 - g0).days + 1) // 7
    ch = (92 if rows <= 5 else 80) if not compact else (80 if rows <= 5 else 70)
    x0 = (W - cw * 7) / 2
    d.rounded_rectangle([x0 - 16, top - 16, x0 + cw * 7 + 16, top + 90 + (rows - 1) * ch + 60], radius=28, fill=BG)
    for i, w in enumerate(WK_SUN):
        ctext(d, top, w, font(38), RED if i == 0 else BLUE if i == 6 else INK, x0 + cw * i + cw / 2)
    cross = start.month != end.month
    cur = g0
    while cur <= g1:
        idx = (cur - g0).days
        col, row = idx % 7, idx // 7
        cx, cy = x0 + cw * col + cw / 2, top + 90 + row * ch
        CELLS[cur] = (cx, cy + 4)
        if start <= cur <= end:
            col_ = RED if col == 0 or cur in holis else BLUE if col == 6 else INK
            if cur in shown:
                r = 46 * pop(shown[cur])
                d.ellipse([cx - r, cy - r + 4, cx + r, cy + r + 4], fill=RED); col_ = BG
            if cross and (cur.day == 1 or cur == start):
                ctext(d, cy - 24, f'{cur.month}/{cur.day}', font(36), col_, cx)
            else:
                ctext(d, cy - 30, str(cur.day), font(46), col_, cx)
            if cur in opens and final > 0:
                d.ellipse([cx - 42, cy - 38, cx + 42, cy + 46], outline=accent, width=5)
        cur += dt.timedelta(days=1)
    return top + 90 + (rows - 1) * ch + 60

# ---------- BGM（自作・著作権フリー） ----------
def make_bgm(path, sec=SEC, seed=0, style=None):
    import numpy as np, wave
    sr = 44100
    n = int(sr * sec)
    out = np.zeros(n)
    bpm = 112; beat = 60 / bpm
    prog = [[60, 64, 67], [57, 60, 64], [65, 69, 72], [67, 71, 74]]   # C Am F G
    mel_pat = [[0, 2, 1, 2], [2, 1, 0, 1], [0, 1, 2, 3], [2, 1, 2, 0]]
    if style == 'autumn':
        return _bgm_autumn(path, sec, seed)
    if style == 'xmas':
        return _bgm_xmas(path, sec, seed)
    if style == 'koto':
        return _bgm_koto(path, sec, seed)
    rng = np.random.default_rng(seed)
    def tone(f, dur, amp, kind='bell'):
        t = np.arange(int(sr * dur)) / sr
        if kind == 'bell':
            w = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2 * t) + 0.12 * np.sin(2 * np.pi * f * 3.01 * t)
            env = np.exp(-t * 4.5)
        else:
            w = np.sin(2 * np.pi * f * t); env = np.exp(-t * 2.0)
        att = np.minimum(1, t / 0.008)
        return amp * w * env * att
    def add(sig, at):
        i = int(at * sr); j = min(n, i + len(sig))
        if i < n: out[i:j] += sig[:j - i]
    mf = lambda m: 440 * 2 ** ((m - 69) / 12)
    bar = beat * 4; t = 0.0; b = 0
    while t < sec:
        ch = prog[b % 4]
        add(tone(mf(ch[0] - 24), bar, 0.30, 'pad'), t)                    # ベース
        for k in range(4):                                               # 和音の刻み
            for m in ch: add(tone(mf(m - 12), beat * 0.9, 0.07, 'pad'), t + k * beat + beat / 2)
        pat = mel_pat[b % 4]
        for k in range(8):                                               # メロディ（8分）
            if rng.random() < 0.82:
                m = ch[pat[k % 4] % 3] + (12 if pat[k % 4] == 3 else 0) + 12
                add(tone(mf(m), beat * 0.7, 0.16), t + k * beat / 2)
        t += bar; b += 1
    fade = np.minimum(1, np.minimum(np.arange(n) / (sr * 0.5), (n - np.arange(n)) / (sr * 1.2)))
    out = out * fade
    out = out / max(1e-9, np.abs(out).max()) * 0.5
    pcm = (out * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

def _bgm_autumn(path, sec, seed):
    # 晩秋：ゆったりしたマリンバ＋ウッドベース＋シェイカー（F→Dm→B♭→C）
    import numpy as np, wave
    sr = 44100; n = int(sr * sec); out = np.zeros(n)
    beat = 60 / 92
    prog = [[65, 69, 72], [62, 65, 69], [58, 62, 65], [60, 64, 67]]
    mel = [[2, 1, 0, None, 1, 2, 3, None], [2, None, 1, 0, 1, None, 0, None],
           [1, 2, 3, None, 2, 1, None, 0], [0, 1, 2, None, 3, None, 2, None]]
    mf = lambda m: 440 * 2 ** ((m - 69) / 12)
    def add(sig, at):
        i = int(at * sr); j = min(n, i + len(sig))
        if i < n: out[i:j] += sig[:j - i]
    def marimba(f, dur, amp):
        t = np.arange(int(sr * dur)) / sr
        w = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 30)
        return amp * w * np.exp(-t * 6) * np.minimum(1, t / 0.004)
    def bass(f, dur, amp):
        t = np.arange(int(sr * dur)) / sr
        w = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2 * t)
        return amp * w * np.exp(-t * 3.5) * np.minimum(1, t / 0.01)
    rng = np.random.default_rng(seed)
    def shaker(amp):
        t = np.arange(int(sr * 0.06)) / sr
        return amp * rng.standard_normal(len(t)) * np.exp(-t * 70)
    bar = beat * 4; t = 0.0; b = 0
    while t < sec:
        ch = prog[b % 4]
        add(bass(mf(ch[0] - 24), beat * 1.8, 0.35), t)
        add(bass(mf(ch[2] - 24), beat * 1.8, 0.28), t + beat * 2)
        for k in (1, 3):
            for m in ch: add(marimba(mf(m - 12), beat, 0.05), t + k * beat)
        for k in range(8):
            sw = 0.06 if k % 2 else 0.0                                       # 少しはねる
            add(shaker(0.025 if k % 2 else 0.04), t + k * beat / 2 + sw * beat)
            idx = mel[b % 4][k]
            if idx is not None:
                m = ch[idx % 3] + (12 if idx == 3 else 0) + 12
                add(marimba(mf(m), beat * 0.9, 0.17), t + k * beat / 2 + sw * beat)
        t += bar; b += 1
    fade = np.minimum(1, np.minimum(np.arange(n) / (sr * 0.5), (n - np.arange(n)) / (sr * 1.2)))
    out = out * fade
    out = out / max(1e-9, np.abs(out).max()) * 0.5
    pcm = (out * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

def _bgm_xmas(path, sec, seed):
    # クリスマス：ジングルベル（1857年・パブリックドメイン）をチェレスタ＋鈴＋ベースで
    import numpy as np, wave
    sr = 44100; n = int(sr * sec); out = np.zeros(n)
    beat = 60 / 128
    E, G, C, D, F = 76, 79, 72, 74, 77
    mel = [(E,1),(E,1),(E,2),(E,1),(E,1),(E,2),(E,1),(G,1),(C,1.5),(D,.5),(E,4),
           (F,1),(F,1),(F,1.5),(F,.5),(F,1),(E,1),(E,1),(E,.5),(E,.5),(E,1),(D,1),(D,1),(E,1),(D,2),(G,2),
           (E,1),(E,1),(E,2),(E,1),(E,1),(E,2),(E,1),(G,1),(C,1.5),(D,.5),(E,4),
           (F,1),(F,1),(F,1.5),(F,.5),(F,1),(E,1),(E,1),(E,.5),(E,.5),(G,1),(G,1),(F,1),(D,1),(C,4)]
    chords = [48, 48, 48, 48, 53, 48, 43, 43, 48, 48, 48, 48, 53, 48, 43, 48]    # C C C C F C G G ...
    triad = {48: [60, 64, 67], 53: [60, 65, 69], 43: [59, 62, 67]}
    mf = lambda m: 440 * 2 ** ((m - 69) / 12)
    def add(sig, at):
        i = int(at * sr); j = min(n, i + len(sig))
        if 0 <= i < n: out[i:j] += sig[:j - i]
    def celesta(f, dur, amp):
        t = np.arange(int(sr * max(dur, 0.25) * 1.6)) / sr
        w = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 6) + 0.2 * np.sin(2 * np.pi * f * 4.2 * t) * np.exp(-t * 14)
        return amp * w * np.exp(-t * 3.2) * np.minimum(1, t / 0.003)
    def pad(f, dur, amp):
        t = np.arange(int(sr * dur)) / sr
        w = sum(np.sin(2 * np.pi * f * (1 + dt_) * t) for dt_ in (-0.003, 0, 0.003)) / 3
        env = np.minimum(1, t / 0.15) * np.minimum(1, (dur - t) / 0.2)
        return amp * w * env
    def bass(f, dur, amp):
        t = np.arange(int(sr * dur)) / sr
        return amp * (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 2 * t)) * np.exp(-t * 3) * np.minimum(1, t / 0.01)
    rng = np.random.default_rng(seed)
    def bells(amp):                                     # 鈴（シャンシャン）
        t = np.arange(int(sr * 0.12)) / sr
        noise = rng.standard_normal(len(t))
        hp = np.diff(np.concatenate([[0], noise]))
        ring = sum(np.sin(2 * np.pi * f * t) for f in (5200, 6400, 7900)) * 0.3
        return amp * (hp * 0.6 + ring) * np.exp(-t * 35)
    t0 = 0.0
    for (m, l) in mel:
        add(celesta(mf(m), l * beat, 0.22), t0)
        add(celesta(mf(m - 12), l * beat, 0.07), t0 + 0.01)
        t0 += l * beat
    bar = beat * 4
    for b, root in enumerate(chords):
        tb = b * bar
        add(bass(mf(root - 12), beat * 1.9, 0.33), tb); add(bass(mf(root - 5), beat * 1.9, 0.26), tb + beat * 2)
        for m in triad[root]: add(pad(mf(m), bar, 0.035), tb)
        for k in range(8):
            add(bells(0.05 if k % 2 == 0 else 0.03), tb + k * beat / 2)
    fade = np.minimum(1, np.minimum(np.arange(n) / (sr * 0.3), (n - np.arange(n)) / (sr * 1.5)))
    out = out * fade
    # 軽いリバーブ
    rev = out.copy()
    for dl, g in ((0.073, 0.25), (0.131, 0.18), (0.197, 0.12)):
        k = int(dl * sr); rev[k:] += out[:-k] * g
    out = rev / max(1e-9, np.abs(rev).max()) * 0.5
    pcm = (out * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

def _bgm_koto(path, sec, seed):
    # お正月：琴（倍音合成）＋太鼓＋鈴。D の陽音階（レミソラシ）で自作メロディ
    import numpy as np, wave
    sr = 44100; n = int(sr * sec); out = np.zeros(n)
    beat = 60 / 96
    mf = lambda m: 440 * 2 ** ((m - 69) / 12)
    def add(sig, at):
        i = int(at * sr); j = min(n, i + len(sig))
        if 0 <= i < n: out[i:j] += sig[:j - i]
    rng = np.random.default_rng(seed)
    def koto(f, dur, amp):
        t = np.arange(int(sr * max(dur, 0.4) * 2.2)) / sr
        bend = 1 + 0.012 * np.exp(-t * 40)                 # 弾いた瞬間だけ少し高い（琴らしさ）
        ph = 2 * np.pi * f * np.cumsum(bend) / sr
        w = sum(a * np.sin(k * ph) * np.exp(-t * (2.2 + k * 1.6)) for k, a in ((1, 1.0), (2, 0.55), (3, 0.35), (4, 0.18), (5, 0.1), (7, 0.05)))
        click = rng.standard_normal(len(t)) * np.exp(-t * 400) * 0.25
        return amp * (w + click) * np.minimum(1, t / 0.002)
    def taiko(amp):
        t = np.arange(int(sr * 0.5)) / sr
        f = 70 + 50 * np.exp(-t * 18)
        return amp * (np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 7) + rng.standard_normal(len(t)) * np.exp(-t * 60) * 0.2)
    def suzu(amp):
        t = np.arange(int(sr * 0.25)) / sr
        return amp * sum(np.sin(2 * np.pi * f * t) for f in (4200, 5600, 6900)) * np.exp(-t * 16) / 3
    D4, E4, G4, A4, B4, D5, E5 = 62, 64, 67, 69, 71, 74, 76
    _ = None
    bars = [[A4, _, B4, A4, G4, _, E4, _], [G4, A4, D5, _, B4, A4, _, _],
            [E5, D5, B4, _, A4, B4, A4, G4], [E4, _, G4, _, A4, _, _, _],
            [A4, _, B4, D5, E5, _, D5, B4], [A4, G4, E4, G4, D4, _, _, _]]
    roots = [50, 55, 52, 57, 50, 50]                      # D G E A D D
    bar = beat * 4
    for b, notes in enumerate(bars):
        tb = b * bar
        for k, m in enumerate(notes):
            if m is not None: add(koto(mf(m), beat * 0.5, 0.2), tb + k * beat / 2)
        r = roots[b]
        for k, m in enumerate((r, r + 7, r + 12, r + 7)):  # 低い弦のアルペジオ
            add(koto(mf(m - 12), beat, 0.09), tb + k * beat)
        add(taiko(0.35), tb)
        if b % 2 == 1: add(taiko(0.22), tb + beat * 3); add(taiko(0.22), tb + beat * 3.5)
    for k in range(6): add(suzu(0.06), 0.05 + k * 0.07)   # はじまりの鈴
    for k in range(8): add(suzu(0.05), 5 * bar + beat * 1.5 + k * 0.08)
    fade = np.minimum(1, np.minimum(np.arange(n) / (sr * 0.2), (n - np.arange(n)) / (sr * 1.5)))
    out = out * fade
    rev = out.copy()
    for dl, g in ((0.061, 0.28), (0.113, 0.2), (0.179, 0.14), (0.251, 0.08)):
        k = int(dl * sr); rev[k:] += out[:-k] * g
    out = rev / max(1e-9, np.abs(rev).max()) * 0.5
    pcm = (out * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())

def render(cfg, out):
    start, end = iso(cfg['start']), iso(cfg['end'])
    mode = cfg.get('mode', 'month')                      # month=1日〜末 / week=第3週〜翌月第2週
    th = THEMES[(start.month if mode == 'month' else start.month, 'announce' if mode == 'month' else 'reminder')]
    closed = sorted(iso(x) for x in cfg['closed'] if start <= iso(x) <= end)
    opens = {iso(o['date']): o['text'] for o in cfg.get('open_notes', [])}
    holis = set(iso(x) for x in cfg.get('holidays', []))
    finals = list(opens.values()) + cfg.get('finals', [])
    banner = cfg.get('banner', [])
    compact = bool(banner)
    fx = FX(th['fx'], th['cols'], seed=start.toordinal())
    logo = Image.open(os.path.join(A, 'logo_line.png')).convert('RGBA')
    logo = logo.resize((int(logo.width * 290 / logo.height), 290), Image.LANCZOS)
    cross = start.month != end.month
    def lab(x):
        w = WK[x.weekday()]
        return f'{x.month}/{x.day}({w})' if cross else f'{x.day}日({w})'
    if mode == 'month':
        title, sub = f'{start.month}月の店休日', 'のお知らせ'
    else:
        title, sub = f'{start.month}/{start.day}〜{end.month}/{end.day}', 'のお休み'
    intro = cfg.get('intro', 'お休みはこの日！')

    n = len(closed)
    T_DATES = 2.6
    STEP = min(1.25, 7.2 / max(n, 1))
    T_END = T_DATES + STEP * n
    USE_Y[0] = bool(th.get('yusei'))
    NIGHT = Night(start.toordinal()) if th.get('night') else None
    BGIMG = None
    if th.get('bg'):
        BGIMG = Image.new('RGB', (W, H), BG); bg_grad(BGIMG, *th['bg'])
    tmp = tempfile.mkdtemp()
    for fi in range(FPS * SEC):
        t = fi / FPS
        if NIGHT:
            im = Image.new('RGBA', (W, H), (0, 0, 0, 255))
            NIGHT.draw_back(im, t); NIGHT.draw_snow(im, t, {0, 1}); NIGHT.draw_ground(im, t)
            ha = ease(t / 0.5)
            card = Image.new('RGBA', (W, H), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([56, 200 + 14, W - 56, 690 + 14], radius=44, fill=(0, 0, 20, int(90 * ha)))
            card = card.filter(ImageFilter.GaussianBlur(14)); cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([56, 196, W - 56, 688], radius=44, fill=(255, 255, 255, int(246 * ha)))
            im.alpha_composite(card)
            NIGHT.lights(im, t)
            d = ImageDraw.Draw(im)
        else:
            im = BGIMG.copy() if BGIMG else Image.new('RGB', (W, H), BG)
            d = ImageDraw.Draw(im)
            for dk in th.get('deco', []):
                if dk != 'snowground': DECO[dk](d, t)
            fx.draw(im, t)
            d = ImageDraw.Draw(im)
            if 'snowground' in th.get('deco', []): deco_snowground(d, t)
        a = ease(t / 0.5)
        im.paste(logo, (70, int(200 - 40 * (1 - a))), logo)
        ctext(d, 300, 'ヤキニク セルン', font(64), INK, W / 2 + 70)
        k = pop((t - 0.3) / 0.6)
        if k > 0:
            ctext(d, 470, title, font(int((96 if mode == 'month' else 84) * min(k, 1.2))))
            ctext(d, 600, sub, font(int(54 * min(k, 1.2)), False))
            lw = int(260 * ease((t - 0.6) / 0.5))
            d.line([W / 2 - lw, 680, W / 2 + lw, 680], fill=th['accent'], width=6)
            if th.get('greet') and t > 0.9:
                ctext(d, 418, th['greet'], font(34), th['accent'])
        shown = {}
        for i, x in enumerate(closed):
            st = T_DATES + STEP * i + 0.4
            if t >= st: shown[x] = min(1, (t - st) / 0.35)
        ca = ease((t - 1.2) / 0.6)
        bottom = 1240
        if ca > 0:
            final = ease((t - T_END - 0.3) / 0.5)
            bottom = calendar(d, 710 + int(60 * (1 - ca)), start, end, shown, opens, final, th['accent'], compact, holis)
            if NIGHT:
                for i, x in enumerate(closed):
                    st = T_DATES + STEP * i + 0.4
                    NIGHT.burst(im, *CELLS[x], (t - st) / 0.8)
                d = ImageDraw.Draw(im)
        ky = (1745 if th.get('costume') in ('knit', 'hitsuji') else 1700 if th.get('costume') == 'santa' else 1650) if compact else 1620
        enter = ease((t - 0.8) / 0.7)
        kx = W - 200 + int(500 * (1 - enter))
        talking = T_DATES <= t < T_END or (T_END + 0.6 <= t < T_END + 2.4)
        mo = (math.sin(t * 2 * math.pi * 5) + 1) / 2 if talking else 0
        hop = abs(math.sin(t * math.pi * 2.4)) * 18 if talking else math.sin(t * 2) * 6
        kun(im, kx, ky - hop, 0.5, mo, (t % 3.1) < 0.12, t, th.get('costume'))
        d = ImageDraw.Draw(im)
        bx, by = 335, 1560
        tail = (kx - 140, ky + 10 - hop)
        if 1.4 < t < T_DATES:
            sc = pop((t - 1.4) / 0.3)
            bubble(d, bx, by, 560, 170, *tail, sc)
            if sc > 0.6: ctext(d, by - 42, intro, font(52 if len(intro) > 8 else 56), INK, bx)
        elif T_DATES <= t < T_END and n:
            i = int((t - T_DATES) // STEP)
            sc = pop(((t - T_DATES) - STEP * i) / 0.3)
            bubble(d, bx, by, 560, 190, *tail, sc)
            if sc > 0.6: ctext(d, by - 62, lab(closed[i]), font(92 if not cross else 84), RED, bx)
        elif t >= T_END + 0.4:
            lt = t - T_END - 0.4
            fl = finals or ['ご来店\nお待ちしてます！']
            seg = (SEC - T_END - 0.6) / len(fl)
            j = min(int(lt // seg), len(fl) - 1)
            sc = pop((lt - seg * j) / 0.3)
            bubble(d, bx, by, 600, 230, *tail, sc)
            if sc > 0.6:
                l1, _, l2 = fl[j].partition('\n')
                ctext(d, by - 82, l1, font(50), INK, bx); ctext(d, by - 12, l2, font(50), th['accent'], bx)
        fa = ease((t - T_END - 0.6) / 0.5)
        if fa > 0:
            yy = bottom + 6 + int(30 * (1 - fa))
            if banner:
                bh = 132 + 48 * (len(banner) - 2)
                d.rounded_rectangle([90, yy, W - 90, yy + bh], radius=24, fill=BG, outline=th['accent'], width=5)
                ctext(d, yy + 10, banner[0], font(36), th['accent'])
                ctext(d, yy + 56, banner[1], font(50), RED)
                for i, ln in enumerate(banner[2:]):
                    ctext(d, yy + 122 + i * 46, ln, font(34, False), INK)
            else:
                ctext(d, yy, 'ご予約はLINEから ／ TEL 078-927-0021', font(34, False), INK)
        if NIGHT:
            NIGHT.draw_snow(im, t, {2}); im = im.convert('RGB')
        im.save(os.path.join(tmp, f'{fi:04d}.png'))
        if fi in (60, 200, 330, 420): im.save(out.replace('.mp4', f'_check{fi}.png'))
    bgm = os.path.join(tmp, 'bgm.wav'); make_bgm(bgm, seed=start.toordinal(), style=th.get('bgm'))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(tmp, '%04d.png'),
                    '-i', bgm, '-shortest',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-crf', '20', '-movflags', '+faststart',
                    '-c:a', 'aac', '-b:a', '128k', '-ac', '2', out], check=True)
    shutil.rmtree(tmp)

if __name__ == '__main__':
    render(json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2])
    print(sys.argv[2])
