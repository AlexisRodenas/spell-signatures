# -*- coding: utf-8 -*-
import os
import re
import math
import logging

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import matplotlib.image as mpimg
from matplotlib.path import Path
from matplotlib.patches import RegularPolygon, Circle, PathPatch, Arc, Rectangle
from matplotlib.transforms import Affine2D
from matplotlib.offsetbox import OffsetImage, AnnotationBbox
from matplotlib.font_manager import FontProperties, findfont
from matplotlib import font_manager as fm

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")

# ---------------- Constantes par défaut (compat rétro) ----------------
TRIANGLE_OFFSET = 0.5      # offset radial "historique" si diamètres non fournis
TRIANGLE_RADIUS = 0.18     # taille des triangles (rayon du RegularPolygon → distance sommet)
POINT_RADIUS    = 0.12     # rayon visuel des points

# images optionnelles
_POINT_IMAGE_ARRAY = None               # pour points principaux (bits=1)
_MID_POINT_IMAGES  = [None, None, None] # (resté pour rétro-compat, non utilisé par la nouvelle logique)
_LEVEL_IMG = {0: None, 1: None}

# ---------------- CSV ----------------
spells_csv      = "spells_merged.csv"   # sep=';'
attributes_csv  = "attributes_list.csv" # sep=';'

attributes_to_encode = ["level", "range", "area", "attack", "type", "tag", "duration"]
concentration_attr   = "concentration"

def _load_attributes_df():
    if os.path.exists(attributes_csv):
        try:
            return pd.read_csv(attributes_csv, sep=";", engine="python", encoding="utf-8-sig")
        except Exception as e:
            logging.error(f"Erreur lecture {attributes_csv}: {e}")
    # fallback déduction depuis spells_csv
    vals = {a: [] for a in attributes_to_encode}
    if os.path.exists(spells_csv):
        try:
            df_sp = pd.read_csv(spells_csv, sep=";", engine="python", encoding="utf-8-sig")
            for a in attributes_to_encode:
                if a in df_sp.columns:
                    vals[a] = pd.Series(df_sp[a]).dropna().astype(str).unique().tolist()
        except Exception as e:
            logging.error(f"Erreur lecture {spells_csv}: {e}")
    return pd.DataFrame(vals)

df_attr = _load_attributes_df()
mappings = {}
required_bits = {}

def _norm_value(attr: str, x):
    s = str(x).strip()
    if attr == "level":
        try:
            f = float(s); i = int(f)
            if i == f: return str(i)
        except Exception:
            pass
    return s.casefold()

def _rebuild_mappings():
    global mappings, required_bits
    mappings = {}
    required_bits = {}
    for attr in attributes_to_encode:
        if attr not in df_attr.columns:
            continue
        ser = df_attr[attr].dropna()
        seen = set(); ordered = []
        for v in ser:
            key = _norm_value(attr, v)
            if key and key not in seen:
                seen.add(key); ordered.append(key)
        mappings[attr] = { key: idx for idx, key in enumerate(ordered) }
        n_vals = max(1, len(ordered))
        required_bits[attr] = max(1, math.ceil(math.log2(n_vals)))
_rebuild_mappings()

# --------- Mapping d'affichage TAG → TAG_NAME depuis attributes_list.csv ---------
TAG_DISPLAY_MAP = {}

def _norm_tag_key(s: str) -> str:
    return str(s or "").strip().lower()

def _build_tag_display_map():
    """Construit TAG_DISPLAY_MAP si colonnes 'tag' et 'tag_name' existent dans attributes_list.csv."""
    global TAG_DISPLAY_MAP
    TAG_DISPLAY_MAP = {}
    try:
        if "tag" in df_attr.columns and "tag_name" in df_attr.columns:
            for _, row in df_attr.iterrows():
                k = _norm_tag_key(row.get("tag", ""))
                v = str(row.get("tag_name", "")).strip()
                if k and v:
                    TAG_DISPLAY_MAP[k] = v
        else:
            # Si colonnes absentes, on log juste une info (fallback: affichage texte brut)
            missing = []
            if "tag" not in df_attr.columns: missing.append("tag")
            if "tag_name" not in df_attr.columns: missing.append("tag_name")
            if missing:
                logging.info(f"attributes_list.csv ne contient pas les colonnes requises pour tag_name: {', '.join(missing)}")
    except Exception as e:
        logging.warning(f"Impossible de construire TAG_DISPLAY_MAP: {e}")

_build_tag_display_map()

def _display_text_for_tag(raw_value: str) -> str:
    """
    Retourne le libellé à afficher pour un tag :
    - Normalise la valeur brute (tag/tag2/...) et cherche dans TAG_DISPLAY_MAP -> tag_name
    - Sinon renvoie la valeur d'origine.
    """
    base = str(raw_value or "").strip()
    key = _norm_tag_key(base)
    if not key:
        return ""
    mapped = TAG_DISPLAY_MAP.get(key, "")
    return mapped if mapped else base

