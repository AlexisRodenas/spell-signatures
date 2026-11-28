// Planche de figures : node tools/sheet.js out.html "Fireball" "Summon Beast#2" ...
// (#k = k-ième version du sort). MONO=1 pour le noir et blanc, THEME=dark.
const fs = require('fs');
const SC = require('./load')();
const S = globalThis.SCEAU_SPELLS;
const [out, ...names] = process.argv.slice(2);
const mode = process.env.NUM || 'cistercian';
const mono = !!process.env.MONO;
const th = process.env.THEME === 'dark' ? SC.themes.dark : SC.themes.light;
const W = +process.env.W || 520;
let html = `<html><head><meta charset="utf-8"></head><body style="background:${th.paper};margin:0;font:14px sans-serif;color:${th.ink}">`;
for (const arg of names) {
  const [n, k] = arg.split('#');
  const r = S.find((s) => s.name.toLowerCase() === n.toLowerCase()) || S.find((s) => s.name.toLowerCase().includes(n.toLowerCase()));
  if (!r) { console.error('introuvable :', n); continue; }
  const { versions } = SC.encodeAll(r);
  const v = versions[Math.min(versions.length - 1, (+k || 1) - 1)];
  const ov = SC.overlaps(SC.layout(v.ast, { theme: th, numerals: mode, mono }));
  html += `<div style="display:inline-block;width:${W}px;text-align:center;vertical-align:top;margin-bottom:8px">${SC.renderSVG(v.ast, { theme: th, numerals: mode, mono, size: W - 20 })}<br><b>${r.name}</b>${v.label ? ' — ' + v.label : ''} ${ov.length ? '<span style="color:red">chevauchements : ' + ov.length + '</span>' : ''}</div>`;
}
fs.writeFileSync(out, html + '</body></html>');
