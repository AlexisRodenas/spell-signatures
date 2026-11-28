# -*- coding: utf-8 -*-
"""
signatures_wizard_V6.py

V6 = nouveau langage graphique (Core/Body/Vein/Artery/Nerve/Eye)
- Partie CSV conservée pour l'app (spell.py)
- Partie graphique reset et reconstruite

spell.py attend au minimum :
  - spells_csv, attributes_csv
  - df_attr, attributes_to_encode, _rebuild_mappings()
  - generate_signature_spell()
"""

from __future__ import annotations

import math
import os
import re
import io
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from matplotlib.offsetbox import OffsetImage, AnnotationBbox

import spell_logic_graph as logic_graph
import phonetic_glyphs as phonetic
from spell_symbols import COMPOSED_SYMBOLS, get_french_symbol_name

# Optionnel: support SVG (si cairosvg est installé)
try:
    import cairosvg  # type: ignore
except Exception:
    cairosvg = None


# -------------------------------------------------------------------
# CSV / DATA (valeurs par défaut, overridées par settings.json via spell.py)
# -------------------------------------------------------------------

_BASE_DIR = Path(__file__).resolve().parent

# Your own full spell list if it is there, otherwise the free SRD 5.1 spells shipped in data/
_FULL_SPELLS_CSV = _BASE_DIR / "spells_with_descriptions.csv"
spells_csv: str = str(_FULL_SPELLS_CSV if _FULL_SPELLS_CSV.exists() else _BASE_DIR / "data" / "spells_srd.csv")
attributes_csv: str = str(_BASE_DIR / "attributes_list.csv")

# spell.py va remplacer wiz.df_attr par son propre df chargé.
df_attr: pd.DataFrame = pd.DataFrame()

# Liste des attributs "configurables" (utilisée dans l'onglet Paramètres avancés)
attributes_to_encode: list[str] = []


def _rebuild_mappings() -> None:
    """
    Reconstruit le strict nécessaire côté liste d'attributs.
    """
    global attributes_to_encode

    if df_attr is None or not isinstance(df_attr, pd.DataFrame) or df_attr.empty:
        attributes_to_encode = []
        return

    candidate_cols = ["attribute", "attr", "name", "field", "key"]
    col = next((c for c in candidate_cols if c in df_attr.columns), None)
    if col is None:
        col = df_attr.columns[0]

    seen = set()
    out: list[str] = []
    for v in df_attr[col].dropna().astype(str).tolist():
        v = v.strip()
        if not v:
            continue
        if v not in seen:
            seen.add(v)
            out.append(v)

    attributes_to_encode = out


# -------------------------------------------------------------------
# Skins + Organ (mis de côté mais conservé dans le fichier)
# -------------------------------------------------------------------

SKIN_DIR = _BASE_DIR / "Skin"
NUMBER_DIR = SKIN_DIR / "Number"
NUMBER_CACHE_DIR = NUMBER_DIR / "_cache_384"
SYMBOL_DIR = SKIN_DIR / "symbol"
FULL_SIZE_SYMBOL_IMAGES = frozenset({
    "+", "d", "ft", "vis", "ranged", "point", "pt", "time",
    "carré", "carre", "sq", "son", "sound", "magic", "magie",
})
SYMBOL_FILE_ALIASES = {
    "+": ("grant", "plus", "add"),
    "Magic": ("magie",),
    "magic": ("magie",),
    "PT": ("point",),
    "pt": ("point",),
    "SQ": ("carré", "carre", "square"),
    "sq": ("carré", "carre", "square"),
}
SYMBOL_IMAGE_FILL_RATIO = 0.86
SYMBOL_IMAGE_FULL_FILL_RATIO = 0.92
SYMBOL_IMAGE_OVERSIZE_FILL_RATIOS = {
    "son": 1.02,
    "sound": 1.02,
}
SYMBOL_IMAGE_PADDING_RATIO = 0.055
SYMBOL_STROKE_EXPANSION_RATIO = 0.010
ORGAN_RING_FIT_RATIO = 0.84
SYMBOL_RENDER_MAX_PX = 512
# Cache pour éviter de relire les images à chaque rendu (évite le lag)
_DIGIT_IMG_CACHE = {}       # digit -> ndarray
_DIGIT_VARIANT_CACHE = {}   # (digit, flip_h, flip_v) -> ndarray
_DIGIT_VECTOR_PATH_CACHE = {}  # (digit, flip_h, flip_v) -> matplotlib Path
_SYMBOL_IMG_CACHE = {}
_SYMBOL_SVG_CACHE = {}
_RASTER_VECTOR_PATH_CACHE = {}

_IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp")
_SYMBOL_IMG_EXTS = (".svg", *_IMG_EXTS)
DIGIT_RASTER_MAX_PX = 384
_PHONETIC_GLYPH_MODEL = "model1"
_PHONETIC_GLYPH_LANGUAGE = "latin"


def _element_linewidth(base_lw: float) -> float:
    """Stroke used for readable organs/nerves; only slightly stronger than body/vein."""

    base = float(base_lw)
    return max(1.55, base + 0.22, base * 1.08)


def _inner_element_linewidth(base_lw: float) -> float:
    base = float(base_lw)
    return max(1.25, base + 0.10, _element_linewidth(base_lw) * 0.74)


def _type_element_linewidth(base_lw: float) -> float:
    """Damage/type icons keep their original ink; no extra visual thickening."""

    return max(0.9, float(base_lw))


def _organ_element_linewidth(kind, base_lw: float) -> float:
    if str(kind if kind is not None else "").casefold() == "type":
        return _type_element_linewidth(base_lw)
    return _element_linewidth(base_lw)


def _logic_visual_load_value(vein_spec) -> float:
    raw_count, token_count = _logic_vein_visual_load(vein_spec)
    return float(max(raw_count, token_count))


def _logic_scaled_vein_radius(base_radius: float, vein_spec, *, attached=False) -> float:
    load = _logic_visual_load_value(vein_spec)
    if load <= 4.0 or getattr(vein_spec, "role", "") == "body_marker":
        return float(base_radius)
    per_step = 0.075 if attached else 0.09
    cap = 0.46 if attached else 0.86
    scale = 1.0 + min(cap, max(0.0, load - 4.0) * per_step)
    return float(base_radius) * scale


def _is_number(v) -> bool:
    try:
        if v is None:
            return False
        s = str(v).strip().replace(",", ".")
        if re.fullmatch(r"\d+", s):
            return True
        float(s)
        return True
    except Exception:
        return False


def _image_to_fast_rgba_array(image, max_px: int = DIGIT_RASTER_MAX_PX):
    """Convertit une image PIL en petit tableau RGBA uint8 pour imshow."""
    try:
        from PIL import Image
        import numpy as np
    except Exception:
        return None

    try:
        im = image.convert("RGBA")
        if max(im.size) > int(max_px):
            try:
                resample = Image.Resampling.LANCZOS
            except AttributeError:
                resample = Image.LANCZOS
            im.thumbnail((int(max_px), int(max_px)), resample)
        return np.asarray(im, dtype=np.uint8).copy()
    except Exception:
        return None


def _save_digit_cache_file(digit: str, arr) -> None:
    try:
        from PIL import Image
        import numpy as np
        NUMBER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        out = arr
        if getattr(out, "dtype", None) != np.uint8:
            out = np.clip(out, 0, 1) * 255 if np.nanmax(out) <= 1 else np.clip(out, 0, 255)
            out = out.astype(np.uint8)
        Image.fromarray(out, mode="RGBA").save(str((NUMBER_CACHE_DIR / str(digit)).with_suffix(".png")))
    except Exception:
        pass


def _load_digit_cache_file(digit: str, source_path: Path | None = None):
    p = (NUMBER_CACHE_DIR / str(digit)).with_suffix(".png")
    if not (p.exists() and p.is_file()):
        return None
    try:
        if source_path is not None and source_path.exists():
            if p.stat().st_mtime < source_path.stat().st_mtime:
                return None
        from PIL import Image
        with Image.open(str(p)) as im:
            return _image_to_fast_rgba_array(im)
    except Exception:
        return None



def _load_digit_image(digit: str):
    """Charge une image de chiffre depuis Skin/Number avec cache."""
    if digit is None:
        return None
    d = str(digit).strip()
    if not d or (not d.isdigit()) or len(d) != 1:
        return None

    if d in _DIGIT_IMG_CACHE:
        return _DIGIT_IMG_CACHE[d]

    source_path = None
    for ext in _IMG_EXTS:
        p = (NUMBER_DIR / d).with_suffix(ext)
        if p.exists() and p.is_file():
            source_path = p
            break

    cached = _load_digit_cache_file(d, source_path)
    if cached is not None:
        _DIGIT_IMG_CACHE[d] = cached
        return cached

    if source_path is not None:
        try:
            from PIL import Image
            with Image.open(str(source_path)) as im:
                img = _image_to_fast_rgba_array(im)
            if img is not None:
                _save_digit_cache_file(d, img)
                _DIGIT_IMG_CACHE[d] = img
                return img
        except Exception:
            try:
                img = plt.imread(str(source_path))
                _DIGIT_IMG_CACHE[d] = img
                return img
            except Exception:
                pass

    # Tentative SVG (si cairosvg disponible) : Skin/Number/<digit>.svg
    if cairosvg is not None:
        psvg = (NUMBER_DIR / d).with_suffix('.svg')
        if psvg.exists() and psvg.is_file():
            cached = _load_digit_cache_file(d, psvg)
            if cached is not None:
                _DIGIT_IMG_CACHE[d] = cached
                return cached
            try:
                png_bytes = cairosvg.svg2png(url=str(psvg))
                import io
                try:
                    from PIL import Image
                except Exception:
                    return None
                img = Image.open(io.BytesIO(png_bytes))
                arr = _image_to_fast_rgba_array(img)
                if arr is None:
                    return None
                _save_digit_cache_file(d, arr)
                _DIGIT_IMG_CACHE[d] = arr
                return arr
            except Exception:
                pass

    return None


def _flip_img_from_digit(digit: str, flip_h=False, flip_v=False):
    """Retourne la variante (digit, flip_h, flip_v) avec cache."""
    key = (str(digit), bool(flip_h), bool(flip_v))
    if key in _DIGIT_VARIANT_CACHE:
        return _DIGIT_VARIANT_CACHE[key]

    img = _load_digit_image(digit)
    if img is None:
        return None

    out = img
    if flip_h:
        out = out[:, ::-1, ...]
    if flip_v:
        out = out[::-1, :, ...]
    try:
        import numpy as np
        out = np.ascontiguousarray(out)
    except Exception:
        pass
    _DIGIT_VARIANT_CACHE[key] = out
    return out






# --- Digits: PNG/JPG/WEBP + SVG avec normalisation d'épaisseur ---
# Cache: (digit, flip_h, flip_v, stroke_px_rounded, dpi_rounded) -> ndarray RGBA
_DIGIT_RENDER_CACHE = {}


def _set_svg_stroke_width(svg_text: str, stroke_px: float) -> str:
    """
    Force stroke-width dans un SVG (approx):
    - remplace/ajoute stroke-width sur les éléments et styles.
    """
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(svg_text)

        for el in root.iter():
            style = el.attrib.get("style")
            if style:
                if "stroke-width" in style:
                    style = re.sub(r"stroke-width\s*:\s*[^;]+", f"stroke-width:{stroke_px}px", style)
                else:
                    style = style.rstrip(";") + f";stroke-width:{stroke_px}px"
                el.attrib["style"] = style

            if "stroke-width" in el.attrib:
                el.attrib["stroke-width"] = f"{stroke_px}px"

            stroke = el.attrib.get("stroke")
            if stroke and ("stroke-width" not in el.attrib):
                el.attrib["stroke-width"] = f"{stroke_px}px"

        return ET.tostring(root, encoding="unicode")
    except Exception:
        return svg_text


def _render_digit_raster(digit: str, flip_h: bool, flip_v: bool, stroke_px: float, dpi: float):
    d = str(digit).strip()
    key = (d, bool(flip_h), bool(flip_v), round(float(stroke_px), 2), round(float(dpi), 2))
    if key in _DIGIT_RENDER_CACHE:
        return _DIGIT_RENDER_CACHE[key]

    # Raster natif
    img = _load_digit_image(d)
    if img is not None:
        out = img
        if flip_h:
            out = out[:, ::-1, ...]
        if flip_v:
            out = out[::-1, :, ...]
        try:
            import numpy as np
            out = np.ascontiguousarray(out)
        except Exception:
            pass
        _DIGIT_RENDER_CACHE[key] = out
        return out

    # SVG
    if cairosvg is None:
        return None

    psvg = (NUMBER_DIR / d).with_suffix(".svg")
    if not (psvg.exists() and psvg.is_file()):
        return None

    try:
        svg_text = psvg.read_text(encoding="utf-8")
    except Exception:
        try:
            svg_text = psvg.read_text()
        except Exception:
            return None

    svg_text2 = _set_svg_stroke_width(svg_text, stroke_px)

    try:
        png_bytes = cairosvg.svg2png(bytestring=svg_text2.encode("utf-8"), dpi=float(dpi))
    except Exception:
        return None

    try:
        import io
        try:
            from PIL import Image
            import numpy as np
        except Exception:
            return None
        im = Image.open(io.BytesIO(png_bytes))
        arr = _image_to_fast_rgba_array(im)
        if arr is None:
            return None
        out = arr
        if flip_h:
            out = out[:, ::-1, ...]
        if flip_v:
            out = out[::-1, :, ...]
        try:
            out = np.ascontiguousarray(out)
        except Exception:
            pass
        _DIGIT_RENDER_CACHE[key] = out
        return out
    except Exception:
        return None



def _digit_vector_path(digit: str, flip_h=False, flip_v=False):
    """Trace le PNG du chiffre en Path vectoriel cacheable."""
    key = (str(digit), bool(flip_h), bool(flip_v))
    if key in _DIGIT_VECTOR_PATH_CACHE:
        return _DIGIT_VECTOR_PATH_CACHE[key]

    try:
        import numpy as np
        import contourpy
        from matplotlib.path import Path as MplPath
    except Exception:
        _DIGIT_VECTOR_PATH_CACHE[key] = None
        return None

    img = _load_digit_image(str(digit))
    if img is None:
        _DIGIT_VECTOR_PATH_CACHE[key] = None
        return None

    try:
        arr = np.asarray(img)
        if arr.ndim < 2:
            _DIGIT_VECTOR_PATH_CACHE[key] = None
            return None
        if flip_h:
            arr = arr[:, ::-1, ...]
        if flip_v:
            arr = arr[::-1, :, ...]

        rgb = arr[..., :3].astype(float)
        if rgb.max() > 1.0:
            rgb /= 255.0
        lum = rgb.mean(axis=2)
        if arr.shape[-1] >= 4:
            alpha = arr[..., 3].astype(float)
            if alpha.max() > 1.0:
                alpha /= 255.0
            mask = (alpha > 0.35) & (lum < 0.32)
        else:
            mask = lum < 0.32

        ys, xs = np.nonzero(mask)
        if len(xs) < 12:
            _DIGIT_VECTOR_PATH_CACHE[key] = None
            return None

        pad = 3
        y0 = max(0, int(ys.min()) - pad)
        y1 = min(mask.shape[0], int(ys.max()) + pad + 1)
        x0 = max(0, int(xs.min()) - pad)
        x1 = min(mask.shape[1], int(xs.max()) + pad + 1)
        cropped_mask = mask[y0:y1, x0:x1]
        dilate_px = 0
        if dilate_px > 0:
            padded = np.pad(cropped_mask, dilate_px, mode="constant", constant_values=False)
            dilated = np.zeros_like(cropped_mask, dtype=bool)
            for dy in range(-dilate_px, dilate_px + 1):
                for dx in range(-dilate_px, dilate_px + 1):
                    if (dx * dx + dy * dy) <= (dilate_px * dilate_px):
                        ys0 = dilate_px + dy
                        xs0 = dilate_px + dx
                        dilated |= padded[ys0:ys0 + cropped_mask.shape[0],
                                          xs0:xs0 + cropped_mask.shape[1]]
            cropped_mask = dilated
        cropped = cropped_mask.astype(float)

        generator = contourpy.contour_generator(z=cropped, name="serial")
        contours = generator.lines(0.5)
        if not contours:
            _DIGIT_VECTOR_PATH_CACHE[key] = None
            return None

        full_h, full_w = mask.shape
        scale = max(float(full_w), float(full_h), 1.0)
        cx = (full_w - 1.0) / 2.0
        cy = (full_h - 1.0) / 2.0

        vertices = []
        codes = []
        for contour in contours:
            if contour is None or len(contour) < 3:
                continue
            pts = np.asarray(contour, dtype=float)
            vx = ((pts[:, 0] + x0) - cx) / scale
            vy = -((pts[:, 1] + y0) - cy) / scale
            path_pts = np.column_stack([vx, vy])
            vertices.extend(path_pts.tolist())
            codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(path_pts) - 1))
            vertices.append(path_pts[0].tolist())
            codes.append(MplPath.CLOSEPOLY)

        if not vertices:
            _DIGIT_VECTOR_PATH_CACHE[key] = None
            return None

        path = MplPath(vertices, codes)
        _DIGIT_VECTOR_PATH_CACHE[key] = path
        return path
    except Exception:
        _DIGIT_VECTOR_PATH_CACHE[key] = None
        return None


def _draw_digit_vector_in_circle(ax, digit, flip_h, flip_v, center, radius,
                                 clip_patch=None, fill_ratio=0.78, zorder=10,
                                 rotation=0.0, outline_lw=0.0):
    path = _digit_vector_path(digit, flip_h=flip_h, flip_v=flip_v)
    if path is None:
        return None
    try:
        from matplotlib.patches import PathPatch
        from matplotlib.transforms import Affine2D
        transform = (
            Affine2D()
            .scale(float(radius) * 2.0 * float(fill_ratio))
            .rotate(float(rotation))
            .translate(float(center[0]), float(center[1]))
            + ax.transData
        )
        patch = PathPatch(
            path,
            transform=transform,
            facecolor="black",
            edgecolor="black",
            linewidth=max(0.65, float(outline_lw) * 0.70),
            joinstyle="round",
            zorder=zorder,
        )
        if clip_patch is not None:
            try:
                patch.set_clip_path(clip_patch)
            except Exception:
                pass
        ax.add_patch(patch)
        return patch
    except Exception:
        return None


def Number(ax, value, pos, fontsize=10, image_zoom=0.22, max_digits_per_cell=4,
           cell_radius=None, cell_lw=1.2, cell_spacing_ratio=2.4,
           stroke_lw=None, fill_ratio=0.84, rotation=0.0,
           show_border=False):
    """
    Affiche un nombre (ordre B: unités d'abord) avec digits superposés.
    PNG/JPG/WEBP ou SVG (stroke-width normalisé pour matcher linewidth).
    Les images sont rendues en coordonnées DATA pour rester proportionnelles au cercle au zoom.
    """
    try:
        raw_s = str(value).strip()
        s = raw_s

        try:
            if re.fullmatch(r"\d+", raw_s):
                s = raw_s
            else:
                raise ValueError
        except Exception:
            try:
                fv = float(raw_s.replace(",", "."))
                if float(fv).is_integer():
                    s = str(int(fv))
                else:
                    return ax.text(pos[0], pos[1], str(value), ha="center", va="center",
                                   fontsize=fontsize, fontweight="bold",
                                   rotation=math.degrees(float(rotation)))
            except Exception:
                return ax.text(pos[0], pos[1], str(value), ha="center", va="center",
                               fontsize=fontsize, fontweight="bold",
                               rotation=math.degrees(float(rotation)))

        try:
            fv = float(s.replace(",", "."))
            if float(fv).is_integer():
                if not re.fullmatch(r"0+\d*", s):
                    s = str(int(fv))
            else:
                return ax.text(pos[0], pos[1], str(value), ha="center", va="center",
                               fontsize=fontsize, fontweight="bold",
                               rotation=math.degrees(float(rotation)))
        except Exception:
            return ax.text(pos[0], pos[1], str(value), ha="center", va="center",
                           fontsize=fontsize, fontweight="bold",
                           rotation=math.degrees(float(rotation)))

        if s.startswith("-") or (not s.isdigit()) or len(s) == 0:
            return ax.text(pos[0], pos[1], str(value), ha="center", va="center",
                           fontsize=fontsize, fontweight="bold",
                           rotation=math.degrees(float(rotation)))

        if stroke_lw is None:
            stroke_lw = cell_lw

        fig = ax.figure
        dpi = float(getattr(fig, "dpi", 100.0))
        stroke_px = float(stroke_lw) * dpi / 72.0

        flips = [
            (False, False),  # unités
            (True,  False),  # dizaines
            (True,  True),   # centaines
            (False, True),   # milliers
        ]

        digits = list(s)
        cells = []
        while digits:
            chunk = digits[-max_digits_per_cell:]
            digits = digits[:-max_digits_per_cell]
            cells.append(chunk)

        artists = []

        def _draw_cell(cell_digits_lr, center_xy, draw_circle: bool):
            cx, cy = center_xy
            circle_patch = None

            if draw_circle and cell_radius is not None:
                bg = _get_bg_color(ax)
                circle_patch = Circle((cx, cy), cell_radius, fill=True, facecolor=bg,
                                      edgecolor="black" if show_border else "none",
                                      linewidth=cell_lw if show_border else 0, zorder=9)
                ax.add_patch(circle_patch)
                artists.append(circle_patch)

            cell_digits_rl = list(reversed(cell_digits_lr))  # ordre B

            # si la première cellule n'a pas de cercle fourni, on ne clippe pas
            for i, ch in enumerate(cell_digits_rl[:4]):
                fh, fv = flips[i]
                r = cell_radius if cell_radius is not None else 0.18
                vector_art = _draw_digit_vector_in_circle(
                    ax,
                    ch,
                    fh,
                    fv,
                    (cx, cy),
                    r,
                    clip_patch=circle_patch,
                    fill_ratio=fill_ratio,
                    zorder=10,
                    rotation=rotation,
                    outline_lw=stroke_lw,
                )
                if vector_art is not None:
                    artists.append(vector_art)
                    continue

                img2 = _render_digit_raster(ch, fh, fv, stroke_px=stroke_px, dpi=dpi)
                if img2 is None:
                    artists.append(ax.text(cx, cy, str(value), ha="center", va="center",
                                           fontsize=fontsize, fontweight="bold", zorder=10,
                                           rotation=math.degrees(float(rotation))))
                    return

                art = _draw_image_in_circle(
                    ax, img2, (cx, cy), r, clip_patch=circle_patch,
                    fill_ratio=fill_ratio, zorder=10, rotation=rotation,
                )
                if art is not None:
                    artists.append(art)

        _draw_cell(cells[0], pos, draw_circle=False)

        if len(cells) > 1 and cell_radius is not None:
            step = cell_radius * float(cell_spacing_ratio)
            base_x, base_y = pos
            for k in range(1, len(cells)):
                _draw_cell(cells[k], (base_x + step * k, base_y), draw_circle=True)

        return artists
    except Exception:
        return ax.text(pos[0], pos[1], str(value), ha="center", va="center",
                       fontsize=fontsize, fontweight="bold",
                       rotation=math.degrees(float(rotation)))


def Text(ax, value, pos, fontsize=10):
    return ax.text(pos[0], pos[1], str(value), ha="center", va="center",
                   fontsize=fontsize)


def _time_to_minutes(value: str):
    """
    Convertit une durée en minutes (float).
    Retourne None si ce n'est pas une durée scalaire.
    Ignore action / bonus action / reaction.
    Ex: "1 minute"->1, "1 hour"->60, "8 hours"->480, "1 day"->1440, "1 round"->0.1
    """
    if not value:
        return None
    s = str(value).lower().strip()

    if any(k in s for k in ("action", "bonus", "reaction")):
        return None

    m = re.search(r"(\d+(?:\.\d+)?)\s*(round|minute|hour|day)s?\b", s)
    if not m:
        return None

    number = float(m.group(1))
    unit = m.group(2)

    if unit == "round":
        return number / 10.0
    if unit == "minute":
        return number
    if unit == "hour":
        return number * 60.0
    if unit == "day":
        return number * 1440.0
    return None


def _find_skin_file(attribute: str, value=None) -> Path | None:
    if not attribute:
        return None

    attr = str(attribute).strip()
    base = SKIN_DIR / attr

    # Skin/<attribute>.ext
    for ext in _IMG_EXTS:
        p = base.with_suffix(ext)
        if p.exists() and p.is_file():
            return p

    # Skin/<attribute>/<value>.ext
    if base.exists() and base.is_dir() and value is not None:
        val = str(value).strip()
        for ext in _IMG_EXTS:
            p = (base / val).with_suffix(ext)
            if p.exists() and p.is_file():
                return p

    return None


def _find_symbol_file(symbol) -> Path | None:
    if symbol is None:
        return None
    key = str(symbol).strip()
    if not key:
        return None

    candidates = [key, key.lower(), key.casefold()]
    candidates.extend(SYMBOL_FILE_ALIASES.get(key, ()))
    if re.fullmatch(r"[A-Za-z0-9_-]+", key):
        candidates.extend([key, key.lower()])
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", key).strip("_")
    if safe:
        candidates.extend([safe, safe.lower()])

    seen = set()
    for name in candidates:
        if not name or name in seen:
            continue
        seen.add(name)
        for ext in _SYMBOL_IMG_EXTS:
            try:
                p = (SYMBOL_DIR / name).with_suffix(ext)
            except ValueError:
                continue
            if p.exists() and p.is_file():
                return p
    return None


def _is_full_size_symbol_image(symbol) -> bool:
    return str(symbol if symbol is not None else "").strip().casefold() in FULL_SIZE_SYMBOL_IMAGES


