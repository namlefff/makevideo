# -*- coding: utf-8 -*-
"""Dựng video tranh cổ tích.  python co_tich/lam_phim.py job.json out
job.json = {"script": "...", "gon": true, "giong_ke": "Mẹ Kể", "nhac": "nhe_nhang", "nhac_vol": 50, "kieu": "mau_nuoc"}
FAKE_TTS=1: tiếng giả. TRANH=thư_mục: dùng tranh có sẵn t00.png, t01.png… và kb.json, không gọi SenseNova."""
import json, math, os, random, re, subprocess, sys, tempfile, time, unicodedata
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__)); GOC = os.path.dirname(HERE); sys.path[:0] = [HERE, os.path.join(GOC, 'ke_chuyen')]
FF = os.environ.get('FFMPEG', 'ffmpeg'); W, H, FPS, SR = 1080, 1920, 30, 44100
APP, WEB, KHAU = ('Truyện Cổ Tích', 'Audio'), 'nhacotich.com', 'Mỗi nhân vật một giọng riêng'
LOI_KET = 'Bố mẹ tải ứng dụng Truyện Cổ Tích Audio, để bé nghe thêm nhiều truyện nhé.'
KEM, VANG, NHAT = (240, 232, 214), (244, 203, 139), (163, 186, 178)
MAU_VAI = [(240, 134, 100), (143, 208, 168), (182, 160, 226), (130, 190, 230), (240, 160, 180), (214, 200, 120)]
GIONG = {'nam': ['Chàng trai', 'Bố Kể'], 'nu': ['Cô gái', 'Cô Kể'], 'be_trai': ['Chàng trai', 'Cô gái'], 'be_gai': ['Cô gái', 'Cô Kể'], 'ong': ['Ông Bụt', 'Bố Kể'], 'ba': ['Bà Kể', 'Cô Kể'], 'gian': ['Kẻ gian', 'Chằn tinh'], 'di_ghe': ['Dì ghẻ', 'Cô Kể'], 'du': ['Chằn tinh', 'Kẻ gian']}
NGUOI_KE = {'Mẹ Kể': 'Mẹ kể', 'Bố Kể': 'Bố kể', 'Cô Kể': 'Cô kể', 'Bà Kể': 'Bà kể'}
GIONG_NAM = {'Minh Đức', 'Thiện Minh', 'Phạm Tuyên', 'Hải Đăng', 'Quốc Tuấn', 'Xuân Vĩnh', 'Thanh Bình', 'Thiền Tâm Đức'}
TO = 1.5      # âm lượng cả phim: 1 = mức chuẩn -16 LUFS, 1.5 = 150%
def log(*a): print(*a, flush=True)
def F(n, w=600): f = ImageFont.truetype(os.path.join(GOC, 'engine/assets/fonts/Montserrat.ttf'), n); f.set_variation_by_axes([w]); return f
def G(n): return ImageFont.truetype(os.path.join(HERE, 'NotoSerif-Bold.ttf'), n)
def mem(x): x = max(0, min(1, x)); return x * x * (3 - 2 * x)
def nay(x): return 0 if x <= 0 else 1 if x >= 1 else 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2

# ---------------- giọng và nhạc ----------------
def chon_giong(kb, ke):
    loai = {str(x.get('ten', '')).lower(): str(x.get('loai', '')).split()[0] if x.get('loai') else '' for x in kb.get('nhan_vat', []) if isinstance(x, dict)}; ra = {'KỂ': ke}; dung = {ke}
    for v in dict.fromkeys(y['vai'] for c in kb['canh'] for y in c['cau']):
        if v == 'KỂ': continue
        k = v.lower(); L = GIONG.get(loai.get(k) or next((b for a, b in loai.items() if a and (a in k or k in a)), 'nam'), GIONG['nam'])
        ra[v] = kb.get('vai', {}).get(k) or next((g for g in L if g not in dung), L[0]); dung.add(ra[v])
    return ra
