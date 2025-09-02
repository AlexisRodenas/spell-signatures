import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Button

# Nombre de points
n = 8
r = 1

# Calcul des coordonnées des points sur le cercle
angles = np.linspace(0, 2 * np.pi, n, endpoint=False)
x = r * np.cos(angles)
y = r * np.sin(angles)

# Variables globales
fig, ax = plt.subplots(figsize=(6, 6))
ax.set_aspect('equal', adjustable='box')
ax.plot(x, y, 'bo')  # Points en bleu

# Liste pour stocker les lignes tracées
lines = []
# Liste pour stocker les points cliqués
points = []

# Fonction pour réinitialiser le graphique
def effacer(event):
    global lines, points
    # Effacer toutes les lignes précédemment tracées
    for line in lines:
        line.remove()
    lines.clear()  # Réinitialiser la liste des lignes
    points.clear()  # Réinitialiser la liste des points cliqués
    ax.cla()  # Clear all elements in axes
    ax.set_aspect('equal', adjustable='box')
    ax.plot(x, y, 'bo')  # Redessiner les points en bleu
    plt.draw()

# Fonction pour gérer les clics
def on_click(event):
    global points
    # Si on clique à l'intérieur de la figure
    if event.inaxes:
        # Récupère les coordonnées du clic
        clicked_x, clicked_y = event.xdata, event.ydata
        
        # Vérifie si le clic est proche d'un des points
        distance = np.sqrt((x - clicked_x)**2 + (y - clicked_y)**2)
        closest_point = np.argmin(distance)

        # Si un point a été sélectionné, on l'affiche en vert
        ax.plot(x[closest_point], y[closest_point], 'go', markersize=10)  # Marquer le point sélectionné en vert
        points.append(closest_point)
        
        # Si deux points ont été cliqués, on relie ces deux points
        if len(points) == 2:
            ax.plot([x[points[0]], x[points[1]]], [y[points[0]], y[points[1]]], 'r-', linewidth=2)  # Lignes rouges
            lines.append(ax.plot([x[points[0]], x[points[1]]], [y[points[0]], y[points[1]]], 'r-', linewidth=2)[0])  # Ajouter la ligne à la liste
            points.clear()  # Réinitialiser la liste des points cliqués
        
        plt.draw()

# Ajouter un bouton "Effacer"
ax_effacer = plt.axes([0.05, 0.05, 0.1, 0.075])  # Position du bouton Effacer
btn_effacer = Button(ax_effacer, 'Effacer', color='red', hovercolor='lightcoral')
btn_effacer.on_clicked(effacer)

# Connecter l'événement de clic
fig.canvas.mpl_connect('button_press_event', on_click)

# Titre et affichage
plt.title("Relier les points avec un clic")
plt.grid(True)

# Afficher le graphique
plt.show()
