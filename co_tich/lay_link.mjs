// Dựng hàng loạt: job.json chỉ có link, tải chữ truyện về điền vào "script". Dùng chung bộ đọc với trang web.
// Chạy: node co_tich/lay_link.mjs job.json out
import fs from 'fs';
const [tep, ra] = process.argv.slice(2), job = JSON.parse(fs.readFileSync(tep, 'utf8'));
if (job.url && !job.script) {
  const { linkTruyen, docTruyen } = await import('data:text/javascript;base64,' + fs.readFileSync(new URL('../web/src/lay_truyen.js', import.meta.url)).toString('base64'));
  const u = linkTruyen(job.url); let loi = u ? '' : 'Link truyện chưa đúng.', t = null;
  for (let i = 0; u && !t && i < 3; i++) {
    if (i) await new Promise(r => setTimeout(r, 8000));
    try { const r = await fetch(u, { signal: AbortSignal.timeout(20000) }); if (r.ok) t = docTruyen(await r.text()); loi = r.ok ? 'Trang này không có phần lời truyện.' : 'nhacotich.com báo lỗi ' + r.status + '.'; } catch (e) { loi = 'nhacotich.com chưa trả lời.'; }
  }
  if (!t) { fs.mkdirSync(ra, { recursive: true }); fs.writeFileSync(ra + '/info.json', JSON.stringify({ ok: false, loai: 'co_tich', error: 'Không lấy được truyện: ' + loi })); console.log('LỖI', loi); process.exit(1); }
  job.script = t.text; fs.writeFileSync(tep, JSON.stringify(job)); console.log('Đã lấy truyện:', t.ten, t.text.length, 'ký tự');
}
