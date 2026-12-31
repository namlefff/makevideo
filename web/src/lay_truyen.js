// Lấy chữ một truyện trên nhacotich.com thành: TÊN / NHÃN / VAI (giọng web đã gán), rồi lời kể và "Tên: lời thoại".
const GIONG = { 'chang-trai': 'Chàng trai', 'co-gai': 'Cô gái', 'ke-gian': 'Kẻ gian', 'di-ghe': 'Dì ghẻ', 'ong-but': 'Ông Bụt', 'chan-tinh': 'Chằn tinh' };
const KT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', hellip: '…', ldquo: '“', rdquo: '”', lsquo: '‘', rsquo: '’', ndash: '–', mdash: '—' };
const chu = s => String(s || '').replace(/<br\s*\/?>/gi, ' ').replace(/<[^>]+>/g, '').replace(/&(#x[0-9a-f]+|#\d+|\w+);/gi, (m, k) => { try { return k[0] === '#' ? String.fromCodePoint(/^#x/i.test(k) ? parseInt(k.slice(2), 16) : +k.slice(1)) : KT[k.toLowerCase()] ?? m; } catch { return m; } }).replace(/\s+/g, ' ').trim();

/** Link hợp lệ -> địa chỉ sạch, sai -> null. Chỉ nhận trang truyện của nhacotich.com. */
export function linkTruyen(s) {
  let u; try { s = String(s || '').trim(); u = new URL(/^https?:\/\//i.test(s) ? s : 'https://' + s); } catch { return null; }
  const m = u.pathname.match(/^\/truyen\/([a-z0-9-]+)\/?$/);
  return /^(www\.)?nhacotich\.com$/i.test(u.hostname) && m ? `https://nhacotich.com/truyen/${m[1]}/` : null;
}
export function docTruyen(h) {
  const i = h.indexOf('<div class="loi">'); if (i < 0) return null;
  const het = h.indexOf('</section>', i), loi = h.slice(i, het < 0 ? undefined : het), dong = [], vai = new Map();
  for (const m of loi.matchAll(/<p\b([^>]*)>([\s\S]*?)<\/p>/g)) {
    const v = m[2].match(/<b class="vai([^"]*)">([\s\S]*?)<\/b>/);
    if (!v) { const t = chu(m[2]); if (t) dong.push(t); continue; }
    const ten = chu(v[2]).replace(/[:;=]/g, ''), t = chu(m[2].replace(v[0], '')), g = GIONG[(v[1].match(/v-([a-z-]+)/) || [])[1]];
    if (!t) continue;
    dong.push(ten ? `${ten}: ${t}` : t); if (ten && g && !vai.has(ten)) vai.set(ten, g);
  }
  if (!dong.length) return null;
  const ten = chu((h.match(/<h1[^>]*>([\s\S]*?)<\/h1>/) || [])[1]), vun = (h.match(/<nav class="vun"[\s\S]*?<\/nav>/) || [''])[0], nhan = chu([...vun.matchAll(/<a [^>]*>([\s\S]*?)<\/a>/g)].map(x => x[1])[1]);
  return { ten, text: `TÊN: ${ten}\n${nhan ? `NHÃN: ${nhan}\n` : ''}${vai.size ? `VAI: ${[...vai].map(x => x.join(' = ')).join('; ')}\n` : ''}\n${dong.join('\n')}` };
}
