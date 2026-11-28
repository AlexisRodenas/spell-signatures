// Planche de figures : node tools/sheet.js out.html "Fireball" "Summon Beast#2" ...
// (#k = k-ième version du sort)
const fs = require('fs');
const SC = require('./load')();
const S = globalThis.SCEAU_SPELLS;
const [out, ...names] = process.argv.slice(2);
const mode = process.env.NUM || 'cistercian';
const th = process.env.THEME === 'dark' ? SC.themes.dark : SC.themes.light;
let html = `<html><body style="background:${th.paper};margin:0;font:14px sans-serif;color:${th.ink}">`;
for (const arg of names) {
  const [n, k] = arg.split('#');
  const r = S.find((s) => s.name.toLowerCase() === n.toLowerCase()) || S.find((s) => s.name.toLowerCase().includes(n.toLowerCase()));
  if (!r) continue;
  const { versions } = SC.encodeAll(r);
  const v = versions[Math.min(versions.length - 1, (+k || 1) - 1)];
  const ov = SC.overlaps(SC.layout(v.ast, { theme: th, numerals: mode }));
  html += `<div style="display:inline-block;width:520px;text-align:center;vertical-align:top">${SC.renderSVG(v.ast, { theme: th, numerals: mode, size: 500 })}<br><b>${r.name}</b>${v.label ? ' — ' + v.label : ''} ${ov.length ? '<span style="color:red">chevauchements: ' + ov.length + '</span>' : ''}</div>`;
}
fs.writeFileSync(out, html + '</body></html>');