def _load_symbol_image(path: Path, stroke_expansion_ratio: float | None = None):
    """Load a black symbol image with a slightly expanded alpha stroke."""
    try:
        from PIL import Image, ImageFilter
        import numpy as np

        if stroke_expansion_ratio is None:
            stroke_expansion_ratio = SYMBOL_STROKE_EXPANSION_RATIO
        stroke_expansion_ratio = max(0.0, float(stroke_expansion_ratio))
        modified = path.stat().st_mtime_ns
        cache_key = (str(path), modified, stroke_expansion_ratio)
        cached = _SYMBOL_IMG_CACHE.get(cache_key)
        if cached is not None:
            return cached

        if path.suffix.casefold() == ".svg":
            if cairosvg is None:
                return None
            png_bytes = cairosvg.svg2png(
                url=str(path),
                output_width=SYMBOL_RENDER_MAX_PX * 2,
                output_height=SYMBOL_RENDER_MAX_PX * 2,
            )
            with Image.open(io.BytesIO(png_bytes)) as source:
                image = source.convert("RGBA")
        else:
            with Image.open(path) as source:
                image = source.convert("RGBA")
        rgba = np.asarray(image, dtype=np.uint8).copy()
        alpha_values = rgba[..., 3]
        if alpha_values.size and (alpha_values > 0).mean() > 0.98:
            luminance = (
                rgba[..., 0].astype(float) * 0.2126
                + rgba[..., 1].astype(float) * 0.7152
                + rgba[..., 2].astype(float) * 0.0722
            )
            ink = luminance < 245.0
            if 0 < int(ink.sum()) < int(ink.size * 0.90):
                rgba[..., 3] = np.where(ink, alpha_values, 0).astype(np.uint8)
                image = Image.fromarray(rgba, mode="RGBA")
        bbox = image.getchannel("A").getbbox()
        if bbox is not None:
            image = image.crop(bbox)
        if max(image.size) > SYMBOL_RENDER_MAX_PX:
            try:
                resample = Image.Resampling.LANCZOS
            except AttributeError:
                resample = Image.LANCZOS
            image.thumbnail((SYMBOL_RENDER_MAX_PX, SYMBOL_RENDER_MAX_PX), resample)
        alpha = image.getchannel("A")
        expansion = int(round(max(image.size) * stroke_expansion_ratio))
        filter_size = expansion * 2 + 1
        thick_alpha = alpha.filter(ImageFilter.MaxFilter(filter_size)) if expansion > 0 else alpha
        thickened = Image.new("RGBA", image.size, (0, 0, 0, 0))
        thickened.putalpha(thick_alpha)
        bbox = thickened.getchannel("A").getbbox()
        if bbox is not None:
            thickened = thickened.crop(bbox)
        max_side = max(thickened.size)
        padding = max(2, int(round(max_side * SYMBOL_IMAGE_PADDING_RATIO)))
        canvas_side = max_side + padding * 2
        canvas = Image.new("RGBA", (canvas_side, canvas_side), (0, 0, 0, 0))
        canvas.alpha_composite(
            thickened,
            (
                (canvas_side - thickened.width) // 2,
                (canvas_side - thickened.height) // 2,
            ),
        )
        array = np.asarray(canvas, dtype=np.uint8).copy()
        _SYMBOL_IMG_CACHE[cache_key] = array
        return array
    except Exception:
        if str(path).casefold().endswith(".svg"):
            return None
        return plt.imread(str(path))


def _symbol_image_fill_ratio(symbol) -> float:
    key = str(symbol if symbol is not None else "").strip().casefold()
    if key in SYMBOL_IMAGE_OVERSIZE_FILL_RATIOS:
        return SYMBOL_IMAGE_OVERSIZE_FILL_RATIOS[key]
    if _is_full_size_symbol_image(symbol):
        return SYMBOL_IMAGE_FULL_FILL_RATIO
    return SYMBOL_IMAGE_FILL_RATIO


def _raster_image_vector_path(path: Path, stroke_expansion_ratio: float | None = None):
    """Convert a black raster symbol to a normalized vector Path for SVG export."""
    try:
        import numpy as np
        import contourpy
        from matplotlib.path import Path as MplPath
    except Exception:
        return None

    if stroke_expansion_ratio is None:
        stroke_expansion_ratio = SYMBOL_STROKE_EXPANSION_RATIO
    stroke_expansion_ratio = max(0.0, float(stroke_expansion_ratio))
    try:
        modified = path.stat().st_mtime_ns
    except Exception:
        modified = 0
    cache_key = (str(path), modified, stroke_expansion_ratio)
    if cache_key in _RASTER_VECTOR_PATH_CACHE:
        return _RASTER_VECTOR_PATH_CACHE[cache_key]

    try:
        img = _load_symbol_image(path, stroke_expansion_ratio=stroke_expansion_ratio)
        if img is None:
            _RASTER_VECTOR_PATH_CACHE[cache_key] = None
            return None

        arr = np.asarray(img)
        if arr.ndim < 2:
            _RASTER_VECTOR_PATH_CACHE[cache_key] = None
            return None

        if arr.ndim == 2:
            lum = arr.astype(float)
            if lum.max() > 1.0:
                lum /= 255.0
            mask = lum < 0.72
        else:
            rgb = arr[..., :3].astype(float)
            if rgb.max() > 1.0:
                rgb /= 255.0
            lum = rgb.mean(axis=2)
            if arr.shape[-1] >= 4:
                alpha = arr[..., 3].astype(float)
                if alpha.max() > 1.0:
                    alpha /= 255.0
                mask = (alpha > 0.12) & (lum < 0.86)
            else:
                mask = lum < 0.72

        ys, xs = np.nonzero(mask)
        if len(xs) < 12:
            _RASTER_VECTOR_PATH_CACHE[cache_key] = None
            return None

        pad = 2
        y0 = max(0, int(ys.min()) - pad)
        y1 = min(mask.shape[0], int(ys.max()) + pad + 1)
        x0 = max(0, int(xs.min()) - pad)
        x1 = min(mask.shape[1], int(xs.max()) + pad + 1)
        cropped = mask[y0:y1, x0:x1].astype(float)

        contours = contourpy.contour_generator(z=cropped, name="serial").lines(0.5)
        if not contours:
            _RASTER_VECTOR_PATH_CACHE[cache_key] = None
            return None

        full_h, full_w = mask.shape
        scale = max(float(full_w), float(full_h), 1.0)
        cx = (full_w - 1.0) / 2.0
        cy = (full_h - 1.0) / 2.0
        vertices = []
        codes = []
        for contour in contours:
            if contour is None or len(contour) < 3:
                continue
            pts = np.asarray(contour, dtype=float)
            vx = ((pts[:, 0] + x0) - cx) / scale
            vy = -((pts[:, 1] + y0) - cy) / scale
            path_pts = np.column_stack([vx, vy])
            vertices.extend(path_pts.tolist())
            codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(path_pts) - 1))
            vertices.append(path_pts[0].tolist())
            codes.append(MplPath.CLOSEPOLY)

        if not vertices:
            _RASTER_VECTOR_PATH_CACHE[cache_key] = None
            return None

        vector_path = MplPath(vertices, codes)
        _RASTER_VECTOR_PATH_CACHE[cache_key] = vector_path
        return vector_path
    except Exception:
        _RASTER_VECTOR_PATH_CACHE[cache_key] = None
        return None


def _draw_raster_vector_file_in_circle(ax, path: Path, center, radius, *,
                                       clip_patch=None, fill_ratio=0.72,
                                       zorder=6, rotation=0.0,
                                       stroke_expansion_ratio: float | None = None):
    if stroke_expansion_ratio is None:
        stroke_expansion_ratio = SYMBOL_STROKE_EXPANSION_RATIO
    vector_path = _raster_image_vector_path(path, stroke_expansion_ratio=stroke_expansion_ratio)
    if vector_path is None:
        return None
    try:
        from matplotlib.patches import PathPatch
        from matplotlib.transforms import Affine2D
    except Exception:
        return None

    transform = (
        Affine2D()
        .scale(float(radius) * 2.0 * float(fill_ratio))
        .rotate(float(rotation))
        .translate(float(center[0]), float(center[1]))
        + ax.transData
    )
    patch = PathPatch(
        vector_path,
        transform=transform,
        facecolor="black",
        edgecolor="black" if float(stroke_expansion_ratio) > 0 else "none",
        linewidth=max(0.45, float(radius) * 0.010) if float(stroke_expansion_ratio) > 0 else 0,
        joinstyle="round",
        capstyle="round",
        zorder=zorder,
    )
    if clip_patch is not None:
        try:
            patch.set_clip_path(clip_patch)
        except Exception:
            pass
    ax.add_patch(patch)
    return [patch]


def _phonetic_label_for_symbol(symbol):
    raw = str(symbol if symbol is not None else "").strip()
    if not raw or raw in {"+", "-", "=", "<", "<=", ">", ">=", "/", "|", "?", "%"}:
        return "", ""
    french_name = get_french_symbol_name(raw)
    source = french_name or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", raw)
    source = re.sub(r"[_:|/]+", " ", source).strip()
    if not re.search(r"[A-Za-zÀ-ÿ]", source):
        return "", ""
    if _PHONETIC_GLYPH_LANGUAGE == "french":
        return "french", source

    latin_parts = [latin for _source, latin in phonetic.latinize_french_text(source)]
    latin_name = " ".join(part for part in latin_parts if part)
    if not latin_name:
        latin_name = phonetic.latinize_french_word(source)
    return ("latin", latin_name) if latin_name else ("", "")


def _draw_phonetic_symbol_fallback(
    ax,
    symbol,
    position,
    radius,
    *,
    rotation=0.0,
    linewidth=0.8,
    zorder=10,
    orientation_center=None,
):
    language, label = _phonetic_label_for_symbol(symbol)
    if not label:
        return None
    if language == "french":
        return phonetic.draw_french_text_matplotlib(
            ax,
            label,
            position,
            radius,
            model=_PHONETIC_GLYPH_MODEL,
            rotation=rotation,
            linewidth=linewidth,
            zorder=zorder,
            expanded=True,
            mask_color=_get_bg_color(ax),
            curve_center=orientation_center,
        )
    return phonetic.draw_latin_text_matplotlib(
        ax,
        label,
        position,
        radius,
        model=_PHONETIC_GLYPH_MODEL,
        rotation=rotation,
        linewidth=linewidth,
        zorder=zorder,
        expanded=True,
        mask_color=_get_bg_color(ax),
        curve_center=orientation_center,
    )


def _phonetic_symbol_visual_weight(symbol) -> float:
    if _find_symbol_file(symbol) is not None:
        return 1.0
    language, label = _phonetic_label_for_symbol(symbol)
    if not label:
        return 1.0
    if language == "french":
        return max(1.0, phonetic.french_text_visual_weight(label) * 1.18 + 0.18)
    return max(1.0, phonetic.latin_text_visual_weight(label) * 1.18 + 0.18)


def _numeric_organ_parts(value):
    s = str(value if value is not None else "").strip()
    if not s:
        return None

    s = s.replace("≤", "<=").replace("≥", ">=")
    if _is_number(s):
        try:
            f = float(s.replace(",", "."))
            if float(f).is_integer():
                s = str(int(f))
        except Exception:
            pass
        return "", s, ""

    patterns = (
        r"^(<=|>=|<|>|=)\s*(\d+)\s*([A-Za-z%]*)$",
        r"^([A-Za-z]{1,5})\s*(\d+)$",
        r"^(\d+)\s*([A-Za-z%]{1,5})$",
    )
    for pat in patterns:
        m = re.match(pat, s)
        if not m:
            continue
        groups = m.groups()
        if len(groups) == 3:
            return groups[0], groups[1], groups[2]
        if pat.startswith("^([A-Za-z]"):
            return groups[0], groups[1], ""
        return "", groups[0], groups[1]
    return None


_UNIT_SYMBOLS = {
    "sec", "second", "seconds",
    "ft", "mi", "mile",
    "cre", "obj", "pt", "spc", "crp", "wpn", "tgt", "area", "peb", "fam",
    "r", "rd", "round",
    "m", "min", "minute",
    "h", "hr", "hour",
    "d", "day",
    "w", "week",
    "mo", "month",
    "y", "year",
    "gp", "sl", "lv", "lang", "time", "chk", "ign", "%",
    "ac", "life", "tlife", "str", "dex", "con", "int", "wis", "cha",
}

_QUANTIFIER_SYMBOLS = {"<", "<=", ">", ">=", "=", "/", "+", "-", "x"}
_KNOWN_STANDALONE_SYMBOLS = {"LIFE", "Magic", "MagicMissile", "ranged", "melee"}
_ATOMIC_LOGIC_TOKENS = {"CONE", "INVIS"}
_SPELL_REF_SYMBOLS = {"MagicMissile"}
_LOGIC_SYMBOL_ALIASES = {
    "vision": "VIS",
    "self": "SELF",
    "mod": "MOD",
    "hp": "LIFE",
    "magic": "Magic",
    "ok": "OK",
    "ranged": "ranged",
    "mélée": "melee",
    "melee": "melee",
}
_COMPOUND_LOGIC_TOKENS = (
    "remove",
    "MagicMissile",
    "INVIS",
    "INV",
    "ADV",
    "ATK",
    "SV",
    "CHK",
    "STR",
    "DEX",
    "CON",
    "INT",
    "WIS",
    "CHA",
    "ABR",
    "BST",
    "CEL",
    "ELM",
    "FEY",
    "FND",
    "PLT",
    "SHCH",
    "SHD",
    "SPI",
    "UND",
    "CST",
    "ALLY",
    "WIL",
    "CRE",
    "OBJ",
    "HUM",
    "Magic",
    "ranged",
    "melee",
    "LIFE",
    "SELF",
    "RES",
    "IGN",
    "VIS",
    "HEAR",
    "TIME",
    "E",
    "S",
    "clean",
)


def _is_unit_symbol(value):
    return str(value if value is not None else "").strip().lower() in _UNIT_SYMBOLS


def _is_quantifier_symbol(value):
    return str(value if value is not None else "").strip().lower() in _QUANTIFIER_SYMBOLS


def _is_spell_ref_symbol(value):
    return str(value if value is not None else "").strip() in _SPELL_REF_SYMBOLS


def _logic_symbol_value(value):
    raw = str(value if value is not None else "").strip()
    return _LOGIC_SYMBOL_ALIASES.get(raw.casefold(), raw)


def _split_compound_logic_symbols(value):
    s = str(value if value is not None else "").strip()
    if not s:
        return None
    out = []
    i = 0
    lowered = s.casefold()
    by_length = sorted(
        {*_COMPOUND_LOGIC_TOKENS, *COMPOSED_SYMBOLS},
        key=len,
        reverse=True,
    )
    while i < len(s):
        match = None
        for token in by_length:
            if lowered.startswith(token.casefold(), i):
                match = token
                break
        if match is None:
            return None
        expansion = COMPOSED_SYMBOLS.get(match)
        if expansion:
            for atom in expansion:
                kind = "number" if str(atom).isdigit() else "symbol"
                out.append((kind, _logic_symbol_value(atom)))
        else:
            out.append(("symbol", _logic_symbol_value(match)))
        i += len(match)
    return out if len(out) > 1 else None


def _formula_number_items(value: str):
    if str(value) == "00":
        return [("number", "0"), ("number", "0")]
    return [("number", chunk) for chunk in _split_number_chunks(value)]


def _split_formula_chain(value):
    s = str(value if value is not None else "").strip()
    if not s:
        return None
    s = re.sub(r"\s+", "", s)

    compound = _split_compound_logic_symbols(s)
    if compound:
        return [("formula_chain", tuple(compound))]

    items = []
    i = 0
    has_formula_signal = False
    while i < len(s):
        if s.startswith("<=", i) or s.startswith(">=", i):
            operator = s[i:i + 2]
            expansion = COMPOSED_SYMBOLS.get(operator, (operator,))
            items.extend(("symbol", atom) for atom in expansion)
            i += 2
            has_formula_signal = True
            continue

        ch = s[i]
        if ch in "+-<>=/x":
            expansion = COMPOSED_SYMBOLS.get(ch, (ch,))
            items.extend(("symbol", atom) for atom in expansion)
            i += 1
            has_formula_signal = True
            continue

        m = re.match(r"\d+", s[i:])
        if m:
            items.extend(_formula_number_items(m.group(0)))
            i += len(m.group(0))
            has_formula_signal = True
            continue

        m = re.match(r"[A-Za-z]+?(?=x|[+\-<>=/]|\d|$)", s[i:])
        if m:
            word = m.group(0)
            compound_word = _split_compound_logic_symbols(word)
            if compound_word:
                items.extend(compound_word)
                has_formula_signal = True
            else:
                items.append(("symbol", _logic_symbol_value(word)))
            i += len(word)
            continue

        return None

    if len(items) <= 1 or not has_formula_signal:
        return None
    return [("formula_chain", tuple(items))]


def _logic_token_visual_weight(token):
    kind = token[0]
    if kind == "curve_text":
        text = str(token[1] if len(token) > 1 else "")
        return max(7.0, min(10.0, len(text) / 7.0))
    if kind == "formula_chain":
        weight = 0.0
        for item in token[1]:
            if len(item) < 2:
                continue
            if _is_spell_ref_symbol(item[1]):
                weight += 2.4
            elif item[0] == "symbol":
                weight += _phonetic_symbol_visual_weight(item[1])
            else:
                weight += 1.0
        return max(1.0, weight)
    if kind == "spell_ref":
        return 2.4
    if kind == "dice":
        return 3.0
    if kind == "number_unit":
        return 1.0 + _phonetic_symbol_visual_weight(token[2])
    if kind == "time_amount":
        return (
            1.0
            + _phonetic_symbol_visual_weight(token[2])
            + _phonetic_symbol_visual_weight(token[3])
        )
    if kind == "symbol_unit":
        return (
            _phonetic_symbol_visual_weight(token[1])
            + _phonetic_symbol_visual_weight(token[2])
        )
    if kind == "number_quantifier_unit":
        return (
            1.0
            + _phonetic_symbol_visual_weight(token[2])
            + _phonetic_symbol_visual_weight(token[3])
        )
    if kind == "number_quantifier":
        return 1.0 + _phonetic_symbol_visual_weight(token[2])
    if kind == "number_chain":
        return float(len(token[1]) + (1 if token[2] else 0) + (1 if token[3] else 0))
    if kind == "repeat_until_success":
        return (
            2.0
            + _phonetic_symbol_visual_weight(token[2])
            + _phonetic_symbol_visual_weight(token[3])
            + _phonetic_symbol_visual_weight(token[4])
        )
    if kind == "repeat_loop":
        return 2.0 + _phonetic_symbol_visual_weight(token[2])
    if kind == "symbol_compare_number_symbol":
        return (
            3.0
            + _phonetic_symbol_visual_weight(token[1])
            + _phonetic_symbol_visual_weight(token[4])
        )
    if kind == "symbol":
        return _phonetic_symbol_visual_weight(token[1])
    if kind == "organ":
        organ_spec = token[1]
        if bool(getattr(organ_spec, "skin", False)):
            image = _find_skin_file(
                getattr(organ_spec, "kind", ""),
                getattr(organ_spec, "value", ""),
            )
            if image is not None:
                return 1.0
        return _phonetic_symbol_visual_weight(getattr(organ_spec, "value", ""))
    return 1.0


def _logic_token_semantic_weight(token):
    """Count graph elements without counting phonetic letters as new organs."""
    kind = token[0]
    if kind == "curve_text":
        text = str(token[1] if len(token) > 1 else "")
        return max(7.0, min(10.0, len(text) / 7.0))
    if kind == "formula_chain":
        return max(1.0, sum(
            2.4 if len(item) >= 2 and _is_spell_ref_symbol(item[1]) else 1.0
            for item in token[1]
        ))
    if kind == "spell_ref":
        return 2.4
    if kind == "dice":
        return 3.0
    if kind in {"number_unit", "symbol_unit"}:
        return 2.0
    if kind == "number_quantifier_unit":
        return 3.0
    if kind == "number_chain":
        return float(len(token[1]) + (1 if token[2] else 0) + (1 if token[3] else 0))
    if kind == "repeat_until_success":
        return 5.0
    if kind == "repeat_loop":
        return 3.0
    if kind == "symbol_compare_number_symbol":
        return 5.0
    return 1.0


def _relation_operator_visual_weight(value):
    text = str(value if value is not None else "").strip()
    formula = _split_formula_chain(text)
    if formula and formula[0][0] == "formula_chain":
        weight = 0.0
        for item in formula[0][1]:
            weight += 2.4 if len(item) >= 2 and _is_spell_ref_symbol(item[1]) else 1.0
        return max(1.0, weight)
    return _phonetic_symbol_visual_weight(text)


def _relation_operator_visual_length(value, radius):
    text = str(value if value is not None else "").strip()
    formula = _split_formula_chain(text)
    if not (formula and formula[0][0] == "formula_chain"):
        return float(radius) * 2.0 * _phonetic_symbol_visual_weight(text)
    items = list(formula[0][1])
    if not items:
        return float(radius) * 2.0
    symbol_r = float(radius) * 0.90
    number_r = float(radius) * 1.05
    gap = float(radius) * 0.38
    half_widths = []
    for kind, item in items:
        if kind == "number":
            half_widths.append(number_r)
        elif _is_spell_ref_symbol(item):
            half_widths.append(symbol_r * 2.25)
        elif _is_full_size_symbol_image(item) and _find_symbol_file(item) is not None:
            half_widths.append(number_r)
        else:
            weight = _phonetic_symbol_visual_weight(item)
            draw_r = number_r if weight > 1.0 else symbol_r
            half_widths.append(draw_r * weight)
    return sum(width * 2.0 for width in half_widths) + gap * max(0, len(half_widths) - 1)


def _split_number_chunks(value: str, max_digits: int = 4):
    s = str(value if value is not None else "").strip()
    if not re.fullmatch(r"\d+", s) or len(s) <= max_digits:
        return [s] if s else []
    first = len(s) % max_digits or max_digits
    chunks = [s[:first]]
    for i in range(first, len(s), max_digits):
        chunks.append(s[i:i + max_digits])
    return chunks


def _number_tokens(value: str, quantifier: str = "", unit: str = ""):
    chunks = _split_number_chunks(value)
    if not chunks:
        return []
    quantifier_atoms = COMPOSED_SYMBOLS.get(quantifier)
    if quantifier_atoms:
        items = [("symbol", atom) for atom in quantifier_atoms]
        items.extend(("number", chunk) for chunk in chunks)
        if unit:
            items.append(("symbol", unit))
        return [("formula_chain", tuple(items))]
    if str(value) == "00":
        items = []
        if quantifier:
            items.append(("symbol", quantifier))
        items.extend((("number", "0"), ("number", "0")))
        if unit:
            items.append(("symbol", unit))
        return [("formula_chain", tuple(items))]
    if len(chunks) == 1:
        if quantifier and unit:
            return [("number_quantifier_unit", chunks[0], quantifier, unit)]
        if quantifier:
            return [("number_quantifier", chunks[0], quantifier)]
        if unit:
            return [("number_unit", chunks[0], unit)]
        return [("number", chunks[0])]

    return [("number_chain", tuple(chunks), quantifier, unit)]


