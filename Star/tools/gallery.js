// Écrit une planche HTML de tous les glyphes du lexique (contrôle visuel).
const fs = require('fs');
const SC = require('./load')(false);
const out = process.argv[2] || 'gallery.html';
const th = SC.themes.light;
let html = `<html><body style="background:${th.paper};font:12px sans-serif;margin:10px">`;
let cat = null;
for (const id of SC.lex.order) {
  const it = SC.lex.items[id];
  if (it.cat !== cat) { cat = it.cat; html += `<h3 style="clear:both;margin:6px 0">${SC.lex.cats[cat].fr}</h3>`; }
  html += `<div style="float:left;width:92px;height:96px;text-align:center">${SC.glyphIcon(id, 58, th)}<br>${it.fr}</div>`;
}
html += `<h3 style="clear:both">Jets paramétrés</h3>`;
for (const a of Object.keys(SC.lex.abilities)) for (const b of ['save', 'check', 'score'])
  html += `<div style="float:left;width:92px;height:96px;text-align:center">${SC.glyphIcon(b + ':' + a, 58, th)}<br>${b} ${a}</div>`;
for (const a of ['melee', 'ranged']) html += `<div style="float:left;width:92px;height:96px;text-align:center">${SC.glyphIcon('attack:' + a, 58, th)}<br>${a}</div>`;
html += `<h3 style="clear:both">Chiffres cisterciens & dés</h3>`;
for (const n of [0,1,2,3,4,5,6,7,8,9,10,15,20,30,60,90,120,150,300,500,1000,2024]) {
  html += `<div style="float:left;width:60px;height:86px;text-align:center"><svg width="40" height="60" viewBox="-50 -50 100 100">${SC.drawParts([{d:SC.cistercian(n),t:'s'}],0,0,90,th.ink,th)}</svg><br>${n}</div>`;
}
for (const d of [4,6,8,10,12,20]) html += `<div style="float:left;width:60px;height:86px;text-align:center"><svg width="50" height="50" viewBox="-50 -50 100 100">${SC.drawParts([{d:SC.diePath(d),t:'s'}],0,0,90,th.ink,th)}</svg><br>d${d}</div>`;
fs.writeFileSync(out, html + '</body></html>');
console.log('écrit', out);
