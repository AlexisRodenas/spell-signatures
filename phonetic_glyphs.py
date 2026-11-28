# -*- coding: utf-8 -*-
"""French phoneme extraction and provisional composable glyphs.

The phonetic model, glyph grouping and visual renderer are deliberately kept
separate.  The glyph style can therefore change without changing stored
pronunciations or the reverse decoder.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import itertools
import math
from pathlib import Path
import re
import unicodedata
from typing import Iterable, Sequence

import d20_geometry as d20


MATPLOTLIB_EXPANDED_GLYPH_SCALE = 1.75
MATPLOTLIB_GLYPH_GAP_RATIO = 0.20
MATPLOTLIB_CURVE_RADIAL_OFFSET_RATIO = -0.14


@dataclass(frozen=True)
class PhonemeInfo:
    symbol: str
    example: str

    @property
    def label(self) -> str:
        return f"{self.symbol}  -  {self.example}"


CONSONANTS: tuple[PhonemeInfo, ...] = (
    PhonemeInfo("p", "père"),
    PhonemeInfo("b", "beau"),
    PhonemeInfo("t", "terre"),
    PhonemeInfo("d", "don"),
    PhonemeInfo("k", "corps"),
    PhonemeInfo("kw", "quod"),
    PhonemeInfo("ɡ", "gare"),
    PhonemeInfo("f", "feu"),
    PhonemeInfo("v", "vent"),
    PhonemeInfo("s", "sort"),
    PhonemeInfo("z", "zone"),
    PhonemeInfo("h", "homo"),
    PhonemeInfo("ʃ", "chat"),
    PhonemeInfo("ʒ", "jour"),
    PhonemeInfo("m", "main"),
    PhonemeInfo("n", "nuit"),
    PhonemeInfo("ɲ", "montagne"),
    PhonemeInfo("ŋ", "camping"),
    PhonemeInfo("l", "lune"),
    PhonemeInfo("ʁ", "rune"),
    PhonemeInfo("j", "yeux"),
    PhonemeInfo("w", "oui"),
    PhonemeInfo("ɥ", "huile"),
)

VOWELS: tuple[PhonemeInfo, ...] = (
    PhonemeInfo("i", "vie"),
    PhonemeInfo("e", "été"),
    PhonemeInfo("ɛ", "air"),
    PhonemeInfo("a", "âme"),
    PhonemeInfo("y", "rune"),
    PhonemeInfo("ø", "feu"),
    PhonemeInfo("œ", "peur"),
    PhonemeInfo("ə", "le"),
    PhonemeInfo("u", "roue"),
    PhonemeInfo("o", "eau"),
    PhonemeInfo("ɔ", "or"),
    PhonemeInfo("ae", "caelum"),
    PhonemeInfo("oe", "poena"),
    PhonemeInfo("au", "aurum"),
    PhonemeInfo("eu", "Europa"),
    PhonemeInfo("ei", "deinde"),
    PhonemeInfo("ui", "cui"),
    PhonemeInfo("ɛ̃", "main"),
    PhonemeInfo("ɑ̃", "sang"),
    PhonemeInfo("ɔ̃", "son"),
    PhonemeInfo("œ̃", "un"),
    PhonemeInfo("ɑ", "pâte"),
)

CONSONANT_SYMBOLS = tuple(item.symbol for item in CONSONANTS)
VOWEL_SYMBOLS = tuple(item.symbol for item in VOWELS)
CONSONANT_SET = frozenset(CONSONANT_SYMBOLS)
VOWEL_SET = frozenset(VOWEL_SYMBOLS)


@dataclass(frozen=True)
class GlyphUnit:
    """One reversible glyph carrying one or two adjacent phonemes."""

    phonemes: tuple[str, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.phonemes) <= 2:
            raise ValueError("A glyph must contain one or two phonemes")
        if any(phone not in CONSONANT_SET | VOWEL_SET for phone in self.phonemes):
            raise ValueError(f"Unsupported phoneme sequence: {self.phonemes!r}")
        if len(self.phonemes) == 2:
            first_vowel = self.phonemes[0] in VOWEL_SET
            second_vowel = self.phonemes[1] in VOWEL_SET
            if first_vowel == second_vowel:
                raise ValueError("A combined glyph must contain one consonant and one vowel")

    @property
    def mode(self) -> str:
        if len(self.phonemes) == 1:
            return "V" if self.phonemes[0] in VOWEL_SET else "C"
        return "VC" if self.phonemes[0] in VOWEL_SET else "CV"

    @property
    def consonant(self) -> str | None:
        return next((phone for phone in self.phonemes if phone in CONSONANT_SET), None)

    @property
    def vowel(self) -> str | None:
        return next((phone for phone in self.phonemes if phone in VOWEL_SET), None)

    @property
    def ipa(self) -> str:
        return "".join(self.phonemes)


@dataclass(frozen=True)
class PhoneticWord:
    text: str
    phonemes: tuple[str, ...]
    glyphs: tuple[GlyphUnit, ...]
    source_text: str = ""

    @property
    def ipa(self) -> str:
        return "".join(self.phonemes)

    @property
    def grouping(self) -> str:
        return " · ".join(glyph.ipa for glyph in self.glyphs)

    @property
    def source_or_text(self) -> str:
        return self.source_text or self.text


_PHONE_ALIASES = {
    "g": "ɡ",
    "r": "ʁ",
    "ɹ": "ʁ",
    "ɐ": "a",
}

_LAST_BACKEND = ""


def normalize_phoneme(value: str) -> str:
    phone = str(value or "").strip().replace("ˈ", "").replace("ˌ", "").replace("ː", "")
    return _PHONE_ALIASES.get(phone, phone)


def group_phonemes(phonemes: Iterable[str]) -> tuple[GlyphUnit, ...]:
    """Pack adjacent C/V or V/C pairs while preserving exact reading order."""

    phones = [normalize_phoneme(phone) for phone in phonemes]
    phones = [phone for phone in phones if phone in CONSONANT_SET | VOWEL_SET]
    glyphs: list[GlyphUnit] = []
    index = 0
    while index < len(phones):
        current = phones[index]
        if index + 1 < len(phones):
            following = phones[index + 1]
            if (current in VOWEL_SET) != (following in VOWEL_SET):
                glyphs.append(GlyphUnit((current, following)))
                index += 2
                continue
        glyphs.append(GlyphUnit((current,)))
        index += 1
    return tuple(glyphs)


def decode_glyphs(glyphs: Iterable[GlyphUnit]) -> tuple[str, ...]:
    return tuple(phone for glyph in glyphs for phone in glyph.phonemes)


def _phonemize_with_espeak(source: str) -> tuple[PhoneticWord, ...]:
    import espeakng_loader
    from phonemizer import phonemize
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    from phonemizer.separator import Separator

    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    tokens = re.findall(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", source, flags=re.UNICODE)
    if not tokens:
        return ()
    raw_pronunciations = phonemize(
        tokens,
        language="fr-fr",
        backend="espeak",
        separator=Separator(phone=" ", word=" | ", syllable=""),
        strip=True,
        preserve_punctuation=False,
        with_stress=False,
        njobs=1,
    )
    if isinstance(raw_pronunciations, str):
        raw_pronunciations = [raw_pronunciations]
    words: list[PhoneticWord] = []
    for token, raw_phones in zip(tokens, raw_pronunciations):
        phones = tuple(
            phone
            for phone in (normalize_phoneme(item) for item in str(raw_phones).split())
            if phone in CONSONANT_SET | VOWEL_SET
        )
        if phones:
            words.append(PhoneticWord(token, phones, group_phonemes(phones)))
    return tuple(words)


def _phonemize_with_gruut(source: str) -> tuple[PhoneticWord, ...]:
    try:
        from gruut import sentences
    except ImportError as exc:
        raise RuntimeError(
            "Les moteurs français manquent. Installez les dépendances avec: "
            "python -m pip install --user -r requirements.txt"
        ) from exc

    words: list[PhoneticWord] = []
    for sentence in sentences(source, lang="fr-fr"):
        for word in sentence:
            raw_phones = getattr(word, "phonemes", None) or ()
            phones = tuple(
                phone
                for phone in (normalize_phoneme(item) for item in raw_phones)
                if phone in CONSONANT_SET | VOWEL_SET
            )
            if not phones or not getattr(word, "is_spoken", True):
                continue
            words.append(
                PhoneticWord(
                    text=str(getattr(word, "text", "")),
                    phonemes=phones,
                    glyphs=group_phonemes(phones),
                )
            )
    return tuple(words)


def phonemize_french(text: str) -> tuple[PhoneticWord, ...]:
    """Convert French text to words, IPA phonemes and reversible glyph units."""

    global _LAST_BACKEND
    source = str(text or "").strip()
    if not source:
        return ()
    try:
        words = _phonemize_with_espeak(source)
    except Exception:
        words = _phonemize_with_gruut(source)
        _LAST_BACKEND = "gruut (secours)"
    else:
        _LAST_BACKEND = "eSpeak NG"
    return words


def phonetic_backend_name() -> str:
    return _LAST_BACKEND or "non initialisé"


def _strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _lookup_key(value: str) -> str:
    lowered = _strip_accents(value).casefold()
    return re.sub(r"[^a-z]+", " ", lowered).strip()


FRENCH_TO_LATIN = {
    "a terre": "pronus",
    "aberration": "aberratio",
    "action": "actus",
    "allie": "socius",
    "allié": "socius",
    "arme": "arma",
    "artificiel": "artificialis",
    "attaque": "impetus",
    "audition": "auditus",
    "avantage": "favorem",
    "barriere": "saeptum",
    "barrière": "saeptum",
    "bete": "bestia",
    "bête": "bestia",
    "cadavre": "cadaver",
    "chaleur": "calor",
    "carre": "quadratum",
    "carré": "quadratum",
    "celeste": "caelestis",
    "céleste": "caelestis",
    "charisme": "gratia",
    "charme": "fascinatus",
    "charmé": "fascinatus",
    "chaque": "quisque",
    "choix": "electio",
    "cible": "scopus",
    "commande": "imperium",
    "condition": "condicio",
    "consommer": "consumere",
    "consentant": "volens",
    "constitution": "constitutio",
    "creation": "creatio",
    "création": "creatio",
    "creature": "creatura",
    "créature": "creatura",
    "cube": "cubus",
    "cylindre": "cylindrus",
    "detection": "detectio",
    "détection": "detectio",
    "dexterite": "dexteritas",
    "dextérité": "dexteritas",
    "distance": "distantia",
    "duree": "duratio",
    "durée": "duratio",
    "echec": "defectus",
    "échec": "defectus",
    "effet": "effectus",
    "effraye": "territus",
    "effrayé": "territus",
    "elementaire": "elementalis",
    "élémentaire": "elementalis",
    "embrasement": "ignitio",
    "emplacement": "locus",
    "empoisonne": "venenatus",
    "empoisonné": "venenatus",
    "entrave": "ligatus",
    "entravé": "ligatus",
    "epuisement": "lassitudo",
    "épuisement": "lassitudo",
    "espace": "spatium",
    "esprit": "spiritus",
    "etourdi": "stupor",
    "étourdi": "stupor",
    "familier": "familiaris",
    "fee": "fata",
    "fée": "fata",
    "feu": "ignis",
    "fielon": "daemon",
    "fiélon": "daemon",
    "force": "vis",
    "forme": "forma",
    "galet": "lapillus",
    "humanoide": "humanus",
    "humanoïde": "humanus",
    "illusion": "illusio",
    "image": "imago",
    "immunite": "immunitas",
    "immunité": "immunitas",
    "incapacite": "incapacitas",
    "incapacité": "incapacitas",
    "inconscient": "inscius",
    "intelligence": "intellectus",
    "inverse": "inversus",
    "invisible": "invisibilis",
    "invocation": "invocatio",
    "langue": "lingua",
    "ligne": "linea",
    "lumiere": "lumen",
    "lumière": "lumen",
    "magie": "magia",
    "main": "manus",
    "marque": "nota",
    "melee": "proelium",
    "mêlée": "proelium",
    "metamorphe": "mutabilis",
    "métamorphe": "mutabilis",
    "molecule": "molecula",
    "molécule": "molecula",
    "mort vivant": "immortuus",
    "mort-vivant": "immortuus",
    "mouvement": "motus",
    "niveau": "gradus",
    "objet": "objectum",
    "obscurite": "obscuritas",
    "obscurité": "obscuritas",
    "ombre": "umbra",
    "or": "aurum",
    "orbe": "orbis",
    "chromatique": "chromaticus",
    "paralyse": "paralyticus",
    "paralysé": "paralyticus",
    "pied": "pes",
    "plante": "planta",
    "point": "punctum",
    "propre": "purus",
    "protection": "protectio",
    "rayon": "radius",
    "resistance": "resistentia",
    "résistance": "resistentia",
    "retirer": "removere",
    "sagesse": "sapientia",
    "sauvegarde": "salvatio",
    "saveur": "sapor",
    "seconde": "tempus",
    "sens": "sensus",
    "silence": "silentium",
    "soi": "ipse",
    "soin": "cura",
    "son": "sonus",
    "sphere": "sphaera",
    "sphère": "sphaera",
    "succes": "successus",
    "succès": "successus",
    "surface": "superficies",
    "telepathie": "telepathia",
    "télépathie": "telepathia",
    "teleportation": "teleportatio",
    "téléportation": "teleportatio",
    "temps": "tempus",
    "terrain difficile": "terra difficilis",
    "test": "probatio",
    "transformation": "transformatio",
    "vie": "vita",
    "vie temporaire": "vita temporaria",
    "vision": "visio",
    "zone": "area",
}

FRENCH_TO_LATIN_NORMALIZED = {
    _lookup_key(french): latin for french, latin in FRENCH_TO_LATIN.items()
}
LATIN_TO_FRENCH = {}
for french, latin in FRENCH_TO_LATIN.items():
    key = _lookup_key(latin)
    existing = LATIN_TO_FRENCH.get(key)
    french_has_accents = _strip_accents(french) != french
    existing_has_accents = existing is not None and _strip_accents(existing) != existing
    if existing is None or (french_has_accents and not existing_has_accents):
        LATIN_TO_FRENCH[key] = french


def latinize_french_word(word: str) -> str:
    key = _lookup_key(word)
    if not key:
        return ""
    translated = FRENCH_TO_LATIN_NORMALIZED.get(key)
    if translated:
        return translated
    return re.sub(r"[^a-z]+", "", key)


def latinize_french_text(text: str) -> tuple[tuple[str, str], ...]:
    """Translate known French words/terms to stable system Latin."""

    words = re.findall(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", str(text or ""), flags=re.UNICODE)
    pairs: list[tuple[str, str]] = []
    for word in words:
        latin = latinize_french_word(word)
        if latin:
            pairs.append((word, latin))
    return tuple(pairs)


def french_from_latin_word(word: str) -> str | None:
    return LATIN_TO_FRENCH.get(_lookup_key(word))


def french_from_latin_text(text: str) -> tuple[tuple[str, str], ...]:
    words = re.findall(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", str(text or ""), flags=re.UNICODE)
    return tuple((word, french_from_latin_word(word) or "?") for word in words)


def _latin_normal_form(value: str) -> str:
    stripped = _strip_accents(value).casefold()
    return re.sub(r"[^a-z]+", "", stripped)


def latin_word_to_phonemes(word: str) -> tuple[str, ...]:
    """Regular system-Latin reading using the current glyph phoneme inventory."""

    value = _latin_normal_form(word)
    phones: list[str] = []
    index = 0
    while index < len(value):
        chunk2 = value[index:index + 2]
        char = value[index]
        if chunk2 == "qu":
            phones.append("kw")
            index += 2
        elif chunk2 in {"ae", "oe", "au", "eu", "ei", "ui"}:
            phones.append(chunk2)
            index += 2
        elif chunk2 == "ph":
            phones.append("f")
            index += 2
        elif chunk2 == "th":
            phones.append("t")
            index += 2
        elif chunk2 == "ch":
            phones.append("k")
            index += 2
        elif chunk2 == "rh":
            phones.append("ʁ")
            index += 2
        elif char == "x":
            phones.extend(("k", "s"))
            index += 1
        elif char == "c":
            phones.append("k")
            index += 1
        elif char == "g":
            phones.append("ɡ")
            index += 1
        elif char == "r":
            phones.append("ʁ")
            index += 1
        elif char == "y":
            phones.append("i")
            index += 1
        elif char == "v":
            phones.append("w")
            index += 1
        elif char == "h":
            phones.append("h")
            index += 1
        elif char in {"a", "e", "i", "o", "u"}:
            phones.append(char)
            index += 1
        elif char in {"p", "b", "t", "d", "k", "f", "s", "z", "m", "n", "l", "j", "w"}:
            phones.append(char)
            index += 1
        elif char == "q":
            phones.append("k")
            index += 1
        else:
            index += 1
    return tuple(phone for phone in phones if phone in CONSONANT_SET | VOWEL_SET)


def phonemize_latin(text: str) -> tuple[PhoneticWord, ...]:
    words = re.findall(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", str(text or ""), flags=re.UNICODE)
    result: list[PhoneticWord] = []
    for word in words:
        phones = latin_word_to_phonemes(word)
        if phones:
            result.append(PhoneticWord(word, phones, group_phonemes(phones)))
    return tuple(result)


def phonemize_french_to_latin(text: str) -> tuple[PhoneticWord, ...]:
    result: list[PhoneticWord] = []
    for source_word, latin_word in latinize_french_text(text):
        phones = latin_word_to_phonemes(latin_word)
        if phones:
            result.append(
                PhoneticWord(
                    latin_word,
                    phones,
                    group_phonemes(phones),
                    source_text=source_word,
                )
            )
    return tuple(result)


_PHONE_TO_FRENCH = {
    "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "kw": "qu", "ɡ": "g",
    "f": "f", "v": "v", "s": "s", "z": "z", "ʃ": "ch", "ʒ": "j",
    "h": "h", "m": "m", "n": "n", "ɲ": "gn", "ŋ": "ng", "l": "l", "ʁ": "r",
    "j": "y", "w": "ou", "ɥ": "u",
    "i": "i", "e": "é", "ɛ": "è", "a": "a", "ɑ": "â", "y": "u",
    "ø": "eu", "œ": "oe", "ə": "e", "u": "ou", "o": "o", "ɔ": "o",
    "ae": "ae", "oe": "oe", "au": "au", "eu": "eu", "ei": "ei", "ui": "ui",
    "ɛ̃": "in", "ɑ̃": "an", "ɔ̃": "on", "œ̃": "un",
}


def pronunciation_hint(phonemes: Iterable[str]) -> str:
    """Return a readable approximation, not an orthographic translation."""

    return "".join(_PHONE_TO_FRENCH.get(normalize_phoneme(phone), "?") for phone in phonemes)


def speak_french(text: str, rate: int = 155) -> None:
    """Speak a pronunciation hint with an installed French system voice."""

    message = str(text or "").strip()
    if not message:
        raise ValueError("Aucune prononciation à lire")
    import pyttsx3

    engine = pyttsx3.init("sapi5")
    voices = engine.getProperty("voices") or ()
    french_voice = None
    for voice in voices:
        searchable = " ".join(
            str(value)
            for value in (
                getattr(voice, "id", ""),
                getattr(voice, "name", ""),
                *(getattr(voice, "languages", ()) or ()),
            )
        ).casefold()
        if "fr-fr" in searchable or "french" in searchable or "français" in searchable:
            french_voice = voice
            break
    if french_voice is not None:
        engine.setProperty("voice", french_voice.id)
    engine.setProperty("rate", int(rate))
    engine.say(message)
    engine.runAndWait()
    engine.stop()


def phoneme_labels(kind: str) -> tuple[str, ...]:
    values = CONSONANTS if kind.casefold().startswith("c") else VOWELS
    return tuple(item.label for item in values)


def symbol_from_label(label: str) -> str | None:
    value = str(label or "").strip()
    if not value or value.startswith("∅"):
        return None
    symbol = value.split(None, 1)[0]
    return symbol if symbol in CONSONANT_SET | VOWEL_SET else None


def make_glyph(consonant: str | None, vowel: str | None, order: str = "CV") -> GlyphUnit:
    consonant = normalize_phoneme(consonant or "") or None
    vowel = normalize_phoneme(vowel or "") or None
    if consonant not in CONSONANT_SET:
        consonant = None
    if vowel not in VOWEL_SET:
        vowel = None
    if consonant and vowel:
        phones = (vowel, consonant) if str(order).upper() == "VC" else (consonant, vowel)
    elif consonant:
        phones = (consonant,)
    elif vowel:
        phones = (vowel,)
    else:
        raise ValueError("Sélectionnez au moins une consonne ou une voyelle")
    return GlyphUnit(phones)


def _masks(count: int, minimum_bits: int) -> tuple[int, ...]:
    candidates: list[int] = []
    for bit_count in range(minimum_bits, 7):
        for positions in itertools.combinations(range(6), bit_count):
            mask = sum(1 << position for position in positions)
            candidates.append(mask)
    # Spread neighbouring entries so consecutive phonemes do not look alike.
    return tuple(candidates[::2] + candidates[1::2])[:count]


CONSONANT_MASKS = dict(zip(CONSONANT_SYMBOLS, _masks(len(CONSONANT_SYMBOLS), 2)))
VOWEL_MASKS = dict(zip(VOWEL_SYMBOLS, _masks(len(VOWEL_SYMBOLS), 1)))

GLYPH_MODEL_LABELS = {
    "model1": "Modèle 1 - Hexagonal",
    "model2": "Modèle 2 - D20 sur sommet",
    "model3": "Modèle 3 - D20 sur arête",
}

GLYPH_LANGUAGE_LABELS = {
    "latin": "Latin classique",
    "french": "Français",
}

MODEL_PATHS = {
    "model2": {
        "mode": "vertex",
        "vowels": ("DL", "LK", "KA", "AI", "IJ", "JD"),
        "consonants": ("DB", "GK", "EI", "JBL", "JEA", "LGA", "BG", "GE", "EB"),
    },
    "model3": {
        "mode": "edge",
        "vowels": ("BD", "DH", "HC", "CA", "AG", "GB"),
        "consonants": ("LK", "BLH", "DLG", "GKC", "HKA"),
    },
}


def _segment_masks(count: int, segment_count: int) -> tuple[int, ...]:
    candidates: list[int] = []
    for bit_count in range(1, segment_count + 1):
        for positions in itertools.combinations(range(segment_count), bit_count):
            candidates.append(sum(1 << position for position in positions))
    if len(candidates) < count:
        raise ValueError("Not enough segment combinations")
    return tuple(candidates[:count])


def _outer_loop_vowel_masks(count: int, segment_count: int) -> tuple[int, ...]:
    start_order = []
    for start in range(max(1, segment_count // 2)):
        start_order.append((start + 1) % segment_count)
        start_order.append((start + 1 + segment_count // 2) % segment_count)

    candidates: list[int] = []
    full_mask = (1 << segment_count) - 1
    for run_length in range(segment_count - 1, 0, -1):
        for start in start_order:
            positions = tuple((start + offset) % segment_count for offset in range(run_length))
            mask = sum(1 << position for position in positions)
            if mask != full_mask and mask not in candidates:
                candidates.append(mask)
    candidates.append(full_mask)
    if len(candidates) < count:
        raise ValueError("Not enough vowel loop combinations")
    return tuple(candidates[:count])


MODEL_MASKS = {
    "model2": {
        "vowels": dict(zip(VOWEL_SYMBOLS, _outer_loop_vowel_masks(len(VOWEL_SYMBOLS), 6))),
        "consonants": dict(zip(CONSONANT_SYMBOLS, _segment_masks(len(CONSONANT_SYMBOLS), 9))),
    },
    "model3": {
        "vowels": dict(zip(VOWEL_SYMBOLS, _outer_loop_vowel_masks(len(VOWEL_SYMBOLS), 6))),
        "consonants": dict(zip(CONSONANT_SYMBOLS, _segment_masks(len(CONSONANT_SYMBOLS), 5))),
    },
}


def _draw_d20_component(canvas, center_x: float, center_y: float, size: float,
                        model: str, component: str, symbol: str, color: str,
                        width: float, tags) -> None:
    definition = MODEL_PATHS[model]
    projection = d20.project_d20(definition["mode"])
    paths = definition[component]
    mask = MODEL_MASKS[model][component][symbol]
    referenced = {name for path in (*definition["vowels"], *definition["consonants"]) for name in path}
    indices = [d20.VERTEX_NAMES.index(name) for name in referenced]
    max_extent = max(
        max(abs(projection.points[index][0]), abs(projection.points[index][1]))
        for index in indices
    )
    scale = float(size) * 0.47 / max(max_extent, 1e-9)
    for path_index, path in enumerate(paths):
        if not mask & (1 << path_index):
            continue
        coordinates = []
        for name in path:
            index = d20.VERTEX_NAMES.index(name)
            x, y = projection.points[index]
            coordinates.extend((center_x + x * scale, center_y - y * scale))
        canvas.create_line(
            *coordinates,
            fill=color,
            width=width,
            capstyle="round",
            joinstyle="round",
            tags=tags,
        )

ASSET_STEMS = {
    "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "kw": "qu", "ɡ": "g",
    "f": "f", "v": "v", "s": "s", "z": "z", "ʃ": "sh", "ʒ": "zh",
    "h": "h", "m": "m", "n": "n", "ɲ": "gn", "ŋ": "ng", "l": "l", "ʁ": "r",
    "j": "y", "w": "w", "ɥ": "uy",
    "i": "i", "e": "e", "ɛ": "open_e", "a": "a", "ɑ": "long_a",
    "y": "u", "ø": "eu_closed", "œ": "eu_open", "ə": "schwa", "u": "ou",
    "o": "o", "ɔ": "open_o", "ɛ̃": "in", "ɑ̃": "an", "ɔ̃": "on", "œ̃": "un",
    "ae": "ae", "oe": "oe", "au": "au", "eu": "eu", "ei": "ei", "ui": "ui",
}


def glyph_asset_path(folder: str | Path, symbol: str) -> Path | None:
    root = Path(folder).expanduser() if str(folder or "").strip() else None
    if root is None or not root.is_dir() or symbol not in ASSET_STEMS:
        return None
    consonant = symbol in CONSONANT_SET
    stem = ASSET_STEMS[symbol]
    directories = ("consonnes", "consonants") if consonant else ("voyelles", "vowels")
    prefix = "c" if consonant else "v"
    candidates = [
        *(root / directory / f"{stem}.png" for directory in directories),
        root / f"{prefix}_{stem}.png",
        root / f"{symbol}.png",
    ]
    return next((path for path in candidates if path.is_file()), None)


def glyph_asset_summary(folder: str | Path) -> tuple[int, int]:
    symbols = (*CONSONANT_SYMBOLS, *VOWEL_SYMBOLS)
    return sum(glyph_asset_path(folder, symbol) is not None for symbol in symbols), len(symbols)


def create_glyph_asset_template(folder: str | Path) -> Path:
    root = Path(folder).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    consonants_dir = root / "consonnes"
    vowels_dir = root / "voyelles"
    consonants_dir.mkdir(exist_ok=True)
    vowels_dir.mkdir(exist_ok=True)
    lines = [
        "STYLE DE GLYPHES PHONETIQUES",
        "",
        "Utiliser des PNG carres a fond transparent.",
        "base.png est un calque commun facultatif.",
        "Les consonnes et voyelles sont superposees par l'application.",
        "",
        "CONSONNES",
    ]
    lines.extend(f"/{item.symbol}/ -> consonnes/{ASSET_STEMS[item.symbol]}.png" for item in CONSONANTS)
    lines.extend(("", "VOYELLES"))
    lines.extend(f"/{item.symbol}/ -> voyelles/{ASSET_STEMS[item.symbol]}.png" for item in VOWELS)
    guide = root / "noms_fichiers.txt"
    guide.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return guide


def _draw_asset_layer(canvas, path: Path, center_x: float, center_y: float, size: float,
                      color: str, tint: bool, image_cache: dict | None, tags) -> bool:
    try:
        from PIL import Image, ImageColor, ImageTk

        pixel_size = max(16, int(round(float(size))))
        modified = path.stat().st_mtime_ns
        cache = image_cache if image_cache is not None else {}
        key = (str(path), modified, pixel_size, color if tint else "")
        photo = cache.get(key)
        if photo is None:
            with Image.open(path) as source:
                image = source.convert("RGBA")
            try:
                resample = Image.Resampling.LANCZOS
            except AttributeError:
                resample = Image.LANCZOS
            image.thumbnail((pixel_size, pixel_size), resample)
            layer = Image.new("RGBA", (pixel_size, pixel_size), (0, 0, 0, 0))
            layer.alpha_composite(
                image,
                ((pixel_size - image.width) // 2, (pixel_size - image.height) // 2),
            )
            if tint:
                alpha = layer.getchannel("A")
                rgb = ImageColor.getrgb(color)
                tinted = Image.new("RGBA", layer.size, (*rgb, 255))
                tinted.putalpha(alpha)
                layer = tinted
            photo = ImageTk.PhotoImage(layer)
            cache[key] = photo
        canvas.create_image(center_x, center_y, image=photo, tags=tags)
        return True
    except Exception:
        return False


def draw_glyph(canvas, center_x: float, center_y: float, size: float, glyph: GlyphUnit,
               *, color: str = "#111111", consonant_color: str | None = None,
               vowel_color: str | None = None, width: float = 3.0, tags=(),
               asset_folder: str = "", image_cache: dict | None = None,
               tint_assets: bool = False, model: str = "model1") -> None:
    """Draw one provisional vector glyph on a Tk Canvas-like object."""

    cx, cy = float(center_x), float(center_y)
    radius = float(size) * 0.48
    line_width = max(1.5, float(width))
    tag_value = tags if isinstance(tags, tuple) else (tags,)
    consonant_ink = consonant_color or color
    vowel_ink = vowel_color or color
    model = model if model in GLYPH_MODEL_LABELS else "model1"

    consonant = glyph.consonant
    vowel = glyph.vowel
    consonant_asset = glyph_asset_path(asset_folder, consonant) if consonant else None
    vowel_asset = glyph_asset_path(asset_folder, vowel) if vowel else None
    base_path = Path(asset_folder) / "base.png" if str(asset_folder or "").strip() else None
    base_asset = base_path if base_path is not None and base_path.is_file() else None
    custom_style = any((base_asset, consonant_asset, vowel_asset))
    if base_asset is not None:
        _draw_asset_layer(
            canvas, base_asset, cx, cy, size, color, False, image_cache, tag_value
        )

    outer = []
    inner = []
    for index in range(6):
        angle = math.radians(-90 + index * 60)
        outer.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
        inner.append((cx + math.cos(angle) * radius * 0.58, cy + math.sin(angle) * radius * 0.58))

    if not custom_style and model == "model1":
        canvas.create_line(
            cx, cy - radius,
            cx, cy + radius,
            fill=color,
            width=line_width,
            capstyle="round",
            tags=tag_value,
        )

    vowel_drawn = False
    if vowel_asset is not None:
        vowel_drawn = _draw_asset_layer(
            canvas, vowel_asset, cx, cy, size, vowel_ink, tint_assets, image_cache, tag_value
        )
    if vowel and not vowel_drawn:
        if model == "model1":
            mask = VOWEL_MASKS[vowel]
            for index in range(6):
                if mask & (1 << index):
                    p1 = outer[index]
                    p2 = outer[(index + 1) % 6]
                    canvas.create_line(
                        *p1, *p2,
                        fill=vowel_ink,
                        width=line_width,
                        capstyle="round",
                        joinstyle="round",
                        tags=tag_value,
                    )
        else:
            _draw_d20_component(
                canvas, cx, cy, size, model, "vowels", vowel,
                vowel_ink, line_width, tag_value,
            )

    consonant_drawn = False
    if consonant_asset is not None:
        consonant_drawn = _draw_asset_layer(
            canvas, consonant_asset, cx, cy, size, consonant_ink,
            tint_assets, image_cache, tag_value,
        )
    if consonant and not consonant_drawn:
        if model == "model1":
            mask = CONSONANT_MASKS[consonant]
            for index in range(6):
                if mask & (1 << index):
                    canvas.create_line(
                        cx, cy, *inner[index],
                        fill=consonant_ink,
                        width=line_width,
                        capstyle="round",
                        tags=tag_value,
                    )
        else:
            _draw_d20_component(
                canvas, cx, cy, size, model, "consonants", consonant,
                consonant_ink, line_width, tag_value,
            )

    if glyph.mode == "VC":
        caret_half_width = float(size) * 0.20
        caret_height = float(size) * 0.13
        caret_base_y = cy - radius - line_width * 5.4
        caret_apex_y = caret_base_y - caret_height
        marker_tags = (*tag_value, "direction-marker")
        canvas.create_line(
            cx - caret_half_width,
            caret_base_y,
            cx,
            caret_apex_y,
            cx + caret_half_width,
            caret_base_y,
            fill=color,
            width=line_width,
            capstyle="round",
            joinstyle="round",
            tags=marker_tags,
        )


@lru_cache(maxsize=512)
def french_text_glyphs(text: str) -> tuple[GlyphUnit, ...]:
    """Return a cached, flattened glyph sequence for a French label."""
    try:
        words = phonemize_french(str(text or ""))
    except Exception:
        return ()
    return tuple(glyph for word in words for glyph in word.glyphs)


@lru_cache(maxsize=512)
def latin_text_glyphs(text: str) -> tuple[GlyphUnit, ...]:
    """Return a cached, flattened glyph sequence for system-Latin text."""

    return tuple(glyph for word in phonemize_latin(str(text or "")) for glyph in word.glyphs)


def french_text_visual_weight(text: str) -> float:
    """Width of an expanded phonetic word measured in Number-sized slots."""
    count = len(french_text_glyphs(str(text or "")))
    if count <= 0:
        return 0.0
    glyph_scale = MATPLOTLIB_EXPANDED_GLYPH_SCALE
    gap_ratio = MATPLOTLIB_GLYPH_GAP_RATIO
    return (count * glyph_scale + max(0, count - 1) * glyph_scale * gap_ratio) / 2.0


def latin_text_visual_weight(text: str) -> float:
    """Width of an expanded system-Latin glyph word measured in Number-sized slots."""

    count = len(latin_text_glyphs(str(text or "")))
    if count <= 0:
        return 0.0
    glyph_scale = MATPLOTLIB_EXPANDED_GLYPH_SCALE
    gap_ratio = MATPLOTLIB_GLYPH_GAP_RATIO
    return (count * glyph_scale + max(0, count - 1) * glyph_scale * gap_ratio) / 2.0


def _matplotlib_glyph_segments(glyph: GlyphUnit, model: str, size: float):
    """Build local line segments for one vector glyph in data coordinates."""
    model = model if model in GLYPH_MODEL_LABELS else "model1"
    radius = float(size) * 0.48
    segments: list[tuple[tuple[float, float], ...]] = []

    if model == "model1":
        outer = []
        inner = []
        for index in range(6):
            angle = math.radians(90 - index * 60)
            outer.append((math.cos(angle) * radius, math.sin(angle) * radius))
            inner.append((math.cos(angle) * radius * 0.58, math.sin(angle) * radius * 0.58))
        segments.append(((0.0, -radius), (0.0, radius)))
        if glyph.vowel:
            mask = VOWEL_MASKS[glyph.vowel]
            for index in range(6):
                if mask & (1 << index):
                    segments.append((outer[index], outer[(index + 1) % 6]))
        if glyph.consonant:
            mask = CONSONANT_MASKS[glyph.consonant]
            for index in range(6):
                if mask & (1 << index):
                    segments.append(((0.0, 0.0), inner[index]))
    else:
        definition = MODEL_PATHS[model]
        projection = d20.project_d20(definition["mode"])
        referenced = {
            name
            for path in (*definition["vowels"], *definition["consonants"])
            for name in path
        }
        indices = [d20.VERTEX_NAMES.index(name) for name in referenced]
        max_extent = max(
            max(abs(projection.points[index][0]), abs(projection.points[index][1]))
            for index in indices
        )
        scale = float(size) * 0.47 / max(max_extent, 1e-9)
        for component, symbol in (("vowels", glyph.vowel), ("consonants", glyph.consonant)):
            if not symbol:
                continue
            paths = definition[component]
            mask = MODEL_MASKS[model][component][symbol]
            for path_index, path in enumerate(paths):
                if not mask & (1 << path_index):
                    continue
                segments.append(tuple(
                    (
                        projection.points[d20.VERTEX_NAMES.index(name)][0] * scale,
                        projection.points[d20.VERTEX_NAMES.index(name)][1] * scale,
                    )
                    for name in path
                ))

    if glyph.mode == "VC":
        half_width = float(size) * 0.20
        base_y = radius + float(size) * 0.15
        apex_y = base_y + float(size) * 0.13
        segments.append(((-half_width, base_y), (0.0, apex_y), (half_width, base_y)))
    return tuple(segments)


def draw_french_text_matplotlib(
    ax,
    text: str,
    center: tuple[float, float],
    radius: float,
    *,
    model: str = "model1",
    rotation: float = 0.0,
    color: str = "black",
    linewidth: float = 0.8,
    zorder: float = 10.0,
    expanded: bool = False,
    mask_color=None,
    curve_center: tuple[float, float] | None = None,
):
    """Draw a non-overlapping French phonetic label on a line or circular arc."""
    glyphs = french_text_glyphs(str(text or ""))
    if not glyphs:
        return None

    count = len(glyphs)
    gap_ratio = MATPLOTLIB_GLYPH_GAP_RATIO
    if expanded:
        glyph_size = float(radius) * MATPLOTLIB_EXPANDED_GLYPH_SCALE
    else:
        width_units = count + gap_ratio * max(0, count - 1)
        glyph_size = min(float(radius) * 1.18, float(radius) * 1.72 / max(1.0, width_units))
    gap = glyph_size * gap_ratio
    total_width = glyph_size * count + gap * max(0, count - 1)
    first_x = -total_width / 2.0 + glyph_size / 2.0
    cx, cy = float(center[0]), float(center[1])
    artists = []
    draw_linewidth = max(1.15 if expanded else 0.45, float(linewidth))
    curved = False
    curve_cx = curve_cy = support_radius = curve_draw_radius = anchor_angle = 0.0
    if curve_center is not None:
        curve_cx, curve_cy = float(curve_center[0]), float(curve_center[1])
        support_radius = math.hypot(cx - curve_cx, cy - curve_cy)
        if support_radius > max(1e-8, glyph_size * 0.55):
            curve_draw_radius = max(
                1e-8,
                support_radius + glyph_size * MATPLOTLIB_CURVE_RADIAL_OFFSET_RATIO,
            )
            anchor_angle = math.atan2(cy - curve_cy, cx - curve_cx)
            curved = True

    def glyph_placement(offset_x):
        if curved:
            theta = anchor_angle - float(offset_x) / curve_draw_radius
            glyph_center = (
                curve_cx + math.cos(theta) * curve_draw_radius,
                curve_cy + math.sin(theta) * curve_draw_radius,
            )
            return glyph_center, theta + math.pi * 1.5
        cosine = math.cos(float(rotation))
        sine = math.sin(float(rotation))
        return (
            (cx + float(offset_x) * cosine, cy + float(offset_x) * sine),
            float(rotation),
        )

    def transform_local(point, glyph_center, glyph_rotation):
        cosine = math.cos(float(glyph_rotation))
        sine = math.sin(float(glyph_rotation))
        local_x = float(point[0])
        local_y = float(point[1])
        return (
            float(glyph_center[0]) + local_x * cosine - local_y * sine,
            float(glyph_center[1]) + local_x * sine + local_y * cosine,
        )

    if mask_color is not None:
        try:
            from matplotlib.patches import Polygon

            pad_x = glyph_size * 0.08
            local_bottom = -glyph_size * 0.58
            local_top = glyph_size * 0.78
            if curved:
                start_offset = -total_width / 2.0 - pad_x
                end_offset = total_width / 2.0 + pad_x
                steps = max(12, int(abs(end_offset - start_offset) / glyph_size * 8.0))
                offsets = [
                    start_offset + (end_offset - start_offset) * index / steps
                    for index in range(steps + 1)
                ]
                outer_r = curve_draw_radius + local_top
                inner_r = max(1e-8, curve_draw_radius + local_bottom)
                outer = [
                    (
                        curve_cx + math.cos(anchor_angle - offset / curve_draw_radius) * outer_r,
                        curve_cy + math.sin(anchor_angle - offset / curve_draw_radius) * outer_r,
                    )
                    for offset in offsets
                ]
                inner = [
                    (
                        curve_cx + math.cos(anchor_angle - offset / curve_draw_radius) * inner_r,
                        curve_cy + math.sin(anchor_angle - offset / curve_draw_radius) * inner_r,
                    )
                    for offset in reversed(offsets)
                ]
                mask_points = outer + inner
            else:
                base_center, base_rotation = glyph_placement(0.0)
                corners = (
                    (-total_width / 2.0 - pad_x, local_bottom),
                    (total_width / 2.0 + pad_x, local_bottom),
                    (total_width / 2.0 + pad_x, local_top),
                    (-total_width / 2.0 - pad_x, local_top),
                )
                mask_points = [
                    transform_local(point, base_center, base_rotation)
                    for point in corners
                ]
            mask = Polygon(
                mask_points,
                closed=True,
                facecolor=mask_color,
                edgecolor="none",
                linewidth=0,
                zorder=zorder - 1.0,
            )
            ax.add_patch(mask)
            artists.append(mask)
        except Exception:
            pass

    for index, glyph in enumerate(glyphs):
        offset_x = first_x + index * (glyph_size + gap)
        glyph_center, glyph_rotation = glyph_placement(offset_x)
        for segment in _matplotlib_glyph_segments(glyph, model, glyph_size):
            points = [
                transform_local(point, glyph_center, glyph_rotation)
                for point in segment
            ]
            line, = ax.plot(
                [point[0] for point in points],
                [point[1] for point in points],
                color=color,
                linewidth=draw_linewidth,
                solid_capstyle="round",
                solid_joinstyle="round",
                zorder=zorder,
            )
            artists.append(line)
    return artists


def draw_latin_text_matplotlib(
    ax,
    text: str,
    center: tuple[float, float],
    radius: float,
    *,
    model: str = "model1",
    rotation: float = 0.0,
    color: str = "black",
    linewidth: float = 0.8,
    zorder: float = 10.0,
    expanded: bool = False,
    mask_color=None,
    curve_center: tuple[float, float] | None = None,
):
    """Draw a non-overlapping system-Latin phonetic label on a line or arc."""

    glyphs = latin_text_glyphs(str(text or ""))
    if not glyphs:
        return None

    count = len(glyphs)
    gap_ratio = MATPLOTLIB_GLYPH_GAP_RATIO
    if expanded:
        glyph_size = float(radius) * MATPLOTLIB_EXPANDED_GLYPH_SCALE
    else:
        width_units = count + gap_ratio * max(0, count - 1)
        glyph_size = min(float(radius) * 1.18, float(radius) * 1.72 / max(1.0, width_units))
    gap = glyph_size * gap_ratio
    total_width = glyph_size * count + gap * max(0, count - 1)
    first_x = -total_width / 2.0 + glyph_size / 2.0
    cx, cy = float(center[0]), float(center[1])
    artists = []
    draw_linewidth = max(1.15 if expanded else 0.45, float(linewidth))
    curved = False
    curve_cx = curve_cy = support_radius = curve_draw_radius = anchor_angle = 0.0
    if curve_center is not None:
        curve_cx, curve_cy = float(curve_center[0]), float(curve_center[1])
        support_radius = math.hypot(cx - curve_cx, cy - curve_cy)
        if support_radius > max(1e-8, glyph_size * 0.55):
            curve_draw_radius = max(
                1e-8,
                support_radius + glyph_size * MATPLOTLIB_CURVE_RADIAL_OFFSET_RATIO,
            )
            anchor_angle = math.atan2(cy - curve_cy, cx - curve_cx)
            curved = True

    def glyph_placement(offset_x):
        if curved:
            theta = anchor_angle - float(offset_x) / curve_draw_radius
            glyph_center = (
                curve_cx + math.cos(theta) * curve_draw_radius,
                curve_cy + math.sin(theta) * curve_draw_radius,
            )
            return glyph_center, theta + math.pi * 1.5
        cosine = math.cos(float(rotation))
        sine = math.sin(float(rotation))
        return (
            (cx + float(offset_x) * cosine, cy + float(offset_x) * sine),
            float(rotation),
        )

    def transform_local(point, glyph_center, glyph_rotation):
        cosine = math.cos(float(glyph_rotation))
        sine = math.sin(float(glyph_rotation))
        local_x = float(point[0])
        local_y = float(point[1])
        return (
            float(glyph_center[0]) + local_x * cosine - local_y * sine,
            float(glyph_center[1]) + local_x * sine + local_y * cosine,
        )

    if mask_color is not None:
        try:
            from matplotlib.patches import Polygon

            pad_x = glyph_size * 0.08
            local_bottom = -glyph_size * 0.58
            local_top = glyph_size * 0.78
            if curved:
                start_offset = -total_width / 2.0 - pad_x
                end_offset = total_width / 2.0 + pad_x
                steps = max(12, int(abs(end_offset - start_offset) / glyph_size * 8.0))
                offsets = [
                    start_offset + (end_offset - start_offset) * index / steps
                    for index in range(steps + 1)
                ]
                outer_r = curve_draw_radius + local_top
                inner_r = max(1e-8, curve_draw_radius + local_bottom)
                outer = [
                    (
                        curve_cx + math.cos(anchor_angle - offset / curve_draw_radius) * outer_r,
                        curve_cy + math.sin(anchor_angle - offset / curve_draw_radius) * outer_r,
                    )
                    for offset in offsets
                ]
                inner = [
                    (
                        curve_cx + math.cos(anchor_angle - offset / curve_draw_radius) * inner_r,
                        curve_cy + math.sin(anchor_angle - offset / curve_draw_radius) * inner_r,
                    )
                    for offset in reversed(offsets)
                ]
                mask_points = outer + inner
            else:
                base_center, base_rotation = glyph_placement(0.0)
                corners = (
                    (-total_width / 2.0 - pad_x, local_bottom),
                    (total_width / 2.0 + pad_x, local_bottom),
                    (total_width / 2.0 + pad_x, local_top),
                    (-total_width / 2.0 - pad_x, local_top),
                )
                mask_points = [
                    transform_local(point, base_center, base_rotation)
                    for point in corners
                ]
            mask = Polygon(
                mask_points,
                closed=True,
                facecolor=mask_color,
                edgecolor="none",
                linewidth=0,
                zorder=zorder - 1.0,
            )
            ax.add_patch(mask)
            artists.append(mask)
        except Exception:
            pass

    for index, glyph in enumerate(glyphs):
        offset_x = first_x + index * (glyph_size + gap)
        glyph_center, glyph_rotation = glyph_placement(offset_x)
        for segment in _matplotlib_glyph_segments(glyph, model, glyph_size):
            points = [
                transform_local(point, glyph_center, glyph_rotation)
                for point in segment
            ]
            line, = ax.plot(
                [point[0] for point in points],
                [point[1] for point in points],
                color=color,
                linewidth=draw_linewidth,
                solid_capstyle="round",
                solid_joinstyle="round",
                zorder=zorder,
            )
            artists.append(line)
    return artists


def inventory_is_unique() -> bool:
    return (
        len(set(CONSONANT_MASKS.values())) == len(CONSONANT_MASKS)
        and len(set(VOWEL_MASKS.values())) == len(VOWEL_MASKS)
    )