def _split_numeric_logic_tokens(value):
    s = str(value if value is not None else "").strip()
    if not s:
        return None
    s = s.replace("≤", "<=").replace("≥", ">=")
    s = s.replace("â‰¤", "<=").replace("â‰¥", ">=")

    if re.fullmatch(r"\d+", s):
        return _number_tokens(s)
    if _is_number(s):
        return [("number", s)]
    if s in _ATOMIC_LOGIC_TOKENS:
        return [("symbol", s)]
    if _is_quantifier_symbol(s):
        expansion = COMPOSED_SYMBOLS.get(s)
        if expansion:
            return [("formula_chain", tuple(("symbol", atom) for atom in expansion))]
        return [("symbol", s)]
    if s in _KNOWN_STANDALONE_SYMBOLS:
        return [("symbol", s)]
    alias = _logic_symbol_value(s)
    if alias != s:
        return [("symbol", alias)]
    compound = _split_compound_logic_symbols(s)
    if compound:
        return [("formula_chain", tuple(compound))]

    m = re.match(r"^(\d+)\s*time\s*cercle\s*OK([+-])$", s, re.IGNORECASE)
    if m:
        return [("repeat_loop", m.group(1), "time")]

    m = re.match(r"^(\d+)\s*time\s*cercle$", s, re.IGNORECASE)
    if m:
        return [("repeat_loop", m.group(1), "time")]

    if "x" in s:
        formula = _split_formula_chain(s)
        if formula:
            return formula

    m = re.match(r"^([A-Za-z]{1,8})\s*(SV|CHK)$", s, re.IGNORECASE)
    if m:
        symbol = m.group(1).upper() if m.group(2).casefold() == "sv" else _logic_symbol_value(m.group(1))
        return [("symbol_unit", symbol, m.group(2).upper())]

    m = re.match(r"^([A-Za-z]{1,5})\s*(<=|>=|<|>|=)\s*(\d+)\s*\+\s*([A-Za-z]{1,8})$", s)
    if m:
        expansion = COMPOSED_SYMBOLS.get(m.group(2))
        if expansion:
            return [(
                "formula_chain",
                (
                    ("symbol", _logic_symbol_value(m.group(1))),
                    *(("symbol", atom) for atom in expansion),
                    *_formula_number_items(m.group(3)),
                    ("symbol", _logic_symbol_value(m.group(4))),
                ),
            )]
        return [("symbol_compare_number_symbol", m.group(1), m.group(2), m.group(3), _logic_symbol_value(m.group(4)))]

    m = re.match(r"^(\d+)\s*([dD])\s*(\d+)$", s)
    if m:
        return [("dice", m.group(1), m.group(2).lower(), m.group(3))]

    m = re.match(r"^(<=|>=|<|>|=)\s*(\d+)\s*([A-Za-z%]{1,5})$", s)
    if m and _is_unit_symbol(m.group(3)):
        return _number_tokens(m.group(2), quantifier=m.group(1), unit=m.group(3))

    m = re.match(r"^(<=|>=|<|>|=)\s*(\d+)$", s)
    if m:
        return _number_tokens(m.group(2), quantifier=m.group(1))

    m = re.match(r"^([A-Za-z]{1,8})\s*(\d+)\s*([A-Za-z%]{1,5})$", s)
    if m and _is_unit_symbol(m.group(3)):
        return [(
            "formula_chain",
            (
                ("symbol", _logic_symbol_value(m.group(1))),
                *_formula_number_items(m.group(2)),
                ("symbol", m.group(3)),
            ),
        )]

    m = re.match(r"^(\d+)\s*([A-Za-z%]{1,5})$", s)
    if m:
        if _is_unit_symbol(m.group(2)):
            return _number_tokens(m.group(1), unit=m.group(2))
        if _is_quantifier_symbol(m.group(2)):
            return _number_tokens(m.group(1), quantifier=m.group(2))

    formula = _split_formula_chain(s)
    if formula:
        return formula

    m = re.match(r"^([A-Za-z]{1,8})\s*(<=|>=|<|>|=|\+|-)\s*(\d+)$", s)
    if m:
        return [("symbol", _logic_symbol_value(m.group(1))), *_number_tokens(m.group(3), quantifier=m.group(2))]

    m = re.match(r"^(\d+)\s*([A-Za-z%]{1,5})$", s)
    if m:
        if _is_unit_symbol(m.group(2)):
            return _number_tokens(m.group(1), unit=m.group(2))
        if _is_quantifier_symbol(m.group(2)):
            return _number_tokens(m.group(1), quantifier=m.group(2))
        return [("number", m.group(1)), ("symbol", m.group(2))]

    patterns = (
        (r"^([A-Za-z]{1,8})\s*(\d+)$", ("symbol", "number")),
    )
    for pat, kinds in patterns:
        m = re.match(pat, s)
        if m:
            groups = list(m.groups())
            if kinds[0] == "symbol":
                groups[0] = _logic_symbol_value(groups[0])
            return list(zip(kinds, groups))
    compound = _split_compound_logic_symbols(s)
    if compound:
        return [("formula_chain", tuple(compound))]
    return None


def _draw_number_in_organ(ax, value, position, radius, lw, fontsize,
                          fill_ratio=0.84, rotation=0.0, show_border=False):
    stroke_lw = _element_linewidth(lw)
    num_art = Number(
        ax,
        value,
        position,
        fontsize=fontsize,
        cell_radius=radius,
        cell_lw=stroke_lw,
        stroke_lw=stroke_lw,
        fill_ratio=min(0.92, float(fill_ratio)),
        rotation=rotation,
        show_border=show_border,
    )
    return num_art if isinstance(num_art, list) else [num_art]


def _draw_text_path_in_data(ax, text, position, radius, fill_ratio=0.66,
                            zorder=10, rotation=0.0):
    try:
        from matplotlib.font_manager import FontProperties
        from matplotlib.patches import PathPatch
        from matplotlib.textpath import TextPath
        from matplotlib.transforms import Affine2D
    except Exception:
        return None

    s = str(text)
    if not s:
        return None

    try:
        path = TextPath((0, 0), s, size=1, prop=FontProperties(weight="bold"))
        bbox = path.get_extents()
        w = float(bbox.width)
        h = float(bbox.height)
        if w <= 0 or h <= 0:
            return None
        scale = (float(radius) * 2.0 * float(fill_ratio)) / max(w, h)
        transform = (
            Affine2D()
            .translate(-(bbox.x0 + w / 2.0), -(bbox.y0 + h / 2.0))
            .scale(scale)
            .rotate(float(rotation))
            .translate(float(position[0]), float(position[1]))
            + ax.transData
        )
        patch = PathPatch(path, transform=transform, facecolor="black",
                          edgecolor="none", linewidth=0, zorder=zorder)
        ax.add_patch(patch)
        return patch
    except Exception:
        return None


def _normalize_upright_angle(angle_rad):
    deg = math.degrees(float(angle_rad))
    while deg > 180.0:
        deg -= 360.0
    while deg < -180.0:
        deg += 360.0
    if deg > 90.0:
        deg -= 180.0
    elif deg < -90.0:
        deg += 180.0
    return math.radians(deg)


