# -*- coding: utf-8 -*-
"""Dựng video tranh cổ tích.  python co_tich/lam_phim.py job.json out
job.json = {"script": "...", "gon": true, "giong_ke": "Mẹ Kể", "nhac": "nhe_nhang", "nhac_vol": 50, "kieu": "mau_nuoc"}
FAKE_TTS=1: tiếng giả. TRANH=thư_mục: dùng tranh có sẵn t00.png, t01.png… và kb.json, không gọi SenseNova."""
import json, math, os, random, re, subprocess, sys, tempfile, time, unicodedata
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont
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
    o = Image.new('RGBA', (W, 260)); d = ImageDraw.Draw(o); f = F(30, 700); w = f.getlength(nhan); d.rounded_rectangle([W / 2 - w / 2 - 30, 92, W / 2 + w / 2 + 30, 148], 28, fill=VANG); giua(d, 119, nhan, f, (38, 34, 24))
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
        s.L, s.dai, s.tep = d['L'], d['dai'], d['tranh']; s.nk = len(s.tep); s.nen = nen(); s.dau = dau(d['ten'], d['nhan']); s.chan = chan(); s.mn = mat_na(); s.im = {}; vai = [v for v in dict.fromkeys(l['vai'] for l in s.L) if v != 'KỂ']
        mau = {'KỂ': VANG, **{v: MAU_VAI[i % len(MAU_VAI)] for i, v in enumerate(vai)}}; s.pd = [phu_de(l, mau) for l in s.L]; s.canh = []
        for l in s.L:
            if not s.canh or s.canh[-1][0] != l['c']: s.canh.append([l['c'], l['a'] - .45 if s.canh else 0, s.dai])
        for a, b in zip(s.canh, s.canh[1:]): a[2] = b[1]
        n = nen(); r = np.hypot(np.arange(W)[None] - 860, np.arange(H)[:, None] - 250); g = np.zeros((H, W, 4), np.uint8); g[..., :3] = VANG; g[..., 3] = np.clip(1 - r / 520, 0, 1) ** 2.2 * 120; n.alpha_composite(Image.fromarray(g)); b = Image.new('RGBA', (W * 2, H * 2)); q = ImageDraw.Draw(b)
        q.ellipse([1460, 240, 1980, 760], fill=(247, 212, 150)); q.ellipse([-900, 3300, 1900, 5200], fill=(24, 62, 56)); q.ellipse([500, 3430, 3300, 5200], fill=(17, 46, 46)); n.alpha_composite(b.resize((W, H), Image.LANCZOS)); s.kn = n; s.ic = icon(300, 68); s.na = nut(tao(66), 'App Store'); s.np = nut(play(66), 'Google Play')
    def tranh(s, k, t):
        c, a, b = s.canh[k]
        if c not in s.im: s.im = {i: v for i, v in s.im.items() if i == c - 1}; s.im[c] = Image.open(s.tep[c]).convert('RGB')
        im = s.im[c]; w, h = im.size; u = max(0, min(1, (t - a) / (b + .6 - a))); z = 1.02 + .11 * (1 - u if c % 2 else u); ww, hh = w / z, h / z; ti = IW / IH
        if ww / hh > ti: ww = hh * ti
        else: hh = ww / ti
        x, y = (w - ww) * .5, (h - hh) * (.5 if c % 3 else .62); return im.resize((IW, IH), Image.BICUBIC, box=(x, y, x + ww, y + hh))
    def ket(s, t):
        im = s.kn.copy(); sao(im, t, 1500)
        def dat(o, cx, cy, t0):
            k = nay((t - t0) / .55)
            if k > .02: q = o.resize((max(1, int(o.width * k)), max(1, int(o.height * k))), Image.BICUBIC) if k < 1 else o; dan(im, q, cx - q.width / 2, cy - q.height / 2)
        def chu(y, x, f, c, t0): k = mem((t - t0) / .5); o = Image.new('RGBA', (W, 180)); giua(ImageDraw.Draw(o), 90, x, f, (*c, int(255 * k))); im.alpha_composite(o, (0, int(y - 90 + 24 * (1 - k))))
        dat(s.ic, W / 2, 600, .1); chu(830, APP[0], G(90), KEM, .45); chu(945, APP[1], G(90), VANG, .6); chu(1052, KHAU, F(40, 550), NHAT, .8); dat(s.na, W / 2 - 236, 1210, 1.2); dat(s.np, W / 2 + 236, 1210, 1.4); chu(1378, 'Xem thêm tại', F(36, 550), NHAT, 2.0); chu(1448, WEB, F(66, 750), VANG, 2.15); return im
    def khung(s, t):
        k = max(i for i, c in enumerate(s.canh) if t >= c[1] - 1e-6); c, a, _ = s.canh[k]; q = mem((t - a) / .6); cuoi = c >= s.nk
        if cuoi and q >= 1: return s.ket(t - a)
        im = s.nen.copy(); sao(im, t, 1380); A = np.asarray(s.tranh(k - 1 if cuoi else k, t), np.float32)
        if q < 1 and k and not cuoi: A = A * q + np.asarray(s.tranh(k - 1, t), np.float32) * (1 - q)
        im.alpha_composite(Image.fromarray(np.dstack([A, s.mn * 255 * (1 if k else .25 + .75 * mem(t / .6))]).astype(np.uint8), 'RGBA'), (0, IY)); domdom(im, t); im.alpha_composite(s.dau); im.alpha_composite(s.chan, (0, 1732))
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
        if co: kb = json.load(open(os.path.join(co, 'kb.json'), encoding='utf-8')); tranh = [os.path.join(co, f't{i:02d}.png') for i in range(len(kb['canh']))]; bao = []
        else:
            import hoa_si
            kb = hoa_si.soan(job['script'], bool(job.get('gon', True))); json.dump(kb, open(os.path.join(tam, 'kb.json'), 'w', encoding='utf-8'), ensure_ascii=False); log('Truyện:', kb['ten'], '|', len(kb['canh']), 'cảnh |', ', '.join(str(x.get('ten')) for x in kb['nhan_vat'] if isinstance(x, dict)))
            tranh, bao = hoa_si.ve_het(kb, tam, str(job.get('kieu') or 'mau_nuoc')); log(f'Tranh xong sau {time.time() - t0:.0f}s')
        L, dai, m4a, kt, hong = lam_tieng(kb, chon_giong(kb, job.get('giong_ke') or 'Mẹ Kể'), tam, str(job.get('nhac', 'nhe_nhang')), float(job.get('nhac_vol', 50))); log(f'Tiếng xong sau {time.time() - t0:.0f}s, phim {dai:.1f}s')
        d = dict(ten=kb['ten'], nhan=kb['nhan'], L=L, dai=dai, tranh=tranh); n = int(dai * FPS); m = max(1, math.ceil(n / 75)); B = [n * i // m for i in range(m + 1)]
        with ProcessPoolExecutor(os.cpu_count() or 2) as x: fs = list(x.map(khuc, [(d, tam, i, B[i], B[i + 1]) for i in range(m)]))
        ds = os.path.join(tam, 'ds.txt'); open(ds, 'w', encoding='utf-8').write(''.join(f"file '{f.replace(os.sep, '/')}'\n" for f in fs)); tep = ten_tep(kb['ten']) + '.mp4'
        subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', ds, '-i', m4a, '-c', 'copy', '-movflags', '+faststart', '-shortest', os.path.join(out, tep)], check=True)
        May(d).khung(min(2.2, L[0]['b'])).convert('RGB').save(os.path.join(out, 'bia_doc.jpg'), quality=90)
        vai = {l['vai']: l['giong'] for l in L if l['vai'] != 'KỂ'}; kb_chu = f'TÊN: {kb["ten"]}\nNHÃN: {kb["nhan"]}\n' + ('VAI: ' + '; '.join(f'{a} = {b}' for a, b in vai.items()) + '\n' if vai else '') + ''.join(f'\nCẢNH: {c.get("ta") or c.get("tranh", "")}\n' + ''.join(f'{y["vai"]}: {y["loi"]}\n' for y in c['cau']) for c in kb['canh'])
        info.update(ok=True, kieu=str(job.get('kieu') or 'mau_nuoc'), title=kb['ten'], seconds=round(dai, 1), file=tep, script=kb_chu, tranh_can_xem=bao, giong_du_phong=hong, doc_chua_ro=[k['cau'] for k in kt if k['diem'] < .85 and not k['mat_tieng']], cau_mat_tieng=[k['cau'] for k in kt if k['mat_tieng']], chua_kiem_giong=any(k['chua_kiem'] for k in kt), phut_dung=round((time.time() - t0) / 60, 1))
    except Exception as e: import traceback; traceback.print_exc(); info['error'] = str(e)[:300] or type(e).__name__
    json.dump(info, open(os.path.join(out, 'info.json'), 'w', encoding='utf-8'), ensure_ascii=False); log('Xong' if info['ok'] else 'LỖI', f'{time.time() - t0:.0f}s'); return 0 if info['ok'] else 1
if __name__ == '__main__': sys.exit(main(json.load(open(sys.argv[1], encoding='utf-8')), sys.argv[2] if len(sys.argv) > 2 else 'out'))
