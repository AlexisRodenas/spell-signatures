/* Star — guide de lecture et lexique (généré à partir du lexique). */
(function (root) {
  'use strict';
  const SC = root.SC;
  const LEX = SC.lex;
  const p = SC.P;

  // Schéma : le cœur, le corps et l'œil, puis un arbre de satellites
  function schema(theme) {
    const t = theme;
    const txt = (x, y, s, size = 22, anchor = 'middle', w = 400) => `<text x="${x}" y="${y}" font-size="${size}" text-anchor="${anchor}" fill="${t.ink}" font-family="Georgia, serif" font-weight="${w}">${s}</text>`;
    const circ = (cx, cy, r, extra = '') => `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${t.paper}" stroke="${t.ink}" stroke-width="2.4" ${extra}/>`;
    const RC = 150;
    const RB = 255;
    let s = `<svg class="schema" viewBox="-430 -330 860 900" role="img" aria-label="Schéma d’une figure Star">`;
    s += `<circle r="${RB}" fill="none" stroke="${t.ink}" stroke-width="2.2"/>`;
    for (let i = 0; i < 24; i++) { const q = p.pt(0, 0, RB, -90 + 15 * i); s += `<circle cx="${q[0]}" cy="${q[1]}" r="3.4" fill="${t.faint}"/>`; }
    s += circ(0, 0, RC);
    s += `<path d="${SC.rosette(3, RC - 32)}" fill="none" stroke="${t.ink}" stroke-width="2"/>`;
    // barres d'incantation en 0 · 4 · 8 ; composantes entre elles (S 2 h, M 6 h, V 10 h)
    for (const a of [-90, 30, 150]) { const u = p.pt(0, 0, RC - 22, a); const v = p.pt(0, 0, RC + 22, a); s += `<path d="${p.line(u[0], u[1], v[0], v[1])}" stroke="${t.ink}" stroke-width="5"/>`; }
    for (const [k, a] of [['S', -30], ['M', 90], ['V', 210]]) { const q = p.pt(0, 0, RC, a); s += circ(q[0], q[1], 20, 'stroke-width="1.6"') + txt(q[0], q[1] + 7, k, 19, 'middle', 700); }
    // œil ; portée juste après (sens horaire), durée juste avant
    s += circ(0, -RB, 28) + `<circle cx="0" cy="${-RB}" r="6" fill="${t.ink}"/>`;
    for (const a of [-77.6, -67.4, -102.4, -112.6]) { const q = p.pt(0, 0, RB, a); s += circ(q[0], q[1], 19, 'stroke-width="1.6"'); }
    s += txt(0, -RB - 42, 'œil : ○ rituel · ● concentration', 20);
    s += txt(150, -RB + 2, 'portée', 19, 'start') + txt(-150, -RB + 2, 'durée', 19, 'end');
    s += txt(0, -RC - 54, 'incantation', 19) + txt(0, -RC - 33, '1 réaction · 2 bonus · 3 action', 14);
    s += txt(0, 112, 'V · S · M : composantes', 14);
    s += txt(0, 62, 'niveau', 19, 'middle', 700) + txt(0, 84, '(un pétale par niveau)', 15);
    // arbre de satellites : portée (sur le corps) → jet ; RÉUSSI continue le
    // cercle (même orbite, sens horaire), ÉCHOUÉ s'en va (orbite suivante)
    const sc = p.pt(0, 0, RB, 90);
    const RJ = 382;
    const yes = p.pt(0, 0, RJ, 122);
    const deg = (x) => (x * 180) / Math.PI;
    s += `<path d="${p.line(sc[0], sc[1] + 62, 0, RJ - 52)}" stroke="${t.ink}" stroke-width="2"/>`;
    s += `<path d="${p.arc(0, 0, RJ, 90 + deg(Math.asin(52 / RJ)), 122 - deg(Math.asin(48 / RJ)))}" fill="none" stroke="${t.ink}" stroke-width="2"/>`;
    s += `<path d="${p.line(0, RJ + 52, 0, 512 - 48)}" stroke="${t.ink}" stroke-width="2"/>`;
    s += circ(sc[0], sc[1], 62, `stroke="${SC.tone('#2f6fc4', t)}"`) + txt(sc[0], sc[1] + 8, 'PORTÉE', 19, 'middle', 700);
    s += circ(0, RJ, 52, `stroke="${SC.tone('#c0392b', t)}"`) + txt(0, RJ + 7, 'JET', 19, 'middle', 700);
    s += circ(yes[0], yes[1], 48) + txt(yes[0], yes[1] + 7, 'EFFET', 17, 'middle', 700);
    s += circ(0, 512, 48) + txt(0, 519, 'EFFET', 17, 'middle', 700);
    s += txt(yes[0] - 56, yes[1] - 4, 'réussi', 18, 'end') + txt(yes[0] - 56, yes[1] + 16, 'on continue le cercle', 15, 'end');
    s += txt(60, 500, 'échoué', 18, 'start') + txt(60, 520, 'on s’en va', 15, 'start');
    s += txt(70, 340, 'artère', 16, 'start');
    return s + '</svg>';
  }

  function lexGrid(cat, theme) {
    const ids = LEX.order.filter((id) => LEX.items[id].cat === cat && !LEX.items[id].hidden);
    return `<div class="lex">${ids.map((id) => {
      const it = LEX.items[id];
      const note = [it.latin ? `« ${it.latin} »` : '', it.note].filter(Boolean).join(' — ');
      return `<div>${SC.glyphIcon(id, 34, theme)}<span><b>${SC.esc(it.fr)}</b>${note ? `<small>${SC.esc(note)}</small>` : ''}</span></div>`;
    }).join('')}</div>`;
  }
  // une rangée d'exemples : [[id, légende], …]
  const exRow = (theme, list) => `<div class="lex">${list.map(([id, lab]) => `<div>${SC.glyphIcon(id, 34, theme)}<span><b>${SC.esc(lab)}</b></span></div>`).join('')}</div>`;
  // une syllabe de l'écriture
  function unitIcon(u, theme, size = 30) {
    const d = SC.script.unitPath(u, 0, 0, 1);
    return `<svg width="${size}" height="${size}" viewBox="-1.25 -1.25 2.5 2.5"><path d="${d}" fill="none" stroke="${theme.ink}" stroke-width="0.16" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  }
  function scriptTables(theme) {
    const V = ['a', 'e', 'i', 'o', 'u', 'ae', 'oe', 'au', 'eu', 'ei', 'ui'];
    const C = [['p', 'p'], ['b', 'b'], ['t', 't, th'], ['d', 'd'], ['k', 'c, k, ch'], ['kw', 'qu'], ['ɡ', 'g'], ['f', 'f, ph'], ['s', 's'], ['z', 'z'], ['h', 'h'], ['m', 'm'], ['n', 'n'], ['l', 'l'], ['ʁ', 'r'], ['j', 'j'], ['w', 'v']];
    let h = '<p><b>Voyelles</b> — les arêtes du contour :</p><div class="num-table">';
    for (const v of V) h += `<div>${unitIcon({ v }, theme)}<br>${v}</div>`;
    h += '</div><p><b>Consonnes</b> — les traits intérieurs :</p><div class="num-table">';
    for (const [c, lat] of C) h += `<div>${unitIcon({ c }, theme)}<br>${SC.esc(lat)}</div>`;
    h += '</div><p><b>Syllabes</b> — une consonne et une voyelle se superposent ; voyelle puis consonne = un petit cercle au centre :</p><div class="num-table">';
    for (const [c, v, vc, lab] of [['m', 'a', false, 'ma'], ['n', 'u', false, 'nu'], ['s', 'u', true, 'us'], ['l', 'u', false, 'lu'], ['k', 'ae', false, 'cae'], ['m', 'o', true, 'om']]) h += `<div>${unitIcon({ c, v, vc }, theme)}<br>${lab}</div>`;
    return h + '</div>';
  }
  function counts() {
    let base = 0, der = 0, wr = 0;
    for (const id of LEX.order) {
      const it = LEX.items[id];
      if (it.hidden) continue;
      if (it.written && it.latin) wr++;
      else if (it.derived || it.written) der++;
      else base++;
    }
    return { base, der, wr };
  }
  SC.lexCounts = counts;
  function rules(theme) {
    const c = counts();
    let h = `<h3>Moins de symboles : des règles plutôt que des dessins</h3>
      <p>Star n’a que <b>${c.base} pictogrammes de base</b> (dont tes 14 formes de types de dégâts et tes symboles) ; ${c.der} glyphes se <b>déduisent</b> d’une règle et ${c.wr} noms sont <b>écrits</b>.</p>`;
    h += `<p><b>L’inverse</b> : une barre au-dessus d’un glyphe (comme Ā en logique) donne son contraire. Un être barré dans une portée = « sauf » cet être.</p>`;
    h += exRow(theme, [['success', 'réussir'], ['fail', 'échouer'], ['hit', 'toucher'], ['miss', 'rater'], ['advantage', 'avantage'], ['disadvantage', 'désavantage'], ['boost', 'ajouter'], ['inflict', 'retirer'], ['push', 'repousser'], ['pull', 'attirer'], ['summon', 'invoquer'], ['banish', 'bannir'], ['startTurn', 'début du tour'], ['endTurn', 'fin du tour'], ['yes', 'vrai (⊤)'], ['no', 'faux / sinon'], ['enter', 'entrer'], ['leave', 'sortir'], ['undead', 'mort-vivant'], ['~undead', 'sauf mort-vivant']]);
    h += `<p><b>Les verbes sont des opérateurs</b> : Ψ ajoute à la cible (soins, bonus, un état), Ψ barré retire (dégâts, fin d’un état ou d’un sort), « = » la transforme, « · » multiplie : · ½ = résistance (et la moitié des dégâts), · 0 = immunité ou « empêcher », · 2 = vulnérabilité.</p>`;
    h += exRow(theme, [['boost', 'ajouter'], ['inflict', 'retirer'], ['set', 'devenir (=)'], ['resist', '· ½'], ['immune', '· 0'], ['vulnerable', '· 2']]);
    h += `<p><b>Les zones</b> se composent de formes simples ; le point (ton symbole) marque l’origine. Les nombres suivent la forme, dans l’ordre de ses dimensions (rayon ou longueur, puis largeur, puis hauteur).</p>`;
    h += exRow(theme, [['point', 'point'], ['sphere', 'point + cercle = sphère'], ['cube', 'point + carré = cube'], ['cone', 'cône (en volume)'], ['line', 'point · trait couché = ligne'], ['cylinder', 'cylindre (en volume)'], ['square', 'carré seul = surface'], ['wallZone', 'point · trait debout = mur']]);
    h += `<p><b>Le temps</b> : un seul sablier ; son rang (nombre de points) donne l’unité. « 0 sablier » = instantané, ∞ = sans limite.</p>`;
    h += exRow(theme, [['round', 'round'], ['minute', 'minute'], ['hour', 'heure'], ['day', 'jour'], ['year', 'année'], ['instant', 'instantané'], ['infinite', 'sans limite']]);
    h += `<p><b>Les pointillés</b> = affaibli ou temporaire : PV temporaires, composante consommée.</p>`;
    h += `<h3>L’écriture : les noms en latin, avec les glyphes du spell signature</h3>
      <p>Les êtres, les choses, les plans et les états n’ont pas de pictogramme : leur nom est <b>écrit en latin</b> avec les glyphes phonétiques du V6. On se sert du <b>modèle 3 « D20 sur arête »</b> : un d20 posé sur une arête, vu de face (un hexagone à base plate et ses arêtes intérieures). Un glyphe = une syllabe : la <b>voyelle</b> = des arêtes voisines du contour (tracées d’un seul tenant), la <b>consonne</b> = des traits intérieurs (le trait central et quatre chevrons) ; voyelle puis consonne = un petit cercle au centre. Les syllabes d’un mot forment un bloc, lu de gauche à droite puis de haut en bas. Un nom absent du dictionnaire s’écrit tel qu’il se prononce (ex. « elfus »).</p>`;
    h += scriptTables(theme);
    h += `<p><b>Le nom suffit</b> : pas de cadre. « ens » = une créature, « orbis » = un autre plan ; <b>∀</b> « chaque » se met devant le nom : ∀ ens = chaque créature, ∀ humanus = chaque humanoïde.</p>`;
    h += exRow(theme, [['creature', 'ens (créature)'], ['crowd', '∀ chaque'], ['humanoid', 'humanus'], ['object', 'res (objet)'], ['plane', 'orbis (autre plan)'], ['feywild', 'silva (Féerie)'], ['paralyzed', 'rigidus (paralysé)'], ['dim', 'obscura (lumière faible)']]);
    return h;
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
    h += `<p>Une figure <b>Star</b> a le visuel du spell signature et la logique du Sceau. Au centre, le <b>cœur</b> porte ce qui ne change pas la logique du sort ; autour, le <b>corps</b> porte la <b>constellation</b> : chaque bloc du programme est un satellite (une <b>veine</b>), relié à son parent par une <b>artère</b>.</p>
      <ol>
        <li><b>Le cœur</b> : la <b>rosace</b> donne le niveau (un pétale par niveau ; 1 = un ovale ; vide = sort mineur). Comme dans le spell signature, son bord a 12 emplacements (0 = midi). Les <b>barres</b> d’incantation sont en 0, 4 et 8 : une réaction = la barre de midi, une action bonus = les barres de 4 h et 8 h, une action = les trois ; sinon des perles à midi (nombre + unité). Les <b>composantes</b> sont entre les barres : S (main) à 2 h, M (bourse ; en pointillés = consommée) à 6 h, suivie de son coût, V (son) à 10 h. Le déclencheur d’une réaction suit la barre de midi.</li>
        <li><b>Le corps et l’œil</b> : l’œil, à midi sur le corps, porte un cercle si le sort est un rituel et un point s’il demande la concentration. Juste après l’œil (sens horaire), les perles de la <b>portée</b> ; juste avant, celles de la <b>durée</b>. Les points gris sont les emplacements « fantômes » du spell signature.</li>
        <li><b>Les veines</b> : les blocs du premier niveau sont posés sur le corps. Quand c’est possible, la chaîne <b>s’enroule autour du corps</b> : chaque veine suit la précédente dans le sens horaire, reliée par une artère en arc (sur le corps, l’artère remplace le trait du corps) ; un second sous-bloc monte sur l’orbite suivante, juste au-dessus, et continue à tourner. Après un jet, la place dit l’issue : <b>réussi = on continue le cercle</b>, <b>échoué = on s’en va</b> vers l’orbite suivante. Sinon, les sous-blocs s’accrochent en éventail vers l’extérieur. Le <b>centre</b> d’une veine dit l’essentiel, les <b>perles</b> de son bord (les organes) donnent le détail, une donnée par perle, lues dans le sens horaire en partant du côté du cœur (de l’artère).</li>
        <li><b>Couleurs</b> (bouton « N&amp;B » pour tout passer à l’encre) : portée bleu, condition rouge, moment vert, suite gris, effet orange, fiche violet — une veine colore ses perles, ses glyphes et les artères qui en partent. Dans le cœur : rosace dorée, incantation brune, composantes sarcelle ; sur le corps : portée framboise, durée verte.</li>
        <li><b>Portée</b> — cercle plein (bleu) : au centre <i>pour qui</i> (cibles, chaque créature de la zone, vous, la créature invoquée) ; perles : nombre, zone (origine, forme, taille), filtres, restrictions (taille, PV, écart, seuil de caractéristique : INT = &lt; 4 = « Intelligence 4 ou moins », barrée = « sauf celles-là » ; les êtres non affectés sont barrés). La zone : origine, forme composée, puis ses dimensions.</li>
        <li><b>Condition</b> — cercle épais (rouge), sans entaille : au centre le jet (hexagone = sauvegarde, carré = test, viseur = attaque ; le rayon plein désigne la caractéristique). L’issue se lit à sa <b>place</b> : <b>réussi</b> (la cible réussit sa sauvegarde ou son test, l’attaque touche) = <b>on continue le cercle</b>, sur la même orbite dans le sens horaire ; <b>échoué</b> (la cible échoue, l’attaque rate) = <b>on s’en va</b> vers l’orbite suivante — plusieurs suites d’un échec s’y rangent côte à côte. Les artères sont toujours pleines et portent un <b>nerf</b> avec la marque de l’issue (hexagone coché = réussi, le même barré = échoué ; viseur = touche, viseur barré = rate). Quand la figure ne peut pas s’enrouler (éventail), la réussite vient en premier dans le sens horaire. <b>Condition « si … » sur un fait</b> (pas un jet) : au centre le fait testé (cœur ≤ N, cœur = 0, un nom écrit, un état, une caractéristique : INT = &lt; 5, « 3 × échoue ») ; issues ⊤ vrai / ⊤ barré sinon ; elles s’imbriquent en cascade (« si … sinon si … »).</li>
        <li><b>Tirage</b> — le même cercle rouge, avec au centre <b>le dé qu’on lance</b> (losange = d8, hexagone à triangle = d20 ; « 2 » devant = deux dés). Les issues partent <b>en éventail</b>, chacune sur son propre trait, et le <b>nerf</b> du trait porte les valeurs du dé qui y mènent (« 1 », « 2–6 »), comme le nerf d’une issue de jet. Une valeur sans trait ne fait rien. « Relancer le tirage » = le dé dans une boucle, « 2 × » et les valeurs gardées (« roll twice more, rerolling any 8 » = 2 × 1–7).</li>
        <li><b>Moment</b> — double cercle (vert) : au centre <i>quand</i> (début ou fin de tour, à chaque tour, entrée dans la zone, coup au but (viseur), « quand une créature la touche » (contre + viseur : ce qui suit frappe l’attaquant), « quand elle subit des dégâts » (éclat + cœur), « par son action, pour se libérer » (▶ puis un test), « quand elle se déplace » (la flèche de déplacement ; perles : ✓ volontairement, ≥ 5 = d’au moins 5 pieds, boucle 5 = tous les 5 pieds parcourus), « quand elle lance un sort » (la baguette), fin du sort…).</li>
        <li><b>Suite</b> — cercle pointillé : ses blocs s’enchaînent dans l’ordre des flèches.</li>
        <li><b>Effet</b> — cercle fin : au centre l’objet (tes formes de types de dégâts, attributs, ou un nom écrit : état, être, chose) ; perles : le verbe (un opérateur), la quantité (dés, bonus… ; « · ½ » = la moitié), la durée propre (nombre + sablier, ou des dés + sablier : 3 □ ⧗ = 3d6 minutes), pour qui ou le plan d’origine (une perle plus grande quand elle porte un nom écrit). Une créature invoquée avec fiche devient une <b>fiche</b> (cercle double, violet) entourée de ses satellites en fleur, lus dans le sens horaire : CA, PV, déplacement et sens, chaque attaque, résistances, immunités, chaque capacité.</li>
      </ol>
      <p>Un <b>clic sur une veine</b> l’agrandit ; un nouveau clic remonte. La <b>molette</b> zoome autour du curseur ; une figure zoomée se <b>déplace en la glissant</b>. Un clic sur une ligne de la lecture montre la partie de la figure qui la dit.</p>
      <p><b>Montée en niveau</b> : elle n’est pas dessinée. Un sort lancé à plus haut niveau est un autre sort, plus puissant.</p>
      <p><b>Règles implicites</b> : un nombre égal à 1 n’est pas écrit ; un emplacement vide signifie « rien » ; un sort qui laisse un choix a une figure par choix (boutons « Versions »).</p>`;
    if (ex) {
      h += `<p>Exemple : <b>Hold Person</b></p><div style="max-width:320px">${SC.renderSVG(ex, { theme, size: 320 })}</div>
      <p class="hint">Portée « 1 humanoïde (humanus, dans une arche) que vous voyez » (sur le corps) → condition (sauvegarde de Sagesse) dont seule l’issue « rate » a un effet : ajouter (Ψ) l’état paralysé (rigidus, dans un octogone), et un moment « à la fin de chacun de ses tours » (début du tour barré, boucle) qui mène à une nouvelle condition dont l’issue « réussit » retire (Ψ barré) la paralysie.</p>`;
    }
    h += '</div></div>';
    h += `<h3>Les nombres : tes chiffres (Skin/Number), combinés à la manière cistercienne</h3><p>Un seul glyphe pour tout nombre de 1 à 9999 : une hampe verticale ; les <b>unités</b> en haut à droite, les <b>dizaines</b> en haut à gauche, les <b>centaines</b> en bas à droite, les <b>milliers</b> en bas à gauche (bouton « 0-9 » pour des chiffres arabes).</p>${numerals(theme)}`;
    h += `<h3>Les dés</h3><p>Le nombre de dés est écrit juste avant la forme du dé : « 8 □ » = 8d6.</p>${dice(theme)}`;
    h += `<h3>Les caractéristiques</h3><p>Le cadre dit le type de jet (hexagone = sauvegarde, carré = test, rose = valeur) et le rayon plein désigne la caractéristique : le corps à droite, l’esprit à gauche.</p>${abilities(theme)}`;
    h += rules(theme);
    h += `<h3>Lexique complet</h3>`;
    for (const cat of Object.keys(LEX.cats)) if (cat !== 'school') h += `<h3>${SC.esc(LEX.cats[cat].fr)}</h3>${lexGrid(cat, theme)}`;
    return h + '</div>';
  };
})(typeof window !== 'undefined' ? window : globalThis);
