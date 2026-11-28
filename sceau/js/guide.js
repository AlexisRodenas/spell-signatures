/* Sceau — guide de lecture et lexique (généré à partir du lexique). */
(function (root) {
  'use strict';
  const SC = root.SC;
  const LEX = SC.lex;
  const p = SC.P;

  // Schéma : la couronne, puis les quatre formes de blocs
  function schema(theme) {
    const G = SC.geom;
    const t = theme;
    const txt = (x, y, s, size = 26, anchor = 'middle', w = 400) => `<text x="${x}" y="${y}" font-size="${size}" text-anchor="${anchor}" fill="${t.ink}" font-family="Georgia, serif" font-weight="${w}">${s}</text>`;
    let s = `<svg class="schema" viewBox="-540 -565 1080 1105" role="img" aria-label="Schéma d’un sceau">`;
    s += `<circle r="${G.R_RIM}" fill="${t.paper2}" stroke="${t.ink}" stroke-width="3"/>`;
    s += `<circle r="${G.CROWN_IN}" fill="none" stroke="${t.ink}" stroke-width="1.5"/>`;
    for (let i = 0; i < 3; i++) {
      const a = -90 + i * 120;
      s += `<path d="${p.poly([p.pt(0, 0, G.R_RIM + 26, a), p.pt(0, 0, G.R_RIM, a - 6), p.pt(0, 0, G.R_RIM, a + 6)])}" fill="${t.ink}"/>`;
    }
    for (const a of [-45, 45, 135, 225]) { const u = p.pt(0, 0, G.CROWN_IN, a); const v = p.pt(0, 0, G.R_RIM, a); s += `<path d="${p.line(u[0], u[1], v[0], v[1])}" stroke="${t.faint}" stroke-width="2"/>`; }
    const lab = (a, r, str, size = 26) => { const q = p.pt(0, 0, r, a); return txt(q[0], q[1] + size * 0.35, str, size); };
    s += lab(-90, G.CROWN_MID, 'Incantation', 26) + txt(G.CROWN_MID, -6, 'Compo-', 20) + txt(G.CROWN_MID, 18, 'santes', 20);
    s += lab(90, G.CROWN_MID, 'Portée') + lab(180, G.CROWN_MID, 'Durée', 24) + lab(-90, G.R_RIM + 48, 'une dent par niveau', 22);
    // portée
    s += `<circle cx="-170" cy="-160" r="150" fill="${t.paper}" stroke="${t.ink}" stroke-width="3"/>`;
    s += `<path d="${p.arc(-170, -160, 128, 220, 320)}" stroke="${t.faint}" stroke-width="18" fill="none" stroke-linecap="round"/>`;
    s += txt(-170, -235, 'pour qui', 19) + txt(-170, -150, 'PORTÉE', 26, 'middle', 700) + txt(-170, -115, 'ce qu’elle', 19) + txt(-170, -92, 'contient', 19);
    // condition
    s += `<circle cx="170" cy="-160" r="150" fill="${t.paper}" stroke="${t.ink}" stroke-width="3"/>`;
    s += `<path d="${p.line(170, -270, 170, -10)}" stroke="${t.ink}" stroke-width="2"/>`;
    s += txt(170, -248, '● jet ✓', 22) + txt(108, -150, 'raté', 21) + txt(108, -125, '(touché)', 17) + txt(232, -150, 'réussi', 21) + txt(232, -125, '(raté)', 17) + txt(170, -50, 'CONDITION', 22, 'middle', 700);
    // moment
    s += `<circle cx="-170" cy="170" r="150" fill="${t.paper}" stroke="${t.ink}" stroke-width="2"/><circle cx="-170" cy="170" r="140" fill="none" stroke="${t.ink}" stroke-width="1"/>`;
    const hp = p.pt(-170, 170, 150, 210);
    s += `<path d="${p.head(hp[0], hp[1], 300, 20, 30)}" stroke="${t.ink}" stroke-width="3" fill="none"/>`;
    s += txt(-170, 95, 'quand', 19) + txt(-170, 180, 'MOMENT', 26, 'middle', 700);
    // effet
    s += `<circle cx="170" cy="170" r="150" fill="${t.paper}" stroke="${t.ink}" stroke-width="2"/>`;
    s += txt(170, 180, 'OBJET', 26, 'middle', 700) + txt(80, 178, 'verbe', 18) + txt(260, 172, 'pour qui', 15) + txt(260, 190, 'ou plan', 15) + txt(170, 90, 'quantité', 19) + txt(170, 265, 'durée propre', 18);
    return s + '</svg>';
  }

  function lexGrid(cat, theme) {
    const ids = LEX.order.filter((id) => LEX.items[id].cat === cat && !LEX.items[id].hidden);
    return `<div class="lex">${ids.map((id) => {
      const it = LEX.items[id];
      return `<div>${SC.glyphIcon(id, 34, theme)}<span><b>${SC.esc(it.fr)}</b>${it.note ? `<small>${SC.esc(it.note)}</small>` : ''}</span></div>`;
    }).join('')}</div>`;
  }
  function numerals(theme) {
    const cell = (n) => `<div><svg width="30" height="44" viewBox="-40 -55 80 110">${SC.drawParts([{ d: SC.cistercian(n), t: 's' }], 0, 0, 96, theme.ink, theme)}</svg><br>${n}</div>`;
    let h = '<div class="num-table">';
    for (const n of [1, 2, 3, 4, 5, 6, 7, 8, 9]) h += cell(n);
    h += '</div><div class="num-table" style="margin-top:6px">';
    for (const n of [10, 20, 50, 100, 300, 1000, 15, 60, 120, 150, 500]) h += cell(n);
    return h + '</div>';
  }
  function dice(theme) {
    return '<div class="num-table">' + [4, 6, 8, 10, 12, 20].map((d) => `<div><svg width="40" height="40" viewBox="-50 -50 100 100">${SC.drawParts([{ d: SC.diePath(d), t: 's' }], 0, 0, 92, theme.ink, theme)}</svg><br>d${d}</div>`).join('') + '</div>';
  }
  function abilities(theme) {
    return '<div class="lex">' + Object.entries(LEX.abilities).map(([k, a]) => `<div>${SC.glyphIcon('save:' + k, 34, theme)}<span><b>${a.fr}</b><small>rayon vers ${{ str: 'le haut à droite', dex: 'la droite', con: 'le bas à droite', int: 'le haut à gauche', wis: 'la gauche', cha: 'le bas à gauche' }[k]}</small></span></div>`).join('') + '</div>';
  }

  SC.renderGuide = function renderGuide(theme) {
    const rec = (root.SCEAU_SPELLS || []).find((s) => s.name === 'Hold Person');
    const ex = rec ? SC.encodeAll(rec).versions[0].ast : null;
    let h = '<div class="guide">';
    h += `<div class="guide-grid"><div>${schema(theme)}</div><div>`;
    h += `<p>Un <b>sceau</b> se lit comme un petit programme. Autour, la <b>couronne</b> dit comment on lance le sort ; dedans, des <b>blocs emboîtés</b> disent ce qu’il fait. Un cercle contient tout ce qui dépend de lui, exactement comme une ligne de code indentée sous un « si » ou un « pour chaque ».</p>
      <ol>
        <li><b>Le pourtour</b> : une dent par niveau de sort (aucune dent, cercle pointillé = sort mineur).</li>
        <li><b>La couronne</b>, lue comme une horloge : à midi l’<b>incantation</b> (temps, déclencheur, rituel, ⇡✱ amélioration particulière), à 3 h les <b>composantes</b>, à 6 h la <b>portée</b>, à 9 h la <b>durée</b> (losange pointé = concentration).</li>
        <li><b>Portée</b> — cercle simple dont le bord porte une inscription : <i>pour qui</i> vaut ce qu’il contient (des cibles, les créatures d’une zone, vous, la créature invoquée), avec ses restrictions (taille, PV, écart, crochets barrés = êtres non affectés).</li>
        <li><b>Condition</b> — sur le bord : [marque] [jet] [marque] ; le cercle est coupé : à gauche ce qui arrive si la cible <b>rate</b> sa sauvegarde (ou si l’attaque <b>touche</b>), à droite si elle <b>réussit</b> (ou si l’attaque rate). Si une seule issue a un effet, le cercle n’est pas coupé et ne garde que sa marque.</li>
        <li><b>Moment</b> — double cercle avec une flèche d’entrée ; le bord dit <i>quand</i> : début ou fin de tour (suivi d’une boucle = à chaque tour), entrée dans la zone, prochain coup au but, action à chaque tour, fin du sort…</li>
        <li><b>Suite</b> — cercle pointillé : ses blocs s’enchaînent dans l’ordre des flèches.</li>
        <li><b>Effet</b> — la feuille : verbe à gauche, objet au centre, quantité en haut, durée propre en bas, à droite pour qui (ou le plan d’origine d’une créature appelée). Une créature invoquée avec fiche devient une <b>fiche</b> ligne par ligne.</li>
      </ol>
      <p>N’importe quel bloc peut contenir n’importe quel bloc : on peut donc écrire des sorts aussi complexes qu’on veut (une condition dans un moment dans une portée…). Un <b>clic sur un cercle</b> l’agrandit ; un clic sur une ligne de la lecture zoome sur le bloc correspondant.</p>
      <p><b>Règles implicites</b> : un nombre égal à 1 n’est pas écrit ; un emplacement vide signifie « rien » ; un sort qui laisse un choix a une figure par choix (boutons « Versions »).</p>`;
    if (ex) {
      h += `<p>Exemple : <b>Hold Person</b></p><div style="max-width:320px">${SC.renderSVG(ex, { theme, size: 320 })}</div>
      <p class="hint">Portée « 1 humanoïde que vous voyez » → condition (sauvegarde de Sagesse) dont seule l’issue « raté » a un effet : cadenas + paralysé, et un moment « à la fin de chacun de ses tours » qui contient une nouvelle condition dont l’issue « réussi » met fin (✕) à la paralysie.</p>`;
    }
    h += '</div></div>';
    h += `<h3>Les nombres : chiffres cisterciens</h3><p>Un seul glyphe pour tout nombre de 1 à 9999 : une hampe verticale ; les <b>unités</b> en haut à droite, les <b>dizaines</b> en haut à gauche, les <b>centaines</b> en bas à droite, les <b>milliers</b> en bas à gauche (bouton « 0-9 » pour des chiffres arabes).</p>${numerals(theme)}`;
    h += `<h3>Les dés</h3><p>Le nombre de dés est écrit juste avant la forme du dé : « 8 □ » = 8d6.</p>${dice(theme)}`;
    h += `<h3>Les caractéristiques</h3><p>Le cadre dit le type de jet (hexagone = sauvegarde, carré = test, rose = valeur) et le rayon plein désigne la caractéristique : le corps à droite, l’esprit à gauche.</p>${abilities(theme)}`;
    for (const cat of Object.keys(LEX.cats)) if (cat !== 'school') h += `<h3>${SC.esc(LEX.cats[cat].fr)}</h3>${lexGrid(cat, theme)}`;
    return h + '</div>';
  };
})(typeof window !== 'undefined' ? window : globalThis);
