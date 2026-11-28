// Charge les modules du navigateur dans Node (pour les outils d'audit),
// dans le même ordre que index.html.
const path = require('path');
const fs = require('fs');
const ROOT = path.resolve(__dirname, '..');
const ORDER = ['js/core', 'js/script', 'data/skins', 'data/symbols', 'js/lexicon', 'js/glyphs', 'js/model', 'data/statblocks', 'data/statblocks.full', 'js/entities', 'js/versions', 'js/program', 'js/encoder', 'js/layout', 'js/render', 'js/describe', 'js/match'];
// Les fichiers *.full.js (données locales, non publiées) sont chargés s'ils existent,
// sauf avec SCEAU_PUBLIC=1 : on teste alors exactement ce qui est publié.
const PUBLIC = process.env.SCEAU_PUBLIC === '1';
module.exports = function load(withData = true) {
  for (const f of ORDER) {
    const p = path.join(ROOT, f + '.js');
    if (PUBLIC && f.endsWith('.full')) continue;
    if (fs.existsSync(p)) require(p);
  }
  if (withData) {
    require(path.join(ROOT, 'data', 'spells.js'));
    const full = path.join(ROOT, 'data', 'spells.full.js');
    if (!PUBLIC && fs.existsSync(full)) require(full);
  }
  return globalThis.SC;
};
