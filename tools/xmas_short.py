"""
セルン君サンタのクリスマス告知ショート（お子さまにお菓子プレゼント）
使い方: python3 xmas_short.py config.json out.mp4
config: {"period": "12/19(土)〜12/25(金)", "note": "※12/21(月)は店休日"}
"""
import json, math, os, random, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen
from gen import W, H, FPS, INK, RED, ease, pop, ctext, font, kun, bubble

SEC = 15
GOLD, GREEN = (240, 195, 60), (40, 140, 80)


def candy(d, kind, x, y, s, a, c):
    if kind == 'cane':                      # キャンディケイン
        ux, uy = math.cos(a), math.sin(a)
        L = 70 * s
        x0, y0 = x - ux * L / 2, y - uy * L / 2
        x1, y1 = x + ux * L / 2, y + uy * L / 2
        d.line([x0, y0, x1, y1], fill=(255, 255, 255), width=int(18 * s))
        for k in range(5):
            px, py = x0 + (x1 - x0) * (k + .5) / 5, y0 + (y1 - y0) * (k + .5) / 5
            d.line([px - uy * 8 * s, py + ux * 8 * s, px + uy * 8 * s, py - ux * 8 * s], fill=(220, 40, 50), width=int(7 * s))
        r = 18 * s
        d.arc([x1 - r * 2 + uy * r, y1 - r - ux * r, x1 + uy * r, y1 + r - ux * r], 180, 360, fill=(220, 40, 50), width=int(16 * s))
    elif kind == 'wrap':                    # 包みキャンディ
        r = 22 * s
        ux, uy = math.cos(a), math.sin(a)
        for sg in (-1, 1):
            cx, cy = x + sg * ux * r * 1.5, y + sg * uy * r * 1.5
            d.polygon([(x + sg * ux * r * .8, y + sg * uy * r * .8), (cx - uy * r * .8, cy + ux * r * .8), (cx + uy * r * .8, cy - ux * r * .8)], fill=c, outline=INK)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=INK, width=3)
        d.ellipse([x - r * .45, y - r * .6, x - r * .05, y - r * .25], fill=(255, 255, 255))
    elif kind == 'lolli':                   # ぺろぺろキャンディ
        r = 26 * s
        ux, uy = math.cos(a), math.sin(a)
        d.line([x, y, x + ux * r * 2.4, y + uy * r * 2.4], fill=(240, 240, 240), width=int(7 * s))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline=INK, width=3)
        pts = [(x + (r * .85) * (k / 30) * math.cos(a + k * .5), y + (r * .85) * (k / 30) * math.sin(a + k * .5)) for k in range(31)]
        d.line(pts, fill=(255, 255, 255), width=int(5 * s))
    elif kind == 'cookie':                  # 星のクッキー
        r = 28 * s
        pts = [(x + (r if j % 2 == 0 else r * .5) * math.cos(a + j * math.pi / 5), y + (r if j % 2 == 0 else r * .5) * math.sin(a + j * math.pi / 5)) for j in range(10)]
        d.polygon(pts, fill=(222, 170, 100), outline=(150, 100, 50))
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255))


class Sweets:
    def __init__(self, ox, oy, t0, n=22, seed=3):
        r = random.Random(seed)
        self.t0, self.ox, self.oy = t0, ox, oy
        cols = [(230, 60, 80), (60, 150, 230), (250, 190, 40), (120, 200, 90), (230, 120, 200)]
        self.p = [dict(vx=r.uniform(-520, 520), vy=r.uniform(-1500, -900), sp=r.uniform(-4, 4), a=r.uniform(0, 6.3),
                       k=r.choice(['cane', 'wrap', 'wrap', 'lolli', 'cookie']), c=r.choice(cols), s=r.uniform(1.0, 1.5),
                       dl=r.uniform(0, 0.5)) for _ in range(n)]

    def draw(self, d, t):
        for q in self.p:
            tt = t - self.t0 - q['dl']
            if tt < 0: continue
            x = self.ox + q['vx'] * tt
            y = self.oy + q['vy'] * tt + 1100 * tt * tt
            if y > H + 100: continue
            candy(d, q['k'], x, y, q['s'], q['a'] + q['sp'] * tt, q['c'])


