"""Exact icosahedron geometry and hidden-edge orthographic projections."""

from __future__ import annotations

from dataclasses import dataclass
import itertools
import math


Vector3 = tuple[float, float, float]
Vector2 = tuple[float, float]


def _add(a: Vector3, b: Vector3) -> Vector3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: Vector3, b: Vector3) -> Vector3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _scale(a: Vector3, factor: float) -> Vector3:
    return (a[0] * factor, a[1] * factor, a[2] * factor)


def _dot(a: Vector3, b: Vector3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vector3, b: Vector3) -> Vector3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a: Vector3) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a: Vector3) -> Vector3:
    length = _norm(a)
    if length <= 1e-12:
        raise ValueError("Zero-length direction")
    return _scale(a, 1.0 / length)


PHI = (1.0 + math.sqrt(5.0)) / 2.0
VERTICES: tuple[Vector3, ...] = (
    (0.0, -1.0, -PHI),
    (0.0, -1.0, PHI),
    (0.0, 1.0, -PHI),
    (0.0, 1.0, PHI),
    (-1.0, -PHI, 0.0),
    (-1.0, PHI, 0.0),
    (1.0, -PHI, 0.0),
    (1.0, PHI, 0.0),
    (-PHI, 0.0, -1.0),
    (-PHI, 0.0, 1.0),
    (PHI, 0.0, -1.0),
    (PHI, 0.0, 1.0),
)
VERTEX_NAMES = tuple(chr(ord("A") + index) for index in range(len(VERTICES)))


def _convex_faces() -> tuple[tuple[int, int, int], ...]:
    faces: list[tuple[int, int, int]] = []
    epsilon = 1e-8
    for i, j, k in itertools.combinations(range(len(VERTICES)), 3):
        a, b, c = VERTICES[i], VERTICES[j], VERTICES[k]
        normal = _cross(_sub(b, a), _sub(c, a))
        if _norm(normal) <= epsilon:
            continue
        distances = [_dot(normal, _sub(point, a)) for point in VERTICES]
        if not (all(distance <= epsilon for distance in distances) or
                all(distance >= -epsilon for distance in distances)):
            continue
        centroid = _scale(_add(_add(a, b), c), 1.0 / 3.0)
        if _dot(normal, centroid) < 0.0:
            j, k = k, j
        faces.append((i, j, k))
    return tuple(faces)


FACES = _convex_faces()
EDGES = tuple(sorted({
    tuple(sorted((face[index], face[(index + 1) % 3])))
    for face in FACES
    for index in range(3)
}))


def _face_normal(face: tuple[int, int, int]) -> Vector3:
    a, b, c = (VERTICES[index] for index in face)
    return _unit(_cross(_sub(b, a), _sub(c, a)))


@dataclass(frozen=True)
class ProjectionFrame:
    horizontal: Vector3
    vertical: Vector3
    camera: Vector3


@dataclass(frozen=True)
class D20Projection:
    points: tuple[Vector2, ...]
    depths: tuple[float, ...]
    visible_faces: tuple[tuple[int, int, int], ...]
    visible_edges: tuple[tuple[int, int], ...]
    visible_vertices: tuple[int, ...]
    support_vertices: tuple[int, ...]
    frame: ProjectionFrame


def _vertex_support_frame() -> tuple[ProjectionFrame, tuple[int, ...]]:
    support_index = 0
    support = VERTICES[support_index]
    upward = _scale(_unit(support), -1.0)
    neighbours = sorted(
        other if first == support_index else first
        for first, other in EDGES
        if support_index in (first, other)
    )
    guide = VERTICES[neighbours[0]]
    camera_component = _sub(guide, _scale(upward, _dot(guide, upward)))
    preliminary_camera = _unit(camera_component)
    preliminary_horizontal = _unit(_cross(upward, preliminary_camera))

    # Select the face nearest the projected centre inside the same mirror plane,
    # then look directly at its centroid so the central triangle is truly centred.
    central_face = min(
        (face for face in FACES if support_index not in face),
        key=lambda face: (
            abs(_dot(
                _scale(_add(_add(VERTICES[face[0]], VERTICES[face[1]]), VERTICES[face[2]]), 1.0 / 3.0),
                preliminary_horizontal,
            )),
            abs(_dot(
                _scale(_add(_add(VERTICES[face[0]], VERTICES[face[1]]), VERTICES[face[2]]), 1.0 / 3.0),
                upward,
            )),
        ),
    )
    central_centroid = _scale(
        _add(
            _add(VERTICES[central_face[0]], VERTICES[central_face[1]]),
            VERTICES[central_face[2]],
        ),
        1.0 / 3.0,
    )
    camera = _unit(central_centroid)
    vertical = _unit(_sub(upward, _scale(camera, _dot(upward, camera))))
    horizontal = _unit(_cross(vertical, camera))
    return ProjectionFrame(horizontal, vertical, camera), (support_index,)


def _edge_support_frame() -> tuple[ProjectionFrame, tuple[int, ...]]:
    edge = min(EDGES)
    a, b = (VERTICES[index] for index in edge)
    horizontal = _unit(_sub(b, a))
    midpoint = _scale(_add(a, b), 0.5)
    vertical = _scale(_unit(midpoint), -1.0)
    camera = _unit(_cross(horizontal, vertical))
    return ProjectionFrame(horizontal, vertical, camera), edge


def project_d20(mode: str = "face") -> D20Projection:
    if str(mode).casefold() == "edge":
        frame, support = _edge_support_frame()
    else:
        frame, support = _vertex_support_frame()

    points = tuple(
        (_dot(vertex, frame.horizontal), _dot(vertex, frame.vertical))
        for vertex in VERTICES
    )
    depths = tuple(_dot(vertex, frame.camera) for vertex in VERTICES)
    visible_faces = tuple(
        face for face in FACES
        if _dot(_face_normal(face), frame.camera) > 1e-9
    )
    visible_edge_set = {
        tuple(sorted((face[index], face[(index + 1) % 3])))
        for face in visible_faces
        for index in range(3)
    }
    visible_edges = tuple(sorted(visible_edge_set))
    visible_vertices = tuple(sorted({vertex for edge in visible_edges for vertex in edge}))
    return D20Projection(
        points=points,
        depths=depths,
        visible_faces=visible_faces,
        visible_edges=visible_edges,
        visible_vertices=visible_vertices,
        support_vertices=tuple(support),
        frame=frame,
    )


def axial_symmetry_error(projection: D20Projection) -> float:
    points = [projection.points[index] for index in projection.visible_vertices]
    if not points:
        return 0.0
    worst = 0.0
    for x, y in points:
        nearest = min(math.hypot(other_x + x, other_y - y) for other_x, other_y in points)
        worst = max(worst, nearest)
    return worst
