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

    def graph_layout(self, graph):
        plain = graph.pipe(format="plain").decode("utf-8")
        dimensions = None
        nodes = {}
        for line in plain.splitlines():
            fields = line.split()
            if not fields:
                continue
            if fields[0] == "graph":
                dimensions = (float(fields[2]), float(fields[3]))
            elif fields[0] == "node":
                nodes[fields[1]] = (float(fields[2]), float(fields[3]))
        return dimensions, nodes

    def test_positions_select_neato_and_fix_centers(self):
        harness = self.harness({"X1": {"x": 20, "y": 35}, "X2": {"x": 80, "y": 65}})

        graph = harness.create_graph()

        self.assertEqual(graph.engine, "neato")
        self.assertIn("layout=neato", graph.source)
        self.assertIn("start=random", graph.source)
        self.assertIn("__wireviz_position_canvas_top_left_0", graph.source)

    def test_graphviz_render_preserves_normalized_positions(self):
        auto_dimensions, auto_nodes = self.graph_layout(self.harness().create_graph())
        graph = self.harness({"X1": {"x": 20, "y": 35}}).create_graph()
        _, nodes = self.graph_layout(graph)

        anchor = nodes["__wireviz_position_canvas_top_left_0"]
        bottom_right = nodes["__wireviz_position_canvas_bottom_right_0"]
        self.assertAlmostEqual(
            bottom_right[0] - anchor[0], auto_dimensions[0], places=2
        )
        self.assertAlmostEqual(
            anchor[1] - bottom_right[1], auto_dimensions[1], places=2
        )
        self.assertAlmostEqual(
            nodes["X1"][0] - anchor[0], auto_dimensions[0] * 0.2, places=2
        )
        self.assertAlmostEqual(
            anchor[1] - nodes["X1"][1], auto_dimensions[1] * 0.35, places=2
        )
        for actual, expected in zip(nodes["X2"], auto_nodes["X2"]):
            self.assertAlmostEqual(actual, expected, delta=0.01)

        svg = graph.pipe(format="svg").decode("utf-8")
        self.assertIn("<title>__wireviz_position_canvas_top_left_0</title>", svg)
        self.assertIn("splines=true", graph.source)
        self.assertRegex(svg, r'<path[^>]+d="[^"]*C')

    def test_connected_cable_follows_moved_connector(self):
        auto_dimensions, auto_nodes = self.graph_layout(self.harness().create_graph())
        graph = self.harness({"X1": {"x": 20, "y": 35}}).create_graph()
        _, nodes = self.graph_layout(graph)

        target = (auto_dimensions[0] * 0.2, auto_dimensions[1] * 0.65)
        connector_delta = tuple(target[i] - auto_nodes["X1"][i] for i in range(2))
        cable_delta = tuple(
            (nodes["W1"][i] - nodes["X2"][i])
            - (auto_nodes["W1"][i] - auto_nodes["X2"][i])
            for i in range(2)
        )
        for actual, expected in zip(cable_delta, connector_delta):
            self.assertAlmostEqual(actual, expected / 2, delta=0.01)

    def test_connections_follow_horizontal_connector_reordering(self):
        graph = self.harness(
            {"X1": {"x": 80, "y": 50}, "X2": {"x": 20, "y": 50}}
        ).create_graph()
        source = graph.source

        self.assertIn("X1:p1l:w -- W1:w1:e", source)
        self.assertIn("W1:w1:w -- X2:p1r:e", source)
        graph.pipe(format="plain")
        cable_start = source.index("\tW1 [")
        cable_end = source.index("]\n", cable_start)
        cable_label = source[cable_start:cable_end]
        self.assertLess(cable_label.index("X2:1"), cable_label.index("X1:1"))

    def test_unpositioned_connectors_keep_auto_positions(self):
        _, auto_nodes = self.graph_layout(self.harness().create_graph())
        graph = self.harness({"X1": {"x": 20, "y": 35}}).create_graph()
        _, nodes = self.graph_layout(graph)

        self.assertEqual(graph.engine, "neato")
        for actual, expected in zip(nodes["X2"], auto_nodes["X2"]):
            self.assertAlmostEqual(actual, expected, delta=0.01)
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