def gift(d, cx, by, w, h, lid_up, lid_ang):
    d.rounded_rectangle([cx - w / 2, by - h, cx + w / 2, by], radius=14, fill=(205, 45, 55), outline=INK, width=8)
    d.rectangle([cx - 22, by - h, cx + 22, by], fill=GOLD, outline=INK, width=4)
    # ふた
    ly = by - h - lid_up
    lx = cx + lid_up * 0.6
    ca, sa = math.cos(lid_ang), math.sin(lid_ang)
    def R(px, py): return (lx + px * ca - py * sa, ly + px * sa + py * ca)
    pts = [R(-w / 2 - 16, -46), R(w / 2 + 16, -46), R(w / 2 + 16, 0), R(-w / 2 - 16, 0)]
    d.polygon(pts, fill=(220, 55, 65), outline=INK, width=8)
    d.polygon([R(-22, -46), R(22, -46), R(22, 0), R(-22, 0)], fill=GOLD, outline=INK, width=4)
    for sg in (-1, 1):
        bx, bly = R(sg * 34, -70)
        d.ellipse([bx - 36, bly - 26, bx + 36, bly + 26], outline=GOLD, width=14)
        d.ellipse([bx - 36, bly - 26, bx + 36, bly + 26], outline=INK, width=3)


