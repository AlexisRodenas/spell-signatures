import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import RegularPolygon

def compute_circle_points(n, radius=1.0):
    return [(np.cos(2*np.pi*i/n)*radius, np.sin(2*np.pi*i/n)*radius) for i in range(n)]

def draw_triangle_attribute(ax, bin_str, circle_points, center, color):
    triangle_centers = []
    d = 0.3
    for i, bit in enumerate(bin_str):
        x_pt, y_pt = circle_points[i]
        angle = np.arctan2(y_pt - center[1], x_pt - center[0])
        orientation = angle - np.pi/2
        tri_center = (x_pt + d * np.cos(angle), y_pt + d * np.sin(angle))
        triangle_centers.append((bit, tri_center))

        tri = RegularPolygon(tri_center, numVertices=3, radius=0.15,
                             orientation=orientation,
                             facecolor=color if bit == "1" else "none",
                             edgecolor=color)
        ax.add_patch(tri)
    return triangle_centers

def draw_concentration_circle(ax, triangle_centers):
    for bit, (x, y) in triangle_centers:
        if bit == "1":
            circle = plt.Circle((x, y), radius=0.25, edgecolor='red',
                                facecolor='none', linewidth=2)
            ax.add_patch(circle)

def test_draw(concentration="True"):
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.set_aspect('equal')
    ax.axis('off')

    center = (0, 0)
    n_points = 8
    bin_str = "01000000"  # Triangle en position 1
    circle_points = compute_circle_points(n_points, radius=1.0)

    triangle_centers = draw_triangle_attribute(ax, bin_str, circle_points, center, "blue")

    if concentration == "True":
        draw_concentration_circle(ax, triangle_centers)

    plt.show()

test_draw("True")  # Change to "False" to test sans cercle