def lam_tieng(kb, giong, tam, nhac, vol):
    from yupvox import doc_loi, GIONG as YV
    dung = {k.lower(): k for k in YV}; giong = {k: dung.get(v.lower(), v) for k, v in giong.items()}
    L = [dict(c=i, vai=y['vai'], loi=y['loi'], giong=giong[y['vai']]) for i, c in enumerate(kb['canh']) for y in c['cau']] + [dict(c=len(kb['canh']), vai='KỂ', loi=LOI_KET, giong=giong['KỂ'])]
    ds, kt, hong = doc_loi(L, tam, log); out = [np.zeros(int(.9 * SR), np.float32)]; p = len(out[0]); truoc = 0
    for i, (l, a) in enumerate(zip(L, ds)):
        if i: n = int((.75 if l['c'] != truoc else .3) * SR); out.append(np.zeros(n, np.float32)); p += n
        l['a'] = p / SR; p += len(a); l['b'] = p / SR; out.append(a.astype(np.float32)); truoc = l['c']
    n = int(max(2.2, 6.3 - (p / SR - L[-1]['a'])) * SR); out.append(np.zeros(n, np.float32)); x = np.concatenate(out); dai = len(x) / SR; f = os.path.join(tam, 'loi.wav'); m4a = os.path.join(tam, 'tieng.m4a')
    wavfile.write(f, SR, (np.clip(x, -1, 1) * 32767).astype(np.int16)); nh = os.path.join(GOC, 'engine/assets/nhac', nhac + '.m4a'); can = f'loudnorm=I=-16:TP=-1.5,aresample=48000,volume={TO},alimiter=limit=0.89:attack=3:release=80:level=false'
    if nhac and vol > 0 and os.path.isfile(nh):
        lo = ['-stream_loop', '-1', '-i', nh, '-filter_complex', f'[1:a]volume={-19 + 20 * math.log10(vol / 50):.1f}dB,afade=t=in:d=1.5,afade=t=out:st={dai - 2.5:.2f}:d=2.5,aformat=sample_rates=44100:channel_layouts=stereo[m];[0:a]pan=stereo|c0=c0|c1=c0[v];[v][m]amix=inputs=2:duration=first:normalize=0,{can}']
    else: lo = ['-af', can, '-ac', '2']
    subprocess.run([FF, '-v', 'error', '-y', '-i', f, *lo, '-t', f'{dai:.3f}', '-c:a', 'aac', '-b:a', '192k', m4a], check=True)
    return L, dai, m4a, kt, hong

# ---------------- vẽ khung hình ----------------
IW, IH, IY = 1080, 1215, 236; rd = random.Random(7)
SAO = [(rd.uniform(20, W - 20), rd.uniform(10, H - 200), rd.uniform(1.2, 3.4), rd.uniform(0, 6.3), rd.uniform(.6, 1.6)) for _ in range(60)]
SAO = [s for s in SAO if not (120 < s[0] < 960 and s[1] > 760) and not (100 < s[0] < 980 and 70 < s[1] < 280)]      # sao không đè lên chữ: dễ nhìn nhầm thành dấu
BAY = [(rd.uniform(60, W - 60), rd.uniform(700, 1400), rd.uniform(2.5, 5), rd.uniform(0, 6.3), rd.uniform(.3, .8)) for _ in range(14)]
def nen():
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(-1, 1, W)[None]; k = np.clip(1 - np.hypot(x * .8, (y - .12) * 1.5), 0, 1)[..., None]
    return Image.fromarray((np.array([13, 36, 38]) * (1 - k) + np.array([31, 78, 74]) * k).astype(np.uint8)).convert('RGBA')
