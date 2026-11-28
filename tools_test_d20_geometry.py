import unittest

import d20_geometry as d20


class D20GeometryTests(unittest.TestCase):
    def test_icosahedron_topology(self):
        self.assertEqual(12, len(d20.VERTICES))
        self.assertEqual(20, len(d20.FACES))
        self.assertEqual(30, len(d20.EDGES))
        self.assertEqual(12, len(set(d20.VERTEX_NAMES)))

    def test_vertex_support_is_unique_lowest_and_symmetric(self):
        projection = d20.project_d20("vertex")
        self.assertEqual(1, len(projection.support_vertices))
        support_y = [projection.points[index][1] for index in projection.support_vertices]
        self.assertAlmostEqual(min(support_y), min(y for _x, y in projection.points), places=9)
        self.assertAlmostEqual(0.0, d20.axial_symmetry_error(projection), places=9)
        central_face_distance = min(
            (
                sum(projection.points[index][0] for index in face) / 3.0
            ) ** 2 + (
                sum(projection.points[index][1] for index in face) / 3.0
            ) ** 2
            for face in projection.visible_faces
        )
        self.assertAlmostEqual(0.0, central_face_distance, places=9)

    def test_edge_support_is_level_lowest_and_symmetric(self):
        projection = d20.project_d20("edge")
        self.assertEqual(2, len(projection.support_vertices))
        support_y = [projection.points[index][1] for index in projection.support_vertices]
        self.assertAlmostEqual(support_y[0], support_y[1], places=9)
        self.assertAlmostEqual(min(support_y), min(y for _x, y in projection.points), places=9)
        self.assertAlmostEqual(0.0, d20.axial_symmetry_error(projection), places=9)

    def test_only_topological_edges_are_rendered(self):
        topology = set(d20.EDGES)
        for mode in ("vertex", "edge"):
            projection = d20.project_d20(mode)
            self.assertTrue(set(projection.visible_edges).issubset(topology))
            visible_from_edges = {
                vertex for edge in projection.visible_edges for vertex in edge
            }
            self.assertEqual(set(projection.visible_vertices), visible_from_edges)


if __name__ == "__main__":
    unittest.main()
