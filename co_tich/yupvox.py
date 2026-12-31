# -*- coding: utf-8 -*-
"""Đọc lời bằng YupVox (https://yupvox.com/api-docs). Cần YUPVOX_API_KEY. 1 credit mỗi ký tự, câu lỗi được hoàn."""
import json, os, subprocess, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
SR = 44100; FF = os.environ.get('FFMPEG', 'ffmpeg')
GOC = (os.environ.get('YUPVOX_API_URL') or '').strip('"\' ').rstrip('/') or 'https://api.yupvox.com'
GIONG = {'Mẹ Kể': 'CL1397', 'Bố Kể': 'CL1399', 'Cô Kể': 'CL1401', 'Bà Kể': 'CL1395', 'Chàng trai': 'CL1403', 'Cô gái': 'CL1405', 'Kẻ gian': 'CL1407', 'Dì ghẻ': 'CL1409', 'Ông Bụt': 'CL1411', 'Chằn tinh': 'CL1413'}
CHAM = {'CL1403': .9, 'CL1407': .92, 'CL1413': .92}      # giọng đọc hơi nhanh so với truyện cho bé
DU_PHONG = {'Mẹ Kể': 'Ngọc Huyền', 'Bố Kể': 'Minh Đức', 'Cô Kể': 'Đoan Trang', 'Bà Kể': 'Trúc Ly', 'Chàng trai': 'Hải Đăng', 'Cô gái': 'Mai Anh', 'Kẻ gian': 'Phạm Tuyên', 'Dì ghẻ': 'Quỳnh Anh', 'Ông Bụt': 'Thiền Tâm Đức', 'Chằn tinh': 'Quốc Tuấn'}      # YupVox hỏng thì đọc bằng VieNeu
def co_khoa(): return bool(os.environ.get('YUPVOX_API_KEY', '').strip('"\' '))
def goi(duong, than=None):
    q = urllib.request.Request(GOC + duong, json.dumps(than).encode() if than else None, {'Authorization': 'Bearer ' + os.environ.get('YUPVOX_API_KEY', '').strip('"\' '), 'Content-Type': 'application/json', 'User-Agent': 'videomaker/1.0'})
    try:
        with urllib.request.urlopen(q, timeout=40) as r: return json.load(r)['data']
    except urllib.error.HTTPError as e: raise RuntimeError(f'YupVox {e.code}: ' + e.read()[:160].decode('utf-8', 'replace'))
