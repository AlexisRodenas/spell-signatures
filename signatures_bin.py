import numpy as np
import matplotlib.pyplot as plt

# ---------------------------
# Configuration du cercle
# ---------------------------
n_points = 12
radius = 1

# Calcul des angles pour 12 points :
# Point 0 est en haut (angle = 90° en radians = pi/2) et on descend dans le sens horaire.
angles = [np.pi/2 - (2 * np.pi / n_points) * i for i in range(n_points)]
# Coordonnées des points sur le cercle
points = [(radius * np.cos(a), radius * np.sin(a)) for a in angles]

# ---------------------------
# Mappings pour les attributs
# ---------------------------
# Pour level, on suppose que les valeurs sont numériques : 0, 1, 2
level_mapping = {0: "00", 1: "01", 2: "10"}
# Pour school, on définit les valeurs selon l'exemple
school_mapping = {"Abjuration": "01", "Conjuration": "10", "Evocation": "11"}
# Pour range, on définit les valeurs
range_mapping = {"Self": "01", "Touch": "10", "60 Feet": "11"}

# Indice "k" pour chaque attribut
k_values = {"level": 0, "school": 1, "range": 2}

# ---------------------------
# Exemple de sort
# ---------------------------
# Tu peux modifier ces valeurs pour tester d'autres sorts
sort = {
    "spell_name": "Exemple_Spell",
    "level": 0,            # Pour level, 1 (donc selon notre mapping "01")
    "school": "Conjuration",  # Pour school, "Conjuration" correspond à "10"
    "range": "Touch"       # Pour range, "Touch" correspond à "10"
}

# ---------------------------
# Fonction de tracé pour un attribut
# ---------------------------
def draw_attribute(ax, attr_name, bin_str, k):
    """
    Pour un attribut donné, parcourt la chaîne binaire (bin_str).
    Pour chaque bit (index n) égal à '1', trace un trait reliant le point n
    au point (n + 1 + k) mod 12.
    Les bits à 0 sont calculés mais ne sont pas tracés.
    """
    for n, bit in enumerate(bin_str):
        if bit == "1":
            start_idx = n % n_points
            end_idx = (n + 1 + k) % n_points
            x_start, y_start = points[start_idx]
            x_end, y_end = points[end_idx]
            ax.plot([x_start, x_end], [y_start, y_end], 'k-', linewidth=2)
        # Optionnel : tracer une ligne discrète pour les 0 (non tracé ici)
        # else:
        #     start_idx = n % n_points
        #     end_idx = (n + 1 + k) % n_points
        #     x_start, y_start = points[start_idx]
        #     x_end, y_end = points[end_idx]
        #     ax.plot([x_start, x_end], [y_start, y_end], 'k--', linewidth=1, alpha=0.3)

# ---------------------------
# Fonction pour générer la signature graphique d'un sort
# ---------------------------
def generate_signature(sort):
    fig, ax = plt.subplots(figsize=(6,6))
    ax.set_aspect('equal')
    ax.axis('off')
    
    # Tracer le cercle et les points numérotés
    circle = plt.Circle((0,0), radius, color='gray', fill=False, linestyle='dotted')
    ax.add_artist(circle)
    for idx, (x, y) in enumerate(points):
        ax.plot(x, y, 'ko')  # points noirs
        ax.text(x*1.1, y*1.1, str(idx), fontsize=9, ha='center', va='center')
    
    # Pour chaque attribut, récupérer la valeur, convertir en binaire via le mapping,
    # et tracer selon la règle : pour chaque bit à 1, tracer un trait reliant [point n, point n+1+k].
    
    # Traitement de "level"
    level_val = sort.get("level", 0)
    bin_level = level_mapping.get(level_val, "00")
    draw_attribute(ax, "level", bin_level, k_values["level"])
    
    # Traitement de "school"
    school_val = sort.get("school", "none")
    bin_school = school_mapping.get(school_val, "00")
    draw_attribute(ax, "school", bin_school, k_values["school"])
    
    # Traitement de "range"
    range_val = sort.get("range", "none")
    bin_range = range_mapping.get(range_val, "00")
    draw_attribute(ax, "range", bin_range, k_values["range"])
    
    # Afficher le nom du sort
    ax.set_title(sort.get("spell_name", "unknown"))
    return fig, ax

# ---------------------------
# Générer et afficher la signature du sort d'exemple
# ---------------------------
fig, ax = generate_signature(sort)
plt.show()
