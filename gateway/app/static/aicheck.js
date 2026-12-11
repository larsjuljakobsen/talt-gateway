// Kontrol af, om en tekst eller en fil er skrevet af AI i Talt (AI-forordningens artikel 50, stk. 2: mærket skal kunne findes igen).
// Siden sætter selv værktøjet ind i elementet med id="aicheck". Adressen til kontrollen står i data-verify.
// Teksten bliver i browseren. Kun mærke-id'er og aftryk (afkortede hashværdier) sendes til kontrol.
// Filen er den samme i Talts egen tjeneste og i Talt Gateway og har ingen afhængigheder.
const Z = ['​', '‌', '‍', '⁠'];
const MARK_RE = /⁣[​‌‍⁠]{30}⁣/g, SIGNED_RE = /talt-ai1\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{60,}/g;
const TEXT_KINDS = ['summary', 'notes', 'draft', 'answer'];
const KIND = { summary: 'et referat', notes: 'løbende noter', draft: 'et udkast til en mail', answer: 'et svar på et spørgsmål', rewrite: 'en omskrevet tekst', restyle: 'en tekst skrevet om i en stil', title: 'en overskrift' };
const hex = (b) => Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
const strip = (t) => String(t || '').replace(MARK_RE, '');
function decodeMarks(text) {
  const out = [], seen = new Set();
  for (const m of String(text || '').match(MARK_RE) || []) {
    const v = Array.from(m.slice(1, -1), (c) => Z.indexOf(c));
    if (v[0] !== 1) continue;
    const b = [];
    for (let i = 2; i < 30; i += 4) b.push((v[i] << 6) | (v[i + 1] << 4) | (v[i + 2] << 2) | v[i + 3]);
    if (b.slice(0, 6).reduce((a, x) => (a + x) & 255, v[1] + 1) !== b[6]) continue;
    const id = hex(b.slice(0, 6));
    if (!seen.has(id)) { seen.add(id); out.push({ id, kind: TEXT_KINDS[v[1]] }); }
  }
  return out;
}
const normalize = (s) => strip(s).normalize('NFKC').toLowerCase().replace(/^\s*(?:[-*•–]\s+|\d{1,2}[.)]\s+|#{1,6}\s+|>\s+)/, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
async function fingerprints(text) {
  const parts = new Set(), lines = strip(text).split('\n'), whole = lines.map(normalize).filter(Boolean).join(' ');
  if (whole.length >= 60) parts.add(whole);
  for (const l of lines) { const n = normalize(l); if (n.length >= 60) parts.add(n); }
  const out = [];
  for (const p of [...parts].slice(0, 400)) out.push(hex(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(p)))).slice(0, 24));
  return out;
}
/// Henter enkelte filer ud af en zip-fil (Word-filer er zip-filer)
async function unzip(buf, wanted) {
  const v = new DataView(buf), u8 = new Uint8Array(buf), out = {};
  let e = buf.byteLength - 22; while (e >= 0 && v.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw new Error('ikke en zip-fil');
  let p = v.getUint32(e + 16, true);
  for (let i = 0, n = v.getUint16(e + 10, true); i < n && v.getUint32(p, true) === 0x02014b50; i++) {
    const method = v.getUint16(p + 10, true), size = v.getUint32(p + 20, true), nl = v.getUint16(p + 28, true), off = v.getUint32(p + 42, true);
    const name = new TextDecoder().decode(u8.subarray(p + 46, p + 46 + nl));
    if (wanted.includes(name)) {
      const start = off + 30 + v.getUint16(off + 26, true) + v.getUint16(off + 28, true), data = u8.subarray(start, start + size);
      out[name] = method === 0 ? data : new Uint8Array(await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer());
    }
    p += 46 + nl + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
  }
  return out;
}
const xmlText = (x) => x.replace(/<\/w:p>/g, '\n').replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
export async function readFile(file) {
  const buf = await file.arrayBuffer();
  if (/\.docx$/i.test(file.name)) {
    const f = await unzip(buf, ['word/document.xml', 'docProps/custom.xml']), dec = (b) => (b ? new TextDecoder().decode(b) : '');
    return { text: xmlText(dec(f['word/document.xml'])), signed: (xmlText(dec(f['docProps/custom.xml'])).match(SIGNED_RE) || [])[0] || '' };
  }
  if (/\.pdf$/i.test(file.name)) throw new Error('En PDF kan ikke læses her. Markér teksten i PDF-filen, kopiér den, og sæt den ind i feltet.');
  const text = new TextDecoder().decode(buf);
  return { text, signed: (text.match(SIGNED_RE) || [])[0] || '' };
}
/// Selve kontrollen. Giver det, der blev fundet, i en form siden kan vise.
export async function check(verifyUrl, text, signed = '') {
  signed = signed || (String(text).match(SIGNED_RE) || [])[0] || '';
  const marks = decodeMarks(text), hashes = await fingerprints(text);
  const r = await fetch(verifyUrl, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ ids: marks.map((m) => m.id), hashes, ...(signed ? { mark: signed } : {}) }) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || 'Kontrollen svarede ikke. Prøv igen.');
  return { marks, lines: Math.max(0, hashes.length - 1), byId: d.by_id || [], byText: d.by_text || [], signed: signed ? (d.mark || { valid: false }) : null, system: d.system || 'Talt', provider: d.provider || '' };
}
const day = (d) => (d ? d.split('-').reverse().join('.') : '');
export function explain(res) {
  const out = [], sys = res.system;
  for (const m of res.marks) {
    const hit = res.byId.find((x) => x.id === m.id);
    out.push(hit ? { ok: true, text: `Teksten bærer et usynligt AI-mærke fra ${sys}. Den er ${KIND[hit.kind] || 'tekst'}, skrevet af AI den ${day(hit.date)}${hit.model ? ' med modellen ' + hit.model : ''}. Mærke-id: ${m.id}.` }
      : { ok: true, text: `Teksten bærer et usynligt AI-mærke i Talts format (${KIND[m.kind] || 'tekst'}, mærke-id ${m.id}), men mærket står ikke i loggen her. Det kan komme fra en anden installation af Talt.` });
  }
  for (const t of res.byText.filter((x) => !res.marks.some((m) => m.id === x.id)))
    out.push({ ok: true, text: `${t.hashes.length} af ${res.lines || t.hashes.length} længere linjer er genkendt som ${KIND[t.kind] || 'tekst'}, skrevet af AI i ${sys} den ${day(t.date)}. Det usynlige mærke er væk, men aftrykket af teksten passer.` });
  if (res.signed) out.push(res.signed.valid ? { ok: true, text: `Filen bærer et signeret AI-mærke, og signaturen er ægte: ${KIND[res.signed.payload.kind] || 'tekst'} fra ${res.signed.payload.sys} (${res.signed.payload.by}), ${day(String(res.signed.payload.t || '').slice(0, 10))}.` }
    : { ok: false, text: 'Filen bærer et signeret AI-mærke, men signaturen passer ikke til dette systems nøgle. Mærket er ændret eller kommer fra en anden installation.' });
  if (!out.length) out.push({ ok: false, none: true, text: `Der blev ikke fundet noget AI-mærke fra ${sys} i teksten. Det betyder ikke, at et menneske har skrevet den: mærket kan være fjernet, teksten kan være rettet, eller den kan komme fra et andet AI-system. Tale, som Talt kun har skrevet ned og renset, mærkes ikke, fordi ordene er talerens egne.` });
  return out;
}
function mount(root) {
  const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
  const txt = el('textarea', { placeholder: 'Sæt teksten ind her', rows: 9 }), file = el('input', { type: 'file', accept: '.docx,.md,.txt,.html,.pdf' }), out = el('div', { className: 'aicheck-out' });
  const go = el('button', { type: 'button', textContent: 'Tjek teksten' });
  let signed = '';
  file.onchange = async () => { if (!file.files[0]) return; try { const f = await readFile(file.files[0]); txt.value = f.text; signed = f.signed; go.click(); } catch (e) { out.replaceChildren(el('p', { className: 'bad', textContent: e.message })); } };
  txt.oninput = () => { signed = ''; };
  go.onclick = async () => {
    if (!txt.value.trim()) { out.replaceChildren(el('p', { textContent: 'Sæt en tekst ind, eller vælg en fil.' })); return; }
    out.replaceChildren(el('p', { textContent: 'Tjekker …' })); go.disabled = true;
    try { out.replaceChildren(...explain(await check(root.dataset.verify, txt.value, signed)).map((x) => el('p', { className: x.ok ? 'ok' : (x.none ? 'none' : 'bad'), textContent: x.text }))); }
    catch (e) { out.replaceChildren(el('p', { className: 'bad', textContent: e.message })); }
    go.disabled = false;
  };
  root.replaceChildren(txt, el('div', { className: 'aicheck-row' }, go, el('label', {}, 'eller vælg en fil (Word, tekst): ', file)),
    el('p', { className: 'aicheck-note', textContent: 'Teksten bliver i din browser. Kun mærke-id og aftryk af teksten (hashværdier) sendes til kontrol.' }), out);
}
if (typeof document !== 'undefined') { const root = document.getElementById('aicheck'); if (root) mount(root); }