# Couleurs par attribut
colors = list(mcolors.TABLEAU_COLORS.values())
attribute_colors = {attr: colors[i % len(colors)] for i, attr in enumerate(attributes_to_encode)}

# Groupes (packing)
def _build_groups():
    max_points_per_circle = 50
    groups, current, cur_sum = [], [], 0
    for attr in attributes_to_encode:
        w = required_bits.get(attr, 1)
        if cur_sum + w <= max_points_per_circle:
            current.append(attr); cur_sum += w
        else:
            groups.append(current); current = [attr]; cur_sum = w
    if current: groups.append(current)
    return groups
groups = _build_groups()

# ---------------- Utils ----------------
def sanitize_filename(filename: str) -> str:
    return re.sub(r'[\\/*?:"<>|]', "_", filename)

def compute_angles(num_points: int):
    if num_points <= 0: return []
    return [np.pi/2 - (2*np.pi/num_points)*i for i in range(num_points)]  # 0 en haut, horaire

def points_on_circle(center, radius, angles):
    cx, cy = center
    return [(cx + radius*np.cos(a), cy + radius*np.sin(a)) for a in angles]

def encode_group(spell: dict, group: list[str]):
    bin_str = ""; info = []; start = 0
    for idx, attr in enumerate(group):
        val_key = _norm_value(attr, spell.get(attr, ""))
        idx_val = mappings.get(attr, {}).get(val_key, 0)
        w = required_bits.get(attr, 1)
        bits = format(idx_val, f"0{w}b")[::-1]  # LSB first
        bin_str += bits
        info.append((attr, start, w, idx))
        start += w
    return bin_str, info

def _bool(spell, key):
    v = str(spell.get(key, "")).strip().lower()
    return v in ("true", "1", "yes", "y", "oui")

# ----- Types: colonnes dans l'ordre -----
TYPE_COLS_ORDERED = ["type"] + [f"type{i}" for i in range(1, 12)]  # type, type1..type11

# ----- Couleurs fallback par type (si pas d'image) -----
TYPE_COLOR_MAP = {
    "acid":        "#3b8c2a",
    "cold":        "#4aa3d8",
    "fire":        "#d6472b",
    "lightning":   "#f2c84b",
    "thunder":     "#7e57c2",
    "poison":      "#6b8e23",
    "necrotic":    "#4b4b4b",
    "radiant":     "#f7f3c6",
    "psychic":     "#c26bb3",
    "force":       "#8fa1b3",
    "bludgeoning": "#8b6f47",
    "slashing":    "#c76d3a",
    "piercing":    "#7aa3a1",
}

def _norm_type_value(val: str) -> str:
    s = str(val or "").strip().lower()
    # Traite aussi 'nan' comme vide
    if s in {"", "none", "null", "nan", "n/a", "-"}:
        return ""
    return s

def _collect_types_for_spell(spell_row: dict) -> list:
    raw = [_norm_type_value(spell_row.get(c, "")) for c in TYPE_COLS_ORDERED if c in spell_row]
    items = [v for v in raw if v]  # non vides
    return items

def _repeat_to_length(values: list, n: int) -> list:
    if n <= 0:
        return []
    if not values:
        return [""] * n
    out = []
    i = 0
    while len(out) < n:
        out.append(values[i % len(values)])
        i += 1
    return out[:n]

# ----- TAGS courbés (4 zones) -----
TAG_COLS_ORDERED = ["tag", "tag2", "tag3", "tag4"]

def _norm_tag_value(val: str) -> str:
    s = str(val or "").strip()
    # Considère aussi 'nan' comme vide pour les tags
    if s.lower() in {"", "none", "null", "nan", "n/a", "-"}:
        return ""
    return s

def _collect_tag_texts_for_spell(spell_row: dict) -> list:
    """
    Récupère [tag, tag2, tag3, tag4], filtre les vides, puis répète pour remplir 4 zones.
    Si aucune valeur, renvoie ["", "", "", ""] (rien ne sera dessiné).
    """
    vals = [_norm_tag_value(spell_row.get(c, "")) for c in TAG_COLS_ORDERED if c in spell_row]
    non_empty = [v for v in vals if v]
    if not non_empty:
        return ["", "", "", ""]
    return _repeat_to_length(non_empty, 4)

