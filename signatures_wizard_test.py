import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import RegularPolygon

# Paramètres de test
num_points = 12
radius = 1.0
offset = 5         # Supposons que cet attribut occupe les positions 5 à 8
width = 4
# Exemple de chaîne binaire pour cet attribut (après inversion) – par exemple "1010"
bin_str = "1010"  

def compute_circle_points(num_points, radius):
    angles = [np.pi/2 - (2*np.pi/num_points)*i for i in range(num_points)]
    return [(radius * np.cos(a), radius * np.sin(a)) for a in angles]

pts = compute_circle_points(num_points, radius)
center = (0, 0)
circle_points = [(x + center[0], y + center[1]) for (x, y) in pts]

fig, ax = plt.subplots(figsize=(4, 4))
ax.set_aspect('equal')
ax.set_xlim(-1.5, 1.5)
ax.set_ylim(-1.5, 1.5)
ax.add_artist(plt.Circle(center, radius, color='gray', fill=False, linestyle='dotted', linewidth=1.5))
for (x, y) in circle_points:
    ax.plot(x, y, marker='o', markersize=6, markerfacecolor='none', markeredgecolor='black')

print("Segment binaire (positions offset à offset+width) :", bin_str)
print("Offset :", offset, "Width :", width)

# Pour chaque position du cercle, dessiner un triangle au-dessus du point
# Ici, on fixe le radius du triangle à 0.15 pour qu'il ait la même taille que le marqueur.
for pos in range(num_points):
    if offset <= pos < offset + width:
        bit = bin_str[pos - offset]
    else:
        bit = "0"
    x_pt, y_pt = circle_points[pos]
    angle = np.arctan2(y_pt - center[1], x_pt - center[0])
    orientation = angle - np.pi/2
    d = 0.3  # décalage pour placer le triangle au-dessus du point
    tri_center = (x_pt + d * np.cos(angle), y_pt + d * np.sin(angle))
    facecolor = 'blue' if bit == "1" else 'none'
    tri = RegularPolygon(tri_center, numVertices=3, radius=0.15, orientation=orientation,
                          facecolor=facecolor, edgecolor='blue')
    ax.add_patch(tri)
    ax.text(x_pt, y_pt, f"{bit}", fontsize=8, ha='center', va='center', color='red')

plt.show()
