import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os, math, hashlib, re

# ============================================================
# 1. Chargement et filtrage des données
# ============================================================
spells_csv = "spells.csv"
attributes_csv = "attributes_list.csv"

df_spells = pd.read_csv(spells_csv, sep=";")
df_spells = df_spells[df_spells["source"].isin(["Basic Rules", "Players Handbook"])]
df_attr = pd.read_csv(attributes_csv, sep=";")

# Liste des attributs à encoder
attributes_to_encode = ["level", "school", "range", "area", "attack", "type", "tag", "concentration", "duration"]

# ============================================================
# 2. Création des mappings et calcul du nombre minimal de bits
# ============================================================
mappings = {}
required_bits = {}

for attr in attributes_to_encode:
    vals = df_attr[attr].dropna().tolist()
    unique_vals = []
    for v in vals:
        if v != "" and v not in unique_vals:
            unique_vals.append(v)
    mappings[attr] = {val: idx for idx, val in enumerate(unique_vals)}
    n_vals = len(unique_vals)
    required_bits[attr] = max(1, math.ceil(math.log2(n_vals)) if n_vals > 0 else 1)

# ============================================================
# 3. Attribution des couleurs pour chaque attribut
# ============================================================
import matplotlib.cm as cm
import matplotlib.colors as mcolors

colors = list(mcolors.TABLEAU_COLORS.values())  # Palette de couleurs
attribute_colors = {attr: colors[i % len(colors)] for i, attr in enumerate(attributes_to_encode)}

# ============================================================
# 4. Regroupement des attributs par cercle
# ============================================================
max_points_per_circle = 20

groups = []
current_group = []
current_sum = 0
for attr in attributes_to_encode:
    bits_needed = required_bits[attr]
    if current_sum + bits_needed <= max_points_per_circle:
        current_group.append(attr)
        current_sum += bits_needed
    else:
        groups.append(current_group)
        current_group = [attr]
        current_sum = bits_needed
if current_group:
    groups.append(current_group)

print("Groupes d'attributs :")
for i, group in enumerate(groups):
    print(f"Groupe {i+1} : {group}")

# ============================================================
# 5. Fonctions d'encodage et de dessin
# ============================================================

def encode_group(spell, group):
    bin_str = ""
    info = []
    start = 0
    for offset, attr in enumerate(group):
        value = spell.get(attr, None)
        if pd.isna(value) or value == "":
            value = "none"
        idx_val = mappings[attr].get(value, 0)
        width = required_bits[attr]
        b_str = format(idx_val, f"0{width}b")
        bin_str += b_str
        info.append((attr, start, width, offset))
        start += width
    return bin_str, info

def compute_circle_points(num_points, radius):
    angles = [np.pi/2 - (2*np.pi/num_points)*i for i in range(num_points)]
    return [(radius * np.cos(a), radius * np.sin(a)) for a in angles]

def generate_signature_spell(spell):
    n_groups = len(groups)
    gap = 4  
    centers = [((i - (n_groups-1)/2)*gap, -2) for i in range(n_groups)]
    
    fig, ax = plt.subplots(figsize=(n_groups*3, 6))
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-6, 6)
    ax.set_ylim(-5, 4)
    
    spell_name = spell.get("spell_name", "unknown")
    ax.text(0, 3.5, spell_name, fontsize=20, ha='center')
    
    for i, group in enumerate(groups):
        bin_str, info = encode_group(spell, group)
        num_points = len(bin_str)
        if num_points == 0:
            continue
        radius = 0.8 + 0.05 * num_points
        pts = compute_circle_points(num_points, radius)
        center = centers[i]
        circle_points = [(x + center[0], y + center[1]) for (x, y) in pts]
        circle = plt.Circle(center, radius, color='gray', fill=False, linestyle='dotted', linewidth=1.5)
        ax.add_artist(circle)
        
        for idx, (x, y) in enumerate(circle_points):
            ax.plot(x, y, 'ko', markersize=6)
        
        for (attr, start, width, offset) in info:
            attr_color = attribute_colors[attr]
            for j in range(width):
                global_index = start + j
                if bin_str[global_index] == "1":
                    start_idx = global_index % num_points
                    end_idx = (start_idx + 1 + offset) % num_points
                    x_start, y_start = circle_points[start_idx]
                    x_end, y_end = circle_points[end_idx]
                    ax.plot([x_start, x_end], [y_start, y_end], color=attr_color, linewidth=2)
    
    return fig, ax

# ============================================================
# 6. Génération des signatures graphiques pour chaque sort
# ============================================================
output_dir_spells = "colored_signatures"
os.makedirs(output_dir_spells, exist_ok=True)

