import unittest

from wireviz.wireviz import parse


class ConnectorPositionTests(unittest.TestCase):
    def harness(self, positions=None):
        data = {
            "connectors": {
                "X1": {"pincount": 1},
                "X2": {"pincount": 1},
            },
            "cables": {"W1": {"wirecount": 1}},
            "connections": [["X1", "W1", "X2"]],
        }
        if positions is not None:
            data["positions"] = positions
        return parse(data, return_types="harness")

    def test_positions_select_neato_and_fix_centers(self):
        harness = self.harness({"X1": {"x": 20, "y": 35}, "X2": {"x": 80, "y": 65}})

        graph = harness.create_graph()

        self.assertEqual(graph.engine, "neato")
        self.assertIn("layout=neato", graph.source)
        self.assertIn('pos="4.0,13.0!"', graph.source)
        self.assertIn('pos="16.0,7.0!"', graph.source)
        self.assertIn("__wireviz_position_canvas_top_left_0", graph.source)

    def test_graphviz_render_preserves_normalized_positions(self):
        graph = self.harness(
            {"X1": {"x": 20, "y": 35}, "X2": {"x": 80, "y": 65}}
        ).create_graph()
        plain = graph.pipe(format="plain").decode("utf-8")
        nodes = {}
        for line in plain.splitlines():
            fields = line.split()
            if fields and fields[0] == "node":
                nodes[fields[1]] = (float(fields[2]), float(fields[3]))

        anchor = nodes["__wireviz_position_canvas_top_left_0"]
        bottom_right = nodes["__wireviz_position_canvas_bottom_right_0"]
        self.assertAlmostEqual(bottom_right[0] - anchor[0], 20.0, places=2)
        self.assertAlmostEqual(anchor[1] - bottom_right[1], 20.0, places=2)
        self.assertAlmostEqual(nodes["X1"][0] - anchor[0], 4.0, places=2)
        self.assertAlmostEqual(nodes["X1"][1] - anchor[1], -7.0, places=2)

        svg = graph.pipe(format="svg").decode("utf-8")
        self.assertIn("<title>__wireviz_position_canvas_top_left_0</title>", svg)

    def test_unpositioned_connectors_remain_automatic(self):
        graph = self.harness({"X1": {"x": 20, "y": 35}}).create_graph()

        self.assertEqual(graph.engine, "neato")
        self.assertEqual(graph.source.count("pos="), 3)
        self.assertIn("\tX1 [label=", graph.source)
        self.assertIn("\tX2 [label=", graph.source)

    def test_default_layout_remains_dot(self):
        self.assertEqual(self.harness().create_graph().engine, "dot")

    def test_invalid_position_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "from 0 to 100"):
            self.harness({"X1": {"x": 101, "y": 50}})

    def test_unquoted_yaml_y_key_is_supported(self):
        harness = parse(
            "connectors:\n"
            "  X1:\n"
            "    pincount: 1\n"
            "positions:\n"
            "  X1:\n"
            "    x: 20\n"
            "    y: 35\n"
            "connections:\n"
            "  - [X1]\n",
            return_types="harness",
        )

        self.assertEqual(harness.connectors["X1"].position, {"x": 20, "y": 35})

    def test_unknown_connector_position_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown connector"):
            self.harness({"MISSING": {"x": 50, "y": 50}})


if __name__ == "__main__":
    unittest.main()