# ---------------- Rendu : Points / Arcs / Triangles ----------------
def draw_first_attribute(bin_str, start, width, attr, attr_color, circle_points, ax,
                         point_radius: float, point_angles=None):
    """Points principaux du 1er attribut.
       - Cas spécial 'level': affiche image 0/1 sans bord, fallback remplissage (noir/gris).
       - Autres attributs: logique existante (image unique si fournie, sinon remplissage couleur).
    """
    global _POINT_IMAGE_ARRAY
    n = len(circle_points)
    if n == 0:
        return
    if point_angles is None:
        point_angles = [0.0] * n

    bits_local = [bin_str[start + j] for j in range(width)]
    if n > width:
        k = (n + width - 1) // width
        bits = (bits_local * k)[:n]
    else:
        bits = bits_local[:n]

    for i in range(n):
        b = bits[i]
        (x_pt, y_pt) = circle_points[i]
        a = point_angles[i]  # angle au point

        if attr == "level":
            # --- Cas spécial LEVEL: image 0/1 + pas de bord ---
            bit_val = 1 if b == "1" else 0
            img_arr = _find_level_image_array(bit_val)

            # base blanche sans bord (pour clip)
            base = Circle((x_pt, y_pt), radius=point_radius,
                          facecolor="white", edgecolor="none",
                          linewidth=0.0, zorder=9)
            ax.add_patch(base)

            if img_arr is not None:
                r = point_radius
                im = ax.imshow(img_arr, extent=(x_pt - r, x_pt + r, y_pt - r, y_pt + r), zorder=10)
                rot = Affine2D().rotate_around(x_pt, y_pt, a - np.pi / 2.0)  # rotation tangente horaire
                im.set_transform(rot + ax.transData)
                im.set_clip_path(base)
            else:
                # fallback: 1 => noir, 0 => gris clair, toujours sans bord
                fill = "black" if bit_val == 1 else "#d9d9d9"
                ax.add_patch(Circle((x_pt, y_pt), radius=point_radius,
                                    facecolor=fill, edgecolor="none",
                                    linewidth=0.0, zorder=10))
        else:
            # --- Logique standard pour les autres attributs ---
            # base blanche + bord de la couleur de l'attribut
            base = Circle((x_pt, y_pt), radius=point_radius,
                          facecolor="white", edgecolor=attr_color,
                          linewidth=1.2, zorder=9)
            ax.add_patch(base)

            if b == "1":
                img_arr = _POINT_IMAGE_ARRAY
                if img_arr is not None:
                    r = point_radius
                    im = ax.imshow(img_arr, extent=(x_pt - r, x_pt + r, y_pt - r, y_pt + r), zorder=10)
                    rot = Affine2D().rotate_around(x_pt, y_pt, a - np.pi/2.0)
                    im.set_transform(rot + ax.transData)
                    im.set_clip_path(base)
                    # liseré par-dessus
                    ax.add_patch(Circle((x_pt, y_pt), radius=point_radius,
                                        facecolor="none", edgecolor=attr_color,
                                        linewidth=1.2, zorder=11))
                else:
                    ax.add_patch(Circle((x_pt, y_pt), radius=point_radius,
                                        facecolor=attr_color, edgecolor=attr_color,
                                        linewidth=1.2, zorder=10))

def _draw_type_points(ax, inter_points, types_seq, assets_dir="Type_figures", point_radius=0.018, force_all_black=False):
    """
    inter_points : liste de tuples (x, y, angle_radians) dans l'ordre horaire
    types_seq    : liste des types normalisés (même taille que inter_points)
    assets_dir   : dossier contenant {type}.png
    """
    for (x, y, theta), tval in zip(inter_points, types_seq):
        # fond sans bord
        base = Circle((x, y), radius=point_radius, facecolor="white",
                      edgecolor="none", linewidth=0.0, zorder=8)
        ax.add_patch(base)

        img_used = False
        if tval:
            # Essayer l'image {type}.png
            candidates = [tval, tval.lower(), tval.replace(" ", "_"), tval.lower().replace(" ", "_")]
            exts = [".png", ".jpg", ".jpeg", ".bmp"]
            for cand in candidates:
                for ext in exts:
                    path = os.path.join(assets_dir, f"{cand}{ext}")
                    if os.path.exists(path):
                        try:
                            arr = mpimg.imread(path)
                            im = ax.imshow(arr, extent=(x - point_radius, x + point_radius,
                                                        y - point_radius, y + point_radius), zorder=9)
                            rot = Affine2D().rotate_around(x, y, theta - np.pi/2.0)
                            im.set_transform(rot + ax.transData)
                            im.set_clip_path(base)
                            img_used = True
                            break
                        except Exception as e:
                            logging.warning(f"Type image illisible '{path}': {e}")
                if img_used:
                    break

        if not img_used:
            # fallback couleur par type (ou noir si demandé)
            col = TYPE_COLOR_MAP.get(tval, "#bdc3c7")
            if force_all_black:
                col = "black"
            ax.add_patch(Circle((x, y), radius=point_radius, facecolor=col,
                                edgecolor="none", linewidth=0.0, zorder=9))