def dan(im, o, x, y):                                                       # dán hình nhỏ, chỉ tính vùng của nó cho nhanh
    if x < 0 or y < 0 or x + o.width > im.width or y + o.height > im.height: t = Image.new('RGBA', im.size); t.paste(o, (int(x), int(y))); im.alpha_composite(t)
    else: im.alpha_composite(o, (int(x), int(y)))
def cham(im, x, y, r, c):
    R = int(r) + 2; o = Image.new('RGBA', (2 * R, 2 * R)); ImageDraw.Draw(o).ellipse([R - r, R - r, R + r, R + r], fill=c)
    if R <= x < W - R and R <= y < H - R: im.alpha_composite(o, (int(x - R), int(y - R)))
def sao(im, t, ymax=H):
    for x, y, r, p, s in SAO:
        if y < ymax: cham(im, x, y, r, (245, 215, 160, int(90 + 90 * math.sin(p + t * s * 1.6))))
def domdom(im, t):
    for x, y, r, p, s in BAY:
        X = x + 40 * math.sin(p + t * s); Y = y - (t * 14 * s) % 500 + 30 * math.cos(p * 2 + t * s); a = max(0, math.sin(p + t * s * 1.7))
        if a > .02: cham(im, X, Y, r * 3, (255, 214, 130, int(40 * a))); cham(im, X, Y, r, (255, 232, 170, int(210 * a)))
# đường máy quay cho từng tranh: (lệch ngang, lệch dọc, phóng) đầu -> cuối; lệch -1..1 là sát mép tranh
QUAY = [(0, .2, 1.05, 0, -.1, 1.22), (-.9, 0, 1.17, .9, .1, 1.17), (.2, -.3, 1.25, 0, .1, 1.07), (.9, .2, 1.17, -.9, 0, 1.2), (0, .9, 1.18, 0, -.8, 1.18), (-.5, .3, 1.07, .4, -.2, 1.23)]
def _hat(khi):
    """Hình nhỏ cho lá, tuyết, bụi vàng: vài cỡ và góc xoay, vẽ sẵn."""
    ra = []
    for i in range(24):
        n = 120; o = Image.new('RGBA', (n, n)); d = ImageDraw.Draw(o)
        if khi == 'la_bay': c = [(222, 158, 62), (198, 104, 48), (150, 160, 74)][i % 3]; d.polygon([(60 + 46 * math.cos(a) * (1 if math.cos(a) > 0 else .9), 60 + 25 * math.sin(a) * abs(math.sin(a)) ** .3) for a in np.linspace(0, 6.28, 40)], fill=(*c, 235)); d.line([(14, 60), (104, 60)], fill=(90, 60, 30, 160), width=3)
        elif khi == 'tuyet': d.ellipse([30, 30, 90, 90], fill=(240, 246, 252, 235))
        else: d.polygon([(60, 8), (68, 52), (112, 60), (68, 68), (60, 112), (52, 68), (8, 60), (52, 52)], fill=(255, 226, 140, 255))
        if khi == 'la_bay': o = o.resize((n, max(20, int(n * (.5 + .5 * abs(math.cos(i * .9)))))), Image.BICUBIC).rotate(i * 15, Image.BICUBIC, expand=True)
        ra.append(o)
    return ra