total_spells = len(df_spells)
for idx, row in df_spells.iterrows():
    spell = row.to_dict()
    fig, ax = generate_signature_spell(spell)
    filename = f"{output_dir_spells}/{spell.get('spell_name', 'unknown').replace(' ', '_').replace('/', '_')}.png"
    fig.savefig(filename, bbox_inches='tight', dpi=150)
    plt.close(fig)
    print(f"[{idx+1}/{total_spells}] Signature générée pour : {spell.get('spell_name', 'unknown')}")

# ============================================================
# 7. Génération des signatures graphiques pour chaque valeur unique
# ============================================================
def sanitize_filename(filename):
    return re.sub(r'[\\/*?:"<>|]', "_", filename)

output_dir_values = "colored_signature_values"
os.makedirs(output_dir_values, exist_ok=True)

# ============================================================
# 7. Génération des signatures graphiques pour chaque valeur unique
# ============================================================

def generate_single_attribute_signature(attr, val):
    """
    Génère la signature graphique pour une valeur unique d'un attribut.
    Les points autour du cercle seront ceux utilisés dans le groupe auquel appartient l'attribut.
    """
    # Chercher le groupe auquel appartient l'attribut
    group_found = None
    for group in groups:
        if attr in group:
            group_found = group
            break
    if group_found is None:
        group_found = [attr]  # Cas par défaut
    
    # Nombre total de points pour le cercle = somme des bits requis pour tous les attributs du groupe
    num_points = sum(required_bits[a] for a in group_found)
    # Calculer l'offset pour l'attribut dans ce groupe : somme des bits requis pour les attributs précédents
    offset = 0
    for a in group_found:
        if a == attr:
            break
        offset += required_bits[a]
        
    # Pour cet attribut, la largeur d'encodage fixe est :
    width = required_bits[attr]
    # Encoder la valeur en binaire sur cette largeur
    idx_val = mappings[attr].get(val, 0)
    bin_str = format(idx_val, f"0{width}b")
    
    # Utiliser le même nombre de points que dans le groupe
    # Choisir un rayon adapté (on peut utiliser une formule similaire à celle utilisée dans la génération des signatures pour les sorts)
    radius = 0.8 + 0.05 * num_points
    pts = compute_circle_points(num_points, radius)
    center = (0, 0)
    circle_points = [(x + center[0], y + center[1]) for (x, y) in pts]
    
    # Création de la figure
    fig, ax = plt.subplots(figsize=(4, 4))
    ax.axis('off')
    ax.set_aspect('equal')
    # Dessiner le cercle
    circle = plt.Circle(center, radius, color="gray", fill=False, linestyle='dotted', linewidth=1.5)
    ax.add_artist(circle)
    # Afficher les points
    for (x, y) in circle_points:
        ax.plot(x, y, 'ko', markersize=6)
    # Tracer les traits pour la valeur (seulement pour les bits à 1)
    attr_color = attribute_colors[attr]
    for j in range(width):
        if bin_str[j] == "1":
            # La position dans le cercle pour ce bit est décalée de l'offset
            start_idx = (offset + j) % num_points
            # On utilise le même offset pour la fin (comme dans la génération des signatures pour les sorts)
            end_idx = (start_idx + 1 + offset) % num_points
            x_start, y_start = circle_points[start_idx]
            x_end, y_end = circle_points[end_idx]
            ax.plot([x_start, x_end], [y_start, y_end], color=attr_color, linewidth=2)
    # Afficher le nom de l'attribut et la valeur en dessous
    ax.text(0, -radius - 0.4, f"{attr} = {val}", fontsize=12, ha='center')
    return fig, ax


# Création du dossier pour stocker les images des valeurs uniques
output_dir_values = "colored_signature_values"
os.makedirs(output_dir_values, exist_ok=True)

# Génération des images
for attr in attributes_to_encode:
    for val, idx_val in mappings[attr].items():
        fig, ax = generate_single_attribute_signature(attr, val)
        clean_val = sanitize_filename(str(val))
        filename = f"{output_dir_values}/{attr}_{clean_val}.png"
        fig.savefig(filename, bbox_inches='tight', dpi=150)
        plt.close(fig)
        print(f"✅ Signature générée pour {attr} = {val}")

# ============================================================
# 8. Vérification de l'unicité des signatures graphiques
# ============================================================
def compute_md5(filename):
    with open(filename, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()

all_files = []
for folder in [output_dir_spells, output_dir_values]:
    for root, dirs, files in os.walk(folder):
        for file in files:
            if file.endswith(".png"):
                all_files.append(os.path.join(root, file))

hashes = {}
duplicates = []
for file in all_files:
    h = compute_md5(file)
    if h in hashes:
        duplicates.append((file, hashes[h]))
    else:
        hashes[h] = file

if duplicates:
    print("⚠️ Des signatures identiques ont été trouvées :")
    for dup in duplicates:
        print(dup)
else:
    print("✅ Toutes les signatures graphiques sont uniques.")