def draw_intermediate_attribute(bin_str, start, width, index_in_group, k_limit,
                                attr, attr_color,
                                angles, center, ax,
                                lines_radius: float, lines_are_arcs: bool,
                                stroke_width: float = 1.8,
                                start_offset: int = 0):
    """Traits (k≥1) + rotation de départ progressive."""
    cx, cy = center
    k = max(1, index_in_group)   # 1er trait => k=1
    n = len(angles)
    if n == 0: return

    for j in range(width):
        pos = start + j
        bit = bin_str[pos]
        if bit != "1": continue

        start_idx = (pos + start_offset) % n
        end_idx   = (start_idx + 1 + k) % n

        a0 = angles[start_idx]; a1 = angles[end_idx]
        x_start = cx + lines_radius*np.cos(a0); y_start = cy + lines_radius*np.sin(a0)
        x_end   = cx + lines_radius*np.cos(a1); y_end   = cy + lines_radius*np.sin(a1)

        if lines_are_arcs:
            ctrl_x = (x_start + x_end + cx) / 3.0
            ctrl_y = (y_start + y_end + cy) / 3.0
            verts = [(x_start, y_start), (ctrl_x, ctrl_y), (x_end, y_end)]
            codes = [Path.MOVETO, Path.CURVE3, Path.CURVE3]
        else:
            verts = [(x_start, y_start), (x_end, y_end)]
            codes = [Path.MOVETO, Path.LINETO]

        path = Path(verts, codes)
        ax.add_patch(PathPatch(path, edgecolor=attr_color, linewidth=stroke_width,
                               facecolor='none', zorder=3))

def _four_cardinal_angles(rad_offset=0.0):
    return [np.pi/2 + rad_offset, 0.0 + rad_offset, -np.pi/2 + rad_offset, np.pi + rad_offset]  # N,E,S,W

