"""Kịch bản chữ -> phim "Đời thật" dọc 9:16.
python phim_bo/lam.py job.json out     máy dựng trên GitHub (job: script, nhac)"""
import base64, json, os, re, subprocess, sys, time, unicodedata
import numpy as np
O = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(O, '..', 'ke_chuyen'))
import dung_phim as D
from playwright.sync_api import sync_playwright
FF, SR, FPS = D.FF, D.SR, 30
# ---- tiếng động thêm cho chuyện kịch tính
def _coi():
    t = D.t_(1.9); f = 760 + 210 * np.sin(2 * np.pi * .95 * t); ph = 2 * np.pi * np.cumsum(f) / SR
    return D.loc(np.sin(ph) + .35 * np.sin(3 * ph), 500, 3200) * np.minimum(1, t / .15) * np.minimum(1, (1.9 - t) / .4) * .22
def _quan(d):
    n = int(d * SR); t = np.arange(n) / SR; y = D.on(d, 180, 1100) * .06 + D.on(d, 60, 160) * .05; b = np.zeros(n)
    for k in np.arange(0, d, .5):
        z = D.t_(.22); s = np.sin(2 * np.pi * (52 * z + 5 * np.exp(-30 * z))) * np.exp(-14 * z) * .2; i = int(k * SR); e = min(n, i + len(s)); b[i:e] += s[:e - i]
    y = y + b; k = min(int(.3 * SR), n // 3); y[:k] *= np.linspace(0, 1, k); y[-k:] *= np.linspace(1, 0, k); return y
THEM = {'coi': _coi, 'tim': lambda: D.ghep(*[(a, np.sin(2 * np.pi * 54 * D.t_(.2)) * np.exp(-19 * D.t_(.2)), v) for a, v in ((0, .8), (.21, .55))]),
        'cua': lambda: D.ghep((0, np.sin(2 * np.pi * 88 * D.t_(.18)) * np.exp(-26 * D.t_(.18)), .7), (0, D.hinh(D.on(.05, 300, 2200)), .4)),
        'no': lambda: D.ghep((0, D.hinh(D.on(.22, 300, 7000), .3), .75), (0, np.sin(2 * np.pi * 46 * D.t_(.7)) * np.exp(-7 * D.t_(.7)), .8), *[(.1 + .07 * k, D.hinh(D.on(.09, 2500, 9000)), .22 - .03 * k) for k in range(6)])}
_t, _n = D.tieng, D.nen_tieng
D.tieng = lambda ten: THEM[ten]() if ten in THEM else _t(ten)
D.nen_tieng = lambda loai, d: _quan(d) if loai == 'quan' else _n(loai, d)

def mo(p, script):
    a = ['--allow-file-access-from-files', '--force-color-profile=srgb', '--disable-gpu']
    try: b = p.chromium.launch(args=a)
    except Exception: b = p.chromium.launch(args=a, channel='chrome')
    pg = b.new_page(); loi = []; pg.set_default_timeout(0); pg.on('pageerror', lambda e: loi.append(str(e))); pg.goto(f'file://{O}/may.html')
    kb = pg.evaluate("s=>{const k=window.kb=CT.doc(s);window.CV=document.getElementById('c');window.X=CV.getContext('2d');return{ten:k.ten,nhac:k.nhac,loi:k.loi,bao:k.bao,bai:k.bai,chung:k.chung,ke:k.ke}}", script); return b, pg, loi, kb
def phan(tam, a, b):
    d = json.load(open(f'{tam}/du_lieu.json', encoding='utf-8')); ra = f'{tam}/h_{a:06d}.mp4'
    with sync_playwright() as p:
        br, pg, loi, _ = mo(p, d['script']); pg.evaluate('async([d,e])=>{await CT.nap(kb);CT.dung(kb,d,e)}', [d['dai'], d['env']])
        f = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast', '-threads', '2', ra + '.t.mp4'], stdin=subprocess.PIPE)
        for i in range(a, b, 6):
            for u in pg.evaluate("([a,n])=>{const r=[];for(let i=a;i<n;i++){CT.ve(X,i/30);r.push(CV.toDataURL('image/jpeg',.92))}return r}", [i, min(b, i + 6)]): f.stdin.write(base64.b64decode(u.split(',')[1]))
        f.stdin.close(); assert f.wait() == 0 and not loi, loi
    os.rename(ra + '.t.mp4', ra)
def gon(x, k):  # cắt khoảng lặng hai đầu, đọc nhanh hơn một chút cho dồn dập
    a = np.where(np.abs(x) > .012)[0]
    if len(a): x = x[max(0, a[0] - 700):a[-1] + 2200]
    return np.frombuffer(subprocess.run([FF, '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', f'atempo={k}', '-f', 'f32le', '-'], input=x.astype(np.float32).tobytes(), capture_output=True).stdout, np.float32).copy()
def lam(job, out):
    t0 = time.time(); tam = f'{out}/_tam'; os.makedirs(tam, exist_ok=True)
    with sync_playwright() as p:
        br, pg, loi, kb = mo(p, job['script']); D.log('Phim:', kb['ten'], len(kb['loi']), 'câu. Lưu ý:', kb['bao'], loi)
        if not kb['loi']: raise RuntimeError('Kịch bản chưa có câu nào đúng dạng "KỂ: lời" hoặc "Tên (nét mặt): lời". Hãy xem kịch bản mẫu.')
        giong, kt = D.doc_giong(kb['loi'], tam); giong = [gon(x, 1.12 if l['ai'] == kb['ke'] else 1.06) for x, l in zip(giong, kb['loi'])]
        D.log(f'Giọng xong sau {time.time() - t0:.0f}s'); dai = [round(len(x) / SR, 3) for x in giong]
        tl = pg.evaluate('async d=>{await CT.nap(kb);return CT.dung(kb,d)}', dai)
        w, env = D.tron_tieng(tl, giong, job.get('nhac') or kb['nhac'], float(job.get('nhac_vol', 52)), tam); json.dump({'script': job['script'], 'dai': dai, 'env': env}, open(f'{tam}/du_lieu.json', 'w', encoding='utf-8'), ensure_ascii=False)
        bia = next((c for c in tl['cu'] if c['k'] == 'nguoi'), tl['cu'][0]); open(f'{out}/bia_doc.jpg', 'wb').write(base64.b64decode(pg.evaluate("t=>{CT.ve(X,t);return CV.toDataURL('image/jpeg',.92)}", min(2.4, bia['t0'] + (bia['t1'] - bia['t0']) * .7)).split(',')[1]))
        br.close(); assert not loi, loi
    N = int(tl['T'] * FPS); may = max(2, os.cpu_count() or 2); khuc = max(240, -(-N // (may * 2))); viec = [(a, min(N, a + khuc)) for a in range(0, N, khuc)]; chay = []
    while viec or chay:
        while viec and len(chay) < may: a, b = viec.pop(0); chay.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), '--phan', tam, str(a), str(b)]))
        time.sleep(1)
        for c in chay[:]:
            if c.poll() is not None: chay.remove(c); assert c.returncode == 0, 'Lỗi khi dựng hình'; D.log(f'  còn {len(viec) + len(chay)} khúc ({time.time() - t0:.0f}s)')
    ten = re.sub(r'[^a-z0-9]+', '_', unicodedata.normalize('NFD', kb['ten'].lower().replace('đ', 'd')).encode('ascii', 'ignore').decode()).strip('_')[:50] or 'phim'
    ds = sorted(f for f in os.listdir(tam) if re.fullmatch(r'h_\d+\.mp4', f)); open(f'{tam}/l.txt', 'w').write(''.join(f"file '{f}'\n" for f in ds))
    subprocess.run([FF, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{tam}/l.txt', '-i', w, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'loudnorm=I=-15:TP=-1.5', '-ar', '44100', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', f'{out}/{ten}.mp4'], check=True)
    return {'ok': True, 'loai': 'doi_that', 'title': kb['ten'], 'seconds': round(tl['T'], 1), 'file': ten + '.mp4', 'canh_bao': kb['bao'], 'bai': kb['bai'][:3000], 'chung': kb['chung'][:12], 'doc_chua_ro': [k['cau'] for k in kt if k['diem'] < .8][:20], 'cau_mat_tieng': [k['cau'] for k in kt if k.get('mat_tieng')][:20], 'chua_kiem_giong': any(k.get('chua_kiem') for k in kt), 'phut_dung': round((time.time() - t0) / 60, 1), 'script': job['script']}
if __name__ == '__main__':
    if sys.argv[1] == '--phan': phan(sys.argv[2], int(sys.argv[3]), int(sys.argv[4])); sys.exit()
    out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    try: info = lam(json.load(open(sys.argv[1], encoding='utf-8')), out)
    except Exception as e:
        import traceback; traceback.print_exc(); info = {'ok': False, 'loai': 'doi_that', 'error': ('' if isinstance(e, RuntimeError) else 'Máy dựng gặp lỗi, hãy gửi dòng này cho Claude: ') + str(e)[:400]}
    json.dump(info, open(f'{out}/info.json', 'w', encoding='utf-8'), ensure_ascii=False); sys.exit(0 if info['ok'] else 1)