def _draw_arc_mask_band(ax, center, arc_radius, start_angle, end_angle, width, zorder=8.6):
    try:
        from matplotlib.path import Path as MplPath
        from matplotlib.patches import PathPatch
    except Exception:
        return None

    cx, cy = center
    r = max(1e-6, float(arc_radius))
    half_w = max(1e-6, float(width) / 2.0)
    span = abs(float(end_angle) - float(start_angle))
    steps = max(10, int(span * 36.0))
    angles = [
        float(start_angle) + (float(end_angle) - float(start_angle)) * (i / steps)
        for i in range(steps + 1)
    ]
    outer_r = r + half_w
    inner_r = max(1e-6, r - half_w)
    outer = [(cx + math.cos(a) * outer_r, cy + math.sin(a) * outer_r) for a in angles]
    inner = [(cx + math.cos(a) * inner_r, cy + math.sin(a) * inner_r) for a in reversed(angles)]
    verts = outer + inner + [outer[0]]
    codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(verts) - 2) + [MplPath.CLOSEPOLY]
    patch = PathPatch(
        MplPath(verts, codes),
        facecolor=_get_bg_color(ax),
        edgecolor="none",
        linewidth=0,
        zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def _draw_curved_text_path_in_data(
    ax,
    text,
    circle_center,
    arc_radius,
    center_angle,
    text_height,
    zorder=11,
    mask_under=True,
):
    try:
        from matplotlib.font_manager import FontProperties
        from matplotlib.patches import PathPatch
        from matplotlib.textpath import TextPath
        from matplotlib.transforms import Affine2D
    except Exception:
        return None

    s = str(text if text is not None else "")
    if not s:
        return None

    try:
        prop = FontProperties(weight="bold")
        glyphs = []
        max_h = 0.0
        for ch in s:
            if ch.isspace():
                glyphs.append((ch, None, None))
                continue
            path = TextPath((0, 0), ch, size=1, prop=prop)
            bbox = path.get_extents()
            w = max(0.05, float(bbox.width))
            h = max(0.05, float(bbox.height))
            max_h = max(max_h, h)
            glyphs.append((ch, path, bbox))
        if max_h <= 0:
            return None

        scale = float(text_height) / max_h
        tracking = float(text_height) * 0.08
        widths = []
        for ch, _path, bbox in glyphs:
            if bbox is None:
                widths.append(float(text_height) * 0.38)
            else:
                widths.append(max(float(text_height) * 0.16, float(bbox.width) * scale))
        total_len = sum(widths) + tracking * max(0, len(widths) - 1)
        r = max(float(arc_radius), float(text_height) * 2.0)

        # Clockwise reading is fixed around the whole support. This also keeps
        # every glyph's bottom edge facing the circle center on the lower arc.
        direction = -1.0

        start_offset = -total_len / 2.0
        end_offset = total_len / 2.0
        start_angle = float(center_angle) + direction * (start_offset / r)
        end_angle = float(center_angle) + direction * (end_offset / r)
        if mask_under:
            _draw_arc_mask_band(
                ax,
                circle_center,
                r,
                start_angle,
                end_angle,
                width=float(text_height) * 1.65,
                zorder=zorder - 1.4,
            )

        artists = []
        cursor = start_offset
        cx0, cy0 = circle_center
        for (ch, path, bbox), width in zip(glyphs, widths):
            char_center_offset = cursor + width / 2.0
            theta = float(center_angle) + direction * (char_center_offset / r)
            if path is not None and bbox is not None:
                px = cx0 + math.cos(theta) * r
                py = cy0 + math.sin(theta) * r
                tangent = theta - math.pi / 2.0
                transform = (
                    Affine2D()
                    .translate(-(float(bbox.x0) + float(bbox.width) / 2.0),
                               -(float(bbox.y0) + float(bbox.height) / 2.0))
                    .scale(scale)
                    .rotate(tangent)
                    .translate(px, py)
                    + ax.transData
                )
                patch = PathPatch(
                    path,
                    transform=transform,
                    facecolor="black",
                    edgecolor="none",
                    linewidth=0,
                    zorder=zorder,
                )
                ax.add_patch(patch)
                artists.append(patch)
            cursor += width + tracking
        return artists
    except Exception:
        return None


def _draw_oriented_text_path_in_data(
    ax,
    text,
    position,
    text_height,
    angle=0.0,
    zorder=11,
    mask_under=True,
):
    try:
        from matplotlib.font_manager import FontProperties
        from matplotlib.path import Path as MplPath
        from matplotlib.patches import PathPatch
        from matplotlib.textpath import TextPath
        from matplotlib.transforms import Affine2D
    except Exception:
        return None

    s = str(text if text is not None else "")
    if not s:
        return None

    try:
        path = TextPath((0, 0), s, size=1, prop=FontProperties(weight="bold"))
        bbox = path.get_extents()
        w = float(bbox.width)
        h = float(bbox.height)
        if w <= 0 or h <= 0:
            return None
        scale = float(text_height) / h
        draw_w = w * scale
        draw_h = h * scale
        rotation = _normalize_upright_angle(angle)
        artists = []

        if mask_under:
            pad = max(float(text_height) * 0.22, 0.01)
            rect = [
                (-draw_w / 2.0 - pad, -draw_h / 2.0 - pad),
                (draw_w / 2.0 + pad, -draw_h / 2.0 - pad),
                (draw_w / 2.0 + pad, draw_h / 2.0 + pad),
                (-draw_w / 2.0 - pad, draw_h / 2.0 + pad),
                (-draw_w / 2.0 - pad, -draw_h / 2.0 - pad),
            ]
            rect_codes = [
                MplPath.MOVETO,
                MplPath.LINETO,
                MplPath.LINETO,
                MplPath.LINETO,
                MplPath.CLOSEPOLY,
            ]
            rect_transform = (
                Affine2D()
                .rotate(rotation)
                .translate(float(position[0]), float(position[1]))
                + ax.transData
            )
            mask = PathPatch(
                MplPath(rect, rect_codes),
                transform=rect_transform,
                facecolor=_get_bg_color(ax),
                edgecolor="none",
                linewidth=0,
                zorder=zorder - 1.4,
            )
            ax.add_patch(mask)
            artists.append(mask)

        transform = (
            Affine2D()
            .translate(-(float(bbox.x0) + w / 2.0), -(float(bbox.y0) + h / 2.0))
            .scale(scale)
            .rotate(rotation)
            .translate(float(position[0]), float(position[1]))
            + ax.transData
        )
        patch = PathPatch(
            path,
            transform=transform,
            facecolor="black",
            edgecolor="none",
            linewidth=0,
            zorder=zorder,
        )
        ax.add_patch(patch)
        artists.append(patch)
        return artists
    except Exception:
        return None


def _draw_numeric_organ_value(ax, value, position, radius, lw, fontsize,
                              rotation=0.0, show_border=False):
    tokens = _split_numeric_logic_tokens(value)
    if not tokens or len(tokens) != 1 or tokens[0][0] != "number":
        return None
    return _draw_number_in_organ(
        ax, tokens[0][1], position, radius, lw, fontsize,
        rotation=rotation, show_border=show_border,
    )


def organ(ax, attribute, value, skin: bool, position=(0.0, 0.0), radius=0.18,
          lw=1.2, fontsize=10, image_zoom=0.22,
          force_circle: bool = False,
          mask_under: bool = True,
          orientation_center=None,
          show_border=False):
    """
    Organ = donnée atomique.
    - skin=True  -> image dans Skin/ (fallback texte si image manquante)
    - skin=False -> nombre => cercle + Number(); texte => Text() sans cercle
    """
    x, y = position
    artists = []
    bg = _get_bg_color(ax)
    rotation = _rotation_toward_center(position, orientation_center)

    if skin:
        img_path = _find_skin_file(attribute, value)
        if img_path is not None:
            c = Circle((x, y), radius, fill=True, facecolor=bg,
                       edgecolor="black" if show_border else "none",
                       linewidth=lw if show_border else 0, zorder=7)
            ax.add_patch(c)
            artists.append(c)

            vector_artists = _draw_raster_vector_file_in_circle(
                ax,
                img_path,
                (x, y),
                radius,
                clip_patch=c,
                fill_ratio=0.84,
                zorder=8,
                rotation=rotation,
                stroke_expansion_ratio=0.0 if str(attribute).casefold() == "type" else None,
            )
            if vector_artists:
                artists.extend(vector_artists)
                return artists

            try:
                img = plt.imread(str(img_path))
                im_artist = _draw_image_in_circle(
                    ax, img, (x, y), radius, clip_patch=c,
                    fill_ratio=0.84, zorder=8, rotation=rotation,
                )
                if im_artist is not None:
                    artists.append(im_artist)
            except Exception:
                # fallback non-skin
                pass

            return artists

    if _is_number(value) or force_circle:
        c = Circle((x, y), radius, fill=True, facecolor=bg,
                   edgecolor="black" if show_border else "none",
                   linewidth=lw if show_border else 0, zorder=7)
        ax.add_patch(c)
        artists.append(c)
        if not _is_number(value):
            p = _find_symbol_file(value)
            if p is not None:
                try:
                    symbol_artists = _draw_symbol_file_in_circle(
                        ax,
                        p,
                        (x, y),
                        radius,
                        clip_patch=c,
                        fill_ratio=_symbol_image_fill_ratio(value),
                        zorder=8,
                        rotation=rotation,
                    )
                    if symbol_artists:
                        artists.extend(symbol_artists)
                    return artists
                except Exception:
                    pass
        # Valeur numérique -> glyphes Number (Skin/Number) + fallback texte
        num_art = _draw_numeric_organ_value(
            ax,
            value,
            (x, y),
            radius=radius,
            lw=lw,
            fontsize=fontsize,
            rotation=rotation,
            show_border=show_border,
        )
        if num_art is not None:
            artists.extend(num_art)
        else:
            phonetic_artists = _draw_phonetic_symbol_fallback(
                ax,
                value,
                (x, y),
                radius,
                rotation=rotation,
                linewidth=max(_inner_element_linewidth(lw), lw * 0.86),
                zorder=10,
                orientation_center=orientation_center,
            )
            if phonetic_artists:
                artists.extend(phonetic_artists)
                return artists
            txt = _draw_text_path_in_data(ax, value, (x, y), radius,
                                          fill_ratio=0.68, zorder=10,
                                          rotation=rotation)
            if txt is None:
                txt = ax.text(
                    x, y, str(value), ha="center", va="center",
                    fontsize=fontsize, rotation=math.degrees(rotation),
                )
                txt.set_zorder(8)
            artists.append(txt)
    else:
        if mask_under:
            artists.append(_mask_under_circle(ax, (x, y), radius * 0.72, zorder=6))
        p = _find_symbol_file(value)
        if p is not None:
            try:
                symbol_artists = _draw_symbol_file_in_circle(
                    ax,
                    p,
                    (x, y),
                    radius,
                    clip_patch=artists[-1] if mask_under and artists else None,
                    fill_ratio=_symbol_image_fill_ratio(value),
                    zorder=8,
                    rotation=rotation,
                )
                if symbol_artists:
                    artists.extend(symbol_artists)
                    return artists
            except Exception:
                pass
        phonetic_artists = _draw_phonetic_symbol_fallback(
            ax,
            value,
            (x, y),
            radius,
            rotation=rotation,
            linewidth=max(_inner_element_linewidth(lw), lw * 0.86),
            zorder=10,
            orientation_center=orientation_center,
        )
        if phonetic_artists:
            artists.extend(phonetic_artists)
            return artists
        txt = _draw_text_path_in_data(ax, value, (x, y), radius,
                                      fill_ratio=0.66, zorder=10,
                                      rotation=rotation)
        if txt is None:
            txt = ax.text(
                x, y, str(value), ha="center", va="center",
                fontsize=fontsize, rotation=math.degrees(rotation),
            )
            txt.set_zorder(8)
        artists.append(txt)

    return artists

def Knee(ax, value, position=(0.0, 0.0), radius=0.18, lw=1.2, fontsize=10):
    """
    Knee = cercle de Casting Time scalaire.
    Même taille/comportement visuel qu'un Organ :
    - fond blanc explicite
    - valeur affichée par-dessus
    """
    x, y = position
    artists = []

    bg = _get_bg_color(ax)
    element_lw = _element_linewidth(lw)
    knee_circle = Circle((x, y), radius, fill=True, facecolor=bg,
                         edgecolor="black", linewidth=element_lw, zorder=8)
    ax.add_patch(knee_circle)
    artists.append(knee_circle)

    if _is_number(value):
        num_art = Number(
            ax,
            value,
            (x, y),
            fontsize=fontsize,
            cell_radius=radius,
            cell_lw=element_lw,
            stroke_lw=element_lw,
            fill_ratio=0.84,
        )
        if isinstance(num_art, list):
            artists.extend(num_art)
        else:
            artists.append(num_art)
    else:
        artists.append(
            ax.text(x, y, str(value), ha="center", va="center",
                    fontsize=fontsize, zorder=9)
        )

    return artists



# -------------------------------------------------------------------
# Géométrie / placement (règles V6)
# -------------------------------------------------------------------

def _ring_points_uniform(radius: float, n: int, start_angle_deg: float = 0.0):
    """
    Points uniformément répartis.
    Orientation non importante (mais déterministe).
    start_angle_deg=0 => départ à l'Est, sens anti-horaire.
    """
    pts = []
    if n <= 0:
        return pts
    a0 = math.radians(start_angle_deg)
    for i in range(n):
        theta = a0 + 2 * math.pi * (i / n)
        x = radius * math.cos(theta)
        y = radius * math.sin(theta)
        pts.append((x, y))
    return pts


def _ring_points_eye(radius: float, n: int):
    """
    Eye: index 0 au sommet (Nord), sens horaire.
    """
    pts = []
    if n <= 0:
        return pts
    for i in range(n):
        theta = 2 * math.pi * (i / n)
        x = radius * math.sin(theta)   # 0 => haut
        y = radius * math.cos(theta)
        pts.append((x, y))
    return pts


def _draw_ghost_ring(ax, pts, ghost_size=10.0, alpha=0.18, zorder=1):
    if not pts:
        return
    xs, ys = zip(*pts)
    ax.scatter(xs, ys, s=ghost_size, c="black", alpha=alpha, linewidths=0, zorder=zorder)


def _unit_from_angle(theta: float):
    return (math.cos(theta), math.sin(theta))


def _unit_vec(a, b):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    d = (dx*dx + dy*dy) ** 0.5
    if d == 0:
        return (1.0, 0.0)
    return (dx/d, dy/d)


def _edge_to_edge(c1, r1, c2, r2):
    """
    Rebord-à-rebord entre deux cercles.
    Retourne (start, end).
    """
    u = _unit_vec(c1, c2)
    start = (c1[0] + u[0]*r1, c1[1] + u[1]*r1)
    end   = (c2[0] - u[0]*r2, c2[1] - u[1]*r2)
    return start, end


def _signed_shortest_delta(a1: float, a2: float):
    return (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi


def _angle_on_directed_arc(angle: float, start: float, delta: float, margin: float = 1e-6):
    span = abs(delta)
    if span <= margin:
        return False
    rel = _signed_shortest_delta(start, angle)
    if delta < 0:
        rel = -rel
    return margin < rel < (span - margin)


def _body_arc_is_clear(a1: float, a2: float, blocker_angles):
    delta = _signed_shortest_delta(a1, a2)
    return not any(_angle_on_directed_arc(angle, a1, delta) for angle in blocker_angles)


def draw_body_arc_artery(ax, body_center, body_r, c1, r1, c2, r2, lw=1.2):
    """
    Artery between two Body Veins: use the Body circumference instead of a
    chord through the signature.
    """
    cx, cy = body_center
    a1 = math.atan2(c1[1] - cy, c1[0] - cx)
    a2 = math.atan2(c2[1] - cy, c2[0] - cx)
    delta = _signed_shortest_delta(a1, a2)
    if abs(delta) < 1e-6:
        return draw_artery(ax, c1, r1, c2, r2, lw=lw)

    direction = 1.0 if delta > 0 else -1.0
    span = abs(delta)
    trim1 = math.asin(min(0.75, max(0.0, float(r1)) / max(float(body_r), 1e-6)))
    trim2 = math.asin(min(0.75, max(0.0, float(r2)) / max(float(body_r), 1e-6)))
    trim1 = min(trim1, span * 0.35)
    trim2 = min(trim2, span * 0.35)
    start_a = a1 + direction * trim1
    end_a = a2 - direction * trim2
    arc_delta = _signed_shortest_delta(start_a, end_a)

    steps = max(10, int(abs(arc_delta) / (math.pi / 36.0)))
    angles = [start_a + arc_delta * (i / steps) for i in range(steps + 1)]
    xs = [cx + math.cos(a) * body_r for a in angles]
    ys = [cy + math.sin(a) * body_r for a in angles]
    line, = ax.plot(xs, ys, linewidth=lw, color="black",
                    solid_capstyle="butt", zorder=3.2)

    mid_a = start_a + arc_delta * 0.5
    mid = (cx + math.cos(mid_a) * body_r, cy + math.sin(mid_a) * body_r)
    tangent_angle = mid_a + (math.pi / 2.0 if arc_delta >= 0 else -math.pi / 2.0)
    return {"line": line, "p1": (xs[0], ys[0]), "p2": (xs[-1], ys[-1]), "mid": mid, "angle": tangent_angle}


def draw_outer_body_arc_artery(ax, body_center, body_r, c1, r1, c2, r2, lw=1.2,
                               route_extra=0.0):
    """
    Body-to-Body Artery when the Body segment is occupied by another readable
    element.  It leaves each Vein outward, follows a parallel outer arc, then
    returns to the target Vein.
    """
    cx, cy = body_center
    a1 = math.atan2(c1[1] - cy, c1[0] - cx)
    a2 = math.atan2(c2[1] - cy, c2[0] - cx)
    delta = _signed_shortest_delta(a1, a2)
    if abs(delta) < 1e-6:
        return draw_artery(ax, c1, r1, c2, r2, lw=lw)

    route_r = body_r + max(r1, r2) * 2.55 + float(route_extra)
    p1 = (c1[0] + math.cos(a1) * r1, c1[1] + math.sin(a1) * r1)
    p2 = (c2[0] + math.cos(a2) * r2, c2[1] + math.sin(a2) * r2)
    out1 = (cx + math.cos(a1) * route_r, cy + math.sin(a1) * route_r)
    out2 = (cx + math.cos(a2) * route_r, cy + math.sin(a2) * route_r)

    steps = max(10, int(abs(delta) / (math.pi / 36.0)))
    angles = [a1 + delta * (i / steps) for i in range(steps + 1)]
    arc_pts = [(cx + math.cos(a) * route_r, cy + math.sin(a) * route_r) for a in angles]
    pts = [p1, out1, *arc_pts[1:-1], out2, p2]

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    line, = ax.plot(xs, ys, linewidth=lw, color="black",
                    solid_capstyle="butt", zorder=3.2)

    mid_a = a1 + delta * 0.5
    mid = (cx + math.cos(mid_a) * route_r, cy + math.sin(mid_a) * route_r)
    tangent_angle = mid_a + (math.pi / 2.0 if delta >= 0 else -math.pi / 2.0)
    return {"line": line, "p1": p1, "p2": p2, "mid": mid, "angle": tangent_angle}


def draw_outer_body_anchor_artery(ax, body_center, body_r, c1, r1, a1, c2, r2, a2, lw=1.2,
                                  route_extra=0.0):
    """
    Artery routed by each Vein's Body anchor. Useful when a readable Body Vein
    has been detached outward but should still belong to the clockwise Body flow.
    """
    cx, cy = body_center
    delta = _signed_shortest_delta(a1, a2)
    if abs(delta) < 1e-6:
        return draw_artery(ax, c1, r1, c2, r2, lw=lw)

    d1 = math.hypot(c1[0] - cx, c1[1] - cy)
    d2 = math.hypot(c2[0] - cx, c2[1] - cy)
    route_r = max(
        body_r + max(r1, r2) * 2.55,
        d1 + r1 * 0.45,
        d2 + r2 * 0.45,
    ) + float(route_extra)
    p1 = (c1[0] + math.cos(a1) * r1, c1[1] + math.sin(a1) * r1)
    p2 = (c2[0] + math.cos(a2) * r2, c2[1] + math.sin(a2) * r2)
    out1 = (cx + math.cos(a1) * route_r, cy + math.sin(a1) * route_r)
    out2 = (cx + math.cos(a2) * route_r, cy + math.sin(a2) * route_r)

    steps = max(10, int(abs(delta) / (math.pi / 36.0)))
    angles = [a1 + delta * (i / steps) for i in range(steps + 1)]
    arc_pts = [(cx + math.cos(a) * route_r, cy + math.sin(a) * route_r) for a in angles]
    pts = [p1, out1, *arc_pts[1:-1], out2, p2]

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    line, = ax.plot(xs, ys, linewidth=lw, color="black",
                    solid_capstyle="butt", zorder=3.2)

    mid_a = a1 + delta * 0.5
    mid = (cx + math.cos(mid_a) * route_r, cy + math.sin(mid_a) * route_r)
    tangent_angle = mid_a + (math.pi / 2.0 if delta >= 0 else -math.pi / 2.0)
    return {"line": line, "p1": p1, "p2": p2, "mid": mid, "angle": tangent_angle}


def _get_bg_color(ax):
    """Couleur de fond (pour effacer proprement des traits sous des éléments)."""
    try:
        return ax.figure.get_facecolor()
    except Exception:
        return (1, 1, 1, 1)

def _draw_image_in_circle(ax, img, center, radius, clip_patch=None,
                          fill_ratio=0.72, zorder=6, rotation=0.0,
                          crop_alpha=True):
    """
    Dessine une image en coordonnées DATA (pas en display), pour qu'elle reste
    proportionnelle au cercle même quand on zoom dans le canvas.
    """
    import numpy as np
    if img is None:
        return None
    try:
        arr = np.asarray(img)
        if crop_alpha and arr.ndim == 3 and arr.shape[2] >= 4:
            alpha = arr[..., 3].astype(float)
            alpha_max = float(alpha.max()) if alpha.size else 0.0
            if alpha_max > 0.0:
                threshold = alpha_max * 0.05
                ys, xs = np.nonzero(alpha > threshold)
                if len(xs) and len(ys):
                    x0, x1 = int(xs.min()), int(xs.max()) + 1
                    y0, y1 = int(ys.min()), int(ys.max()) + 1
                    content_size = max(x1 - x0, y1 - y0)
                    pad = max(2, int(round(content_size * 0.04)))
                    x0 = max(0, x0 - pad)
                    x1 = min(arr.shape[1], x1 + pad)
                    y0 = max(0, y0 - pad)
                    y1 = min(arr.shape[0], y1 + pad)
                    img = arr[y0:y1, x0:x1]
    except Exception:
        pass
    x, y = center
    h = float(img.shape[0])
    w = float(img.shape[1])
    if h <= 0 or w <= 0:
        return None

    # boîte max à l'intérieur du cercle
    box = (radius * 2.0) * float(fill_ratio)

    # préserver le ratio de l'image
    if w >= h:
        draw_w = box
        draw_h = box * (h / w)
    else:
        draw_h = box
        draw_w = box * (w / h)

    extent = [x - draw_w / 2.0, x + draw_w / 2.0, y - draw_h / 2.0, y + draw_h / 2.0]
    im_artist = ax.imshow(img, extent=extent, origin="upper", interpolation="nearest", zorder=zorder)
    if rotation:
        try:
            from matplotlib.transforms import Affine2D
            im_artist.set_transform(
                Affine2D().rotate_around(x, y, float(rotation)) + ax.transData
            )
        except Exception:
            pass
    if clip_patch is not None:
        try:
            im_artist.set_clip_path(clip_patch)
        except Exception:
            pass
    return im_artist


def _local_svg_name(element) -> str:
    return str(element.tag).rsplit("}", 1)[-1]


def _svg_number(value, default=0.0) -> float:
    text = str(value if value is not None else "").strip()
    match = re.match(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", text)
    if not match:
        return float(default)
    return float(match.group(0))


def _svg_color(value, default="black"):
    text = str(value if value is not None else "").strip()
    if not text or text.casefold() in {"none", "transparent"}:
        return "none"
    if text.startswith("rgb"):
        nums = re.findall(r"\d+(?:\.\d+)?", text)
        if len(nums) >= 3:
            return tuple(float(v) / 255.0 for v in nums[:3])
    return text or default


def _svg_path_to_mpl(d: str):
    from matplotlib.path import Path as MplPath

    tokens = re.findall(
        r"[MmLlHhVvCcZz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?",
        str(d or ""),
    )
    vertices = []
    codes = []
    index = 0
    current = (0.0, 0.0)
    start = (0.0, 0.0)
    command = None

    def next_number():
        nonlocal index
        value = float(tokens[index])
        index += 1
        return value

    while index < len(tokens):
        token = tokens[index]
        if re.fullmatch(r"[A-Za-z]", token):
            command = token
            index += 1
        if command is None:
            return None

        relative = command.islower()
        op = command.upper()
        if op == "M":
            x, y = next_number(), next_number()
            if relative:
                x += current[0]
                y += current[1]
            current = (x, y)
            start = current
            vertices.append(current)
            codes.append(MplPath.MOVETO)
            command = "l" if relative else "L"
        elif op == "L":
            x, y = next_number(), next_number()
            if relative:
                x += current[0]
                y += current[1]
            current = (x, y)
            vertices.append(current)
            codes.append(MplPath.LINETO)
        elif op == "H":
            x = next_number()
            if relative:
                x += current[0]
            current = (x, current[1])
            vertices.append(current)
            codes.append(MplPath.LINETO)
        elif op == "V":
            y = next_number()
            if relative:
                y += current[1]
            current = (current[0], y)
            vertices.append(current)
            codes.append(MplPath.LINETO)
        elif op == "C":
            points = []
            for _ in range(3):
                x, y = next_number(), next_number()
                if relative:
                    x += current[0]
                    y += current[1]
                points.append((x, y))
            vertices.extend(points)
            codes.extend([MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4])
            current = points[-1]
        elif op == "Z":
            vertices.append(start)
            codes.append(MplPath.CLOSEPOLY)
            current = start
            command = None
        else:
            return None

    if not vertices:
        return None
    return vertices, codes


def _load_simple_svg(path: Path):
    modified = path.stat().st_mtime_ns
    cache_key = (str(path), modified)
    cached = _SYMBOL_SVG_CACHE.get(cache_key)
    if cached is not None:
        return cached

    root = ET.parse(path).getroot()
    view_box = root.attrib.get("viewBox", "0 0 512 512")
    vb = [float(part) for part in re.findall(r"[-+]?\d*\.?\d+", view_box)[:4]]
    if len(vb) != 4:
        vb = [0.0, 0.0, 512.0, 512.0]
    shapes = []

    def walk(node, style):
        current = dict(style)
        for key in (
            "fill", "stroke", "stroke-width", "stroke-linecap",
            "stroke-linejoin", "opacity", "fill-opacity", "stroke-opacity",
        ):
            if key in node.attrib:
                current[key] = node.attrib[key]
        tag = _local_svg_name(node)
        if tag in {"path", "circle", "rect"}:
            shapes.append((tag, dict(node.attrib), current))
        for child in list(node):
            walk(child, current)

    walk(root, {"fill": "black", "stroke": "none", "stroke-width": "1"})
    result = (tuple(vb), tuple(shapes))
    _SYMBOL_SVG_CACHE[cache_key] = result
    return result


def _draw_svg_symbol_in_circle(ax, path: Path, center, radius, clip_patch=None,
                               fill_ratio=0.72, zorder=6, rotation=0.0):
    try:
        from matplotlib.path import Path as MplPath
        from matplotlib.patches import PathPatch
    except Exception:
        return None

    try:
        (min_x, min_y, width, height), shapes = _load_simple_svg(path)
    except Exception:
        return None

    if width <= 0 or height <= 0:
        return None
    box = float(radius) * 2.0 * float(fill_ratio)
    scale = box / max(float(width), float(height))
    mid_x = float(min_x) + float(width) / 2.0
    mid_y = float(min_y) + float(height) / 2.0
    cx, cy = float(center[0]), float(center[1])
    cosine = math.cos(float(rotation))
    sine = math.sin(float(rotation))
    artists = []

    def transform_point(x, y):
        local_x = (float(x) - mid_x) * scale
        local_y = -(float(y) - mid_y) * scale
        return (
            cx + local_x * cosine - local_y * sine,
            cy + local_x * sine + local_y * cosine,
        )

    def add_artist(artist):
        if clip_patch is not None:
            try:
                artist.set_clip_path(clip_patch)
            except Exception:
                pass
        ax.add_patch(artist)
        artists.append(artist)

    for tag, attrs, style in shapes:
        fill = _svg_color(style.get("fill"), "black")
        stroke = _svg_color(style.get("stroke"), "none")
        stroke_width = _svg_number(style.get("stroke-width"), 1.0)
        linewidth = max(0.85, stroke_width / max(float(width), float(height)) * float(radius) * 86.0)
        cap = str(style.get("stroke-linecap", "butt")).lower()
        join = str(style.get("stroke-linejoin", "round")).lower()

        if tag == "circle":
            x, y = transform_point(attrs.get("cx", 0.0), attrs.get("cy", 0.0))
            svg_r = _svg_number(attrs.get("r"), 0.0) * scale
            patch = Circle(
                (x, y),
                svg_r,
                facecolor="none" if fill == "none" else fill,
                edgecolor="none" if stroke == "none" else stroke,
                linewidth=linewidth if stroke != "none" else 0,
                zorder=zorder,
            )
            add_artist(patch)
            continue

        if tag == "rect":
            x = _svg_number(attrs.get("x"), 0.0)
            y = _svg_number(attrs.get("y"), 0.0)
            w = _svg_number(attrs.get("width"), 0.0)
            h = _svg_number(attrs.get("height"), 0.0)
            points = [
                transform_point(x, y),
                transform_point(x + w, y),
                transform_point(x + w, y + h),
                transform_point(x, y + h),
                transform_point(x, y),
            ]
            mpl_path = MplPath(
                points,
                [MplPath.MOVETO, MplPath.LINETO, MplPath.LINETO, MplPath.LINETO, MplPath.CLOSEPOLY],
            )
        else:
            parsed = _svg_path_to_mpl(attrs.get("d", ""))
            if parsed is None:
                continue
            vertices, codes = parsed
            mpl_path = MplPath([transform_point(x, y) for x, y in vertices], codes)

        patch = PathPatch(
            mpl_path,
            facecolor="none" if fill == "none" else fill,
            edgecolor="none" if stroke == "none" else stroke,
            linewidth=linewidth if stroke != "none" else 0,
            capstyle=cap if cap in {"butt", "round", "projecting"} else "round",
            joinstyle=join if join in {"miter", "round", "bevel"} else "round",
            zorder=zorder,
        )
        add_artist(patch)

    return artists or None


def _draw_symbol_file_in_circle(ax, path: Path, center, radius, *,
                                clip_patch=None, fill_ratio=0.72,
                                zorder=6, rotation=0.0):
    if path.suffix.casefold() == ".svg":
        svg_artists = _draw_svg_symbol_in_circle(
            ax,
            path,
            center,
            radius,
            clip_patch=clip_patch,
            fill_ratio=fill_ratio,
            zorder=zorder,
            rotation=rotation,
        )
        if svg_artists:
            return svg_artists

    vector_artists = _draw_raster_vector_file_in_circle(
        ax,
        path,
        center,
        radius,
        clip_patch=clip_patch,
        fill_ratio=fill_ratio,
        zorder=zorder,
        rotation=rotation,
    )
    if vector_artists:
        return vector_artists

    img = _load_symbol_image(path)
    if img is None:
        return None
    art = _draw_image_in_circle(
        ax,
        img,
        center,
        radius,
        clip_patch=clip_patch,
        fill_ratio=fill_ratio,
        zorder=zorder,
        rotation=rotation,
        crop_alpha=False,
    )
    return [art] if art is not None else None


def _rotation_toward_center(position, center):
    """Rotate a glyph so its bottom edge faces its supporting circle's center."""
    if center is None:
        return 0.0
    dx = float(center[0]) - float(position[0])
    dy = float(center[1]) - float(position[1])
    if math.hypot(dx, dy) < 1e-9:
        return 0.0
    inward = math.atan2(dy, dx)
    return inward + math.pi / 2.0


def _mask_under_circle(ax, center, radius, zorder=3):
    """Masque le trait sous-jacent en dessinant un disque plein couleur fond."""
    bg = _get_bg_color(ax)
    m = Circle(center, radius, fill=True, facecolor=bg, edgecolor='none', linewidth=0, zorder=zorder)
    ax.add_patch(m)
    return m

def place_vein_on_body(body_center, body_r, theta, vein_r):
    """
    Centre de Vein sur la circonférence de Body (centre-sur-ligne).
    """
    ux, uy = _unit_from_angle(theta)
    return (body_center[0] + body_r*ux, body_center[1] + body_r*uy)


def place_dependent_vein(parent_center, parent_r, child_r, away_from=(0.0, 0.0), gap=0.0):
    """Place une Vein dépendante autour de sa Vein parent (pas sur Body)."""
    u = _unit_vec(away_from, parent_center)
    dist = parent_r + child_r + float(gap)
    return (parent_center[0] + u[0]*dist, parent_center[1] + u[1]*dist)


# -------------------------------------------------------------------
def _circles_collide(center, radius, occupied_centers, occupied_radii, margin=0.0):
    x, y = center
    for other, other_r in zip(occupied_centers, occupied_radii):
        dx = x - other[0]
        dy = y - other[1]
        min_dist = float(radius) + float(other_r) + float(margin)
        if (dx * dx + dy * dy) < (min_dist * min_dist):
            return True
    return False


def _segment_circle_distance(p1, p2, center):
    vx = p2[0] - p1[0]
    vy = p2[1] - p1[1]
    wx = center[0] - p1[0]
    wy = center[1] - p1[1]
    denom = vx * vx + vy * vy
    if denom <= 1e-12:
        return math.hypot(wx, wy), 0.0
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / denom))
    closest = (p1[0] + vx * t, p1[1] + vy * t)
    return math.hypot(center[0] - closest[0], center[1] - closest[1]), t


def _dependency_path_is_clear(parent_center, parent_r, child_center, child_r,
                              occupied_centers, occupied_radii):
    p1, p2 = _edge_to_edge(parent_center, parent_r, child_center, child_r)
    for other_center, other_r in zip(occupied_centers, occupied_radii):
        if math.hypot(other_center[0] - parent_center[0], other_center[1] - parent_center[1]) < 1e-8:
            continue
        distance, t = _segment_circle_distance(p1, p2, other_center)
        if 0.05 < t < 0.95 and distance < other_r * 1.24:
            return False
    return True


def _dependency_path_avoids_core(parent_center, parent_r, child_center, child_r,
                                 core_center, core_radius):
    p1, p2 = _edge_to_edge(parent_center, parent_r, child_center, child_r)
    distance, t = _segment_circle_distance(p1, p2, core_center)
    return not (0.05 < t < 0.95 and distance < float(core_radius) * 1.04)


def _circle_is_clear_of_segments(center, radius, segments):
    for p1, p2 in segments:
        distance, t = _segment_circle_distance(p1, p2, center)
        if 0.05 < t < 0.95 and distance < radius * 1.22:
            return False
    return True


# -------------------------------------------------------------------
# Primitives du langage : Vein / Artery / Nerve / Eye
# -------------------------------------------------------------------

def draw_vein(ax, center=(0.0, 0.0), radius=0.6, lw=1.2,
              ghost_n=12, ghost_alpha=0.18, ghost_size=10.0,
              start_angle_deg: float = 0.0,
              mask_under: bool = False, mask_extra: float = 0.0):
    """
    Vein = cercle container + couronne fantôme (positions organ/nerve).
    - positions uniformes (orientation non importante)
    - IMPORTANT: les positions sont relatives au centre de la Vein
    """
    cx, cy = center
    if mask_under:
        pad = max(float(mask_extra), radius * 0.04)
        _mask_under_circle(ax, (cx, cy), radius + pad, zorder=3.6)

    c = Circle((cx, cy), radius, fill=False, edgecolor="black", linewidth=lw, zorder=4)
    ax.add_patch(c)

    pts = _ring_points_uniform(radius, ghost_n, start_angle_deg=start_angle_deg)
    pts = [(cx + x, cy + y) for (x, y) in pts]
    _draw_ghost_ring(ax, pts, ghost_size=ghost_size, alpha=ghost_alpha, zorder=5)

    return {"center": (cx, cy), "radius": radius, "circle": c, "ghost_pts": pts}


def draw_artery(ax, c1, r1, c2, r2, lw=1.2):
    """
    Artery = trait rebord-à-rebord (pas centre-à-centre).
    """
    p1, p2 = _edge_to_edge(c1, r1, c2, r2)
    line, = ax.plot([p1[0], p2[0]], [p1[1], p2[1]],
                    linewidth=lw, color="black", zorder=3.2)
    angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    return {"line": line, "p1": p1, "p2": p2, "angle": angle}


def _logic_artist_list(artists):
    if artists is None:
        return []
    if isinstance(artists, dict):
        return _logic_artist_list(list(artists.values()))
    if isinstance(artists, (list, tuple, set)):
        out = []
        for item in artists:
            out.extend(_logic_artist_list(item))
        return out
    if hasattr(artists, "set_gid") or hasattr(artists, "set_color") or hasattr(artists, "set_edgecolor"):
        return [artists]
    return []


def _register_logic_element(ax, key, artists=None, *, center=None, radius=None, segment=None):
    if not key:
        return
    elements = getattr(ax, "_spell_logic_elements", None)
    if elements is None:
        elements = {}
        ax._spell_logic_elements = elements
    artist_list = _logic_artist_list(artists)
    elements.setdefault(key, []).extend(artist_list)
    for artist in artist_list:
        try:
            artist.set_gid(key)
        except Exception:
            pass

    hitboxes = getattr(ax, "_spell_logic_hitboxes", None)
    if hitboxes is None:
        hitboxes = []
        ax._spell_logic_hitboxes = hitboxes
    if center is not None and radius is not None:
        hitboxes.append({
            "key": key,
            "kind": "circle",
            "center": (float(center[0]), float(center[1])),
            "radius": float(radius),
        })
    if segment is not None:
        p1, p2 = segment
        hitboxes.append({
            "key": key,
            "kind": "segment",
            "p1": (float(p1[0]), float(p1[1])),
            "p2": (float(p2[0]), float(p2[1])),
            "radius": float(radius or 0.08),
        })


def draw_nerve(ax, pos, symbol, fontsize=10, radius=None, lw=0.9,
               orientation_center=None, show_border=False, rotation_angle=None):
    if radius is None:
        radius = max(0.08, float(fontsize) / 75.0)
    bg = _get_bg_color(ax)
    c = Circle(pos, radius, fill=True, facecolor=bg,
               edgecolor="black" if show_border else "none",
               linewidth=lw if show_border else 0, zorder=9)
    ax.add_patch(c)
    rotation = (
        float(rotation_angle)
        if rotation_angle is not None
        else _rotation_toward_center(pos, orientation_center)
    )

    p = _find_symbol_file(symbol)
    if p is not None:
        try:
            image_fill = _symbol_image_fill_ratio(symbol)
            symbol_artists = _draw_symbol_file_in_circle(
                ax,
                p,
                pos,
                radius,
                clip_patch=c,
                fill_ratio=image_fill,
                zorder=10,
                rotation=rotation,
            )
            return [c, *symbol_artists] if symbol_artists else c
        except Exception:
            return c

    phonetic_artists = _draw_phonetic_symbol_fallback(
        ax,
        symbol,
        pos,
        radius,
        rotation=rotation,
        linewidth=max(_inner_element_linewidth(lw), lw * 0.92),
        zorder=10,
        orientation_center=orientation_center if rotation_angle is None else None,
    )
    if phonetic_artists:
        return [c, *phonetic_artists]

    txt = _draw_text_path_in_data(
        ax, symbol, pos, radius, fill_ratio=0.66, zorder=10,
        rotation=rotation,
    )
    if txt is not None:
        return [c, txt]

    x, y = pos
    fallback = ax.text(x, y, str(symbol), ha="center", va="center",
                       fontsize=fontsize, zorder=10,
                       rotation=math.degrees(rotation))
    return [c, fallback]


def draw_eye(ax, center=(0.0, 0.0), radius=0.35, lw=1.2,
             ritual=False, concentration=False):
    """
    Eye = cercle sur Body + indicateurs internes:
      - Ritual=True        -> petit cercle centré
      - Concentration=True -> point centré
      - Les deux           -> cercle + point
    """
    cx, cy = center

    bg = _get_bg_color(ax)
    eye_circle = Circle((cx, cy), radius, fill=True, facecolor=bg, edgecolor="black", linewidth=lw, zorder=6)
    ax.add_patch(eye_circle)

    if ritual:
        inner_r = radius / 2.0
        inner = Circle((cx, cy), inner_r, fill=False, edgecolor="black",
                       linewidth=max(0.8, lw * 0.9), zorder=7)
        ax.add_patch(inner)

    if concentration:
        ax.scatter([cx], [cy], s=max(10.0, radius * 80.0), c="black", zorder=8)

    return {"center": (cx, cy), "radius": radius, "circle": eye_circle}


def _draw_logic_role_marker(ax, vein_spec, center, vein_r, lw):
    symbol = logic_graph.ROLE_SYMBOLS.get(vein_spec.role, "?")
    cx, cy = center
    marker_r = vein_r * 0.18
    pos = (cx, cy + vein_r)
    _mask_under_circle(ax, pos, marker_r * 1.05, zorder=6)
    draw_nerve(
        ax, pos, symbol, fontsize=max(7, int(vein_r * 7)),
        orientation_center=(cx, cy),
    )


def _logic_visual_tokens_for_organ(org):
    if getattr(org, "kind", "") == "time":
        return []
    if getattr(org, "kind", "") == "machimi":
        return [("curve_text", getattr(org, "value", ""))]
    if bool(getattr(org, "skin", False)):
        return [("organ", org)]
    if _is_spell_ref_symbol(getattr(org, "value", "")):
        return [("spell_ref", getattr(org, "value", ""))]
    if getattr(org, "kind", "") == "symbol":
        return [("symbol", getattr(org, "value", ""))]
    if getattr(org, "kind", "") == "connector":
        return [("connector", org)]

    parts = _split_numeric_logic_tokens(getattr(org, "value", ""))
    if parts:
        return parts
    return [("organ", org)]


def _logic_visual_tokens_for_vein(vein_spec, organ_limit=8, token_limit=10):
    raw_organs = list(getattr(vein_spec, "organs", ()) or [])[:organ_limit]
    visual_tokens = []
    choice_damage = next((
        org for org in raw_organs
        if getattr(org, "kind", "") == "damage"
        and getattr(org, "parent", "") == "damage_type_choice"
        and re.fullmatch(r"\d+d\d+", str(getattr(org, "value", "")), re.IGNORECASE)
    ), None)
    choice_types = [
        org for org in raw_organs
        if getattr(org, "kind", "") == "type"
        and getattr(org, "parent", "") == "damage_type_choice"
    ]
    for org in raw_organs:
        if getattr(org, "kind", "") == "count" and getattr(vein_spec, "role", "") != "body_marker":
            continue
        if choice_damage is not None and org is choice_damage and choice_types:
            match = re.fullmatch(r"(\d+)d(\d+)", str(choice_damage.value), re.IGNORECASE)
            visual_tokens.append((
                "formula_chain",
                (
                    ("number", match.group(1)),
                    ("symbol", "d"),
                    ("number", match.group(2)),
                    ("number", "1"),
                    ("symbol", "="),
                    *(("organ", damage_type) for damage_type in choice_types),
                ),
            ))
            continue
        if org in choice_types:
            continue
        visual_tokens.extend(_logic_visual_tokens_for_organ(org))

    compacted_tokens = []
    i = 0
    while i < len(visual_tokens):
        token = visual_tokens[i]
        if (
            token[0] == "dice"
            and i + 1 < len(visual_tokens)
            and visual_tokens[i + 1][0] == "organ"
            and getattr(visual_tokens[i + 1][1], "kind", "") == "type"
        ):
            connector = (
                visual_tokens[i + 2]
                if i + 2 < len(visual_tokens) and visual_tokens[i + 2][0] == "connector"
                else None
            )
            compacted_tokens.append((
                "formula_chain",
                (
                    ("number", token[1]),
                    ("symbol", token[2]),
                    ("number", token[3]),
                    ("organ", visual_tokens[i + 1][1]),
                    *((connector,) if connector else ()),
                ),
            ))
            i += 3 if connector else 2
            continue
        if (
            token[0] == "dice"
            and i + 1 < len(visual_tokens)
            and visual_tokens[i + 1][0] == "connector"
        ):
            compacted_tokens.append((
                "formula_chain",
                (
                    ("number", token[1]),
                    ("symbol", token[2]),
                    ("number", token[3]),
                    visual_tokens[i + 1],
                ),
            ))
            i += 2
            continue
        if (
            token[0] == "number_unit"
            and str(token[2]).casefold() in {"sec", "second", "seconds"}
            and i + 1 < len(visual_tokens)
            and visual_tokens[i + 1][0] == "organ"
            and getattr(visual_tokens[i + 1][1], "kind", "") == "time"
        ):
            compacted_tokens.append(token)
            i += 2
            continue
        compacted_tokens.append(token)
        i += 1

    if token_limit is not None:
        return compacted_tokens[:token_limit]
    return compacted_tokens


def _logic_organ_limit(vein_spec):
    return 12 if getattr(vein_spec, "role", "") == "choice" else 8


def _logic_vein_visual_load(vein_spec):
    raw_count = len(list(getattr(vein_spec, "organs", ()) or []))
    token_count = sum(
        _logic_token_visual_weight(token)
        for token in _logic_visual_tokens_for_vein(
            vein_spec,
            organ_limit=_logic_organ_limit(vein_spec),
            token_limit=None,
        )
    )
    return raw_count, token_count


def _logic_vein_needs_detach(vein_spec):
    raw_count = len(list(getattr(vein_spec, "organs", ()) or []))
    raw_visual_count, visual_count = _logic_vein_visual_load(vein_spec)
    semantic_count = sum(
        _logic_token_semantic_weight(token)
        for token in _logic_visual_tokens_for_vein(
            vein_spec,
            organ_limit=_logic_organ_limit(vein_spec),
            token_limit=None,
        )
    )
    visual_load = max(float(raw_visual_count), float(visual_count))
    return raw_count > 5 or semantic_count > 5 or visual_load > 8.5


def _draw_logic_symbol(ax, value, position, radius, fontsize,
                       orientation_center=None, show_border=False):
    bg = _get_bg_color(ax)
    rotation = _rotation_toward_center(position, orientation_center)
    p = _find_symbol_file(value)
    if p is not None:
        c = Circle(position, radius, fill=True, facecolor=bg,
                   edgecolor="black" if show_border else "none",
                   linewidth=max(0.7, radius * 2.0) if show_border else 0,
                   zorder=7)
        ax.add_patch(c)
        try:
            symbol_artists = _draw_symbol_file_in_circle(
                ax, p, position, radius, clip_patch=c,
                fill_ratio=_symbol_image_fill_ratio(value),
                zorder=8,
                rotation=rotation,
            )
            return [c, *symbol_artists] if symbol_artists else c
        except Exception:
            return c

    c = Circle(position, radius, fill=True, facecolor=bg,
               edgecolor="black" if show_border else "none",
               linewidth=max(0.7, radius * 2.0) if show_border else 0,
               zorder=7)
    ax.add_patch(c)
    phonetic_artists = _draw_phonetic_symbol_fallback(
        ax,
        value,
        position,
        radius,
        rotation=rotation,
        linewidth=max(_element_linewidth(0.9), radius * 2.6),
        zorder=10,
        orientation_center=orientation_center,
    )
    if phonetic_artists:
        return [c, *phonetic_artists]
    text_value = str(value)[:5]
    txt = _draw_text_path_in_data(ax, text_value, position, radius,
                                  fill_ratio=0.72, zorder=10,
                                  rotation=rotation)
    if txt is not None:
        return [c, txt]
    x, y = position
    return ax.text(x, y, text_value, ha="center", va="center",
                   fontsize=max(5, int(fontsize)), zorder=10,
                   rotation=math.degrees(rotation))


def _draw_logic_organ_ring(ax, vein_spec, center, vein_r, lw,
                           show_organ_border=False, show_nerve_border=False,
                           connector_angle=None):
    organ_limit = _logic_organ_limit(vein_spec)
    visual_tokens = _logic_visual_tokens_for_vein(
        vein_spec,
        organ_limit=organ_limit,
        token_limit=max(10, organ_limit + 2),
    )

    if not visual_tokens:
        return

    cx, cy = center
    weights = [_logic_token_visual_weight(token) for token in visual_tokens]
    total_weight = sum(weights)
    token_count = len(visual_tokens)
    max_weight = max(weights) if weights else 1.0
    base_organ_ratio = (
        0.33 if total_weight <= 4
        else 0.275 if total_weight <= 7
        else 0.225 if total_weight <= 11
        else 0.205
    )
    if token_count <= 3 and max_weight >= 5.0:
        if max_weight >= 16.0:
            long_combo_ratio = 0.085
        elif max_weight >= 10.0:
            long_combo_ratio = 0.110
        else:
            long_combo_ratio = 0.155
        base_organ_ratio = min(base_organ_ratio, long_combo_ratio)
    fit_organ_ratio = (
        math.pi * ORGAN_RING_FIT_RATIO
    ) / max(1.0, total_weight + 0.55 * len(visual_tokens))
    organ_r = vein_r * min(base_organ_ratio, fit_organ_ratio)
    organ_fontsize = max(9, int(vein_r * 18))
    ring_r = vein_r
    element_lw = _element_linewidth(lw)
    secondary_lw = _inner_element_linewidth(lw)
    group_gap = 0.36
    start = math.radians(90)

    def ring_pos(angle):
        return (cx + math.cos(angle) * ring_r, cy + math.sin(angle) * ring_r)

    def artist_snapshot():
        return (
            len(ax.patches),
            len(ax.lines),
            len(ax.texts),
            len(ax.collections),
            len(ax.images),
        )

    def artists_since(snapshot):
        p_count, l_count, t_count, c_count, i_count = snapshot
        return [
            *ax.patches[p_count:],
            *ax.lines[l_count:],
            *ax.texts[t_count:],
            *ax.collections[c_count:],
            *ax.images[i_count:],
        ]

    def token_hit_radius(token):
        weight = max(1.0, _logic_token_visual_weight(token))
        return max(organ_r * 1.45, min(ring_r * 0.50, organ_r * (1.0 + weight * 0.38)))

    def draw_spell_ref_text(symbol, angle, text_height=None):
        height = text_height or organ_r * 0.76
        return _draw_phonetic_symbol_fallback(
            ax,
            symbol,
            ring_pos(angle),
            max(height * 0.56, organ_r * 0.26),
            rotation=angle - math.pi / 2.0,
            linewidth=max(_inner_element_linewidth(lw), lw * 0.86),
            zorder=11,
            orientation_center=(cx, cy),
        )

    def draw_curve_text(text, angle):
        text_value = str(text if text is not None else "").strip()
        if not text_value:
            return None
        text_height = max(ring_r * 0.12, min(organ_r * 0.90, ring_r * 0.18))
        phonetic_artists = _draw_phonetic_symbol_fallback(
            ax,
            text_value,
            ring_pos(angle),
            max(text_height * 0.56, organ_r * 0.26),
            rotation=angle - math.pi / 2.0,
            linewidth=max(_inner_element_linewidth(lw), lw * 0.86),
            zorder=11,
            orientation_center=(cx, cy),
        )
        if phonetic_artists:
            return phonetic_artists
        return _draw_curved_text_path_in_data(
            ax,
            text_value,
            (cx, cy),
            ring_r,
            angle,
            text_height=text_height,
            zorder=11,
            mask_under=True,
        )

    def clockwise_touch_delta(distance):
        ratio = min(1.0, max(0.0, float(distance) / max(2.0 * ring_r, 1e-6)))
        return 2.0 * math.asin(ratio)

    def mask_combination_arc(first_angle, last_angle, max_radius):
        if abs(float(first_angle) - float(last_angle)) < 1e-6:
            return
        angular_padding = clockwise_touch_delta(float(max_radius) * 0.96)
        direction = 1.0 if float(last_angle) > float(first_angle) else -1.0
        start_angle = float(first_angle) - direction * angular_padding
        end_angle = float(last_angle) + direction * angular_padding
        _draw_arc_mask_band(
            ax,
            (cx, cy),
            ring_r,
            start_angle,
            end_angle,
            width=max(float(max_radius) * 2.24, lw * 0.14),
            zorder=6.75,
        )

    def draw_number_token(value, draw_pos):
        organ(
            ax,
            "number",
            value,
            False,
            position=draw_pos,
            radius=organ_r,
            lw=element_lw,
            fontsize=organ_fontsize,
            force_circle=True,
            mask_under=True,
            orientation_center=(cx, cy),
            show_border=show_organ_border,
        )
        connector_points = getattr(ax, "_logic_connector_points", None)
        if connector_points is None:
            connector_points = {}
            ax._logic_connector_points = connector_points
        connector_points[(vein_spec.id, "__branch_anchor__")] = draw_pos
        connector_radii = getattr(ax, "_logic_connector_radii", None)
        if connector_radii is None:
            connector_radii = {}
            ax._logic_connector_radii = connector_radii
        connector_radii[(vein_spec.id, "__branch_anchor__")] = organ_r

    def symbol_metrics(symbol, compact_radius=None):
        compact_r = organ_r * 0.52 if compact_radius is None else float(compact_radius)
        if _is_full_size_symbol_image(symbol) and _find_symbol_file(symbol) is not None:
            return organ_r, organ_r
        weight = _phonetic_symbol_visual_weight(symbol)
        if weight > 1.0:
            draw_r = organ_r * min(1.04, 1.0 + (weight - 1.0) * 0.012)
            return draw_r, draw_r * weight * 0.94
        return compact_r, compact_r

    def draw_attached_nerve(symbol, angle, direction, anchor_half_width=None):
        nerve_r, half_width = symbol_metrics(symbol)
        anchor_half = organ_r if anchor_half_width is None else float(anchor_half_width)
        attached_angle = angle + float(direction) * clockwise_touch_delta(anchor_half + half_width)
        attached_pos = ring_pos(
            attached_angle
        )
        draw_nerve(
            ax,
            attached_pos,
            symbol,
            fontsize=max(6, int(organ_fontsize * 0.65)),
            radius=nerve_r,
            lw=element_lw,
            orientation_center=(cx, cy),
            show_border=show_nerve_border,
        )
        return attached_pos, nerve_r, half_width, attached_angle

    def draw_symbol_sequence(symbols, angle, initial_half_width=organ_r):
        current_angle = float(angle)
        current_half = float(initial_half_width)
        result = []
        for symbol in symbols:
            draw_r, half_width = symbol_metrics(symbol)
            current_angle -= clockwise_touch_delta(current_half + half_width)
            draw_pos = ring_pos(current_angle)
            if str(symbol).casefold() == "cercle":
                draw_loop_circle_token(draw_pos, draw_r)
            else:
                draw_nerve(
                    ax,
                    draw_pos,
                    symbol,
                    fontsize=max(6, int(organ_fontsize * 0.65)),
                    radius=draw_r,
                    lw=element_lw,
                    orientation_center=(cx, cy),
                    show_border=show_nerve_border,
                )
            result.append((draw_pos, draw_r, half_width, current_angle))
            current_half = half_width
        return result

    def draw_loop_circle_token(draw_pos, radius):
        bg = _get_bg_color(ax)
        c = Circle(draw_pos, radius, fill=True, facecolor=bg,
                   edgecolor="black", linewidth=element_lw,
                   zorder=9)
        ax.add_patch(c)
        inner = Circle(draw_pos, radius * 0.58, fill=False, edgecolor="black",
                       linewidth=secondary_lw, zorder=10)
        ax.add_patch(inner)

    def draw_connector_point(connector_org, draw_pos, radius):
        point = Circle(
            draw_pos,
            radius,
            fill=True,
            facecolor="black",
            edgecolor="none",
            linewidth=0,
            zorder=12,
        )
        ax.add_patch(point)
        connector_points = getattr(ax, "_logic_connector_points", None)
        if connector_points is None:
            connector_points = {}
            ax._logic_connector_points = connector_points
        connector_key = str(
            getattr(connector_org, "parent", "")
            or getattr(connector_org, "value", "")
            or "__branch_anchor__"
        )
        connector_points[(vein_spec.id, connector_key)] = draw_pos
        connector_radii = getattr(ax, "_logic_connector_radii", None)
        if connector_radii is None:
            connector_radii = {}
            ax._logic_connector_radii = connector_radii
        connector_radii[(vein_spec.id, connector_key)] = radius
        return point

    def draw_number_chain(chunks, angle, quantifier="", unit=""):
        chunk_values = [str(chunk) for chunk in chunks if str(chunk)]
        if not chunk_values:
            return

        chain_angles = [angle]
        chain_radii = [organ_r]
        for _chunk in chunk_values[1:]:
            chain_angles.append(
                chain_angles[-1] - clockwise_touch_delta(chain_radii[-1] + organ_r)
            )
            chain_radii.append(organ_r)
        if quantifier:
            quantifier_r, quantifier_half = symbol_metrics(quantifier)
            chain_angles.insert(0, angle + clockwise_touch_delta(organ_r + quantifier_half))
            chain_radii.insert(0, quantifier_r)
        value_offset = 1 if quantifier else 0
        coverage_angles = list(chain_angles)
        coverage_radii = list(chain_radii)
        if quantifier:
            quantifier_drawn = draw_attached_nerve(quantifier, angle, direction=1.0)
            coverage_angles.append(quantifier_drawn[3])
            coverage_radii.append(quantifier_drawn[1])
        for index, chunk in enumerate(chunk_values):
            draw_number_token(chunk, ring_pos(chain_angles[value_offset + index]))
        if unit:
            last_number_angle = chain_angles[value_offset + len(chunk_values) - 1]
            unit_drawn = draw_attached_nerve(
                unit,
                last_number_angle,
                direction=-1.0,
                anchor_half_width=organ_r,
            )
            coverage_angles.append(unit_drawn[3])
            coverage_radii.append(unit_drawn[1])
        mask_combination_arc(max(coverage_angles), min(coverage_angles), max(coverage_radii))

    def draw_repeat_until_success_token(number, unit, success, outcome, angle):
        draw_number_token(number, ring_pos(angle))
        drawn = draw_symbol_sequence((unit, "cercle", success, outcome), angle)
        if drawn:
            mask_combination_arc(angle, drawn[-1][3], max(organ_r, *(item[1] for item in drawn)))

    def draw_repeat_loop_token(number, unit, angle):
        draw_number_token(number, ring_pos(angle))
        drawn = draw_symbol_sequence((unit, "cercle"), angle)
        if drawn:
            mask_combination_arc(angle, drawn[-1][3], max(organ_r, *(item[1] for item in drawn)))

    def draw_symbol_compare_number_symbol(left, operator, number, right, angle):
        left_r, left_half = symbol_metrics(left)
        current_angle = angle
        draw_nerve(
            ax,
            ring_pos(current_angle),
            left,
            fontsize=max(6, int(organ_fontsize * 0.65)),
            radius=left_r,
            lw=element_lw,
            orientation_center=(cx, cy),
            show_border=show_nerve_border,
        )
        operator_r, operator_half = symbol_metrics(operator)
        current_angle -= clockwise_touch_delta(left_half + operator_half)
        draw_nerve(
            ax,
            ring_pos(current_angle),
            operator,
            fontsize=max(6, int(organ_fontsize * 0.65)),
            radius=operator_r,
            lw=element_lw,
            orientation_center=(cx, cy),
            show_border=show_nerve_border,
        )
        current_angle -= clockwise_touch_delta(operator_half + organ_r)
        draw_number_token(number, ring_pos(current_angle))
        plus_r, plus_half = symbol_metrics("+")
        current_angle -= clockwise_touch_delta(organ_r + plus_half)
        draw_nerve(
            ax,
            ring_pos(current_angle),
            "+",
            fontsize=max(6, int(organ_fontsize * 0.65)),
            radius=plus_r,
            lw=element_lw,
            orientation_center=(cx, cy),
            show_border=show_nerve_border,
        )
        right_r, right_half = symbol_metrics(right)
        current_angle -= clockwise_touch_delta(plus_half + right_half)
        draw_nerve(
            ax,
            ring_pos(current_angle),
            right,
            fontsize=max(6, int(organ_fontsize * 0.65)),
            radius=right_r,
            lw=element_lw,
            orientation_center=(cx, cy),
            show_border=show_nerve_border,
        )
        mask_combination_arc(angle, current_angle, max(organ_r, left_r, operator_r, plus_r, right_r))

    def draw_formula_chain(items, angle):
        chain = [item for item in items if len(item) >= 2 and str(item[1]).strip()]
        if not chain:
            return

        has_number = any(item[0] == "number" for item in chain)
        symbol_r = organ_r * (0.52 if has_number else 0.68)

        def item_metrics(item):
            if len(item) >= 2 and _is_spell_ref_symbol(item[1]):
                radius = symbol_r * 2.25
                return radius, radius
            if item[0] == "connector":
                radius = organ_r * 0.30
                return radius, radius
            if item[0] == "symbol" and _is_full_size_symbol_image(item[1]):
                radius = organ_r * 1.08
                return radius, radius
            if item[0] == "symbol":
                weight = _phonetic_symbol_visual_weight(item[1])
                radius = (
                    organ_r * min(1.04, 1.0 + (weight - 1.0) * 0.012)
                    if weight > 1.0
                    else symbol_r
                )
                return radius, radius * weight * (0.94 if weight > 1.0 else 1.0)
            if item[0] == "organ":
                value = getattr(item[1], "value", "")
                weight = _phonetic_symbol_visual_weight(value)
                radius = organ_r * min(1.04, 1.0 + (weight - 1.0) * 0.012)
                return radius, radius * weight * (0.94 if weight > 1.0 else 1.0)
            return organ_r, organ_r

        def draw_item(item, draw_pos, radius, angle):
            kind, value = item[0], item[1]
            if kind == "number":
                draw_number_token(value, draw_pos)
            elif kind == "connector":
                draw_connector_point(value, draw_pos, radius)
            elif kind == "organ":
                item_lw = _organ_element_linewidth(value.kind, lw)
                organ(
                    ax,
                    value.kind,
                    value.value,
                    bool(value.skin),
                    position=draw_pos,
                    radius=radius,
                    lw=item_lw,
                    fontsize=organ_fontsize,
                    force_circle=True,
                    mask_under=True,
                    orientation_center=(cx, cy),
                    show_border=show_organ_border,
                )
            elif str(value).casefold() == "cercle":
                draw_loop_circle_token(draw_pos, radius)
            elif _is_spell_ref_symbol(value):
                draw_spell_ref_text(value, angle, text_height=organ_r * 0.64)
            else:
                draw_nerve(
                    ax,
                    draw_pos,
                    value,
                    fontsize=max(6, int(organ_fontsize * 0.65)),
                    radius=radius,
                    lw=element_lw,
                    orientation_center=(cx, cy),
                    show_border=show_nerve_border,
                )

        metrics = [item_metrics(item) for item in chain]
        radii = [item[0] for item in metrics]
        half_widths = [item[1] for item in metrics]
        angles = [angle]
        for previous_half, half_width in zip(half_widths, half_widths[1:]):
            angles.append(angles[-1] - clockwise_touch_delta(previous_half + half_width))
        connector_index = next(
            (index for index, item in enumerate(chain) if item[0] == "connector"),
            None,
        )
        if connector_index is not None and connector_angle is not None:
            shift = float(connector_angle) - angles[connector_index]
            angles = [current_angle + shift for current_angle in angles]
        else:
            midpoint = (max(angles) + min(angles)) * 0.5
            shift = float(angle) - midpoint
            angles = [current_angle + shift for current_angle in angles]
        mask_combination_arc(angles[0], angles[-1], max(radii))
        for item, radius, current_angle in zip(chain, radii, angles):
            draw_item(item, ring_pos(current_angle), radius, current_angle)

    def formula_item_half_width(item):
        if len(item) < 2:
            return organ_r
        kind, value = item[0], item[1]
        if kind == "connector":
            return organ_r * 0.30
        if kind == "number":
            return organ_r
        if kind == "organ":
            value = getattr(value, "value", "")
        if _is_spell_ref_symbol(value):
            return organ_r * 2.25
        if kind == "symbol" and _is_full_size_symbol_image(value):
            return organ_r * 1.08
        weight = _phonetic_symbol_visual_weight(value)
        if weight > 1.0:
            return organ_r * min(1.04, 1.0 + (weight - 1.0) * 0.012) * weight * 0.94
        return organ_r * (0.52 if any(part[0] == "number" for part in getattr(item, "_chain", ())) else 0.68)

    def token_half_width(token):
        kind = token[0]
        if kind == "formula_chain":
            chain = [item for item in token[1] if len(item) >= 2 and str(item[1]).strip()]
            has_number = any(item[0] == "number" for item in chain)
            total = 0.0
            for item in chain:
                if len(item) >= 2 and item[0] == "connector":
                    total += organ_r * 0.30
                    continue
                if len(item) >= 2 and item[0] == "number":
                    total += organ_r
                    continue
                if len(item) >= 2 and _is_spell_ref_symbol(item[1]):
                    total += organ_r * 2.25
                    continue
                if len(item) >= 2 and item[0] == "symbol" and _is_full_size_symbol_image(item[1]):
                    total += organ_r * 1.08
                    continue
                value = getattr(item[1], "value", item[1]) if len(item) >= 2 else ""
                weight = _phonetic_symbol_visual_weight(value)
                if weight > 1.0:
                    total += organ_r * min(1.04, 1.0 + (weight - 1.0) * 0.012) * weight * 0.94
                else:
                    total += organ_r * (0.52 if has_number else 0.68)
            return max(organ_r, total)
        if kind == "dice":
            return organ_r * 3.08
        if kind == "number_unit":
            return organ_r + symbol_metrics(token[2])[1]
        if kind == "symbol_unit":
            return symbol_metrics(token[1])[1] + symbol_metrics(token[2])[1]
        if kind == "time_amount":
            return organ_r + symbol_metrics(token[2])[1] + symbol_metrics(token[3])[1]
        if kind == "number_quantifier":
            return organ_r + symbol_metrics(token[2])[1]
        if kind == "number_quantifier_unit":
            return organ_r + symbol_metrics(token[2])[1] + symbol_metrics(token[3])[1]
        if kind == "number_chain":
            return organ_r * max(1.0, len(token[1]) or 1) + sum(
                symbol_metrics(item)[1] for item in (token[2], token[3]) if item
            )
        if kind in {"repeat_until_success", "repeat_loop"}:
            symbols = token[2:] if kind == "repeat_until_success" else token[2:]
            return organ_r + sum(symbol_metrics(item)[1] for item in symbols if item)
        if kind == "symbol_compare_number_symbol":
            return sum(symbol_metrics(item)[1] for item in (token[1], token[2], "+", token[4])) + organ_r
        if kind in {"curve_text", "spell_ref"}:
            return organ_r * max(1.0, _logic_token_visual_weight(token) * 0.44)
        if kind == "symbol":
            return symbol_metrics(token[1])[1]
        return organ_r * max(1.0, min(3.8, _logic_token_visual_weight(token) * 0.58))

    def token_half_angle(token):
        return min(math.pi * 0.72, clockwise_touch_delta(token_half_width(token) * 1.10))

    half_angles = [token_half_angle(token) for token in visual_tokens]
    gap_angle = max(0.10, clockwise_touch_delta(organ_r * 0.90))
    needed_angle = sum(angle * 2.0 for angle in half_angles) + gap_angle * max(0, token_count - 1)
    if token_count > 1 and needed_angle > math.tau * 0.94:
        available = max(math.tau * 0.94 - gap_angle * (token_count - 1), math.tau * 0.42)
        scale = available / max(1e-6, sum(angle * 2.0 for angle in half_angles))
        half_angles = [angle * scale for angle in half_angles]

    token_angles = [start]
    for index in range(1, token_count):
        token_angles.append(
            token_angles[-1] - half_angles[index - 1] - half_angles[index] - gap_angle
        )

    visible_token_index = 0
    for token_index, (token, weight) in enumerate(zip(visual_tokens, weights)):
        theta = token_angles[token_index]
        kind = token[0]
        if kind == "connector" and connector_angle is not None:
            theta = float(connector_angle)
        pos = ring_pos(theta)
        token_key = None
        if kind != "connector":
            token_key = f"organ:{vein_spec.id}:{visible_token_index}"
            visible_token_index += 1
        snapshot = artist_snapshot() if token_key else None
        if (
            getattr(vein_spec, "role", "") == "choice"
            and kind == "organ"
            and getattr(token[1], "parent", "")
        ):
            ax.plot(
                [cx, pos[0]],
                [cy, pos[1]],
                color="black",
                linewidth=secondary_lw,
                solid_capstyle="round",
                zorder=6,
            )
        if kind == "number":
            draw_number_token(token[1], pos)
        elif kind == "number_unit":
            draw_number_token(token[1], pos)
            unit_drawn = draw_attached_nerve(token[2], theta, direction=-1.0)
            mask_combination_arc(theta, unit_drawn[3], max(organ_r, unit_drawn[1]))
        elif kind == "symbol_unit":
            _draw_logic_symbol(
                ax, token[1], pos, organ_r, fontsize=organ_fontsize,
                orientation_center=(cx, cy),
                show_border=show_organ_border,
            )
            unit_drawn = draw_attached_nerve(
                token[2],
                theta,
                direction=-1.0,
                anchor_half_width=organ_r * _phonetic_symbol_visual_weight(token[1]),
            )
            mask_combination_arc(theta, unit_drawn[3], max(organ_r, unit_drawn[1]))
        elif kind == "time_amount":
            draw_number_token(token[1], pos)
            drawn = draw_symbol_sequence((token[2], token[3]), theta)
            if drawn:
                mask_combination_arc(theta, drawn[-1][3], max(organ_r, *(item[1] for item in drawn)))
        elif kind == "number_quantifier":
            quantifier_r = organ_r * 0.52
            quantifier_theta = theta + clockwise_touch_delta(organ_r + quantifier_r)
            draw_number_token(token[1], pos)
            quantifier_drawn = draw_attached_nerve(token[2], theta, direction=1.0)
            mask_combination_arc(quantifier_drawn[3], theta, max(organ_r, quantifier_drawn[1]))
        elif kind == "number_quantifier_unit":
            small_r = organ_r * 0.52
            before_theta = theta + clockwise_touch_delta(organ_r + small_r)
            after_theta = theta - clockwise_touch_delta(organ_r + small_r)
            draw_number_token(token[1], pos)
            quantifier_drawn = draw_attached_nerve(token[2], theta, direction=1.0)
            unit_drawn = draw_attached_nerve(token[3], theta, direction=-1.0)
            mask_combination_arc(
                max(before_theta, quantifier_drawn[3], theta, unit_drawn[3], after_theta),
                min(before_theta, quantifier_drawn[3], theta, unit_drawn[3], after_theta),
                max(organ_r, quantifier_drawn[1], unit_drawn[1]),
            )
        elif kind == "number_chain":
            draw_number_chain(token[1], theta, quantifier=token[2], unit=token[3])
        elif kind == "repeat_until_success":
            draw_repeat_until_success_token(token[1], token[2], token[3], token[4], theta)
        elif kind == "repeat_loop":
            draw_repeat_loop_token(token[1], token[2], theta)
        elif kind == "symbol_compare_number_symbol":
            draw_symbol_compare_number_symbol(token[1], token[2], token[3], token[4], theta)
        elif kind == "formula_chain":
            draw_formula_chain(token[1], theta)
        elif kind == "curve_text":
            draw_curve_text(token[1], theta)
        elif kind == "connector":
            draw_connector_point(token[1], pos, max(organ_r * 0.30, vein_r * 0.025))
        elif kind == "dice":
            draw_number_token(token[1], pos)
            unit_r = organ_r * 1.08
            unit_delta = clockwise_touch_delta(organ_r + unit_r)
            unit_theta = theta - unit_delta
            second_theta = unit_theta - clockwise_touch_delta(unit_r + organ_r)
            mask_combination_arc(theta, second_theta, organ_r)
            draw_nerve(
                ax,
                ring_pos(unit_theta),
                token[2],
                fontsize=max(6, int(organ_fontsize * 0.65)),
                radius=unit_r,
                lw=element_lw,
                orientation_center=(cx, cy),
                show_border=show_nerve_border,
            )
            draw_number_token(token[3], ring_pos(second_theta))
        elif kind == "symbol":
            _draw_logic_symbol(
                ax, token[1], pos, organ_r, fontsize=organ_fontsize,
                orientation_center=(cx, cy),
                show_border=show_organ_border,
            )
        elif kind == "spell_ref":
            draw_spell_ref_text(token[1], theta)
        else:
            org = token[1]
            org_lw = _organ_element_linewidth(org.kind, lw)
            org_radius = organ_r
            if not bool(org.skin) and not _find_symbol_file(org.value):
                org_weight = _phonetic_symbol_visual_weight(org.value)
                if org_weight > 1.0:
                    org_radius = organ_r * min(1.18, 1.0 + (org_weight - 1.0) * 0.040)
            organ(
                ax,
                org.kind,
                org.value,
                bool(org.skin),
                position=pos,
                radius=org_radius,
                lw=org_lw,
                fontsize=organ_fontsize,
                force_circle=True,
                mask_under=True,
                orientation_center=(cx, cy),
                show_border=show_organ_border,
            )
        if token_key and snapshot is not None:
            _register_logic_element(
                ax,
                token_key,
                artists_since(snapshot),
                center=pos,
                radius=token_hit_radius(token),
            )


def _draw_choice_tree(ax, vein_spec, center, vein_r, lw, entry_angle=None,
                      show_organ_border=False):
    organs = list(getattr(vein_spec, "organs", ()) or [])
    count = next((organ for organ in organs if organ.kind == "choice_count"), None)
    options = [
        organ for organ in organs
        if organ.kind in {"option", "type", "element", "choice"}
        and organ is not count
    ]
    if count is None or len(options) < 2:
        return False

    cx, cy = center
    element_lw = _element_linewidth(lw)
    secondary_lw = _inner_element_linewidth(lw)
    count_r = vein_r * 0.31
    option_r = vein_r * (0.18 if len(options) > 6 else 0.21)
    branch_r = max(vein_r * 0.88, count_r + option_r * 1.35)
    incoming_angle = math.pi / 2.0 if entry_angle is None else float(entry_angle)
    artists = []

    step = (2.0 * math.pi) / len(options)
    start = incoming_angle - step / 2.0
    for index, option in enumerate(options):
        angle = start - step * index
        option_pos = (
            cx + math.cos(angle) * branch_r,
            cy + math.sin(angle) * branch_r,
        )
        line, = ax.plot(
            [cx, option_pos[0]],
            [cy, option_pos[1]],
            color="black",
            linewidth=secondary_lw,
            solid_capstyle="round",
            zorder=6,
        )
        artists.append(line)
        option_artists = organ(
            ax,
            option.kind,
            option.value,
            bool(option.skin),
            position=option_pos,
            radius=option_r,
            lw=_organ_element_linewidth(option.kind, lw),
            fontsize=max(8, int(vein_r * 16)),
            force_circle=True,
            mask_under=True,
            orientation_center=center,
            show_border=show_organ_border,
        )
        artists.extend(_logic_artist_list(option_artists))

    count_artists = organ(
        ax,
        count.kind,
        count.value,
        bool(count.skin),
        position=center,
        radius=count_r,
        lw=_organ_element_linewidth(count.kind, lw),
        fontsize=max(9, int(vein_r * 18)),
        force_circle=True,
        mask_under=True,
        show_border=show_organ_border,
    )
    artists.extend(_logic_artist_list(count_artists))
    return artists or True


def _draw_relation_operator_formula(
    ax,
    position,
    value,
    radius,
    fontsize,
    lw,
    angle=0.0,
    show_organ_border=False,
    show_nerve_border=False,
    items_override=None,
    connector_owner=None,
):
    text = str(value if value is not None else "").strip()
    if not text and items_override is None:
        return False

    if items_override is None:
        formula = _split_formula_chain(text)
        items = list(formula[0][1]) if formula and formula[0][0] == "formula_chain" else []
    else:
        items = list(items_override)
    if not items:
        return False

    symbol_r = radius * 0.90
    number_r = radius * 1.05
    gap = radius * 0.38
    element_lw = _element_linewidth(lw)
    metrics = []
    for kind, item in items:
        if kind == "number":
            metrics.append((number_r, number_r))
        elif kind == "connector":
            connector_r = radius * 0.38
            metrics.append((connector_r, connector_r))
        elif kind == "organ":
            value = getattr(item, "value", "")
            weight = _phonetic_symbol_visual_weight(value)
            draw_r = (
                number_r * min(1.08, 1.0 + (weight - 1.0) * 0.018)
                if weight > 1.0
                else symbol_r
            )
            metrics.append((draw_r, draw_r * weight * (1.08 if weight > 1.0 else 1.0)))
        elif _is_spell_ref_symbol(item):
            draw_r = symbol_r * 2.25
            metrics.append((draw_r, draw_r))
        elif _is_full_size_symbol_image(item) and _find_symbol_file(item) is not None:
            metrics.append((number_r, number_r))
        else:
            weight = _phonetic_symbol_visual_weight(item)
            draw_r = (
                number_r * min(1.08, 1.0 + (weight - 1.0) * 0.018)
                if weight > 1.0
                else symbol_r
            )
            metrics.append((draw_r, draw_r * weight * (1.08 if weight > 1.0 else 1.0)))
    total_len = sum(half_width * 2.0 for _draw_r, half_width in metrics) + gap * (len(metrics) - 1)
    ux = math.cos(float(angle))
    uy = math.sin(float(angle))
    x = position[0] - ux * total_len / 2.0
    y = position[1] - uy * total_len / 2.0
    artists = []

    for (kind, item), (item_r, half_width) in zip(items, metrics):
        cx = x + ux * half_width
        cy = y + uy * half_width
        if kind == "number":
            artists.extend(_logic_artist_list(organ(
                ax,
                "number",
                item,
                False,
                position=(cx, cy),
                radius=item_r,
                lw=element_lw,
                fontsize=fontsize,
                force_circle=True,
                mask_under=True,
                show_border=show_organ_border,
            )))
        elif kind == "connector":
            point = Circle(
                (cx, cy),
                item_r,
                fill=True,
                facecolor="black",
                edgecolor="none",
                linewidth=0,
                zorder=12,
            )
            ax.add_patch(point)
            artists.append(point)
            if connector_owner:
                connector_points = getattr(ax, "_logic_connector_points", None)
                if connector_points is None:
                    connector_points = {}
                    ax._logic_connector_points = connector_points
                connector_key = str(
                    getattr(item, "parent", "")
                    or getattr(item, "value", "")
                    or "__branch_anchor__"
                )
                connector_points[(connector_owner, connector_key)] = (cx, cy)
                connector_radii = getattr(ax, "_logic_connector_radii", None)
                if connector_radii is None:
                    connector_radii = {}
                    ax._logic_connector_radii = connector_radii
                connector_radii[(connector_owner, connector_key)] = item_r
        elif kind == "organ":
            artists.extend(_logic_artist_list(organ(
                ax,
                item.kind,
                item.value,
                bool(item.skin),
                position=(cx, cy),
                radius=item_r,
                lw=_organ_element_linewidth(item.kind, lw),
                fontsize=fontsize,
                force_circle=True,
                mask_under=True,
                show_border=show_organ_border,
            )))
        elif _is_spell_ref_symbol(item):
            artists.extend(_logic_artist_list(_draw_oriented_text_path_in_data(
                ax,
                item,
                (cx, cy),
                text_height=item_r * 0.58,
                angle=angle,
                zorder=10,
                mask_under=True,
            )))
        elif str(item).casefold() == "cercle":
            loop = Circle(
                (cx, cy),
                item_r,
                fill=True,
                facecolor=_get_bg_color(ax),
                edgecolor="black",
                linewidth=element_lw,
                zorder=9,
            )
            inner = Circle(
                (cx, cy),
                item_r * 0.58,
                fill=False,
                edgecolor="black",
                linewidth=max(0.55, element_lw * 0.76),
                zorder=10,
            )
            ax.add_patch(loop)
            ax.add_patch(inner)
            artists.extend((loop, inner))
        else:
            artists.extend(_logic_artist_list(draw_nerve(
                ax,
                (cx, cy),
                item,
                fontsize=max(6, int(fontsize * 0.72)),
                radius=item_r,
                lw=element_lw,
                show_border=show_nerve_border,
                rotation_angle=angle,
            )))
        x += ux * (half_width * 2.0 + gap)
        y += uy * (half_width * 2.0 + gap)
    return artists or True


def draw_body_logic_graph(ax, spell, body_center=(0.0, 0.0), body_r=2.5,
                          lw=1.2, ghost_alpha=0.18, ghost_size=10.0,
                          show_organ_border=False, show_nerve_border=False):
    """
    Draw the semantic spell graph inside the Body.

    Core, Eye and Bone/Knee are handled before this function.  This function
    only owns Body logic: Vein = block, Organ = datum, Artery = causality,
    Nerve = operator.
    """
    try:
        graph = logic_graph.build_logic_graph(spell)
    except Exception:
        return None

    veins = list(getattr(graph, "veins", ()) or [])
    if not veins:
        return graph

    arteries = list(getattr(graph, "arteries", ()) or [])
    vein_by_id = {vein_spec.id: vein_spec for vein_spec in veins}

    def is_branch_artery(artery):
        operator = getattr(artery, "operator", "")
        if operator == "branch":
            return True
        if operator != "choose":
            return False
        source = vein_by_id.get(getattr(artery, "source", ""))
        target = vein_by_id.get(getattr(artery, "target", ""))
        return (
            target is not None
            and getattr(target, "parent_id", None) == getattr(artery, "source", "")
            and (
                source is None
                or getattr(source, "role", "") == "choice"
                or getattr(source, "id", "") == getattr(target, "parent_id", None)
            )
        )

    branch_outgoing = {}
    for artery in arteries:
        if is_branch_artery(artery):
            branch_outgoing[artery.source] = branch_outgoing.get(artery.source, 0) + 1
    connected = {
        tuple(sorted((artery.source, artery.target)))
        for artery in arteries
    }
    relation_operator_by_pair = {
        tuple(sorted((artery.source, artery.target))): logic_graph.OPERATOR_SYMBOLS.get(artery.operator, "?")
        for artery in arteries
    }
    vein_ids = {vein_spec.id for vein_spec in veins}

    def is_dependent(vein_spec):
        parent_id = getattr(vein_spec, "parent_id", None)
        return bool(parent_id and parent_id in vein_ids and parent_id != vein_spec.id)

    def is_large_branch_root(vein_spec):
        return branch_outgoing.get(vein_spec.id, 0) >= 4 and not is_dependent(vein_spec)

    detached_veins = [
        v for v in veins
        if (_logic_vein_needs_detach(v) or is_large_branch_root(v)) and not is_dependent(v)
    ]
    detached_ids = {v.id for v in detached_veins}
    body_sequence = [v for v in veins if not is_dependent(v)]
    body_veins = [v for v in body_sequence if v.id not in detached_ids]
    dependent_veins = [v for v in veins if is_dependent(v) and v.id not in detached_ids]

    if len(veins) <= 4:
        vein_r = body_r * 0.18
    elif len(veins) <= 6:
        vein_r = body_r * 0.145
    else:
        vein_r = body_r * 0.125
    dep_vein_r = vein_r * 0.82
    body_marker_r = vein_r * 0.68
    detached_base_r = max(vein_r * 1.48, body_r * 0.19)
    centers = {}
    radii = {}
    edge_radii = {}
    body_ids = set()
    body_angles = {}
    detached_angles = {}
    pending_body_count_markers = []
    vein_overlay_ids = set()

    def is_choice_tree_spec(vein_spec):
        choice_organs = list(getattr(vein_spec, "organs", ()) or [])
        return (
            getattr(vein_spec, "role", "") == "choice"
            and any(organ.kind == "choice_count" for organ in choice_organs)
            and sum(
                organ.kind in {"option", "type", "element", "choice"}
                for organ in choice_organs
            ) >= 2
        )

    def logic_visible_tokens(vein_spec):
        return _logic_visual_tokens_for_vein(
            vein_spec,
            organ_limit=_logic_organ_limit(vein_spec),
            token_limit=None,
        )

    def is_single_element_token(token):
        if token[0] == "number":
            return True
        if token[0] == "symbol":
            value = str(token[1] if len(token) > 1 else "").strip()
            return value.casefold() == "cercle" or _find_symbol_file(value) is not None
        if token[0] != "organ":
            return False
        organ_spec = token[1]
        if getattr(organ_spec, "kind", "") in {"machimi", "rule_text", "text", "spell_ref"}:
            return False
        value = str(getattr(organ_spec, "value", "") or "").strip()
        if not value:
            return False
        if _find_symbol_file(value) is not None:
            return True
        if bool(getattr(organ_spec, "skin", False)):
            return True
        return False

    def single_visible_token(vein_spec):
        if getattr(vein_spec, "role", "") == "body_marker" or is_choice_tree_spec(vein_spec):
            return None
        visible = [
            token for token in logic_visible_tokens(vein_spec)
            if token[0] != "connector"
        ]
        if len(visible) != 1:
            return None
        token = visible[0]
        return token if is_single_element_token(token) else None

    def single_token_node_radius(layout_radius, token):
        weight = max(1.0, _logic_token_visual_weight(token))
        if token[0] in {
            "formula_chain",
            "dice",
            "number_unit",
            "symbol_unit",
            "time_amount",
            "number_quantifier",
            "number_quantifier_unit",
            "number_chain",
            "repeat_until_success",
            "repeat_loop",
            "symbol_compare_number_symbol",
        }:
            return max(layout_radius * 0.30, body_r * 0.052)
        if token[0] in {"curve_text", "spell_ref"}:
            return max(layout_radius * 0.34, body_r * 0.060)
        return max(layout_radius * min(0.68, 0.56 + weight * 0.035), body_r * 0.070)

    def single_token_edge_radius(layout_radius, token):
        node_r = single_token_node_radius(layout_radius, token)
        weight = max(1.0, _logic_token_visual_weight(token))
        if token[0] in {
            "formula_chain",
            "dice",
            "number_unit",
            "symbol_unit",
            "time_amount",
            "number_quantifier",
            "number_quantifier_unit",
            "number_chain",
            "repeat_until_success",
            "repeat_loop",
            "symbol_compare_number_symbol",
        }:
            return max(node_r * 1.30, node_r * weight * 0.92)
        if token[0] in {"curve_text", "spell_ref"}:
            return max(node_r * 1.45, node_r * weight * 0.52)
        return node_r * 1.16

    def predicted_edge_radius(vein_spec, layout_radius):
        token = single_visible_token(vein_spec)
        if token is None:
            return layout_radius
        return min(layout_radius * 1.18, max(layout_radius * 0.24, single_token_edge_radius(layout_radius, token)))

    def edge_radius(vein_id):
        return edge_radii.get(vein_id, radii[vein_id])

    def token_formula_items(token):
        kind = token[0]
        if kind == "formula_chain":
            return tuple(token[1])
        if kind == "number":
            return (("number", token[1]),)
        if kind == "number_unit":
            return (("number", token[1]), ("symbol", token[2]))
        if kind == "symbol_unit":
            return (("symbol", token[1]), ("symbol", token[2]))
        if kind == "time_amount":
            return (("number", token[1]), ("symbol", token[2]), ("symbol", token[3]))
        if kind == "number_quantifier":
            return (("symbol", token[2]), ("number", token[1]))
        if kind == "number_quantifier_unit":
            return (("symbol", token[2]), ("number", token[1]), ("symbol", token[3]))
        if kind == "number_chain":
            items = []
            if token[2]:
                items.append(("symbol", token[2]))
            items.extend(("number", chunk) for chunk in token[1])
            if token[3]:
                items.append(("symbol", token[3]))
            return tuple(items)
        if kind == "repeat_until_success":
            return (
                ("number", token[1]),
                ("symbol", token[2]),
                ("symbol", "cercle"),
                ("symbol", token[3]),
                ("symbol", token[4]),
            )
        if kind == "repeat_loop":
            return (("number", token[1]), ("symbol", token[2]), ("symbol", "cercle"))
        if kind == "symbol_compare_number_symbol":
            operator_atoms = COMPOSED_SYMBOLS.get(token[2], (token[2],))
            return (
                ("symbol", token[1]),
                *(("symbol", atom) for atom in operator_atoms),
                ("number", token[3]),
                ("symbol", "+"),
                ("symbol", token[4]),
            )
        if kind == "dice":
            return (("number", token[1]), ("symbol", token[2]), ("number", token[3]))
        if kind in {"symbol", "spell_ref"}:
            return (("symbol", token[1]),)
        if kind == "organ":
            return (("organ", token[1]),)
        return ()

    def connector_organs_for_token(token):
        if token[0] == "connector":
            return [token[1]]
        if token[0] != "formula_chain":
            return []
        return [
            item[1] for item in token[1]
            if len(item) >= 2 and item[0] == "connector"
        ]

    def draw_single_connector_point(vein_spec, connector_org, center, radius, fallback_angle=None):
        connector_key = str(
            getattr(connector_org, "parent", "")
            or getattr(connector_org, "value", "")
            or "__branch_anchor__"
        )
        target_center = centers.get(connector_key)
        if target_center is not None:
            angle = math.atan2(target_center[1] - center[1], target_center[0] - center[0])
        elif fallback_angle is not None:
            angle = float(fallback_angle)
        else:
            angle = math.pi / 2.0
        point_r = max(radius * 0.12, body_r * 0.010)
        point_pos = (
            center[0] + math.cos(angle) * max(radius * 0.92, point_r * 2.0),
            center[1] + math.sin(angle) * max(radius * 0.92, point_r * 2.0),
        )
        point = Circle(
            point_pos,
            point_r,
            fill=True,
            facecolor="black",
            edgecolor="none",
            linewidth=0,
            zorder=12,
        )
        ax.add_patch(point)
        connector_points = getattr(ax, "_logic_connector_points", None)
        if connector_points is None:
            connector_points = {}
            ax._logic_connector_points = connector_points
        connector_points[(vein_spec.id, connector_key)] = point_pos
        connector_radii = getattr(ax, "_logic_connector_radii", None)
        if connector_radii is None:
            connector_radii = {}
            ax._logic_connector_radii = connector_radii
        connector_radii[(vein_spec.id, connector_key)] = point_r
        return point

    def draw_single_logic_node(vein_spec, center, radius, token, connector_angle=None):
        element_key = f"vein:{vein_spec.id}"
        node_r = single_token_node_radius(radius, token)
        hit_r = predicted_edge_radius(vein_spec, radius)
        edge_radii[vein_spec.id] = hit_r
        _mask_under_circle(ax, center, max(hit_r * 1.08, node_r * 1.35), zorder=3.6)
        artists = []
        if token[0] == "curve_text":
            artists.extend(_logic_artist_list(_draw_phonetic_symbol_fallback(
                ax,
                token[1],
                center,
                max(node_r * 0.84, body_r * 0.070),
                rotation=_rotation_toward_center(center, body_center),
                linewidth=max(_inner_element_linewidth(lw), lw * 0.90),
                zorder=11,
                orientation_center=body_center,
            )))
        else:
            items = token_formula_items(token)
            if items:
                formula_artists = _draw_relation_operator_formula(
                    ax,
                    center,
                    "",
                    max(node_r, body_r * 0.052),
                    fontsize=max(9, int(radius * 18)),
                    lw=max(0.65, lw * 0.48),
                    angle=_normalize_upright_angle(_rotation_toward_center(center, body_center) + math.pi / 2.0),
                    show_organ_border=show_organ_border,
                    show_nerve_border=show_nerve_border,
                    items_override=items,
                    connector_owner=vein_spec.id,
                )
                artists.extend(_logic_artist_list(formula_artists))
        token_connectors = set(id(connector) for connector in connector_organs_for_token(token))
        for connector_org in list(getattr(vein_spec, "organs", ()) or []):
            if getattr(connector_org, "kind", "") != "connector":
                continue
            if id(connector_org) in token_connectors:
                continue
            artists.append(draw_single_connector_point(
                vein_spec,
                connector_org,
                center,
                max(hit_r, node_r),
                fallback_angle=connector_angle,
            ))
        if branch_outgoing.get(vein_spec.id, 0) > 0 and token[0] == "number":
            connector_points = getattr(ax, "_logic_connector_points", None)
            if connector_points is None:
                connector_points = {}
                ax._logic_connector_points = connector_points
            connector_points[(vein_spec.id, "__branch_anchor__")] = center
            connector_radii = getattr(ax, "_logic_connector_radii", None)
            if connector_radii is None:
                connector_radii = {}
                ax._logic_connector_radii = connector_radii
            connector_radii[(vein_spec.id, "__branch_anchor__")] = node_r
        _register_logic_element(
            ax,
            element_key,
            artists,
            center=center,
            radius=max(hit_r * 1.12, node_r * 1.45),
        )
        _register_logic_element(
            ax,
            f"organ:{vein_spec.id}:0",
            artists,
            center=center,
            radius=max(hit_r * 1.08, node_r * 1.35),
        )

    def draw_logic_vein(vein_spec, center, radius):
        element_key = f"vein:{vein_spec.id}"
        if getattr(vein_spec, "role", "") == "body_marker":
            organs = list(getattr(vein_spec, "organs", ()) or [])
            if not organs:
                return
            _mask_under_circle(ax, center, radius * 1.16, zorder=3.6)
            first = organs[0]
            artists = organ(
                ax,
                first.kind,
                first.value,
                bool(first.skin),
                position=center,
                radius=radius,
                lw=_element_linewidth(lw),
                fontsize=max(9, int(radius * 28)),
                force_circle=True,
                mask_under=True,
                orientation_center=body_center,
                show_border=show_organ_border,
            )
            _register_logic_element(ax, element_key, artists, center=center, radius=radius * 1.20)
            _register_logic_element(ax, f"organ:{vein_spec.id}:0", artists, center=center, radius=radius * 1.12)
            return
        branch_target = next(
            (
                artery.target for artery in arteries
                if artery.source == vein_spec.id and is_branch_artery(artery)
                and artery.target in centers
            ),
            None,
        )
        connector_angle = None
        if branch_target is not None:
            target_center = centers[branch_target]
            connector_angle = math.atan2(
                target_center[1] - center[1],
                target_center[0] - center[0],
            )
        token = single_visible_token(vein_spec)
        if token is not None:
            draw_single_logic_node(
                vein_spec,
                center,
                radius,
                token,
                connector_angle=connector_angle,
            )
            return
        is_choice_tree = is_choice_tree_spec(vein_spec)
        if is_choice_tree:
            _mask_under_circle(ax, center, radius * 1.04, zorder=3.6)
            _register_logic_element(ax, element_key, None, center=center, radius=radius * 1.10)
        else:
            vein_art = draw_vein(
                ax,
                center=center,
                radius=radius,
                lw=max(0.8, lw * 0.85),
                ghost_n=max(6, min(12, len(vein_spec.organs) * 2 or 6)),
                ghost_alpha=ghost_alpha,
                ghost_size=ghost_size,
                mask_under=True,
                mask_extra=radius * 0.16,
            )
            _register_logic_element(
                ax,
                element_key,
                vein_art.get("circle") if isinstance(vein_art, dict) else vein_art,
                center=center,
                radius=radius * 1.10,
            )
            vein_overlay_ids.add(vein_spec.id)
        parent_id = getattr(vein_spec, "parent_id", None)
        if is_choice_tree:
            parent_center = centers.get(parent_id)
            entry_angle = None
            if parent_center is not None:
                entry_angle = math.atan2(
                    parent_center[1] - center[1],
                    parent_center[0] - center[0],
                )
            choice_artists = _draw_choice_tree(
                ax,
                vein_spec,
                center,
                radius,
                lw,
                entry_angle=entry_angle,
                show_organ_border=show_organ_border,
            )
            if choice_artists:
                _register_logic_element(
                    ax,
                    element_key,
                    choice_artists,
                    center=center,
                    radius=radius * 1.10,
                )
                return
        _draw_logic_organ_ring(
            ax,
            vein_spec,
            center,
            radius,
            lw,
            show_organ_border=show_organ_border,
            show_nerve_border=show_nerve_border,
            connector_angle=connector_angle,
        )

    def queue_body_count_marker(vein_spec, center, radius, theta):
        count_organs = [
            organ_spec for organ_spec in list(getattr(vein_spec, "organs", ()) or [])
            if getattr(organ_spec, "kind", "") == "count"
        ]
        if count_organs and getattr(vein_spec, "role", "") != "body_marker":
            pending_body_count_markers.append((count_organs[0], vein_spec, center, radius, theta))

    def draw_body_count_markers():
        for count_org, vein_spec, center, radius, theta in pending_body_count_markers:
            marker_r = radius * 0.44
            marker_theta = eye_angle + (_signed_shortest_delta(eye_angle, theta) * 0.5)
            marker_pos = (
                body_center[0] + math.cos(marker_theta) * body_r,
                body_center[1] + math.sin(marker_theta) * body_r,
            )
            organ(
                ax,
                count_org.kind,
                count_org.value,
                bool(count_org.skin),
                position=marker_pos,
                radius=marker_r,
                lw=_element_linewidth(lw),
                fontsize=max(9, int(marker_r * 28)),
                force_circle=True,
                mask_under=True,
                orientation_center=body_center,
                show_border=show_organ_border,
            )

    eye_angle = math.pi / 2.0

    def clockwise_body_angle(index, count):
        if count == 1:
            return 0.0
        step = (2.0 * math.pi) / max(1, count)
        return eye_angle - step / 2.0 - step * index

    dependent_parent_ids = {
        getattr(vein_spec, "parent_id", None)
        for vein_spec in veins
        if getattr(vein_spec, "parent_id", None)
    }

    def is_inline_body_marker(vein_spec):
        if getattr(vein_spec, "role", "") != "body_marker":
            return False
        if vein_spec.id in dependent_parent_ids:
            return False
        organs = list(getattr(vein_spec, "organs", ()) or [])
        if len(organs) != 1:
            return False
        return getattr(organs[0], "kind", "") in {"attack", "count"}

    inline_marker_ids = {
        vein_spec.id for vein_spec in body_sequence
        if is_inline_body_marker(vein_spec)
    }
    primary_body_flow = [
        vein_spec for vein_spec in body_sequence
        if vein_spec.id not in inline_marker_ids
    ]
    if not primary_body_flow:
        primary_body_flow = body_sequence
        inline_marker_ids = set()

    flow_angles = {
        vein_spec.id: clockwise_body_angle(index, len(primary_body_flow))
        for index, vein_spec in enumerate(primary_body_flow)
    }
    attached_angles = {
        vein_spec.id: flow_angles[vein_spec.id]
        for vein_spec in body_veins
        if vein_spec.id in flow_angles
    }

    def clockwise_delta(start_angle, end_angle):
        delta = _signed_shortest_delta(start_angle, end_angle)
        if delta > 0:
            delta -= 2.0 * math.pi
        return delta

    sequence_index_by_id = {
        vein_spec.id: index for index, vein_spec in enumerate(body_sequence)
    }
    primary_ids = {vein_spec.id for vein_spec in primary_body_flow}
    marker_groups = {}
    for marker in body_sequence:
        if marker.id not in inline_marker_ids:
            continue
        marker_index = sequence_index_by_id[marker.id]
        previous_primary = next(
            (
                candidate for candidate in reversed(body_sequence[:marker_index])
                if candidate.id in primary_ids
            ),
            None,
        )
        next_primary = next(
            (
                candidate for candidate in body_sequence[marker_index + 1:]
                if candidate.id in primary_ids
            ),
            None,
        )
        marker_groups.setdefault(
            (
                previous_primary.id if previous_primary is not None else "",
                next_primary.id if next_primary is not None else "",
            ),
            [],
        ).append(marker)

    fallback_step = (2.0 * math.pi) / max(3, len(primary_body_flow) + 1)
    for (previous_id, next_id), markers in marker_groups.items():
        start_angle = flow_angles.get(previous_id, eye_angle)
        end_angle = flow_angles.get(next_id, start_angle - fallback_step)
        delta = clockwise_delta(start_angle, end_angle)
        for marker_index, marker in enumerate(markers, start=1):
            fraction = marker_index / (len(markers) + 1)
            attached_angles[marker.id] = start_angle + delta * fraction

    for index, vein_spec in enumerate(detached_veins):
        anchor = getattr(vein_spec, "anchor_deg", None)
        detached_angles[vein_spec.id] = (
            flow_angles[vein_spec.id]
            if vein_spec.id in flow_angles else
            math.radians(float(anchor))
            if anchor is not None
            else clockwise_body_angle(index, len(detached_veins))
        )

    for vein_spec in body_veins:
        theta = attached_angles[vein_spec.id]
        base_r = body_marker_r if getattr(vein_spec, "role", "") == "body_marker" else vein_r
        current_r = _logic_scaled_vein_radius(base_r, vein_spec, attached=True)
        center = place_vein_on_body(body_center, body_r, theta, current_r)
        centers[vein_spec.id] = center
        radii[vein_spec.id] = current_r
        edge_radii[vein_spec.id] = predicted_edge_radius(vein_spec, current_r)
        body_ids.add(vein_spec.id)
        body_angles[vein_spec.id] = theta
        queue_body_count_marker(vein_spec, center, current_r, theta)

    def detached_radius(vein_spec):
        raw_count, token_count = _logic_vein_visual_load(vein_spec)
        load = max(raw_count, token_count, branch_outgoing.get(vein_spec.id, 0) * 1.55)
        load_scale = 1.58 + min(0.78, max(0, load - 6) * 0.095)
        fit_radius = (
            (body_r * 0.068)
            * max(1.0, load)
            / (math.pi * ORGAN_RING_FIT_RATIO)
        )
        return max(detached_base_r, vein_r * load_scale, fit_radius)

    def dependent_radius(vein_spec):
        raw_count, token_count = _logic_vein_visual_load(vein_spec)
        load = max(raw_count, token_count)
        if load <= 5:
            return dep_vein_r
        load_scale = 1.25 + min(0.70, max(0, load - 5) * 0.09)
        fit_radius = (
            (body_r * 0.058)
            * max(1.0, load)
            / (math.pi * ORGAN_RING_FIT_RATIO)
        )
        return max(dep_vein_r, vein_r * load_scale, fit_radius)

    def place_detached_vein(vein_spec, theta, radius):
        occupied_centers = list(centers.values()) + [(body_center[0], body_center[1] + body_r)]
        occupied_radii = list(radii.values()) + [body_r * 0.12]
        angle_candidates = [theta]
        for deg in (12, 24, 36, 54, 72, 96, 128, 160):
            angle_candidates.extend((theta + math.radians(deg), theta - math.radians(deg)))

        gap = max(body_r * 0.16, radius * 0.48)
        if branch_outgoing.get(vein_spec.id, 0) >= 4:
            gap = max(gap, radius * 1.45, body_r * 0.30)
        base_dist = body_r + radius + gap
        for extra_step in range(9):
            dist = base_dist + radius * 0.58 * extra_step
            for candidate_angle in angle_candidates:
                candidate = (
                    body_center[0] + math.cos(candidate_angle) * dist,
                    body_center[1] + math.sin(candidate_angle) * dist,
                )
                if not _circles_collide(
                    candidate,
                    radius,
                    occupied_centers,
                    occupied_radii,
                    margin=body_r * 0.080,
                ):
                    return candidate, candidate_angle

        dist = base_dist + radius * 5.2
        return (
            body_center[0] + math.cos(theta) * dist,
            body_center[1] + math.sin(theta) * dist,
        ), theta

    detached_fallback_count = max(1, len(body_sequence) + len(detached_veins))
    for index, vein_spec in enumerate(detached_veins):
        theta = detached_angles.get(vein_spec.id)
        if theta is None:
            parent_id = getattr(vein_spec, "parent_id", None)
            if parent_id in centers:
                parent_center = centers[parent_id]
                theta = math.atan2(parent_center[1] - body_center[1],
                                   parent_center[0] - body_center[0])
            else:
                theta = clockwise_body_angle(index, detached_fallback_count)
        radius = detached_radius(vein_spec)
        center, theta = place_detached_vein(vein_spec, theta, radius)
        centers[vein_spec.id] = center
        radii[vein_spec.id] = radius
        edge_radii[vein_spec.id] = predicted_edge_radius(vein_spec, radius)
        detached_angles[vein_spec.id] = theta

    dependent_groups = {}
    for vein_spec in dependent_veins:
        parent_id = getattr(vein_spec, "parent_id", None)
        dependent_groups.setdefault(parent_id, []).append(vein_spec)

    dependency_segments = []
    for parent_id, group in dependent_groups.items():
        if parent_id not in centers:
            continue
        branch_count = branch_outgoing.get(parent_id, 0)
        has_branch_group = any(
            is_branch_artery(artery)
            and artery.source == parent_id
            and artery.target in {vein_spec.id for vein_spec in group}
            for artery in arteries
        )
        parent_center = centers[parent_id]
        parent_r = radii[parent_id]
        base_angle = math.atan2(parent_center[1] - body_center[1],
                                parent_center[0] - body_center[0])
        occupied_centers = list(centers.values()) + [(body_center[0], body_center[1] + body_r)]
        occupied_radii = list(radii.values()) + [body_r * 0.12]
        for j, vein_spec in enumerate(group):
            current_dep_r = dependent_radius(vein_spec)
            if has_branch_group and len(group) > 3:
                spread_deg = min(72.0, max(48.0, 300.0 / max(1, len(group) - 1)))
            else:
                spread_deg = 68.0 if has_branch_group else 46.0
            preferred_offset = math.radians((j - (len(group) - 1) / 2.0) * spread_deg)
            offset_candidates = [preferred_offset]
            for deg in (18, 36, 54, 72, 96, 128, 160):
                offset_candidates.extend((preferred_offset + math.radians(deg),
                                          preferred_offset - math.radians(deg)))
            center = None
            relation_symbol = relation_operator_by_pair.get(
                tuple(sorted((str(parent_id), str(vein_spec.id)))),
                "",
            )
            relation_nerve_r = max(parent_r, current_dep_r) * 0.46
            label_room = _relation_operator_visual_length(relation_symbol, relation_nerve_r)
            parent_spec = vein_by_id.get(parent_id)
            is_choice_parent = getattr(parent_spec, "role", "") == "choice"
            gap = max(body_r * 0.16, relation_nerve_r * 3.55, label_room * 1.42)
            if has_branch_group:
                if len(group) == 1:
                    gap = max(body_r * 0.060, current_dep_r * 0.48, label_room * 0.42)
                elif is_choice_parent:
                    gap = max(body_r * 0.10, current_dep_r * 0.92, label_room * 0.74)
                else:
                    gap = max(gap, current_dep_r * 1.70)
            if branch_count >= 4:
                if is_choice_parent:
                    gap = max(gap, current_dep_r * 1.16, parent_r * 0.46)
                else:
                    gap = max(gap, current_dep_r * 2.85, parent_r * 0.78)
            base_dist = parent_r + current_dep_r + gap
            for extra_step in range(7):
                dist = base_dist + current_dep_r * 0.62 * extra_step
                for offset in offset_candidates:
                    theta = base_angle + offset
                    candidate = (
                        parent_center[0] + math.cos(theta) * dist,
                        parent_center[1] + math.sin(theta) * dist,
                    )
                    if not _circles_collide(
                        candidate,
                        current_dep_r,
                        occupied_centers,
                        occupied_radii,
                        margin=body_r * 0.075,
                    ) and _dependency_path_is_clear(
                        parent_center,
                        parent_r,
                        candidate,
                        current_dep_r,
                        occupied_centers,
                        occupied_radii,
                    ) and _dependency_path_avoids_core(
                        parent_center,
                        parent_r,
                        candidate,
                        current_dep_r,
                        body_center,
                        body_r / 1.70,
                    ) and _circle_is_clear_of_segments(
                        candidate,
                        current_dep_r,
                        dependency_segments,
                    ):
                        center = candidate
                        break
                if center is not None:
                    break
            if center is None:
                theta = base_angle + preferred_offset
                dist = base_dist + current_dep_r * 4.5
                center = (
                    parent_center[0] + math.cos(theta) * dist,
                    parent_center[1] + math.sin(theta) * dist,
                )
            centers[vein_spec.id] = center
            radii[vein_spec.id] = current_dep_r
            edge_radii[vein_spec.id] = predicted_edge_radius(vein_spec, current_dep_r)
            dependency_segments.append(
                _edge_to_edge(parent_center, parent_r, center, current_dep_r)
            )
            occupied_centers.append(center)
            occupied_radii.append(current_dep_r)

    def apply_layout_repulsion(iterations=18):
        movable = {vein_id for vein_id in centers if vein_id not in body_ids}
        if not movable:
            return
        ids = list(centers)
        for _ in range(iterations):
            shifts = {vein_id: [0.0, 0.0] for vein_id in movable}
            for index, left_id in enumerate(ids):
                for right_id in ids[index + 1:]:
                    if left_id not in movable and right_id not in movable:
                        continue
                    left = centers[left_id]
                    right = centers[right_id]
                    dx = left[0] - right[0]
                    dy = left[1] - right[1]
                    distance = math.hypot(dx, dy)
                    if distance < 1e-6:
                        angle = (index + 1) * 2.3999632297
                        ux, uy = math.cos(angle), math.sin(angle)
                        distance = 1e-6
                    else:
                        ux, uy = dx / distance, dy / distance
                    wanted = radii[left_id] + radii[right_id] + body_r * 0.105
                    if distance >= wanted:
                        continue
                    push = min((wanted - distance) * 0.46, body_r * 0.105)
                    if left_id in movable and right_id in movable:
                        shifts[left_id][0] += ux * push * 0.55
                        shifts[left_id][1] += uy * push * 0.55
                        shifts[right_id][0] -= ux * push * 0.55
                        shifts[right_id][1] -= uy * push * 0.55
                    elif left_id in movable:
                        shifts[left_id][0] += ux * push
                        shifts[left_id][1] += uy * push
                    elif right_id in movable:
                        shifts[right_id][0] -= ux * push
                        shifts[right_id][1] -= uy * push
            for vein_id in movable:
                center = centers[vein_id]
                dx = center[0] - body_center[0]
                dy = center[1] - body_center[1]
                distance = math.hypot(dx, dy)
                wanted = body_r + radii[vein_id] + body_r * 0.070
                if distance < wanted:
                    if distance < 1e-6:
                        ux, uy = 1.0, 0.0
                    else:
                        ux, uy = dx / distance, dy / distance
                    push = min((wanted - distance) * 0.40, body_r * 0.095)
                    shifts[vein_id][0] += ux * push
                    shifts[vein_id][1] += uy * push
            moved = False
            for vein_id, shift in shifts.items():
                amount = math.hypot(shift[0], shift[1])
                if amount <= body_r * 0.003:
                    continue
                centers[vein_id] = (
                    centers[vein_id][0] + shift[0],
                    centers[vein_id][1] + shift[1],
                )
                moved = True
            if not moved:
                break

    apply_layout_repulsion()

    drawn_artery_segments = []

    def remember_polyline(points, source_id="", target_id=""):
        clean_points = [point for point in points if point is not None]
        for p1, p2 in zip(clean_points, clean_points[1:]):
            drawn_artery_segments.append((p1, p2, source_id, target_id))

    for vein_spec in detached_veins:
        if vein_spec.id in centers:
            art = draw_artery(
                ax,
                body_center,
                body_r,
                centers[vein_spec.id],
                edge_radius(vein_spec.id),
                lw=max(0.9, lw * 0.86),
            )
            remember_polyline((art.get("p1"), art.get("p2")), "body", vein_spec.id)

    for vein_spec in dependent_veins:
        parent_id = getattr(vein_spec, "parent_id", None)
        pair = tuple(sorted((str(parent_id), str(vein_spec.id))))
        if (
            parent_id in centers
            and vein_spec.id in centers
            and pair not in connected
        ):
            art = draw_artery(
                ax,
                centers[parent_id],
                edge_radius(parent_id),
                centers[vein_spec.id],
                edge_radius(vein_spec.id),
                lw=max(0.8, lw * 0.78),
            )
            remember_polyline((art.get("p1"), art.get("p2")), parent_id, vein_spec.id)

    for vein_spec in [*body_veins, *detached_veins, *dependent_veins]:
        if vein_spec.id in centers:
            draw_logic_vein(vein_spec, centers[vein_spec.id], radii[vein_spec.id])

    draw_body_count_markers()

    route_angles = dict(body_angles)
    route_angles.update(detached_angles)
    parent_by_id = {vein_spec.id: getattr(vein_spec, "parent_id", None) for vein_spec in veins}
    for vein_spec in dependent_veins:
        if vein_spec.id in centers:
            center = centers[vein_spec.id]
            route_angles[vein_spec.id] = math.atan2(
                center[1] - body_center[1],
                center[0] - body_center[0],
            )

    def logic_segment_is_clear(p1, p2, source_id, target_id, clearance=1.16):
        if source_id not in body_ids and target_id not in body_ids:
            body_distance, body_t = _segment_circle_distance(p1, p2, body_center)
            if 0.04 < body_t < 0.96 and body_distance < body_r * 1.04:
                return False
        core_distance, core_t = _segment_circle_distance(p1, p2, body_center)
        if 0.05 < core_t < 0.95 and core_distance < body_r / 1.58:
            return False
        for vein_id, center in centers.items():
            if vein_id in {source_id, target_id}:
                continue
            distance, t = _segment_circle_distance(p1, p2, center)
            if 0.04 < t < 0.96 and distance < edge_radius(vein_id) * clearance:
                return False
        endpoint_prefixes = (
            f"vein:{source_id}",
            f"organ:{source_id}:",
            f"vein:{target_id}",
            f"organ:{target_id}:",
        )
        for hitbox in getattr(ax, "_spell_logic_hitboxes", []) or []:
            key = str(hitbox.get("key", ""))
            if key.startswith("artery:") or any(key.startswith(prefix) for prefix in endpoint_prefixes):
                continue
            if hitbox.get("kind") != "circle":
                continue
            center = hitbox.get("center")
            radius = float(hitbox.get("radius", 0.0) or 0.0) * clearance
            if center is None or radius <= 0:
                continue
            distance, t = _segment_circle_distance(p1, p2, center)
            if 0.04 < t < 0.96 and distance < radius:
                return False
        return True

    def points_are_close(p1, p2, tolerance=None):
        tol = body_r * 0.035 if tolerance is None else float(tolerance)
        return math.hypot(p1[0] - p2[0], p1[1] - p2[1]) <= tol

    def segments_intersect(p1, p2, q1, q2):
        if (
            points_are_close(p1, q1) or points_are_close(p1, q2)
            or points_are_close(p2, q1) or points_are_close(p2, q2)
        ):
            return False

        def orient(a, b, c):
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

        def on_segment(a, b, c):
            return (
                min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9
                and min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9
            )

        o1 = orient(p1, p2, q1)
        o2 = orient(p1, p2, q2)
        o3 = orient(q1, q2, p1)
        o4 = orient(q1, q2, p2)
        if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
            return True
        eps = 1e-9
        return (
            abs(o1) <= eps and on_segment(p1, p2, q1)
            or abs(o2) <= eps and on_segment(p1, p2, q2)
            or abs(o3) <= eps and on_segment(q1, q2, p1)
            or abs(o4) <= eps and on_segment(q1, q2, p2)
        )

    def segment_crosses_drawn(p1, p2, source_id="", target_id=""):
        for q1, q2, other_source, other_target in drawn_artery_segments:
            if {source_id, target_id} & {other_source, other_target}:
                continue
            if segments_intersect(p1, p2, q1, q2):
                return True
        return False

    def routed_polyline(p1, p2, source_id, target_id, preferred_out=None):
        def normalize(vec):
            vx, vy = vec
            length = math.hypot(vx, vy)
            if length <= 1e-8:
                return None
            return (vx / length, vy / length)

        def polyline_clear(points):
            for left, right in zip(points, points[1:]):
                if not logic_segment_is_clear(left, right, source_id, target_id, clearance=1.08):
                    return False
                if segment_crosses_drawn(left, right, source_id, target_id):
                    return False
            return True

        def polyline_score(points):
            length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))
            bends = max(0, len(points) - 2)
            return length + bends * body_r * 0.16

        candidates = [[p1, p2]]
        mid = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)
        ux, uy = _unit_vec(p1, p2)
        normal_candidates = []
        if preferred_out is not None:
            px, py = preferred_out
            if abs(px) + abs(py) > 1e-8:
                plen = math.hypot(px, py)
                normal_candidates.append((px / plen, py / plen))
        normal_candidates.extend(((uy, -ux), (-uy, ux)))
        source_out = _unit_vec(body_center, centers.get(source_id, p1))
        target_out = _unit_vec(body_center, centers.get(target_id, p2))
        normal_candidates.extend((source_out, target_out))

        seen = set()
        candidates = []
        for nx, ny in normal_candidates:
            key = (round(nx, 3), round(ny, 3))
            if key in seen or abs(nx) + abs(ny) <= 1e-8:
                continue
            seen.add(key)
            candidates.append((nx, ny))

        bend_dirs = candidates
        candidates = [[p1, p2]]
        target_radial = normalize((p2[0] - centers.get(target_id, p2)[0], p2[1] - centers.get(target_id, p2)[1]))
        source_radial = normalize((p1[0] - centers.get(source_id, p1)[0], p1[1] - centers.get(source_id, p1)[1]))
        source_dirs = []
        for direction in (preferred_out, source_radial, source_out, (uy, -ux), (-uy, ux)):
            normalized = normalize(direction or (0.0, 0.0))
            if normalized and normalized not in source_dirs:
                source_dirs.append(normalized)
        target_dirs = []
        for direction in (target_radial, target_out, (uy, -ux), (-uy, ux)):
            normalized = normalize(direction or (0.0, 0.0))
            if normalized and normalized not in target_dirs:
                target_dirs.append(normalized)

        for dist in (body_r * 0.28, body_r * 0.46, body_r * 0.70, body_r * 1.00, body_r * 1.38):
            for nx, ny in bend_dirs:
                elbow = (mid[0] + nx * dist, mid[1] + ny * dist)
                candidates.append([p1, elbow, p2])
        for source_dist in (body_r * 0.24, body_r * 0.42, body_r * 0.66, body_r * 0.95):
            for target_dist in (body_r * 0.24, body_r * 0.42, body_r * 0.66, body_r * 0.95):
                for sx, sy in source_dirs[:4]:
                    a = (p1[0] + sx * source_dist, p1[1] + sy * source_dist)
                    for tx, ty in target_dirs[:4]:
                        b = (p2[0] + tx * target_dist, p2[1] + ty * target_dist)
                        candidates.append([p1, a, b, p2])
                        for nx, ny in bend_dirs[:3]:
                            bridge = ((a[0] + b[0]) / 2.0 + nx * body_r * 0.38,
                                      (a[1] + b[1]) / 2.0 + ny * body_r * 0.38)
                            candidates.append([p1, a, bridge, b, p2])

        clear_candidates = [points for points in candidates if polyline_clear(points)]
        if clear_candidates:
            return min(clear_candidates, key=polyline_score)
        return [p1, p2]

    def plot_routed_artery(points, line_lw, zorder=6.8):
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        line, = ax.plot(
            xs,
            ys,
            color="black",
            linewidth=line_lw,
            solid_capstyle="butt",
            solid_joinstyle="round",
            zorder=zorder,
        )
        angle = math.atan2(points[-1][1] - points[0][1], points[-1][0] - points[0][0])
        mid = points[len(points) // 2] if len(points) > 2 else (
            (points[0][0] + points[-1][0]) / 2.0,
            (points[0][1] + points[-1][1]) / 2.0,
        )
        return {
            "line": line,
            "p1": points[0],
            "p2": points[-1],
            "angle": angle,
            "mid": mid,
            "points": tuple(points),
        }

    def quadratic_points(p1, control, p2, steps=18):
        result = []
        for index in range(int(steps) + 1):
            t = index / float(steps)
            mt = 1.0 - t
            result.append((
                mt * mt * p1[0] + 2.0 * mt * t * control[0] + t * t * p2[0],
                mt * mt * p1[1] + 2.0 * mt * t * control[1] + t * t * p2[1],
            ))
        return result

    def branch_path_is_clear(points, source_id, target_id):
        return all(
            branch_segment_is_clear(left, right, source_id, target_id)
            for left, right in zip(points, points[1:])
        )

    def branch_curve_route(p1, p2, source_id, target_id, preferred_out=None):
        direct = [p1, p2]
        if branch_path_is_clear(direct, source_id, target_id):
            return direct, None

        ux, uy = _unit_vec(p1, p2)
        mid = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)
        directions = [(uy, -ux), (-uy, ux)]
        if preferred_out is not None:
            px, py = preferred_out
            plen = math.hypot(px, py)
            if plen > 1e-8:
                directions.insert(0, (px / plen, py / plen))

        seen = set()
        candidates = []
        for nx, ny in directions:
            key = (round(nx, 3), round(ny, 3))
            if key in seen:
                continue
            seen.add(key)
            for dist in (body_r * 0.18, body_r * 0.30, body_r * 0.46, body_r * 0.66, body_r * 0.92):
                control = (mid[0] + nx * dist, mid[1] + ny * dist)
                points = quadratic_points(p1, control, p2)
                if branch_path_is_clear(points, source_id, target_id):
                    length = sum(
                        math.hypot(b[0] - a[0], b[1] - a[1])
                        for a, b in zip(points, points[1:])
                    )
                    candidates.append((length + dist * 0.18, points, control))
        if candidates:
            _score, points, control = min(candidates, key=lambda item: item[0])
            return points, control
        return direct, None

    def plot_branch_artery(p1, p2, source_id, target_id, line_lw, preferred_out=None, zorder=6.8):
        points, control = branch_curve_route(
            p1,
            p2,
            source_id,
            target_id,
            preferred_out=preferred_out,
        )
        if control is None:
            return plot_routed_artery(points, line_lw, zorder=zorder)

        from matplotlib.path import Path as MplPath
        from matplotlib.patches import PathPatch

        path = MplPath([p1, control, p2], [MplPath.MOVETO, MplPath.CURVE3, MplPath.CURVE3])
        patch = PathPatch(
            path,
            fill=False,
            edgecolor="black",
            linewidth=line_lw,
            zorder=zorder,
            capstyle="butt",
            joinstyle="round",
        )
        ax.add_patch(patch)
        mid = quadratic_points(p1, control, p2, steps=2)[1]
        angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        return {
            "line": patch,
            "p1": p1,
            "p2": p2,
            "angle": angle,
            "mid": mid,
            "points": tuple(points),
        }

    def point_over_vein_organ(vein_id, point, padding=0.92):
        organ_prefix = f"organ:{vein_id}:"
        for hitbox in getattr(ax, "_spell_logic_hitboxes", []) or []:
            key = str(hitbox.get("key", ""))
            if not key.startswith(organ_prefix) or hitbox.get("kind") != "circle":
                continue
            center = hitbox.get("center")
            radius = float(hitbox.get("radius", 0.0) or 0.0)
            if center is None or radius <= 0:
                continue
            if math.hypot(point[0] - center[0], point[1] - center[1]) < radius * padding:
                return True
        return False

    def clear_vein_edge_point(vein_id, desired_angle):
        center = centers[vein_id]
        radius = edge_radius(vein_id)
        offsets = (0, 14, -14, 28, -28, 44, -44, 64, -64, 88, -88, 118, -118)
        first = None
        for offset in offsets:
            angle = float(desired_angle) + math.radians(offset)
            point = (
                center[0] + math.cos(angle) * radius,
                center[1] + math.sin(angle) * radius,
            )
            if first is None:
                first = point
            if not point_over_vein_organ(vein_id, point):
                return point
        return first

    def branch_segment_is_clear(p1, p2, source_id, target_id):
        if source_id not in body_ids and target_id not in body_ids:
            body_distance, body_t = _segment_circle_distance(p1, p2, body_center)
            if 0.04 < body_t < 0.96 and body_distance < body_r * 1.02:
                return False
        core_distance, core_t = _segment_circle_distance(p1, p2, body_center)
        if 0.05 < core_t < 0.95 and core_distance < body_r / 1.62:
            return False
        for vein_id, center in centers.items():
            distance, t = _segment_circle_distance(p1, p2, center)
            source_touch = vein_id == source_id and t < 0.15
            target_touch = vein_id == target_id and t > 0.86
            if not (source_touch or target_touch) and 0.035 < t < 0.965:
                if distance < edge_radius(vein_id) * 1.08:
                    return False
        for hitbox in getattr(ax, "_spell_logic_hitboxes", []) or []:
            key = str(hitbox.get("key", ""))
            if key.startswith("artery:") or key.startswith("vein:"):
                continue
            if hitbox.get("kind") != "circle":
                continue
            center = hitbox.get("center")
            radius = float(hitbox.get("radius", 0.0) or 0.0)
            if center is None or radius <= 0:
                continue
            distance, t = _segment_circle_distance(p1, p2, center)
            source_touch = key.startswith(f"organ:{source_id}:") and t < 0.16
            if not source_touch and 0.035 < t < 0.965 and distance < radius * 0.96:
                return False
        return not segment_crosses_drawn(p1, p2, source_id, target_id)

    def branch_target_edge_point(source_point, source_id, target_id):
        target_center = centers[target_id]
        desired_angle = math.atan2(
            source_point[1] - target_center[1],
            source_point[0] - target_center[0],
        )
        target_radius = edge_radius(target_id)
        offsets = (0, 10, -10, 20, -20, 32, -32, 46, -46, 64, -64, 82, -82)
        candidates = []
        for offset in offsets:
            angle = desired_angle + math.radians(offset)
            point = (
                target_center[0] + math.cos(angle) * target_radius,
                target_center[1] + math.sin(angle) * target_radius,
            )
            if point_over_vein_organ(target_id, point, padding=0.80):
                continue
            length = math.hypot(point[0] - source_point[0], point[1] - source_point[1])
            score = length + abs(offset) * body_r * 0.004
            candidates.append((score, point))
            if branch_segment_is_clear(source_point, point, source_id, target_id):
                return point
        clear_candidates = [
            (score, point) for score, point in candidates
            if branch_segment_is_clear(source_point, point, source_id, target_id)
        ]
        if clear_candidates:
            return min(clear_candidates, key=lambda item: item[0])[1]
        if candidates:
            return min(candidates, key=lambda item: item[0])[1]
        return (
            target_center[0] + math.cos(desired_angle) * target_radius,
            target_center[1] + math.sin(desired_angle) * target_radius,
        )

    for artery in arteries:
        if artery.source not in centers or artery.target not in centers:
            continue
        if is_branch_artery(artery):
            artery_key = f"artery:{artery.source}:{artery.target}"
            connector_points = getattr(ax, "_logic_connector_points", {})
            connector_radii = getattr(ax, "_logic_connector_radii", {})
            connector = connector_points.get((artery.source, artery.target))
            connector_key = (artery.source, artery.target)
            connector_r = float(connector_radii.get(connector_key, 0.0) or 0.0)
            if connector is None and branch_outgoing.get(artery.source, 0) >= 4:
                target_center = centers[artery.target]
                out_x, out_y = _unit_vec(centers[artery.source], target_center)
                connector = (
                    centers[artery.source][0] + out_x * edge_radius(artery.source),
                    centers[artery.source][1] + out_y * edge_radius(artery.source),
                )
                connector_r = 0.0
            if connector is None:
                connector_key = (artery.source, "__branch_anchor__")
                connector = connector_points.get((artery.source, "__branch_anchor__"))
                connector_r = float(connector_radii.get(connector_key, 0.0) or 0.0)
            if connector is not None:
                target_center = centers[artery.target]
                target_r = edge_radius(artery.target)
                branch_lw = max(0.9, lw * 0.86)
                if connector_key[1] == "__branch_anchor__":
                    out_x, out_y = _unit_vec(connector, target_center)
                    source_edge = (
                        connector[0] + out_x * connector_r,
                        connector[1] + out_y * connector_r,
                    )
                    target_edge = branch_target_edge_point(source_edge, artery.source, artery.target)
                    points = [source_edge, target_edge]
                else:
                    out_x, out_y = _unit_vec(connector, target_center)
                    source_edge = (
                        connector[0] + out_x * connector_r,
                        connector[1] + out_y * connector_r,
                    )
                    target_edge = branch_target_edge_point(source_edge, artery.source, artery.target)
                    points = [source_edge, target_edge]
                art = plot_branch_artery(
                    points[0],
                    points[-1],
                    artery.source,
                    artery.target,
                    branch_lw,
                    preferred_out=(out_x, out_y),
                    zorder=6.8,
                )
                remember_polyline(
                    points,
                    artery.source,
                    artery.target,
                )
                _register_logic_element(
                    ax,
                    artery_key,
                    art.get("line"),
                    segment=(art.get("p1"), art.get("p2")),
                    radius=max(
                        branch_lw * 0.16,
                        max((edge_radii.values() if edge_radii else radii.values())) * 0.08,
                    ),
                )
                continue
        symbol = logic_graph.OPERATOR_SYMBOLS.get(artery.operator, "?")
        source_edge_r = edge_radius(artery.source)
        target_edge_r = edge_radius(artery.target)
        max_relation_r = max(source_edge_r, target_edge_r)
        relation_weight = _relation_operator_visual_weight(symbol)
        nerve_r = max_relation_r * (0.43 if relation_weight <= 1.0 else 0.46)
        label_len = _relation_operator_visual_length(symbol, nerve_r)
        route_extra = max(0.0, (label_len - max_relation_r * 1.15) * 0.42)
        is_parent_relation = (
            parent_by_id.get(artery.source) == artery.target
            or parent_by_id.get(artery.target) == artery.source
        )
        if (
            artery.source in route_angles
            and artery.target in route_angles
            and not is_parent_relation
        ):
            blocker_angles = [
                angle for id_, angle in body_angles.items()
                if id_ not in (artery.source, artery.target)
            ]
            blocker_angles.append(math.pi / 2.0)  # Eye occupies the north Body slot.
            if artery.source in detached_ids or artery.target in detached_ids:
                def body_routed_endpoint(vein_id):
                    angle = route_angles[vein_id]
                    if vein_id in detached_ids:
                        return (
                            (
                                body_center[0] + math.cos(angle) * body_r,
                                body_center[1] + math.sin(angle) * body_r,
                            ),
                            0.0,
                        )
                    return centers[vein_id], edge_radius(vein_id)

                c1_route, r1_route = body_routed_endpoint(artery.source)
                c2_route, r2_route = body_routed_endpoint(artery.target)
                arc_free = _body_arc_is_clear(
                    route_angles[artery.source],
                    route_angles[artery.target],
                    blocker_angles,
                )
                draw_body_relation = draw_body_arc_artery if arc_free else draw_outer_body_arc_artery
                if draw_body_relation is draw_outer_body_arc_artery:
                    art = draw_body_relation(
                        ax,
                        body_center,
                        body_r,
                        c1_route,
                        r1_route,
                        c2_route,
                        r2_route,
                        lw=max(1.2, lw * 1.12),
                        route_extra=route_extra,
                    )
                else:
                    art = draw_body_relation(
                        ax,
                        body_center,
                        body_r,
                        c1_route,
                        r1_route,
                        c2_route,
                        r2_route,
                        lw=max(1.2, lw * 1.12),
                    )
            elif artery.source in body_ids and artery.target in body_ids:
                arc_free = _body_arc_is_clear(
                    body_angles[artery.source],
                    body_angles[artery.target],
                    blocker_angles,
                )
                draw_body_relation = draw_body_arc_artery if arc_free else draw_outer_body_arc_artery
                if draw_body_relation is draw_outer_body_arc_artery:
                    art = draw_body_relation(
                        ax,
                        body_center,
                        body_r,
                        centers[artery.source],
                        source_edge_r,
                        centers[artery.target],
                        target_edge_r,
                        lw=max(1.2, lw * 1.12),
                        route_extra=route_extra,
                    )
                else:
                    art = draw_body_relation(
                        ax,
                        body_center,
                        body_r,
                        centers[artery.source],
                        source_edge_r,
                        centers[artery.target],
                        target_edge_r,
                        lw=max(1.2, lw * 1.12),
                    )
            else:
                art = draw_outer_body_anchor_artery(
                    ax,
                    body_center,
                    body_r,
                    centers[artery.source],
                    source_edge_r,
                    route_angles[artery.source],
                    centers[artery.target],
                    target_edge_r,
                    route_angles[artery.target],
                    lw=max(1.2, lw * 1.12),
                    route_extra=route_extra,
                )
            mid = art.get("mid")
        else:
            source_edge, target_edge = _edge_to_edge(
                centers[artery.source],
                source_edge_r,
                centers[artery.target],
                target_edge_r,
            )
            out_x, out_y = _unit_vec(body_center, centers[artery.source])
            points = routed_polyline(
                source_edge,
                target_edge,
                artery.source,
                artery.target,
                preferred_out=(out_x, out_y),
            )
            art = plot_routed_artery(points, max(1.2, lw * 1.12), zorder=3.2)
            mid = art.get("mid")
        if isinstance(art, dict) and art.get("p1") and art.get("p2"):
            remember_polyline(
                art.get("points") or (art.get("p1"), art.get("p2")),
                artery.source,
                artery.target,
            )
        if not str(symbol).strip():
            _register_logic_element(
                ax,
                f"artery:{artery.source}:{artery.target}",
                art.get("line") if isinstance(art, dict) else art,
                segment=(art.get("p1"), art.get("p2")) if isinstance(art, dict) and art.get("p1") and art.get("p2") else None,
                radius=max(max_relation_r * 0.12, lw * 0.16),
            )
            continue
        _register_logic_element(
            ax,
            f"artery:{artery.source}:{artery.target}",
            art.get("line") if isinstance(art, dict) else art,
            segment=(art.get("p1"), art.get("p2")) if isinstance(art, dict) and art.get("p1") and art.get("p2") else None,
            center=mid,
            radius=max(max_relation_r * 0.24, nerve_r * 1.3),
        )
        if not _draw_relation_operator_formula(
            ax,
            mid,
            symbol,
            nerve_r,
            fontsize=max(12, int(max_relation_r * 22)),
            lw=max(0.65, lw * 0.45),
            angle=art.get("angle", 0.0),
            show_organ_border=show_organ_border,
            show_nerve_border=show_nerve_border,
        ):
            draw_nerve(
                ax,
                mid,
                symbol,
                fontsize=max(12, int(max_relation_r * 22)),
                radius=nerve_r,
                lw=max(0.65, lw * 0.45),
                show_border=show_nerve_border,
                rotation_angle=art.get("angle", 0.0),
            )

    def cover_vein_and_organ_intersections():
        bg = _get_bg_color(ax)
        for vein_id in vein_overlay_ids:
            if vein_id not in centers or vein_id not in radii:
                continue
            center = centers[vein_id]
            radius = radii[vein_id]
            mask = Circle(
                center,
                radius * 0.985,
                fill=True,
                facecolor=bg,
                edgecolor="none",
                linewidth=0,
                zorder=6.92,
            )
            outline = Circle(
                center,
                radius,
                fill=False,
                edgecolor="black",
                linewidth=max(0.8, lw * 0.85),
                zorder=6.94,
            )
            ax.add_patch(mask)
            ax.add_patch(outline)
        for hitbox in getattr(ax, "_spell_logic_hitboxes", []) or []:
            key = str(hitbox.get("key", ""))
            if not key.startswith("organ:") or hitbox.get("kind") != "circle":
                continue
            center = hitbox.get("center")
            radius = float(hitbox.get("radius", 0.0) or 0.0)
            if center is None or radius <= 0:
                continue
            ax.add_patch(Circle(
                center,
                radius * 0.94,
                fill=True,
                facecolor=bg,
                edgecolor="none",
                linewidth=0,
                zorder=6.93,
            ))

    if centers:
        pad = max(radii.values()) * 1.85
        xs = [center[0] for center in centers.values()]
        ys = [center[1] for center in centers.values()]
        ax._spell_logic_bounds = (
            min(xs) - pad,
            max(xs) + pad,
            min(ys) - pad,
            max(ys) + pad,
        )

    return graph