def draw_four_triangles(ax, bits4, color, center,
                        tri_center_radius: float, triangle_radius: float,
                        angle_offset_deg: float,
                        r_tri_for_base_arc: float,
                        flags: dict):
    """
    4 triangles N/E/S/W + base courbée + cercle interne bord noir (inscrit)
    + INDICATEURS (REMPLACEMENT) :
      - N: concentration → point noir ; ritual → anneau noir
      - E: material → carré noir inscrit, 1 sommet orienté vers la base du triangle (a + π)
      - S: verbal → trait noir (diamètre horizontal)
      - W: somatic → triangle noir inscrit (pointe bas)
    """
    cx, cy = center
    ang_off = np.deg2rad(angle_offset_deg)
    angles = _four_cardinal_angles(ang_off)

    b_local = list(bits4)
    if len(b_local) < 4: b_local = (b_local * (4 // max(1, len(b_local)) + 1))[:4]
    else:                b_local = b_local[:4]

    for idx, a in enumerate(angles):
        bit = b_local[idx]
        orientation = a - np.pi/2
        cx_t = cx + tri_center_radius*np.cos(a)
        cy_t = cy + tri_center_radius*np.sin(a)

        # triangle (remplissage = bit)
        tri = RegularPolygon((cx_t, cy_t), numVertices=3, radius=triangle_radius, orientation=orientation,
                             facecolor=color if bit == "1" else 'none',
                             edgecolor=color, linewidth=1.2, zorder=2)
        ax.add_patch(tri)

        # base courbée
        if r_tri_for_base_arc > 1e-6:
            base_span = 2.0 * math.asin(min(0.95, triangle_radius / r_tri_for_base_arc))
        else:
            base_span = np.deg2rad(18.0)
        start_deg = np.degrees(a - base_span/2.0)
        end_deg   = np.degrees(a + base_span/2.0)
        ax.add_patch(Arc((cx, cy), 2*r_tri_for_base_arc, 2*r_tri_for_base_arc,
                         angle=0.0, theta1=start_deg, theta2=end_deg,
                         edgecolor=color, linewidth=1.4, zorder=5))

        # cercle interne (inscrit) avec contour noir → tangent aux 3 côtés
        hole_r = triangle_radius * 0.5  # inradius = R/2 pour triangle équilatéral
        ax.add_patch(Circle((cx_t, cy_t), hole_r, facecolor="white", edgecolor="black", linewidth=1.0, zorder=3))

        # -------- INDICATEURS (REMPLACEMENT) --------
        # N (idx==0): concentration / ritual
        if idx == 0:
            if flags.get("concentration", False):
                ax.add_patch(Circle((cx_t, cy_t), triangle_radius * 0.18, facecolor="black", edgecolor="none", zorder=6))
            if flags.get("ritual", False):
                ring_r = (hole_r + triangle_radius * 0.18) / 2.0
                ax.add_patch(Circle((cx_t, cy_t), ring_r, facecolor="none", edgecolor="black", linewidth=1.2, zorder=6))

        # E (idx==1): material → carré inscrit, 1 sommet vers la base (direction a + π)
        if idx == 1 and flags.get("material", False):
            sq = RegularPolygon((cx_t, cy_t), numVertices=4, radius=hole_r,
                                orientation=(a + np.pi),
                                facecolor="black", edgecolor="none", zorder=6)
            ax.add_patch(sq)

        # S (idx==2): verbal (diamètre horizontal)
        if idx == 2 and flags.get("verbal", False):
            ax.add_patch(PathPatch(Path([(cx_t - hole_r, cy_t), (cx_t + hole_r, cy_t)], [Path.MOVETO, Path.LINETO]),
                                   edgecolor="black", linewidth=2.0, facecolor="none", zorder=6))

        # W (idx==3): somatic → triangle noir inscrit, pointe vers le bas
        if idx == 3 and flags.get("somatic", False):
            tri_small_r = hole_r * 0.85
            tri_small = RegularPolygon((cx_t, cy_t), numVertices=3, radius=tri_small_r,
                                       orientation=-np.pi/2.0,  # pointe vers le bas
                                       facecolor="black", edgecolor="none", zorder=6)
            ax.add_patch(tri_small)

    a_top = np.pi/2 + ang_off
    return (cx + tri_center_radius*np.cos(a_top), cy + tri_center_radius*np.sin(a_top))

# ---------- Texte courbe horaire ----------
def _get_noto_runic_fontprops(style: dict | None = None):
    """
    Essaie d'utiliser la police 'Noto Sans Runic'.
    - Si non installée, warning et fallback à la police par défaut (None).
    - Si style['tag_font_path'] est fourni, on l'utilise en priorité.
    """
    if style is None:
        style = {}
    font_path = style.get("tag_font_path")
    if isinstance(font_path, str) and os.path.exists(font_path):
        try:
            return FontProperties(fname=font_path)
        except Exception as e:
            logging.warning(f"Police custom '{font_path}' illisible: {e}")

    try:
        _ = findfont(FontProperties(family="Noto Sans Runic"))
        return FontProperties(family="Noto Sans Runic")
    except Exception:
        logging.warning("Police 'Noto Sans Runic' introuvable. Utilisation de la police par défaut.")
        return None

def _draw_curved_text(ax, center, r_text, text, center_angle, arc_span, base_fontsize,
                      transform_fn=None, fontprops=None):
    if not text: return
    cx, cy = center

    # transform optionnel
    if transform_fn is not None:
        try:
            text = transform_fn(text)
        except Exception as e:
            logging.warning(f"Transform fantasy échoué: {e}")

    fontsize = max(6, min(48, base_fontsize))
    chars = list(str(text)); n = len(chars)
    if n == 0: return
    step = arc_span / (n - 1) if n > 1 else 0
    start_angle = center_angle + arc_span/2.0
    for i, ch in enumerate(chars):
        a = start_angle - i * step  # horaire
        x = cx + r_text * np.cos(a); y = cy + r_text * np.sin(a)
        rot_deg = np.degrees(a - np.pi/2.0)
        ax.text(x, y, ch, ha='center', va='center', fontsize=fontsize,
                rotation=rot_deg, rotation_mode='anchor',
                zorder=60, clip_on=False,
                fontproperties=fontprops)
_RUNIC_MAP = {
    'a':'ᚨ','b':'ᛒ','c':'ᚲ','d':'ᛞ','e':'ᛖ','f':'ᚠ','g':'ᚷ','h':'ᚺ',
    'i':'ᛁ','j':'ᛃ','k':'ᚴ','l':'ᛚ','m':'ᛗ','n':'ᚾ','o':'ᛟ','p':'ᛔ',
    'q':'ᛩ','r':'ᚱ','s':'ᛊ','t':'ᛏ','u':'ᚢ','v':'ᚡ','w':'ᚹ','x':'ᛪ',
    'y':'ᚤ','z':'ᛉ'
}
def _to_runic(text: str) -> str:
    out = []
    for ch in str(text):
        low = ch.lower()
        out.append(_RUNIC_MAP.get(low, ch))
    return "".join(out)
def draw_tag_text_zones(ax, center, r_tri, r_outer, angle_offset_deg: float, tag_texts: list,
                        triangle_radius: float, auto_adjust_triangles: bool,
                        style: dict = None):
    """
    tag_texts : [tag, tag2, tag3, tag4] (horaire). On mappe d'abord via TAG_DISPLAY_MAP
    (tag -> tag_name si dispo), puis on convertit en runes et on rend avec Noto Sans Runic.
    """
    if not tag_texts or len(tag_texts) == 0:
        return

    # répéter pour 4 zones si besoin
    non_empty = [t for t in tag_texts if str(t or "").strip()]
    if len(tag_texts) < 4:
        tag_texts = _repeat_to_length(non_empty, 4) if non_empty else ["", "", "", ""]
    else:
        tag_texts = tag_texts[:4]

    # 1) mapping tag -> tag_name (si dispo), sinon garde la valeur brute
    tag_texts_mapped = [_display_text_for_tag(t) for t in tag_texts]

    # 2) conversion runique (latin -> runes) au moment d'écrire
    tag_texts_runes = [_to_runic(t) if t else "" for t in tag_texts_mapped]

    # 3) police Noto Sans Runic (ou fallback)
    fontprops = _get_noto_runic_fontprops(style)

    cx, cy = center
    off = np.deg2rad(angle_offset_deg)

    # rayon d'écriture entre r_tri et r_outer
    r_text = (2*r_tri + r_outer) / 3.0
    gap = max(0.02, (r_outer - r_tri))
    base_fontsize = 32.0 * gap
    scale = 1.0
    if style:
        try:
            scale = float(style.get("tag_font_scale", 1.0))
        except Exception:
            scale = 1.0
    base_fontsize *= max(0.2, min(5.0, scale))
    # éviter chevauchement des triangles
    margin = np.arctan((triangle_radius * 1.05) / max(1e-6, r_text)) + np.deg2rad(3.0)
    arc_span = np.deg2rad(90.0) - 2.0 * margin
    arc_span = float(np.clip(arc_span, np.deg2rad(20.0), np.deg2rad(90.0)))

    # centres d’arcs (NE, SE, SO, NO) = décalés de 45°
    centers = [np.pi/4, -np.pi/4, -3*np.pi/4, 3*np.pi/4]

    # rendu char-par-char sur courbe (runes)
    for ca, text in zip(centers, tag_texts_runes):
        if not text:
            continue
        _draw_curved_text(
            ax, center, r_text, text,
            ca + off, arc_span, base_fontsize,
            transform_fn=None,         # déjà converti en runes
            fontprops=fontprops        # police Noto Sans Runic (ou fichier via style["tag_font_path"])
        )

# ---------------- Helpers : image du type ----------------
def _find_type_image_array(type_value: str):
    """
    Cherche une image dans 'Type_figures/' correspondant à la valeur de 'type'.
    Essais (extensions png/jpg/jpeg/bmp) :
      - {type_value}
      - {type_value.lower()}
      - {type_value.replace(' ', '_')}
      - {type_value.lower().replace(' ', '_')}
    """
    if not type_value:
        return None
    base = str(type_value).strip()
    if not base:
        return None
    candidates = [base, base.lower(), base.replace(" ", "_"), base.lower().replace(" ", "_")]
    exts = [".png", ".jpg", ".jpeg", ".bmp"]
    for cand in candidates:
        for ext in exts:
            path = os.path.join("Type_figures", f"{cand}{ext}")
            if os.path.exists(path):
                try:
                    return mpimg.imread(path)
                except Exception as e:
                    logging.warning(f"Type image illisible '{path}': {e}")
    return None

def _find_level_image_array(bit: int):
    """
    Cherche une image dans 'level_figures/' nommée '0' ou '1' avec ext png/jpg/jpeg/bmp.
    Mise en cache dans _LEVEL_IMG.
    """
    bit = 1 if bit else 0
    if _LEVEL_IMG.get(bit) is not None:
        return _LEVEL_IMG[bit]
    base = str(bit)
    exts = [".png", ".jpg", ".jpeg", ".bmp"]
    for ext in exts:
        path = os.path.join("level_figures", base + ext)
        if os.path.exists(path):
            try:
                arr = mpimg.imread(path)
                _LEVEL_IMG[bit] = arr
                return arr
            except Exception as e:
                logging.warning(f"Level image illisible '{path}': {e}")
    _LEVEL_IMG[bit] = None
    return None

# ---------------- Rendu global ----------------
def generate_signature_spell(spell, img_size=500, **kwargs):
    """
    kwargs :
      - point_image_path: str | None        (points principaux)
      - style: dict (voir app) ; supporte "force_all_black": bool
    Retourne (fig, ax).
    """
    # --- Images Points principaux ---
    global _POINT_IMAGE_ARRAY, _MID_POINT_IMAGES
    _POINT_IMAGE_ARRAY = None
    _MID_POINT_IMAGES = [None, None, None]
    _LEVEL_IMG = {0: None, 1: None}

    pip = kwargs.get("point_image_path")
    if pip and isinstance(pip, str) and os.path.exists(pip):
        try: _POINT_IMAGE_ARRAY = mpimg.imread(pip)
        except Exception as e:
            logging.warning(f"Image points '{pip}' illisible: {e}")

    # --- Style ---
    style = kwargs.get("style", {}) or {}
    force_all_black = bool(style.get("force_all_black", False))

    point_radius    = float(style.get("point_radius", POINT_RADIUS))
    triangle_radius = float(style.get("triangle_radius", TRIANGLE_RADIUS))
    angle_offset    = float(style.get("triangle_angle_offset_deg", 0.0))
    lines_are_arcs  = bool(style.get("lines_are_arcs", True))
    circles_lw      = float(style.get("circles_linewidth", 1.5))
    auto_adjust_triangles = bool(style.get("auto_adjust_triangles", False))
    auto_tri_touch_base   = bool(style.get("auto_tri_touch_base", False))
    auto_adjust_circles   = bool(style.get("auto_adjust_circles", False))

    diam_points = style.get("diam_points")
    diam_tri    = style.get("diam_tri_base")
    diam_outer  = style.get("diam_outer")
    diam_lines  = style.get("diam_lines")

    # Flags pour dessins dans triangles
    flags = {
        "concentration": _bool(spell, "concentration"),
        "ritual": _bool(spell, "ritual"),
        "material": _bool(spell, "material"),
        "verbal": _bool(spell, "verbal"),
        "somatic": _bool(spell, "somatic"),
    }

    # Layout
    n_groups = len(groups)
    gap = 4.0
    centers = [((i - (n_groups - 1) / 2) * gap, 1.0) for i in range(n_groups)]

    fig, ax = plt.subplots(figsize=(max(1, n_groups) * 6, 6))
    ax.axis('off'); ax.set_aspect('equal'); ax.set_xlim(-6, 6); ax.set_ylim(-6, 6)

    # ---------- (Ancienne) Image du 'type' pour points intercalés ----------
    # Gardée pour compat mais non utilisée désormais (on passe par la séquence type/type1..type11)
    type_raw = str(spell.get("type", "")).strip()
    type_img = _find_type_image_array(type_raw)
    if type_img is not None:
        _MID_POINT_IMAGES = [type_img, type_img, type_img]
    else:
        _MID_POINT_IMAGES = [None, None, None]

    for i, group in enumerate(groups):
        if not group: continue

        num_bits   = max(required_bits.get(attr, 1) for attr in group)
        k_max      = max(0, len(group) - 2)
        num_points = num_bits + k_max
        if num_points <= 0: continue

        base_radius_def     = 0.8 + 0.05 * num_points
        tri_base_radius_def = base_radius_def + TRIANGLE_OFFSET
        outer_radius_def    = tri_base_radius_def + TRIANGLE_RADIUS
        lines_radius_def    = base_radius_def + TRIANGLE_OFFSET*0.5

        r_points = (float(diam_points)/2.0) if (diam_points not in (None, "")) else base_radius_def
        r_tri    = (float(diam_tri)/2.0)    if (diam_tri    not in (None, "")) else tri_base_radius_def
        r_outer  = (float(diam_outer)/2.0)  if (diam_outer  not in (None, "")) else outer_radius_def
        r_lines  = (float(diam_lines)/2.0)  if (diam_lines  not in (None, "")) else lines_radius_def

        if auto_adjust_circles:
            r_tri   = r_points + point_radius
            r_lines = max(0.05, r_points - point_radius)

        center = centers[i]
        angles = compute_angles(num_points)
        circle_points = points_on_circle(center, r_points, angles)

        # cercles visibles (déjà noirs)
        ax.add_patch(Circle(center, r_tri,   fill=False, edgecolor="black", linewidth=circles_lw, zorder=1))
        ax.add_patch(Circle(center, r_outer, fill=False, edgecolor="black", linewidth=circles_lw, zorder=1))
        ax.add_patch(Circle(center, r_lines, fill=False, edgecolor="black", linewidth=circles_lw, zorder=1))

        # >>> tags par zone (tag, tag2, tag3, tag4) avec répétition <<
        tag_texts = _collect_tag_texts_for_spell(spell)

        bin_str, info = encode_group(spell, group)

        # angles par point pour rotation d'image (tangente horaire)
        point_angles = angles[:]

        for (attr, start0, width, index_in_group) in info:
            # on ne représente plus 'tag' ici NI 'type' (type = points intercalés, tag = zones)
            if attr in ("tag", "type"):
                continue

            base_color = attribute_colors.get(attr, "black")
            attr_color = "black" if force_all_black else base_color

            val_key    = _norm_value(attr, spell.get(attr, "")) 
            idx_val    = mappings.get(attr, {}).get(val_key, 0)
            bin_local  = format(idx_val, f"0{width}b")[::-1]

            if index_in_group == 0:
                # Points principaux (images pivotées)
                draw_first_attribute(bin_local, 0, width, attr, attr_color, circle_points, ax,
                                     point_radius=POINT_RADIUS if style.get("point_radius") is None else style.get("point_radius"),
                                     point_angles=point_angles)

                # --------- Points intercalés = séquence types (avec 'nan' gérée comme vide) ---------
                n = len(angles)
                if n > 0:
                    # demi-angles entre 2 points principaux
                    mid_angles = []
                    for ii in range(n):
                        a0 = angles[ii]; a1 = angles[(ii+1) % n]
                        v0 = np.array([np.cos(a0), np.sin(a0)])
                        v1 = np.array([np.cos(a1), np.sin(a1)])
                        vm = v0 + v1
                        am = np.arctan2(vm[1], vm[0]) if not np.allclose(vm, 0) else (a0 + a1) / 2.0
                        mid_angles.append(am)
                    mid_points_xy = points_on_circle(center, r_points, mid_angles)
                    inter_points = [(x, y, th) for (x, y), th in zip(mid_points_xy, mid_angles)]

                    # récupère types non vides, puis répète pour couvrir tout le tour
                    types_raw_list = _collect_types_for_spell(spell)  # lit: type, type1..type11
                    if not types_raw_list:
                        types_raw_list = ["force"]  # fallback neutre
                    types_seq = _repeat_to_length(types_raw_list, len(inter_points))

                    pr = float(style.get("point_radius", POINT_RADIUS))
                    _draw_type_points(ax, inter_points, types_seq,
                                      assets_dir="Type_figures",
                                      point_radius=pr,
                                      force_all_black=force_all_black)

            elif index_in_group == len(group) - 1:
                # Triangles (indicateurs)
                if auto_tri_touch_base:
                    tri_center_radius = r_tri + triangle_radius * 0.5  # apothem = R/2
                elif auto_adjust_triangles:
                    tri_center_radius = (r_outer - triangle_radius)
                else:
                    tri_center_radius = r_tri

                bits_for_tri = list(bin_local)
                if len(bits_for_tri) < 4: bits_for_tri = (bits_for_tri * (4 // max(1, len(bits_for_tri)) + 1))[:4]
                else:                     bits_for_tri = bits_for_tri[:4]
                bits_for_tri = "".join(bits_for_tri)

                draw_four_triangles(
                    ax, bits_for_tri, attr_color, center,
                    tri_center_radius=tri_center_radius,
                    triangle_radius=triangle_radius,
                    angle_offset_deg=angle_offset,
                    r_tri_for_base_arc=r_tri,
                    flags=flags
                )

            else:
                # Traits (extrémités sur r_lines), rotation de départ progressive
                trait_rank = index_in_group - 1
                nA = len(angles)
                start_offset = (trait_rank % nA) if nA > 0 else 0
                draw_intermediate_attribute(bin_local, 0, width, index_in_group,
                                            k_limit=9999,
                                            attr=attr, attr_color=attr_color,
                                            angles=angles, center=center, ax=ax,
                                            lines_radius=r_lines,
                                            lines_are_arcs=lines_are_arcs,
                                            stroke_width=1.8,
                                            start_offset=start_offset)

        # Texte courbé pour tags : 4 zones avec répétition des valeurs non vides
        if tag_texts and any(tag_texts):
            draw_tag_text_zones(
                ax, center, r_tri, r_outer, angle_offset, tag_texts,
                triangle_radius=triangle_radius,
                auto_adjust_triangles=auto_adjust_triangles,
                style=style  # <-- pour la police Noto Sans Runic
            )

    return fig, ax

# ---------------- API simple pour l’app ----------------
def load_spells_df(path=None):
    p = path or spells_csv
    if not os.path.exists(p): return pd.DataFrame()
    try:
        return pd.read_csv(p, sep=";", engine="python", encoding="utf-8-sig")
    except Exception as e:
        logging.error(f"Erreur lecture {p}: {e}")
        return pd.DataFrame()

def load_attributes_df(path=None):
    p = path or attributes_csv
    if not os.path.exists(p): return pd.DataFrame()
    try:
        return pd.read_csv(p, sep=";", engine="python", encoding="utf-8-sig")
    except Exception as e:
        logging.error(f"Erreur lecture {p}: {e}")
        return pd.DataFrame()

__all__ = [
    "attributes_to_encode", "concentration_attr", "mappings",
    "required_bits", "attribute_colors", "groups",
    "generate_signature_spell",
    "load_spells_df", "load_attributes_df",
    "spells_csv", "attributes_csv",
    "TRIANGLE_OFFSET", "TRIANGLE_RADIUS", "POINT_RADIUS"
]