def render(cfg, out):
    gen.USE_Y[0] = True
    night = gen.Night(seed=2026)
    period, note = cfg['period'], cfg.get('note', '')
    sweets = Sweets(260, 1120, 5.0)
    sweets2 = Sweets(260, 1120, 6.4, n=16, seed=11)
    tmp = tempfile.mkdtemp()
    for fi in range(FPS * SEC):
        t = fi / FPS
        im = Image.new('RGBA', (W, H), (0, 0, 0, 255))
        night.draw_back(im, t); night.draw_snow(im, t, {0, 1}); night.draw_ground(im, t)
        night.lights(im, t)
        d = ImageDraw.Draw(im)

        # --- シーン1：タイトル（0〜4.5秒）
        if t < 4.6:
            k = pop((t - 0.3) / 0.6)
            out_a = ease((t - 4.0) / 0.5)
            if k > 0:
                y = 330 - int(500 * out_a)
                ctext(d, y, 'ヤキニク セルンに', font(int(64 * min(k, 1.2))), (255, 255, 255))
                ctext(d, y + 100, 'セルン君サンタが', font(int(96 * min(k, 1.2))), GOLD)
                ctext(d, y + 230, 'やってくる！', font(int(110 * min(k, 1.2))), (255, 255, 255))
        # セルン君の動き
        enter = ease((t - 1.2) / 0.9)
        kx = W / 2 + 200 + int(700 * (1 - enter))
        ky = 1530
        scale = 0.78
        if t > 9.6:                      # 情報シーンでは右下へ小さく
            m = ease((t - 9.6) / 0.6)
            kx = kx + (W - 220 - kx) * m; ky = ky + (1640 - ky) * m; scale = 0.78 - 0.26 * m
        talking = (2.2 < t < 4.4) or (7.0 < t < 9.4) or (12.6 < t < 14.4)
        mo = (math.sin(t * 2 * math.pi * 5) + 1) / 2 if talking else 0
        hop = abs(math.sin(t * math.pi * 2.4)) * 22 if talking else math.sin(t * 2) * 6
        if 4.6 < t < 5.2: hop = abs(math.sin((t - 4.6) / 0.6 * math.pi)) * 80   # プレゼントを出す時にジャンプ

        # --- シーン2：プレゼント箱からお菓子（4.5〜9.6秒）
        if 4.4 < t < 10.2:
            ga = ease((t - 4.4) / 0.4) * (1 - ease((t - 9.6) / 0.5))
            gx, gby = 250, 1300 + int(500 * (1 - ga))
            lid = ease((t - 4.9) / 0.4)
            shake = math.sin(t * 40) * 6 if 4.6 < t < 4.95 else 0
            sweets.draw(d, t); sweets2.draw(d, t)
            gift(d, gx + shake, gby, 300, 220, 120 * lid, -0.5 * lid)
            if t > 5.3:
                kk = pop((t - 5.3) / 0.5) * (1 - ease((t - 9.5) / 0.4))
                if kk > 0.05:
                    ctext(d, 300, 'おこさまに', font(int(84 * min(kk, 1.15))), (255, 255, 255))
                    ctext(d, 420, 'お菓子を', font(int(120 * min(kk, 1.15))), GOLD)
                    ctext(d, 570, 'プレゼント！', font(int(120 * min(kk, 1.15))), (255, 255, 255))

        kun(im, kx, ky - hop, scale, mo, (t % 3.1) < 0.12, t, 'santa')
        d = ImageDraw.Draw(im)

        if 2.2 < t < 4.4:
            sc = pop((t - 2.2) / 0.3)
            bubble(d, 330, 1140, 560, 170, W / 2 + 40, 1250, sc)
            if sc > 0.6: ctext(d, 1100, 'メリークリスマス！', font(54), RED, 330)
        if 7.0 < t < 9.4:
            sc = pop((t - 7.0) / 0.3)
            bubble(d, 330, 960, 580, 200, W / 2 + 40, 1240, sc)
            if sc > 0.6:
                ctext(d, 900, 'いい子のみんなに', font(50), INK, 330)
                ctext(d, 966, 'あげるよ〜！', font(56), RED, 330)

        # --- シーン3：期間とご予約（9.8秒〜）
        if t > 9.8:
            a = ease((t - 9.8) / 0.5)
            card = Image.new('RGBA', (W, H), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
            y0 = 250 + int(60 * (1 - a))
            cd.rounded_rectangle([70, y0, W - 70, y0 + 1000], radius=48, fill=(255, 255, 255, int(246 * a)), outline=(205, 45, 55, int(255 * a)), width=10)
            im.alpha_composite(card)
            d = ImageDraw.Draw(im)
            if a > 0.6:
                ctext(d, y0 + 60, '〜 Merry Christmas 〜', font(46), RED)
                ctext(d, y0 + 150, 'おこさまに', font(70), INK)
                ctext(d, y0 + 240, 'お菓子プレゼント', font(96), (40, 120, 70))
                d.line([W / 2 - 300, y0 + 370, W / 2 + 300, y0 + 370], fill=GOLD, width=6)
                ctext(d, y0 + 410, '期間', font(48), INK)
                pk = pop((t - 10.3) / 0.5)
                if pk > 0: ctext(d, y0 + 480, period, font(int(84 * min(pk, 1.15))), RED)
                if note: ctext(d, y0 + 600, note, font(40), INK)
                lk = ease((t - 11.6) / 0.5)
                if lk > 0:
                    yy = y0 + 700 + int(30 * (1 - lk))
                    d.rounded_rectangle([150, yy, W - 150, yy + 110], radius=55, fill=(6, 199, 85))
                    ctext(d, yy + 22, 'ご予約はLINEから', font(58), (255, 255, 255))
                    ctext(d, yy + 150, 'TEL 078-927-0021', font(56), INK)
            if t > 12.6:
                sc = pop((t - 12.6) / 0.3)
                bubble(d, 330, 1500, 560, 170, kx - 130, 1600, sc)
                if sc > 0.6: ctext(d, 1460, 'まってるよ〜！', font(56), RED, 330)

        night.draw_snow(im, t, {2})
        im = im.convert('RGB')
        im.save(os.path.join(tmp, f'{fi:04d}.png'))
        if fi in (100, 200, 260, 400): im.save(out.replace('.mp4', f'_check{fi}.png'))
    if cfg.get('silent'):   # 音なし（インスタ側で音楽を付ける）
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(tmp, '%04d.png'),
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-crf', '20', '-movflags', '+faststart', '-an', out], check=True)
    else:
        bgm = os.path.join(tmp, 'bgm.wav'); gen.make_bgm(bgm, sec=SEC, seed=1225, style='xmas')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(tmp, '%04d.png'),
                        '-i', bgm, '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-crf', '20',
                        '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '128k', '-ac', '2', out], check=True)
    shutil.rmtree(tmp)


if __name__ == '__main__':
    render(json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2])
    print(sys.argv[2])