def _core_points(center, radius, n=12):
    """
    Core indexing stable (comme l'ancien système):
      index 0 = sommet (Nord), sens horaire
      index 3 = Est, 6 = Sud, 9 = Ouest (si n=12)
    """
    cx, cy = center
    pts = _ring_points_eye(radius, n)  # 0 au sommet + horaire
    return [(cx + x, cy + y) for (x, y) in pts]




def draw_level_rosette(ax, level: int, center=(0.0, 0.0), core_r=1.5, lw=1.2):
    """
    Level = rosace: autant de pétales que la valeur de level.
    IMPORTANT: ce ne sont PAS des cercles.

    Implémentation: chaque pétale est une boucle "feuille" (PathPatch)
    composée de deux courbes de Bézier entre le centre et une pointe.
    """
    try:
        n = int(level)
    except Exception:
        return []
    if n <= 0:
        return []

    # Cas spécial: level 1 = ovale (2 pointes touchent le bord du Core)
    if n == 1:
        from matplotlib.path import Path as MplPath
        from matplotlib.patches import PathPatch
        cx, cy = center
        top = (cx, cy + core_r)
        bottom = (cx, cy - core_r)
        ctrl_x = core_r * 0.14  # plus mince, proche d’un pétale de lvl 2
        c1 = (cx + ctrl_x, cy + core_r * 0.26)
        c2 = (cx + ctrl_x, cy - core_r * 0.26)
        c3 = (cx - ctrl_x, cy - core_r * 0.26)
        c4 = (cx - ctrl_x, cy + core_r * 0.26)
        verts = [top, c1, c2, bottom, c3, c4, top]
        codes = [
            MplPath.MOVETO,
            MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
            MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        ]
        path = MplPath(verts, codes)
        patch = PathPatch(path, fill=False, edgecolor="black", linewidth=lw, zorder=7,
                          capstyle="round", joinstyle="round")
        ax.add_patch(patch)
        return [patch]

    from matplotlib.path import Path as MplPath
    from matplotlib.patches import PathPatch

    cx, cy = center

    # Géométrie des pétales (ajustable)
    tip_r = core_r * 1.00          # distance de la pointe
    ctrl_r = core_r * 0.28         # distance des points de contrôle
    spread = 0.55                  # ouverture angulaire du pétale (en radians)

    artists = []
    for i in range(n):
        theta = (math.pi/2.0) + 2.0 * math.pi * (i / n)

        tx = cx + tip_r * math.cos(theta)
        ty = cy + tip_r * math.sin(theta)

        theta_l = theta + spread
        theta_r = theta - spread

        c1x = cx + ctrl_r * math.cos(theta_l)
        c1y = cy + ctrl_r * math.sin(theta_l)

        c2x = cx + ctrl_r * math.cos(theta_r)
        c2y = cy + ctrl_r * math.sin(theta_r)

        verts = [
            (cx, cy),
            (c1x, c1y),
            (tx, ty),
            (c2x, c2y),
            (cx, cy),
        ]
        codes = [
            MplPath.MOVETO,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.CURVE3,
            MplPath.CURVE3,
        ]

        path = MplPath(verts, codes)
        patch = PathPatch(path, fill=False, edgecolor="black", linewidth=lw, zorder=7,
                          capstyle="round", joinstyle="round")
        ax.add_patch(patch)
        artists.append(patch)

    return artists



