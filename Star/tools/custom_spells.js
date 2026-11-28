// Sorts maison pour éprouver le langage : des mécaniques que les sorts officiels
// n'ont pas (ou peu). Chaque sort a sa fiche (comme le formulaire « Sort depuis
// un texte ») et ce que la LECTURE de sa figure doit dire (expect : une
// expression régulière par idée) ou ne doit pas dire (never). Utilisé par
// tools/custom_test.js.
const base = { trigger: '', ritual: false, material: '', attack: '', save: '', category: '', source: 'Sort personnalisé', components: { v: true, s: true, m: false } };
const S = (o) => Object.assign({}, base, o);

module.exports = [
  {
    rec: S({
      name: 'Kamehameha', level: 5, school: 'evocation', castingTime: '1 Action', range: 'Self (100-foot line)', area: 'line 100 ft', duration: '1 Minute', concentration: true, save: 'DEX',
      description: 'You cup your hands at your side and gather energy. Until the spell ends, you can use your action on each of your turns to keep charging: each time you do, the damage of the beam increases by 2d10, to a maximum of 12d10. As a bonus action, you release a beam of blue energy in a line 100 feet long and 5 feet wide. Each creature in the line must make a Dexterity saving throw. A creature takes 6d10 force damage on a failed save, or half as much damage on a successful one. A creature that fails the save is also pushed 15 feet away from you. The spell then ends.',
    }),
    expect: {
      'ligne de 100 pieds': /ligne de 100 pieds/,
      'largeur 5 pieds': /5 pieds de large/,
      'sauvegarde de Dextérité': /sauvegarde de Dextérité/,
      '6d10 force': /6d10 dégâts de force/,
      'moitié si réussite': /moitié de 6d10/,
      'repoussé de 15 pieds, au moment du tir': /action bonus[\s\S]*Repousse[^\n]*15/,
      'charge : +2d10 par action': /Par une action[\s\S]*Augmente[^\n]*2d10/,
      'lâcher par une action bonus': /action bonus[\s\S]*6d10/,
    },
  },
  {
    rec: S({
      name: 'Extension de territoire', level: 8, school: 'conjuration', castingTime: '1 Action', range: 'Self (60-foot radius)', area: 'sphere 60 ft', duration: '1 Minute', concentration: true,
      description: 'You unfold your inner world into a 60-foot-radius sphere centered on you. For the duration, the sphere is sealed: creatures can\'t enter or leave it. Your spell attacks against creatures inside the sphere automatically hit, and creatures of your choice inside the sphere have disadvantage on saving throws against your spells. At the start of each of its turns, each creature of your choice inside the sphere takes 4d8 psychic damage. When the spell ends, you suffer one level of exhaustion.',
    }),
    expect: {
      'sphère de 60 pieds sur vous': /sphère de 60 pieds[^\n]*sur vous/,
      'ni entrer ni sortir': /Empêche[^\n]*entrant[^\n]*sortant|Empêche[^\n]*sortant[^\n]*entrant/,
      'vos attaques réussies d’office': /vous \(le lanceur\)[\s\S]*jet d’attaque[^\n]*d’office/,
      'désavantage aux sauvegardes (pour eux)': /Pour chaque créature[^\n]*sphère[\s\S]*Désavantage[^\n]*sauvegarde/,
      '4d8 psychique au début de son tour': /début de chacun de ses tours[\s\S]*4d8 dégâts psychiques/,
      'épuisement pour vous à la fin': /prend fin[\s\S]*épuisement/,
    },
  },
  {
    rec: S({
      name: 'Foudre rebondissante', level: 4, school: 'evocation', castingTime: '1 Action', range: '120 ft', duration: 'Instantaneous', attack: 'Ranged',
      description: 'A bolt of lightning strikes one creature you can see within range, then leaps to up to three other creatures within 30 feet of the first. Make a ranged spell attack against each target. On a hit, a target takes 3d8 lightning damage.',
    }),
    expect: {
      'attaque à distance': /attaque de sort à distance/,
      '3d8 foudre': /3d8 dégâts de foudre/,
      'jusqu’à 4 cibles (1 + 3)': /jusqu’à 4 créatures/,
      '30 pieds entre les cibles': /30 pieds au plus/,
    },
  },
  {
    rec: S({
      name: 'Lien de vie', level: 3, school: 'abjuration', castingTime: '1 Action', range: 'Touch', duration: '1 Hour', concentration: true,
      description: 'You link your life force to a willing creature you touch. Until the spell ends, whenever the target takes damage, it takes only half of that damage, and you take the other half.',
    }),
    expect: {
      'créature consentante': /consentante/,
      'quand la cible subit des dégâts': /subit des dégâts/,
      'moitié pour la cible': /consentante[\s\S]*Résistance aux dégâts/,
      'l’autre moitié pour vous': /vous \(le lanceur\)[\s\S]*moitié dégâts/,
    },
  },
  {
    rec: S({
      name: 'Malédiction du sablier', level: 4, school: 'necromancy', castingTime: '1 Action', range: '60 ft', duration: 'Instantaneous', save: 'CON',
      description: 'One creature you can see within range must succeed on a Constitution saving throw or age 10 years. A creature that fails is also slowed: its speed is halved and it can\'t take reactions until the end of its next turn.',
    }),
    expect: {
      'sauvegarde de Constitution': /sauvegarde de Constitution/,
      'vieillit de 10 ans si échec': /si la cible échoue :[\s\S]*âge[^\n]*10 ans/,
      'vitesse divisée par 2': /vitesse[^\n]*moitié|moitié[^\n]*vitesse/,
      'pas de réaction': /Empêche[^\n]*réaction/,
      'jusqu’à la fin de son prochain tour': /fin de son prochain tour|pendant 1 round/,
    },
  },
  {
    rec: S({
      name: 'Vol de vitesse', level: 2, school: 'transmutation', castingTime: '1 Bonus Action', range: '30 ft', duration: '1 Minute', concentration: true, save: 'STR',
      description: 'Choose one creature you can see within range. It must make a Strength saving throw. On a failed save, its speed is reduced by 10 feet for the duration, and your speed increases by 10 feet for the duration.',
    }),
    expect: {
      'sauvegarde de Force': /sauvegarde de Force/,
      'sa vitesse −10 si échec': /si la cible échoue :[\s\S]*Réduit vitesse[^\n]*10/,
      'votre vitesse +10': /vous \(le lanceur\)[\s\S]*Augmente vitesse[^\n]*10/,
    },
  },
  {
    rec: S({
      name: 'Portails jumeaux', level: 5, school: 'conjuration', castingTime: '1 Action', range: '500 ft', duration: '10 Minutes', concentration: true,
      description: 'You create two linked portals, each a 10-foot circle, at points you can see within range. Any creature or object that enters one portal immediately exits from the other.',
    }),
    expect: {
      'crée deux portails': /Crée[^\n]*2 ×[^\n]*porte/,
      'téléporte ce qui entre': /Téléporte/,
    },
  },
  {
    rec: S({
      name: 'Golem d’argile', level: 4, school: 'conjuration', castingTime: '1 Action', range: '30 ft', duration: '1 Hour', concentration: true,
      description: 'You summon a clay golem in an unoccupied space you can see within range. The golem is a Large construct with AC 15, 40 hit points, and a walking speed of 20 feet. It is immune to poison and psychic damage. Slam. Melee Weapon Attack: +6 to hit, reach 5 ft., one target. Hit: 2d8 + 4 bludgeoning damage. The golem obeys your verbal commands. When it drops to 0 hit points, it crumbles to dust.',
    }),
    expect: {
      'invoque un artificiel': /(?:Invoque|Fait apparaître)[^\n]*artificiel/,
      'CA 15': /CA 15/,
      '40 PV': /PV 40/,
      'coup 2d8 + 4': /Attaque[^\n]*2d8 \+ 4/,
      'immunité poison et psychique': /Immunité : poison, psychique/,
      'obéit à vos ordres': /Obéit|Contrôle/,
    },
    never: { 'pas de fiche recopiée sur une cible': /Pour 1 créature :/ },
  },
  {
    rec: S({
      name: 'Miroir renvoyeur', level: 3, school: 'abjuration', castingTime: '1 Reaction', trigger: 'which you take when you are targeted by a spell', range: 'Self', duration: '1 Round',
      description: 'A shimmering mirror appears in front of you. You gain a +5 bonus to AC against the triggering spell, and if the spell misses you, it is reflected back at its caster, who takes 4d6 force damage.',
    }),
    expect: {
      'réaction': /réaction/,
      '+5 CA': /classe d’armure[^\n]*5/,
      '4d6 force au lanceur adverse': /4d6 dégâts de force[^\n]*agit contre/,
    },
  },
  {
    rec: S({
      name: 'Pluie de braises', level: 3, school: 'evocation', castingTime: '1 Action', range: '150 ft', area: 'cylinder 40 ft', duration: '1 Minute', concentration: true, save: 'CON',
      description: 'Burning embers fall in a 40-foot-radius, 20-foot-high cylinder centered on a point within range. The area is difficult terrain. When a creature enters the area for the first time on a turn or starts its turn there, it takes 2d6 fire damage and must succeed on a Constitution saving throw or be blinded until the end of its next turn.',
    }),
    expect: {
      'cylindre 40 × 20': /cylindre de 40 pieds[^\n]*20 pieds de haut/,
      'terrain difficile': /terrain difficile/,
      'à l’entrée / au début du tour': /entre dans la zone/,
      '2d6 feu': /2d6 dégâts de feu/,
      'aveuglé 1 round si échec': /si la cible échoue :[\s\S]*aveuglé[^\n]*1 round/,
    },
  },
  {
    rec: S({
      name: 'Prison de glace', level: 4, school: 'evocation', castingTime: '1 Action', range: '60 ft', duration: '1 Minute', concentration: true, save: 'DEX',
      description: 'Ice encases one creature you can see within range. The target must succeed on a Dexterity saving throw or be restrained for the duration. While restrained in this way, it takes 2d6 cold damage at the start of each of its turns. A restrained creature can use its action to make a Strength check against your spell save DC, freeing itself on a success.',
    }),
    expect: {
      'sauvegarde de Dextérité': /sauvegarde de Dextérité/,
      'entravé': /entravé/,
      '2d6 froid au début de ses tours': /début de chacun de ses tours[\s\S]*2d6 dégâts de froid/,
      'test de Force pour se libérer': /se libérer[\s\S]*Test de Force[\s\S]*Met fin à : entravé/,
    },
  },
  {
    rec: S({
      name: 'Forme du loup', level: 2, school: 'transmutation', castingTime: '1 Action', range: 'Self', duration: '1 Hour', concentration: true,
      description: 'You transform into a wolf. Your speed becomes 40 feet, you gain darkvision to a range of 60 feet, and you have advantage on Wisdom (Perception) checks that rely on hearing or smell. You can\'t cast spells while in this form.',
    }),
    expect: {
      'vous vous transformez en bête': /Transforme[^\n]*bête/,
      'vitesse = 40': /vitesse[^\n]*= 40/,
      'vision dans le noir 60': /ténèbres[^\n]*60/,
      'avantage aux tests de Sagesse': /Avantage[^\n]*Sagesse/,
      'pas de sorts': /Empêche[^\n]*magie/,
    },
  },
  {
    rec: S({
      name: 'Sphère tourbillonnante', level: 3, school: 'evocation', castingTime: '1 Action', range: 'Touch', duration: 'Instantaneous', attack: 'Melee',
      description: 'A spinning sphere of wind forms in your palm. Make a melee spell attack against a creature within your reach. On a hit, the target takes 4d10 force damage, is pushed 20 feet away from you, and is knocked prone.',
    }),
    expect: {
      'attaque au corps à corps': /attaque de sort au corps à corps/,
      '4d10 force si touche': /si l’attaque touche :[\s\S]*4d10 dégâts de force/,
      'repoussé 20 pieds': /Repousse[^\n]*20/,
      'à terre': /à terre/,
    },
  },
  {
    rec: S({
      name: 'Morsure du vampire', level: 3, school: 'necromancy', castingTime: '1 Action', range: '30 ft', duration: 'Instantaneous', attack: 'Ranged',
      description: 'A crimson tendril lashes out at one creature you can see within range. Make a ranged spell attack. On a hit, the target takes 4d8 necrotic damage, and you regain hit points equal to half the necrotic damage dealt.',
    }),
    expect: {
      'attaque à distance': /attaque de sort à distance/,
      '4d8 nécrotique': /4d8 dégâts nécrotiques/,
      'vous récupérez la moitié': /vous \(le lanceur\)[\s\S]*Rend[^\n]*moitié/,
    },
  },
  {
    rec: S({
      name: 'Gravité écrasante', level: 4, school: 'transmutation', castingTime: '1 Action', range: '90 ft', area: 'sphere 20 ft', duration: '1 Minute', concentration: true, save: 'STR',
      description: 'Gravity triples in a 20-foot-radius sphere centered on a point within range. Each creature in the area must make a Strength saving throw. On a failed save, a creature\'s speed is halved and it falls prone; a flying creature in the area falls to the ground. For the duration, creatures in the area have disadvantage on Dexterity saving throws.',
    }),
    expect: {
      'sphère de 20 pieds': /sphère de 20 pieds/,
      'sauvegarde de Force': /sauvegarde de Force/,
      'vitesse moitié si échec': /si la cible échoue :[\s\S]*vitesse[^\n]*moitié/,
      'à terre si échec': /si la cible échoue :[\s\S]*à terre/,
      'désavantage aux sauvegardes de Dextérité': /Désavantage[^\n]*Dextérité/,
    },
  },
  {
    rec: S({
      name: 'Rupture de sort', level: 3, school: 'abjuration', castingTime: '1 Reaction', trigger: 'which you take when you see a creature within 60 feet of you casting a spell', range: '60 ft', duration: 'Instantaneous', save: 'INT',
      description: 'You attempt to break the concentration of a spellcaster. The creature must make an Intelligence saving throw. On a failed save, its spell fails and has no effect, and it takes 3d6 psychic damage.',
    }),
    expect: {
      'réaction': /réaction/,
      'sauvegarde d’Intelligence': /sauvegarde d’Intelligence/,
      'sort annulé si échec': /si la cible échoue :[\s\S]*Empêche[^\n]*magie/,
      '3d6 psychique si échec': /si la cible échoue :[\s\S]*3d6 dégâts psychiques/,
    },
  },
  {
    rec: S({
      name: 'Anneau de lames', level: 4, school: 'conjuration', castingTime: '1 Action', range: 'Self (10-foot radius)', area: 'sphere 10 ft', duration: '10 Minutes', concentration: true, save: 'DEX',
      description: 'Spinning blades whirl around you in a 10-foot radius. The area moves with you. When a creature enters the area for the first time on a turn or starts its turn there, it must make a Dexterity saving throw, taking 3d8 slashing damage on a failed save, or half as much damage on a successful one. While the blades whirl, you have a +2 bonus to AC.',
    }),
    expect: {
      'sphère de 10 pieds qui vous suit': /sphère de 10 pieds[^\n]*vous suit/,
      'à l’entrée': /entre dans la zone/,
      '3d8 tranchant, moitié': /moitié de 3d8 dégâts tranchants/,
      '+2 CA pour vous': /vous \(le lanceur\)[\s\S]*classe d’armure[^\n]*2/,
    },
  },
  {
    rec: S({
      name: 'Pluie de météores', level: 7, school: 'evocation', castingTime: '1 Action', range: '1 mile', duration: 'Instantaneous', save: 'DEX',
      description: 'Blazing meteors plummet to the ground at up to four different points you can see within range. Each creature in a 20-foot-radius sphere centered on each point must make a Dexterity saving throw. A creature takes 6d6 fire damage and 6d6 bludgeoning damage on a failed save, or half as much damage on a successful one.',
    }),
    expect: {
      'jusqu’à 4 points': /jusqu’à 4/,
      'sphère de 20 pieds': /sphère de 20 pieds/,
      '6d6 feu et 6d6 contondant': /6d6 dégâts de feu[\s\S]*6d6 dégâts contondants|6d6 dégâts contondants[\s\S]*6d6 dégâts de feu|6d6 dégâts de feu et contondants|6d6 dégâts contondants et de feu/,
      'moitié si réussite': /moitié de 6d6/,
    },
  },

  // ---------------------------------------------------------------- sorts complexes
  {
    rec: S({
      name: 'Jugement du crépuscule', level: 7, school: 'evocation', castingTime: '1 Action', range: '60 ft', duration: 'Instantaneous', save: 'CHA',
      description: 'Choose any number of creatures you can see within range. Each target must make a Charisma saving throw. On a failed save, a creature suffers an effect based on its current hit points:\n\n    20 hit points or fewer: killed instantly\n    40 hit points or fewer: stunned for 1 minute\n    60 hit points or fewer: frightened for 1 minute\n    Otherwise: it takes 4d10 radiant damage',
    }),
    expect: {
      'sauvegarde de Charisme, puis cascade': /si la cible échoue :[\s\S]*Si elle a 20 points de vie ou moins/,
      '≤ 20 : tue': /20 points de vie ou moins :\s*\n\s*si oui :\s*\n\s*Tue la cible/,
      'sinon ≤ 40 : étourdi 1 minute': /sinon :\s*\n\s*Si elle a 40 points de vie ou moins :\s*\n\s*si oui :\s*\n\s*Impose l’état étourdi — pendant 1 minute/,
      'sinon ≤ 60 : effrayé': /Si elle a 60 points de vie ou moins :\s*\n\s*si oui :\s*\n\s*Impose l’état effrayé/,
      'sinon : 4d10 radiant': /sinon :\s*\n\s*Inflige 4d10 dégâts radiants/,
    },
  },
  {
    rec: S({
      name: 'Pétrification lente', level: 6, school: 'transmutation', castingTime: '1 Action', range: '60 ft', duration: '1 Minute', concentration: true, save: 'CON',
      description: 'One creature you can see within range must make a Constitution saving throw. On a failed save, it is restrained as stone creeps over its body. At the end of each of its turns, the target repeats the Constitution saving throw. After three failed saves, it is petrified. After three successful saves, the spell ends.',
    }),
    expect: {
      'entravé si échec': /si la cible échoue :\s*\n\s*Impose l’état entravé/,
      'jet répété à la fin de ses tours': /À la fin de chacun de ses tours :\s*\n\s*Jet de sauvegarde de Constitution/,
      '3 échecs → pétrifié': /Au bout de 3 échecs :\s*\n\s*si oui :\s*\n\s*Impose l’état pétrifié/,
      '3 réussites → fin du sort': /Au bout de 3 réussites :\s*\n\s*si oui :\s*\n\s*Met fin à/,
    },
  },
  {
    rec: S({
      name: 'Lame d’émeraude', level: 2, school: 'evocation', castingTime: '1 Action', range: 'Self (5 ft)', duration: 'Instantaneous', attack: 'Melee',
      description: 'Make a melee spell attack against one creature within 5 feet of you. On a hit, the target takes 3d8 fire damage, and green fire leaps from the target to each other creature within 10 feet of it. Each of those creatures takes 2d6 fire damage.',
    }),
    expect: {
      'attaque au corps à corps sur 1 créature': /Pour 1 créature :\s*\n\s*Jet d’attaque de sort au corps à corps/,
      '3d8 feu si touche': /si l’attaque touche :\s*\n\s*Inflige 3d8 dégâts de feu/,
      'chaque créature à 10 pieds de la cible, si touche': /si l’attaque touche :[\s\S]*Pour chaque créature dans : sphère de 10 pieds[^\n]*sur une créature :\s*\n\s*Inflige 2d6 dégâts de feu/,
    },
    never: { 'pas de zone de 5 pieds autour de vous': /sphère de 5 pieds de rayon centré\(e\) sur vous/ },
  },
  {
    rec: S({
      name: 'Désintégration noire', level: 6, school: 'necromancy', castingTime: '1 Action', range: '60 ft', duration: 'Instantaneous', save: 'DEX',
      description: 'A ray of black energy strikes one creature you can see within range. The target must make a Dexterity saving throw. On a failed save, it takes 10d6 force damage. If this damage reduces the target to 0 hit points, it is reduced to a pile of fine gray dust.',
    }),
    expect: {
      '10d6 force si échec': /si la cible échoue :\s*\n\s*Inflige 10d6 dégâts de force/,
      'si PV à 0 : tue (poussière)': /Si ses points de vie tombent à 0 :\s*\n\s*si oui :\s*\n\s*Tue la cible/,
    },
  },
  {
    rec: S({
      name: 'Fléau des morts', level: 3, school: 'evocation', castingTime: '1 Action', range: '60 ft', duration: 'Instantaneous', save: 'WIS',
      description: 'Radiant light bursts around one creature you can see within range. The target must succeed on a Wisdom saving throw or take 3d8 radiant damage. If the target is undead, it instead takes 6d8 radiant damage and is frightened until the end of your next turn.',
    }),
    expect: {
      'si mort-vivant : 6d8 + effrayé': /Si c’est : mort-vivant :\s*\n\s*si oui :\s*\n\s*Inflige 6d8 dégâts radiants\.\s*\n\s*Impose l’état effrayé/,
      'sinon : 3d8': /sinon :\s*\n\s*Inflige 3d8 dégâts radiants/,
      'le tout si échec': /si la cible échoue :\s*\n\s*Si c’est : mort-vivant/,
    },
  },
  {
    rec: S({
      name: 'Chaînes de l’âme', level: 4, school: 'enchantment', castingTime: '1 Action', range: '60 ft', duration: '1 Minute', concentration: true, save: 'WIS',
      description: 'Spectral chains wrap one creature you can see within range. It must succeed on a Wisdom saving throw or be charmed by you for the duration. If the target is already frightened, it is also stunned until the end of its next turn.',
    }),
    expect: {
      'charmé si échec': /si la cible échoue :\s*\n\s*Impose l’état charmé/,
      'si déjà effrayé : étourdi 1 round': /Si elle est déjà : effrayé :\s*\n\s*si oui :\s*\n\s*Impose l’état étourdi — pendant 1 round/,
    },
  },
  {
    rec: S({
      name: 'Glas affamé', level: 2, school: 'necromancy', castingTime: '1 Action', range: '60 ft', duration: 'Instantaneous', save: 'WIS',
      description: 'A hungry bell tolls around one creature you can see within range. The target must succeed on a Wisdom saving throw or take 2d8 necrotic damage. If the target is missing any of its hit points, it instead takes 2d12 necrotic damage, and you regain hit points equal to half the necrotic damage dealt.',
    }),
    expect: {
      'PV manquants : 2d12': /S’il lui manque des points de vie :\s*\n\s*si oui :\s*\n\s*Inflige 2d12 dégâts nécrotiques/,
      'sinon : 2d8': /sinon :\s*\n\s*Inflige 2d8 dégâts nécrotiques/,
      'vous récupérez la moitié des dégâts infligés': /Rend des points de vie : la moitié des dégâts infligés/,
    },
  },
  {
    rec: S({
      name: 'Mot de fin', level: 9, school: 'enchantment', castingTime: '1 Action', range: '60 ft', duration: 'Instantaneous',
      description: 'You speak a word that unravels one creature you can see within range. If the target has 120 hit points or fewer, it dies. Otherwise, it takes 8d10 psychic damage and is stunned until the end of its next turn.',
    }),
    expect: {
      '≤ 120 PV : tue': /Si elle a 120 points de vie ou moins :\s*\n\s*si oui :\s*\n\s*Tue la cible/,
      'sinon : 8d10 psychique + étourdi': /sinon :\s*\n\s*Inflige 8d10 dégâts psychiques\.\s*\n\s*Impose l’état étourdi/,
    },
  },
  // ---- tirages au dé, seuils de caractéristique, durées en dés, déplacements (2026-11-20) ----
  {
    rec: S({
      name: 'Roue des malheurs', level: 4, school: 'enchantment', castingTime: '1 Action', range: '60 ft', duration: 'Instantaneous', save: 'CHA',
      description: 'A wheel of misfortune spins above one creature you can see within range. The target must make a Charisma saving throw. On a failed save, roll a d6 to determine which misfortune befalls it.\n\n1-2. Ash. The target takes 6d6 fire damage.\n\n3-5. Chains. The target is restrained for 1 minute.\n\n6. Void. The target is banished to another plane of existence.',
    }),
    expect: {
      'tirage d’un d6': /Tirage : on lance un d6/,
      '1 à 2 : 6d6 feu': /de 1 à 2 :\s*\n\s*Inflige 6d6 dégâts de feu/,
      '3 à 5 : entravé 1 minute': /de 3 à 5 :\s*\n\s*Impose l’état entravé — pendant 1 minute/,
      '6 : banni': /sur 6 :\s*\n\s*Bannit/,
      'le tirage suit l’échec': /si la cible échoue :\s*\n\s*Tirage/,
    },
  },
  {
    rec: S({
      name: 'Pile ou face', level: 1, school: 'evocation', castingTime: '1 Bonus Action', range: 'Self', duration: '1 Minute', concentration: true,
      description: 'At the start of each of your turns for the duration, roll a d20. On a roll of 11 or higher, you gain 2d6 temporary hit points.',
    }),
    expect: {
      'au début de chacun de vos tours : d20': /Au début de chacun de ses tours :\s*\n\s*Tirage : on lance un d20/,
      '11 à 20 : 2d6 PV temporaires': /de 11 à 20 :\s*\n\s*Donne 2d6 points de vie temporaires/,
    },
  },
  {
    rec: S({
      name: 'Murmure des simples', level: 2, school: 'enchantment', castingTime: '1 Action', range: '30 ft', area: 'sphere 15 ft', duration: 'Instantaneous', save: 'WIS',
      description: 'Each creature in a 15-foot-radius sphere centered on a point you choose within range must make a Wisdom saving throw. A creature with an Intelligence score of 6 or lower isn\'t affected. On a failed save, a creature takes 3d8 psychic damage and is stunned for 1d4 rounds.',
    }),
    expect: {
      'sauf Intelligence ≤ 6': /sauf celles qui ont une Intelligence de 6 ou moins/,
      'étourdi 1d4 rounds': /étourdi — pendant 1d4 rounds/,
      'les dégâts n’ont pas de durée': /Inflige 3d8 dégâts psychiques\.\n/,
    },
  },
  {
    rec: S({
      name: 'Entraves de ronces', level: 3, school: 'conjuration', castingTime: '1 Action', range: '60 ft', duration: '1 Minute', concentration: true, save: 'STR',
      description: 'Thorny vines grasp one creature you can see within range. The target must succeed on a Strength saving throw or be wrapped in thorns for the duration. While wrapped, it must spend 3 feet of movement for every 1 foot it moves, and if the target willingly moves 10 feet or more on its turn, it takes 2d6 piercing damage.',
    }),
    expect: {
      'vitesse · 1/3': /Réduit vitesse : × 1\/3/,
      'se déplace volontairement d’au moins 10 pieds : 2d6 perforants': /Quand elle se déplace volontairement d’au moins 10 pieds :\s*\n\s*Inflige 2d6 dégâts perforants/,
    },
  },
];