def doc_mot(loi, ma, cho=90):
    """Một câu -> tiếng 44100 Hz, đã cắt lặng hai đầu."""
    j = goi('/v1/tts', dict(blocks=[dict(voiceId=ma, text=loi, speed=CHAM[ma])]) if ma in CHAM else dict(voiceId=ma, text=loi))['jobId']; t = time.time()
    while True:
        time.sleep(1.5); d = goi(f'/v1/tts/{j}')
        if d['status'] == 'completed': break
        if d['status'] == 'failed': raise RuntimeError('YupVox đọc lỗi')
        if time.time() - t > cho: raise RuntimeError('YupVox đọc quá lâu')
    with urllib.request.urlopen(urllib.request.Request(d['audioUrl'], headers={'User-Agent': 'videomaker/1.0'}), timeout=60) as r: mp3 = r.read()
    x = np.frombuffer(subprocess.run([FF, '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], input=mp3, capture_output=True, check=True).stdout, np.float32)
    n = SR // 100; muc = np.array([np.sqrt((x[i:i + n] ** 2).mean()) for i in range(0, max(1, len(x) - n), n)]) if len(x) > n else np.zeros(1); co = np.where(muc > max(.004, muc.max() * .02))[0]
    if not len(co): raise RuntimeError('YupVox trả về tiếng rỗng')
    x = x[max(0, co[0] * n - n * 4):(co[-1] + 1) * n + n * 10].copy(); k = min(len(x) // 2, n); x[:k] *= np.linspace(0, 1, k); x[-k:] *= np.linspace(1, 0, k)
    r = np.sqrt((x[np.abs(x) > .01] ** 2).mean()) if (np.abs(x) > .01).any() else .1; return np.clip(x * min(4, .11 / r), -.97, .97).astype(np.float32)      # các giọng to bằng nhau
def doc_nhieu(viec):
    """viec = [(lời, mã)] -> [tiếng]. Câu hỏng thử lại 2 lần rồi báo lỗi."""
    def mot(v):
        for lan in range(3):
            try: return doc_mot(*v)
            except Exception as e:
                loi = e
                if 'INSUFFICIENT' in str(e) or ' 401' in str(e): break
                time.sleep(3 * (lan + 1))
        raise RuntimeError(str(loi)[:200])
    with ThreadPoolExecutor(4) as x: return list(x.map(mot, viec))
def doc_loi(L, tam, log=print):
    """L = [{'loi', 'giong'}]: giọng có trong GIONG đọc bằng YupVox, còn lại bằng VieNeu. Trả về ([tiếng], [kết quả nghe lại], có phải dùng giọng dự phòng không)."""
    import difflib, dung_phim as dp, nghe_lai
    from scipy.signal import resample_poly
    if os.environ.get('FAKE_TTS'): return (*dp.doc_giong(L, tam), False)
    yv = [i for i, l in enumerate(L) if l['giong'] in GIONG]; ra = [None] * len(L); kt = [None] * len(L); hong = False
    if yv:
        try:
            if not co_khoa(): raise RuntimeError('chưa có YUPVOX_API_KEY')
            t = time.time(); viec = {i: (L[i]['loi'], GIONG[L[i]['giong']]) for i in yv}
            for i, a in zip(yv, doc_nhieu([viec[i] for i in yv])): ra[i] = a
            log(f'YupVox đọc {len(yv)} câu, {sum(len(v[0]) for v in viec.values())} credit, {time.time() - t:.0f}s')
        except Exception as e: log('YupVox chưa đọc được, dùng VieNeu:', e); hong = True; ra = [None] * len(L); yv = []
    if yv:
        m, RO = None, .96
        try: _, m, RO = nghe_lai.mo_may(log)
        except Exception as e: log('Không có máy nghe lại:', e)
        chuan = lambda s: dp.so_chu(dp.tron(nghe_lai.doc_so(s)))
        def nghe(i, a):
            n = m(np.concatenate([np.zeros(4800, np.float32), resample_poly(a, 160, 441).astype(np.float32), np.zeros(4800, np.float32)])); return difflib.SequenceMatcher(None, chuan(L[i]['loi']), chuan(n)).ratio(), n
        for i in yv:
            d, n = -1, ''
            try:
                if m:
                    d, n = nghe(i, ra[i])
                    if d < RO:                                              # chưa rõ chữ: đọc thêm một lượt, giữ lượt rõ hơn
                        a = doc_mot(*viec[i]); d2, n2 = nghe(i, a)
                        if d2 > d: ra[i], d, n = a, d2, n2
            except Exception as e: log('  không nghe lại được câu', i + 1, str(e)[:80])
            if d >= 0: log(f'  nghe lại {i + 1} [{L[i]["giong"]}]: {d:.2f} | {n}')
            kt[i] = {'cau': L[i]['loi'], 'nghe': n, 'diem': round(d, 2) if d >= 0 else 1, 'mat_tieng': False, 'chua_kiem': d < 0}
    con = [i for i in range(len(L)) if ra[i] is None]
    if con:
        a, k = dp.doc_giong([dict(loi=L[i]['loi'], giong=DU_PHONG.get(L[i]['giong'], L[i]['giong'])) for i in con], tam)
        for j, i in enumerate(con): ra[i] = a[j]; kt[i] = k[j]
    return ra, kt, hong
