import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import CheckButtons, Button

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

# Fonction pour relier les points selon les options
def relier_points(options):
    global lines
    ax.set_aspect('equal', adjustable='box')
    ax.plot(x, y, 'bo')  # Redessiner les points en bleu

    # Effacer les anciennes lignes
    for line in lines:
        line.remove()
    lines.clear()  # Réinitialiser la liste des lignes

    # Si l'option "Relier tous les points entre eux" est cochée
    if 'Relier tous les points entre eux' in options:
        for i in range(n):
            for j in range(i + 1, n):
                line, = ax.plot([x[i], x[j]], [y[i], y[j]], 'r-', alpha=0.5)  # Lignes rouges
                lines.append(line)

    # Si l'option "Relier les voisins" est cochée
    if 'Relier les voisins' in options:
        for i in range(n):
            line, = ax.plot([x[i], x[(i + 1) % n]], [y[i], y[(i + 1) % n]], 'g-', alpha=0.5)  # Lignes vertes
            lines.append(line)

    # Si l'option "Relier chaque point à un autre spécifique" est cochée
    if 'Relier chaque point à un autre spécifique' in options:
        for i in range(n):
            line, = ax.plot([x[i], x[(i + 2) % n]], [y[i], y[(i + 2) % n]], 'b--', alpha=0.7)  # Lignes bleues en tirets
            lines.append(line)

    plt.draw()

# Fonction pour réinitialiser le graphique et les cases à cocher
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
    
    # Réinitialiser les cases à cocher (décocher toutes les options)
    for i in range(len(visibility)):
        check.set_active(i, False)  # Désactive chaque case à cocher individuellement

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

# Ajouter des cases à cocher pour relier les points
rax = plt.axes([0.05, 0.5, 0.15, 0.3])  # Position des cases à cocher
labels = ['Relier tous les points entre eux', 'Relier les voisins', 'Relier chaque point à un autre spécifique']
visibility = [False, False, False]  # Initialement, aucune option n'est cochée
check = CheckButtons(rax, labels, visibility)

# Fonction pour gérer l'événement des cases à cocher
def on_checkbox_change(label):
    # Récupérer les options actuellement cochées
    selected_options = [label for label, state in zip(labels, check.get_status()) if state]
    # Relier les points en fonction des options cochées
    relier_points(selected_options)

# Connecter les cases à cocher et les événements de clic
check.on_clicked(on_checkbox_change)
fig.canvas.mpl_connect('button_press_event', on_click)

# Titre et affichage
plt.title("Options pour relier les points")
plt.grid(True)

# Afficher le graphique
plt.show()
