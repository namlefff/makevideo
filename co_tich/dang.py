"""Đẩy phim cổ tích đã dựng lên Tovid, xếp vào giờ đăng trống kế tiếp của project (mặc định 18:00 mỗi ngày).
Chạy: python co_tich/dang.py <thư mục có info.json và .mp4> [--duyet]     (--duyet: người dùng đã xem, đăng cả phim máy còn nghi)
Ghi kết quả vào info.json, mục "dang": {state: lich|giu|loi, gio, kenh, video, loi}. Cần biến TOVID_API."""
import sys, os, re, json, time, unicodedata, urllib.request, urllib.error
GOC = 'https://tovid.app/api/v1'; PROJECT = os.environ.get('TOVID_PROJECT') or 'cmyccjxap00b86b67i23w2xet'      # nhacotich.com
LOI = {'NO_SLOT_TIMES': 'Project trên Tovid chưa đặt giờ đăng.', 'NO_CHANNELS': 'Project trên Tovid chưa nối kênh nào.', 'INSUFFICIENT_CREDITS': 'Tài khoản Tovid không đủ credit.',
       'MEDIA_EXPIRES_FIRST': 'Lịch đăng 7 ngày tới đã kín. Hãy đăng lại sau, hoặc thêm giờ đăng trên Tovid.', 'UNAUTHORIZED': 'Tovid từ chối khoá API.'}
def goi(cach, duong, than=None, cho=100):
    q = urllib.request.Request(GOC + duong, json.dumps(than).encode() if than is not None else None, {'Authorization': 'Bearer ' + os.environ['TOVID_API'].strip(), 'Content-Type': 'application/json', 'User-Agent': 'makevideo/1'}, method=cach)
    try:
        with urllib.request.urlopen(q, timeout=cho) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read())
        except ValueError: d = {}
        ma = 'UNAUTHORIZED' if e.code == 401 else str(d.get('error') or e.code); raise RuntimeError(LOI.get(ma) or f'Tovid báo lỗi {ma}: {str(d.get("message", ""))[:150]}')
def nghi(i):
    """Lý do nên để người xem trước khi đăng; rỗng là đăng được."""
    L = []
    if i.get('tranh_can_xem'): L.append('tranh cảnh ' + ', '.join(map(str, i['tranh_can_xem'])) + ' có thể sai nhân vật')
    if i.get('cau_mat_tieng'): L.append('có câu bị mất tiếng')
    if i.get('chua_kiem_giong'): L.append('máy chưa kiểm tra được giọng đọc')
    return '; '.join(L)
def loi_dang(i):
    ten = i['title'].strip(); dau = ''
    for d in i.get('script', '').split('\n'):
        m = re.match(r'\s*(?:KỂ|Mẹ kể)\s*:\s*(.+)', d, re.I)
        if m and len(dau) + len(m[1]) < 260: dau += (' ' if dau else '') + m[1].strip()
        if len(dau) > 110: break
    the = re.sub(r'[^a-z0-9]', '', ''.join(c for c in unicodedata.normalize('NFD', ten.lower().replace('đ', 'd')) if not unicodedata.combining(c)))[:40]
    chu = (dau + '\n\n' if dau else '') + 'Mở cho bé nghe trước giờ ngủ nhé. 🌙\nTải app Truyện Cổ Tích Audio trên iOS và Google Play, hoặc xem thêm truyện tại nhacotich.com\n\nTranh minh họa và giọng đọc được tạo bằng AI.'
    return dict(title=f'{ten} | Truyện cổ tích cho bé trước giờ ngủ'[:100], caption=chu, hashtags=[x for x in (the, 'truyencotich', 'truyenchobe', 'kechuyenbengu', 'nhacotich') if x])
def dang(thu_muc, i):
    tep = os.path.join(thu_muc, i['file']); nang = os.path.getsize(tep)
    if nang > 200e6: raise RuntimeError('Phim nặng hơn 200 MB, Tovid không nhận.')
    if i.get('seconds', 0) > 600: raise RuntimeError('Phim dài hơn 10 phút, Tovid không nhận.')
    x = loi_dang(i); u = goi('POST', '/uploads', dict(size=nang, type='video/mp4'))
    for lan in range(3):
        try:
            with open(tep, 'rb') as f: urllib.request.urlopen(urllib.request.Request(u['uploadUrl'], f.read(), u['headers'], method='PUT'), timeout=180).close()
            break
        except Exception as e:
            if lan == 2: raise RuntimeError('Không tải được phim lên Tovid: ' + type(e).__name__)
            time.sleep(5)
    v = goi('POST', '/videos/upload', dict(uploadId=u['uploadId'], title=x['title'], caption=x['caption'], projectId=PROJECT, coverSec=3))['video']
    b = goi('POST', '/posts', dict(videoId=v['id'], when='slot', link='none', **x))      # không tự gọi lại lệnh này, kẻo đăng hai lần
    return dict(state='lich', gio=b.get('scheduledAt'), kenh=[p['platform'] for p in b['posts']], video=v['id'])
def main(thu_muc, duyet=False):
    p = os.path.join(thu_muc, 'info.json'); i = json.load(open(p, encoding='utf-8'))
    if not i.get('ok') or (i.get('dang') or {}).get('state') == 'lich': print('Không có gì để đăng'); return
    vi = '' if duyet else nghi(i)
    try:
        if vi: i['dang'] = dict(state='giu', loi=vi)
        elif not os.environ.get('TOVID_API', '').strip(): raise RuntimeError('Chưa có TOVID_API trong GitHub Secrets.')
        else: i['dang'] = dang(thu_muc, i)
    except Exception as e: i['dang'] = dict(state='loi', loi=str(e)[:250] or type(e).__name__)
    i['dang']['luc'] = int(time.time())      # để trang web biết đây là kết quả mới
    json.dump(i, open(p, 'w', encoding='utf-8'), ensure_ascii=False); print('Đăng bài:', json.dumps(i['dang'], ensure_ascii=False))
if __name__ == '__main__': main(sys.argv[1], '--duyet' in sys.argv)
