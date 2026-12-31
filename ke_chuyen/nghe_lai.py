# -*- coding: utf-8 -*-
"""Máy nghe lại giọng đọc: tinyasr (nhanh, chạy CPU), không có thì dùng Whisper.
mo_may() -> (tên, hàm nghe, ngưỡng coi là rõ chữ); hàm nghe nhận tiếng 16 kHz float32, trả về chữ.
TINYASR_DIR: thư mục do .github/cai_tinyasr.sh tạo. MAY_NGHE=whisper: ép dùng Whisper."""
import ctypes as C, json, os, re, sys
import numpy as np

_DV = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín']
def _ba_so(n, du):
    t, c, d = n // 100, n // 10 % 10, n % 10; r = [_DV[t], 'trăm'] if t or du else []
    if c == 0: return r + ((['linh'] if r else []) + [_DV[d]] if d else [])
    r += ['mười'] if c == 1 else [_DV[c], 'mươi']
    return r + ([] if d == 0 else ['lăm' if d == 5 else 'mốt' if d == 1 and c > 1 else _DV[d]])
def _so(s):
    if len(s) > 12 or (len(s) > 1 and s[0] == '0'): return ' '.join(_DV[int(c)] for c in s)      # số điện thoại, mã: đọc từng số
    n = int(s); r = []
    if n == 0: return 'không'
    for u, w in ((10 ** 9, 'tỷ'), (10 ** 6, 'triệu'), (1000, 'nghìn'), (1, '')):
        q, n = divmod(n, u)
        if q: r += _ba_so(q, bool(r)) + ([w] if w else [])
    return ' '.join(r)
def doc_so(t):
    """'năm 2005' -> 'năm hai nghìn không trăm linh năm': máy nghe hay viết số bằng chữ số, đổi về chữ mới so được với kịch bản."""
    t = re.sub(r'(?<!\d)\d{1,3}(?:[.,]\d{3})+(?!\d)', lambda m: re.sub(r'[.,]', '', m[0]), t)
    return re.sub(r'[0-9]+', lambda m: f' {_so(m[0])} ', t)

class TinyASR:
    def __init__(self, thu_muc):
        ten = {'win32': 'tinyasr.dll', 'darwin': 'libtinyasr.dylib'}.get(sys.platform, 'libtinyasr.so'); V = C.c_void_p; S = C.c_char_p; N = C.c_size_t
        self.L = C.CDLL(os.path.join(thu_muc, ten))
        for f, ra, vao in (('load_file', V, [S, S, S, N]), ('set_threads', None, [V, C.c_uint32]), ('file_new', V, [V, S, C.c_uint32, S, N]), ('file_push', None, [V, V, N]),
                           ('file_finish', None, [V]), ('file_next', S, [V]), ('file_free', None, [V])):
            h = getattr(self.L, 'tinyasr_' + f); h.restype = ra; h.argtypes = vao
        e = C.create_string_buffer(512)
        self.m = self.L.tinyasr_load_file(os.path.join(thu_muc, 'vi.tzf').encode(), os.path.join(thu_muc, 'silero_vad.onnx').encode(), e, 512)
        if not self.m: raise RuntimeError(e.value.decode('utf-8', 'replace'))
        self.L.tinyasr_set_threads(self.m, min(4, os.cpu_count() or 1))
    def __call__(self, a):
        e = C.create_string_buffer(512); a = np.ascontiguousarray(a, np.float32); f = self.L.tinyasr_file_new(self.m, b'vi', 0, e, 512); ra = []
        if not f: raise RuntimeError(e.value.decode('utf-8', 'replace'))
        try:
            self.L.tinyasr_file_push(f, a.ctypes.data, len(a)); self.L.tinyasr_file_finish(f)
            while (r := self.L.tinyasr_file_next(f)) is not None: ra += [w['text'].strip() for w in json.loads(r)]
        finally: self.L.tinyasr_file_free(f)
        return ' '.join(ra)

def _whisper():
    from faster_whisper import WhisperModel
    m = WhisperModel(os.environ.get('WHISPER', 'small'), device='cpu', compute_type='int8')
    return lambda a: ' '.join(q.text for q in m.transcribe(a, language='vi', beam_size=3)[0]).strip()

def mo_may(log=print):
    if os.environ.get('MAY_NGHE') != 'whisper':
        try: return 'tinyasr', TinyASR(os.environ.get('TINYASR_DIR') or os.path.expanduser('~/.cache/tinyasr')), .96
        except Exception as e: log('Không mở được tinyasr, dùng Whisper.', e)
    return 'whisper', _whisper(), .92