def _draw_bone_bar(ax, center, radius, index, n=12, length_ratio=0.28, lw=2.2, zorder=4):
    """
    Bone = barre radiale centrée sur le trait du cercle (le trait coupe la barre en son milieu).
    """
    cx, cy = center
    pts = _core_points(center, radius, n=n)
    px, py = pts[index % n]

    # vecteur radial
    ux, uy = _unit_vec((cx, cy), (px, py))

    # longueur totale de la barre
    L = radius * length_ratio

    # segment centré sur le point du cercle (px,py)
    p1 = (px - ux * (L / 2.0), py - uy * (L / 2.0))
    p2 = (px + ux * (L / 2.0), py + uy * (L / 2.0))

    line, = ax.plot(
        [p1[0], p2[0]], [p1[1], p2[1]],
        linewidth=lw, color="black",
        solid_capstyle="butt",  # évite l'effet “bavure”
        zorder=zorder
    )
    return line



# -------------------------------------------------------------------
# Rendu principal (V6 current)
# -------------------------------------------------------------------

def generate_signature_spell(spell=None, img_size: int = 500, **kwargs):
    """
    V6 — Core/Body + ghosts + Eye + Vein/Artery demo.
    (On gardera la partie demo tant que tu ne l'as pas remplacée par un vrai layout.)
    """
    global _PHONETIC_GLYPH_MODEL, _PHONETIC_GLYPH_LANGUAGE
    style = kwargs.get("style", {}) or {}
    requested_model = str(style.get("phonetic_glyph_model", "model1"))
    _PHONETIC_GLYPH_MODEL = (
        requested_model if requested_model in phonetic.GLYPH_MODEL_LABELS else "model1"
    )
    requested_language = str(style.get("phonetic_glyph_language", "latin"))
    _PHONETIC_GLYPH_LANGUAGE = (
        requested_language if requested_language in phonetic.GLYPH_LANGUAGE_LABELS else "latin"
    )

    # Core: on réutilise diam_outer comme diamètre du Core (compat settings)
    core_diam = style.get("diam_outer", 3.0)
    core_lw = float(style.get("circles_linewidth", 1.5))

    # Body: ratio par rapport au core
    body_scale = float(style.get("body_scale", 1.70))
    body_lw = float(style.get("body_linewidth", core_lw))

    # Couronnes fantômes (Core/Body)
    ghost_core_n = int(style.get("ghost_core_n", 12))
    ghost_body_n = int(style.get("ghost_body_n", 24))
    ghost_size   = float(style.get("ghost_size", 10.0))
    ghost_alpha  = float(style.get("ghost_alpha", 0.18))
    show_organ_border = bool(style.get("organ_border", False))
    show_nerve_border = bool(style.get("nerve_border", False))

    # --- rayons ---
    try:
        core_r = float(core_diam) / 2.0
        if core_r <= 0:
            core_r = 1.5
    except Exception:
        core_r = 1.5

    body_r = core_r * body_scale
    body_center = (0.0, 0.0)

    # --- récupération level ---
    level_text = ""
    if spell is not None:
        if isinstance(spell, dict):
            level_text = str(spell.get("level", ""))
        else:
            try:
                level_text = str(spell["level"])
            except Exception:
                level_text = str(getattr(spell, "level", ""))

    if level_text.lower() == "cantrip":
        level_text = "0"

    # --- récupération casting time ---
    casting_time = ""
    if spell is not None:
        if isinstance(spell, dict):
            casting_time = str(spell.get("casting time", spell.get("casting_time", "")))
        else:
            casting_time = str(getattr(spell, "casting time", getattr(spell, "casting_time", "")))
    casting_time_norm = casting_time.strip().lower()

    # Flags (Eye)
    ritual = False
    concentration = False
    if spell is not None:
        def _to_bool(v):
            s = str(v).strip().lower()
            return s in ("true", "1", "yes", "y", "vrai")
        try:
            ritual = _to_bool(spell.get("ritual", False)) if isinstance(spell, dict) else _to_bool(getattr(spell, "ritual", False))
        except Exception:
            ritual = False
        try:
            concentration = _to_bool(spell.get("concentration", False)) if isinstance(spell, dict) else _to_bool(getattr(spell, "concentration", False))
        except Exception:
            concentration = False

    # --- dessin ---
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.set_aspect("equal")
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)

    # Body
    ax.add_patch(Circle(body_center, body_r, fill=False, edgecolor="black", linewidth=body_lw))
    body_pts = _ring_points_uniform(body_r, ghost_body_n, start_angle_deg=0.0)
    _draw_ghost_ring(ax, body_pts, ghost_size=ghost_size, alpha=ghost_alpha)

    # Core
    ax.add_patch(Circle(body_center, core_r, fill=False, edgecolor="black", linewidth=core_lw, zorder=6))
    # Core ghost ring (indexé: 0 au sommet)
    core_slots = int(style.get("core_slots", 12))
    core_pts = _core_points(body_center, core_r, n=core_slots)
    _draw_ghost_ring(ax, core_pts, ghost_size=ghost_size, alpha=ghost_alpha)

    # Level = rosace (boucles)
    level_int = None
    try:
        level_int = int(str(level_text).strip())
    except Exception:
        level_int = None
    if level_int is not None:
        draw_level_rosette(ax, level_int, center=body_center, core_r=core_r, lw=max(0.9, core_lw*0.8))

    # Eye (index 0 au sommet du Body)
    eye_center = (0.0, body_r)  # centre SUR la ligne de Body (index 0 Nord)
    eye_r = body_r * 0.12
    draw_eye(ax, center=eye_center, radius=eye_r, lw=1.1,
            ritual=ritual, concentration=concentration)

    # --- BONE (Casting Time) sur Core ---
    # Règles:
    #  - 1 reaction      -> barre index 0
    #  - 1 bonus action  -> barres index 0 et 6
    #  - 1 action        -> barres index 0, 6, 9
    #  - sinon (temps chiffré: minute/heure/etc.) -> Organ index 0 avec la valeur

    if casting_time_norm.startswith("1") and "reaction" in casting_time_norm:
        _draw_bone_bar(ax, body_center, core_r, index=0, n=core_slots, lw=2.2)

    elif casting_time_norm.startswith("1") and "bonus action" in casting_time_norm:
        _draw_bone_bar(ax, body_center, core_r, index=0, n=core_slots, lw=2.2)
        _draw_bone_bar(ax, body_center, core_r, index=round(core_slots / 2), n=core_slots, lw=2.2)

    elif casting_time_norm.startswith("1") and casting_time_norm.endswith("action") and "bonus" not in casting_time_norm:
        for idx in (0, round(core_slots / 3), round((2 * core_slots) / 3)):
            _draw_bone_bar(ax, body_center, core_r, index=idx, n=core_slots, lw=2.2)

    else:
        minutes = _time_to_minutes(casting_time)
        if minutes is not None:
            if float(minutes).is_integer():
                minutes = int(minutes)
            pos_ct = _core_points(body_center, core_r, n=core_slots)[0]
            Knee(ax, value=minutes, position=pos_ct, radius=core_r * 0.18, lw=core_lw, fontsize=9)

    # Body logic graph: Vein/Organ/Artery/Nerve.

    draw_body_logic_graph(
        ax,
        spell,
        body_center=body_center,
        body_r=body_r,
        lw=core_lw,
        ghost_alpha=ghost_alpha,
        ghost_size=ghost_size,
        show_organ_border=show_organ_border,
        show_nerve_border=show_nerve_border,
    )

    # cadre
    margin = max(0.025, body_r * 0.02)
    xmin, xmax = -body_r - margin, body_r + margin
    ymin, ymax = -body_r - margin, body_r + margin
    bounds = getattr(ax, "_spell_logic_bounds", None)
    if bounds is not None:
        bxmin, bxmax, bymin, bymax = bounds
        xmin = min(xmin, bxmin - margin)
        xmax = max(xmax, bxmax + margin)
        ymin = min(ymin, bymin - margin)
        ymax = max(ymax, bymax + margin)
    frame_side = max(xmax - xmin, ymax - ymin)
    frame_cx = (xmin + xmax) / 2.0
    frame_cy = (ymin + ymax) / 2.0
    frame_half = frame_side / 2.0
    full_view = (
        frame_cx - frame_half,
        frame_cx + frame_half,
        frame_cy - frame_half,
        frame_cy + frame_half,
    )
    readable_half = max(body_r * 1.42, core_r * 2.45)
    body_view = (
        body_center[0] - readable_half,
        body_center[0] + readable_half,
        body_center[1] - readable_half,
        body_center[1] + readable_half,
    )
    ax._spell_full_view = full_view
    ax._spell_body_view = body_view
    ax._spell_body_radius = body_r
    ax.set_xlim(full_view[0], full_view[1])
    ax.set_ylim(full_view[2], full_view[3])

    return fig, ax