_HAT = {}; _R = random.Random(11); HAT = [(_R.random(), _R.random(), _R.random(), _R.uniform(0, 6.3)) for _ in range(26)]
def bay(im, t, khi, ro):
    """Thứ bay trước tranh; hạt gần thì to, nhanh và nhoè hơn nên thấy có chiều sâu. ro = độ rõ 0..1"""
    if ro < .02 or khi in ('khong', 'dom_dom'): return
    if khi == 'tia_nang':
        if 'nang' not in _HAT: _HAT['nang'] = [Image.fromarray(np.dstack([np.full((IH // 4, W // 4), v, np.uint8) for v in (255, 232, 170)] + [_tia(j)])).resize((W, IH), Image.BICUBIC) for j in range(2)]
        for j, o in enumerate(_HAT['nang']): a = ro * (.55 + .45 * math.sin(t * .7 + j * 2.4)); p = o.copy(); p.putalpha(o.getchannel('A').point(lambda v: int(v * a))); im.alpha_composite(p, (0, IY))
        return
    H0 = _HAT.get(khi) or _HAT.setdefault(khi, _hat(khi)); dem = {'la_bay': 15, 'tuyet': 26, 'bui_vang': 24}[khi]
    for i, (x, y, z, p) in enumerate(HAT[:dem]):
        gan = z ** 2; v = {'la_bay': 70, 'tuyet': 62, 'bui_vang': -26}[khi] * (.6 + 1.3 * gan); Y = (y * 1150 + t * v) % 1150; X = (x * 1240 + t * (34 if khi == 'la_bay' else 9) * (.5 + gan) + 42 * math.sin(t * .9 + p)) % 1240 - 80
        n = int({'la_bay': 46 + 74 * gan, 'tuyet': 18 + 36 * gan, 'bui_vang': 26 + 44 * gan}[khi]); o = H0[int(t * 5 * (.5 + z) + p * 4) % 24 if khi == 'la_bay' else 0]; ma = (round(n / 3), id(o)); q = _HAT.get(ma)
        if q is None: k = round(n / 3) * 3; q = o.resize((max(3, k), max(3, int(k * o.height / o.width))), Image.LANCZOS); q = _HAT[ma] = q.filter(ImageFilter.GaussianBlur(1.6)) if gan > .6 else q
        m = ro * min(1, Y / 140, (1150 - Y) / 220) * (1 if khi != 'bui_vang' else max(0, math.sin(t * 2.1 + p * 3))) * (.9 - .25 * gan)
        if m > .03: r = q.copy(); r.putalpha(q.getchannel('A').point(lambda v: int(v * m))); dan(im, r, X, IY + Y)
def _tia(j):
    y, x = np.mgrid[0:IH // 4, 0:W // 4]; g = np.arctan2(y + 30, x + 60) + j * .07; return (np.clip(np.sin(g * (23 + 6 * j)) - .35, 0, 1) * np.clip(1 - np.hypot(x, y) / 330, 0, 1) * np.clip(y / 40, 0, 1) * np.clip((IH // 4 - y) / 60, 0, 1) * 120).astype(np.uint8)
def mat_na(): y = np.arange(IH); a = np.clip(y / 110, 0, 1) * np.clip((IH - y) / 300, 0, 1); a = a * a * (3 - 2 * a); return np.repeat(a[:, None], IW, 1)
def dong(s, f, rong):
    ra, h = [], ''
    for w in s.split():
        if h and f.getlength(h + ' ' + w) > rong: ra.append(h); h = w
        else: h = (h + ' ' + w).strip()
    return ra + [h]
def giua(d, y, s, f, c): d.text((W / 2, y), s, font=f, fill=c, anchor='mm')
def icon(n, r):
    ic = Image.open(os.path.join(HERE, 'icon.png')).convert('RGBA').resize((n, n), Image.LANCZOS); m = Image.new('L', (n * 4, n * 4)); ImageDraw.Draw(m).rounded_rectangle([0, 0, n * 4 - 1, n * 4 - 1], r * 4, fill=255); ic.putalpha(m.resize((n, n), Image.LANCZOS)); return ic
def dau(ten, nhan):
    o = Image.new('RGBA', (W, 300)); d = ImageDraw.Draw(o); f = F(30, 700); w = f.getlength(nhan); d.rounded_rectangle([W / 2 - w / 2 - 30, 92, W / 2 + w / 2 + 30, 148], 28, fill=VANG); giua(d, 119, nhan, f, (38, 34, 24))
    n = 84
    while n > 40 and G(n).getlength(ten) > W - 120: n -= 2
    giua(d, 214, ten, G(n), KEM); return o
def chan():
    o = Image.new('RGBA', (W, 90)); o.alpha_composite(icon(64, 16), (80, 10)); d = ImageDraw.Draw(o); d.text((164, 42), 'Cổ Tích Audio', font=F(32, 700), fill=KEM, anchor='lm'); d.text((W - 80, 42), WEB, font=F(34, 700), fill=VANG, anchor='rm'); return o
def phu_de(l, mau):
    o = Image.new('RGBA', (W, 280)); d = ImageDraw.Draw(o); c = mau[l['vai']]; d.ellipse([80, 14, 98, 32], fill=c); d.text((120, 23), (NGUOI_KE.get(l['giong']) or ('Bố kể' if l['giong'] in GIONG_NAM else 'Mẹ kể')) if l['vai'] == 'KỂ' else l['vai'], font=F(32, 700), fill=c, anchor='lm')
    n = 47
    while n > 30 and len(dong(l['loi'], F(n, 650), W - 210)) > (3 if n > 38 else 4): n -= 2
    for i, s in enumerate(dong(l['loi'], F(n, 650), W - 210)): d.text((120, 50 + i * int(n * 1.34)), s, font=F(n, 650), fill=KEM)
    return o
TAO = "M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701z"
def tao(n):
    k = 4 * n / 24; o = Image.new('RGBA', (4 * n, 4 * n)); d = ImageDraw.Draw(o)
    for khuc in re.findall(r'M[^z]*z', TAO):
        x = y = 0; P = []
        for ch, so in re.findall(r'([Mc])([^Mcz]*)', khuc):
            v = [float(q) for q in re.findall(r'-?(?:\d+\.\d+|\.\d+|\d+)', so)]
            if ch == 'M': x, y = v; P.append((x, y)); continue
            for i in range(0, len(v) - 5, 6):
                b = v[i:i + 6]
                for j in range(1, 13): t = j / 12; u = 1 - t; P.append((x + 3 * u * u * t * b[0] + 3 * u * t * t * b[2] + t ** 3 * b[4], y + 3 * u * u * t * b[1] + 3 * u * t * t * b[3] + t ** 3 * b[5]))
                x += b[4]; y += b[5]
        d.polygon([(a * k, b * k) for a, b in P], fill=(255, 255, 255, 255))
    return o.resize((n, n), Image.LANCZOS)
def play(n):
    m = 4 * n; o = Image.new('RGBA', (m, m)); d = ImageDraw.Draw(o)
    for c, P in (((66, 165, 245), ((.12, .05), (.12, .95), (.54, .5))), ((76, 191, 100), ((.12, .05), (.54, .5), (.68, .36))), ((236, 80, 70), ((.12, .95), (.54, .5), (.68, .64))), ((252, 200, 60), ((.68, .36), (.54, .5), (.68, .64), (.92, .5)))): d.polygon([(x * m, y * m) for x, y in P], fill=c)
    return o.resize((n, n), Image.LANCZOS)
def nut(ic, b): o = Image.new('RGBA', (440, 136)); d = ImageDraw.Draw(o); d.rounded_rectangle([2, 2, 437, 133], 34, fill=(8, 22, 24), outline=(120, 160, 150), width=2); o.alpha_composite(ic, (34, 34)); d.text((124, 44), 'Tải trên', font=F(25, 500), fill=NHAT, anchor='lm'); d.text((124, 88), b, font=F(42, 700), fill=(255, 255, 255), anchor='lm'); return o
class May:
    """Vẽ khung hình ở giây t. d = {ten, nhan, L, dai, tranh}"""
    def __init__(s, d):
        s.L, s.dai, s.tep = d['L'], d['dai'], d['tranh']; s.nk = len(s.tep); s.khi = d.get('khi') or ['khong'] * s.nk; s.nen = nen(); s.dau = dau(d['ten'], d['nhan']); s.chan = chan(); s.mn = mat_na(); s.im = {}; vai = [v for v in dict.fromkeys(l['vai'] for l in s.L) if v != 'KỂ']
        mau = {'KỂ': VANG, **{v: MAU_VAI[i % len(MAU_VAI)] for i, v in enumerate(vai)}}; s.pd = [phu_de(l, mau) for l in s.L]; s.canh = []
        for c in range(s.nk + 1):                                           # mỗi mục một tranh: [cảnh, từ giây, tới giây, tệp]
            Lc = [l for l in s.L if l['c'] == c]
            for j, x in enumerate(s.tep[c] if c < s.nk else [None]):
                if not j: s.canh.append([c, Lc[0]['a'] - .45 if c else 0, s.dai, x and x['tep']]); continue
                l = Lc[min(x['cau'], len(Lc) - 1)]; a = l['a'] + (l['b'] - l['a']) * x['phan'] - .2
                if a - s.canh[-1][1] >= 1.8 and Lc[-1]['b'] - a >= 1.5: s.canh.append([c, a, s.dai, x['tep']])      # tranh hiện quá ngắn thì bỏ
        for a, b in zip(s.canh, s.canh[1:]): a[2] = b[1]
        n = nen(); r = np.hypot(np.arange(W)[None] - 860, np.arange(H)[:, None] - 250); g = np.zeros((H, W, 4), np.uint8); g[..., :3] = VANG; g[..., 3] = np.clip(1 - r / 520, 0, 1) ** 2.2 * 120; n.alpha_composite(Image.fromarray(g)); b = Image.new('RGBA', (W * 2, H * 2)); q = ImageDraw.Draw(b)
        q.ellipse([1460, 240, 1980, 760], fill=(247, 212, 150)); q.ellipse([-900, 3300, 1900, 5200], fill=(24, 62, 56)); q.ellipse([500, 3430, 3300, 5200], fill=(17, 46, 46)); n.alpha_composite(b.resize((W, H), Image.LANCZOS)); s.kn = n; s.ic = icon(300, 68); s.na = nut(tao(66), 'App Store'); s.np = nut(play(66), 'Google Play')
    def tranh(s, k, t):
        _, a, b, tep = s.canh[k]
        if k not in s.im: s.im = {i: v for i, v in s.im.items() if i == k - 1}; s.im[k] = Image.open(tep).convert('RGB')
        im = s.im[k]; w, h = im.size; u = max(0, min(1, (t - a) / (b + .6 - a))); x0, y0, z0, x1, y1, z1 = QUAY[k % len(QUAY)]; z = z0 + (z1 - z0) * u
        g = .007 * math.sin(t * .8 + k); ng = .014 * math.sin(t * .62 + k * 2)      # máy quay đung đưa: xoay và nghiêng rất nhẹ
        le = max(0, .5 * (1 - (1 + 1.13 * (abs(g) + abs(ng))) / z)); ox = (x0 + (x1 - x0) * u) * le; oy = (y0 + (y1 - y0) * u) * le; q = min(w / IW, h / IH) / z; co, si = math.cos(g) * q, math.sin(g) * q
        return im.transform((IW, IH), Image.AFFINE, (co, -si + ng * q, w / 2 + ox * w - co * IW / 2 - (-si + ng * q) * IH / 2, si, co, h / 2 + oy * h - si * IW / 2 - co * IH / 2), Image.BICUBIC)
    def ket(s, t):
        im = s.kn.copy(); sao(im, t, 1500)
        def dat(o, cx, cy, t0):
            k = nay((t - t0) / .55)
            if k > .02: q = o.resize((max(1, int(o.width * k)), max(1, int(o.height * k))), Image.BICUBIC) if k < 1 else o; dan(im, q, cx - q.width / 2, cy - q.height / 2)
        def chu(y, x, f, c, t0): k = mem((t - t0) / .5); o = Image.new('RGBA', (W, 180)); giua(ImageDraw.Draw(o), 90, x, f, (*c, int(255 * k))); im.alpha_composite(o, (0, int(y - 90 + 24 * (1 - k))))
        dat(s.ic, W / 2, 600, .1); chu(830, APP[0], G(90), KEM, .45); chu(945, APP[1], G(90), VANG, .6); chu(1052, KHAU, F(40, 550), NHAT, .8); dat(s.na, W / 2 - 236, 1210, 1.2); dat(s.np, W / 2 + 236, 1210, 1.4); chu(1378, 'Xem thêm tại', F(36, 550), NHAT, 2.0); chu(1448, WEB, F(66, 750), VANG, 2.15); return im
    def khung(s, t):
        k = max(i for i, c in enumerate(s.canh) if t >= c[1] - 1e-6); c, a = s.canh[k][:2]; q = mem((t - a) / (.6 if not k or s.canh[k - 1][0] != c else .4)); cuoi = c >= s.nk
        if cuoi and q >= 1: return s.ket(t - a)
        im = s.nen.copy(); sao(im, t, 1380); A = np.asarray(s.tranh(k - 1 if cuoi else k, t), np.float32)
        if q < 1 and k and not cuoi: A = A * q + np.asarray(s.tranh(k - 1, t), np.float32) * (1 - q)
        im.alpha_composite(Image.fromarray(np.dstack([A, s.mn * 255 * (1 if k else .25 + .75 * mem(t / .6))]).astype(np.uint8), 'RGBA'), (0, IY)); bay(im, t, s.khi[min(c, s.nk - 1)], mem((t - next(x[1] for x in s.canh if x[0] == c)) / .8) * (1 - q if cuoi else 1)); domdom(im, t); im.alpha_composite(s.dau); im.alpha_composite(s.chan, (0, 1732))
        for j, l in enumerate(s.L):
            e = s.L[j + 1]['a'] if j + 1 < len(s.L) else s.dai
            if l['c'] < s.nk and l['a'] - .2 <= t < e - .2: z = mem((t - l['a'] + .2) / .25) * mem((e - .2 - t) / .15); o = s.pd[j].copy(); o.putalpha(o.getchannel('A').point(lambda v: int(v * z))); im.alpha_composite(o, (0, int(1412 + 14 * (1 - mem((t - l['a'] + .2) / .3)))))
        d = ImageDraw.Draw(im); d.rounded_rectangle([80, 1706, W - 80, 1712], 3, fill=(40, 82, 78)); d.rounded_rectangle([80, 1706, 86 + (W - 166) * min(1, t / s.canh[-1][1]), 1712], 3, fill=VANG)
        return Image.blend(im, s.ket(t - a), q) if cuoi else im
_M = {}
def khuc(q):
    d, tam, i, a, b = q; m = _M.get('m') or _M.setdefault('m', May(d)); f = os.path.join(tam, f'k{i:03d}.mp4')
    p = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-threads', '2', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', f], stdin=subprocess.PIPE)
    for n in range(a, b): p.stdin.write(m.khung(n / FPS).convert('RGB').tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError('ffmpeg lỗi ở khúc ' + str(i))
    return f
def ten_tep(s): s = unicodedata.normalize('NFD', s.lower().replace('đ', 'd')); return re.sub(r'[^a-z0-9]+', '_', ''.join(c for c in s if not unicodedata.combining(c))).strip('_')[:60] or 'co_tich'

def main(job, out):
    t0 = time.time(); os.makedirs(out, exist_ok=True); info = dict(ok=False, loai='co_tich', script=job.get('script', '')); tam = tempfile.mkdtemp()
    try:
        co = os.environ.get('TRANH')
        if co: kb = json.load(open(os.path.join(co, 'kb.json'), encoding='utf-8')); tranh = [[x for x in (dict(tep=os.path.join(co, f't{i:02d}' + (f'_{"abcdefgh"[j]}' if j else '') + '.png'), cau=a['cau'], phan=a['phan']) for j, a in enumerate(c.get('anh') or [dict(cau=0, phan=0)])) if os.path.isfile(x['tep'])] for i, c in enumerate(kb['canh'])]; bao = []
        else:
            import hoa_si
            kb = hoa_si.soan(job['script'], bool(job.get('gon', True))); hoa_si.them_tranh(kb); json.dump(kb, open(os.path.join(tam, 'kb.json'), 'w', encoding='utf-8'), ensure_ascii=False); log('Truyện:', kb['ten'], '|', len(kb['canh']), 'cảnh |', ', '.join(str(x.get('ten')) for x in kb['nhan_vat'] if isinstance(x, dict)))
            tranh, bao = hoa_si.ve_het(kb, tam, str(job.get('kieu') or 'mau_nuoc')); log(f'Tranh xong sau {time.time() - t0:.0f}s')
        L, dai, m4a, kt, hong = lam_tieng(kb, chon_giong(kb, job.get('giong_ke') or 'Mẹ Kể'), tam, str(job.get('nhac', 'nhe_nhang')), float(job.get('nhac_vol', 50))); log(f'Tiếng xong sau {time.time() - t0:.0f}s, phim {dai:.1f}s')
        d = dict(ten=kb['ten'], nhan=kb['nhan'], L=L, dai=dai, tranh=tranh, khi=[c.get('khi', 'khong') for c in kb['canh']]); n = int(dai * FPS); m = max(1, math.ceil(n / 75)); B = [n * i // m for i in range(m + 1)]
        with ProcessPoolExecutor(os.cpu_count() or 2) as x: fs = list(x.map(khuc, [(d, tam, i, B[i], B[i + 1]) for i in range(m)]))
        ds = os.path.join(tam, 'ds.txt'); open(ds, 'w', encoding='utf-8').write(''.join(f"file '{f.replace(os.sep, '/')}'\n" for f in fs)); tep = ten_tep(kb['ten']) + '.mp4'
        subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', ds, '-i', m4a, '-c', 'copy', '-movflags', '+faststart', '-shortest', os.path.join(out, tep)], check=True)
        May(d).khung(min(2.2, L[0]['b'])).convert('RGB').save(os.path.join(out, 'bia_doc.jpg'), quality=90)
        vai = {l['vai']: l['giong'] for l in L if l['vai'] != 'KỂ'}; kb_chu = f'TÊN: {kb["ten"]}\nNHÃN: {kb["nhan"]}\n' + ('VAI: ' + '; '.join(f'{a} = {b}' for a, b in vai.items()) + '\n' if vai else '') + ''.join(f'\nCẢNH: {c.get("ta") or c.get("tranh", "")}\n' + ''.join(f'{y["vai"]}: {y["loi"]}\n' for y in c['cau']) for c in kb['canh'])
        info.update(ok=True, kieu=str(job.get('kieu') or 'mau_nuoc'), title=kb['ten'], seconds=round(dai, 1), file=tep, script=kb_chu, tranh_can_xem=bao, so_tranh=sum(map(len, tranh)), giong_du_phong=hong, doc_chua_ro=[k['cau'] for k in kt if k['diem'] < .85 and not k['mat_tieng']], cau_mat_tieng=[k['cau'] for k in kt if k['mat_tieng']], chua_kiem_giong=any(k['chua_kiem'] for k in kt), phut_dung=round((time.time() - t0) / 60, 1))
    except Exception as e: import traceback; traceback.print_exc(); info['error'] = str(e)[:300] or type(e).__name__
    json.dump(info, open(os.path.join(out, 'info.json'), 'w', encoding='utf-8'), ensure_ascii=False); log('Xong' if info['ok'] else 'LỖI', f'{time.time() - t0:.0f}s'); return 0 if info['ok'] else 1
if __name__ == '__main__': sys.exit(main(json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2] if len(sys.argv) > 2 else 'out'))
