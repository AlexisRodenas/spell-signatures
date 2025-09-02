import numpy as np
import matplotlib.pyplot as plt

# Nombre de points
n = 13  # Vous pouvez changer le nombre de points

# Rayon du cercle
r = 1

# Calcul des coordonnées des points sur le cercle
angles = np.linspace(0, 2 * np.pi, n, endpoint=False)
x = r * np.cos(angles)
y = r * np.sin(angles)

# Tracer le cercle
plt.figure(figsize=(6,6))
plt.plot(x, y, 'bo')  # Points en bleu

# Option 1 : Relier tous les points entre eux
for i in range(n):
    for j in range(i+1, n):
        plt.plot([x[i], x[j]], [y[i], y[j]], 'r-', alpha=0.5)  # Lignes rouges

# Relier seulement deux points (par exemple, le premier et le cinquième)
i, j = 0, 2  # Relier le premier point (i=0) et le cinquième point (j=4)
plt.plot([x[i], x[j]], [y[i], y[j]], 'r-', linewidth=2)  # Ligne rouge

# Affichage
plt.gca().set_aspect('equal', adjustable='box')
plt.title("Points reliés en cercle")
plt.grid(True)
plt.show()
