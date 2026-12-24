import random
from pathlib import Path

import pytest

from fireforge.filesystem.save import save_graph
from fireforge.filesystem.load import load_graph, get_node_pos
from fireforge.graph.graph import Graph
from fireforge.nodelib.registry import REGISTRY


pytestmark = pytest.mark.core


@pytest.mark.parametrize("seed", range(4))
def test_random_dag_topological_order_and_round_trip(seed):
    rng = random.Random(seed)
    node_ids = [f"node_{index}" for index in range(30)]
    insertion_order = rng.sample(node_ids, len(node_ids))
    graph = Graph()
    for nid in insertion_order:
        graph.add(nid, "magnitude")
    for src in range(len(node_ids)):
        for dst in range(src + 1, len(node_ids)):
            if rng.random() < 0.12:
                graph.connect(node_ids[src], "array", node_ids[dst], "array")
    positions = {nid: [rng.randint(-100, 100), rng.randint(-100, 100)] for nid in node_ids}
    extension, directory = save_graph(graph, positions, "random_graph")
    path = Path(directory) / f"random_graph{extension}"
    restored = load_graph(path)
    restored.generate_graph()
    order = {nid: index for index, nid in enumerate(restored.graph)}
    assert len(order) == len(node_ids)
    assert all(order[src] < order[dst] for src, _, dst, _ in graph.connections)
    assert restored.connections == graph.connections
    assert get_node_pos(path) == positions


@pytest.mark.parametrize("kind", sorted(REGISTRY))
def test_every_builtin_node_parameter_schema_survives_save_and_load(kind):
    graph = Graph()
    graph.add("node", kind)
    extension, directory = save_graph(graph, {"node": [12, 34]}, "node_schema")
    restored = load_graph(Path(directory) / f"node_schema{extension}")
    assert type(restored.nodes["node"]) is type(graph.nodes["node"])
    assert vars(restored.nodes["node"]) == vars(graph.nodes["node"])


def test_node_removal_preserves_unrelated_edges_and_allows_reuse():
    graph = Graph()
    for nid in ("a", "b", "c", "d"):
        graph.add(nid, "magnitude")
    for src, dst in (("a", "b"), ("b", "c"), ("a", "d")):
        graph.connect(src, "array", dst, "array")
    graph.rmv("b")
    graph.generate_graph()
    assert graph.connections == [("a", "array", "d", "array")]
    graph.add("b", "magnitude")
    graph.connect("d", "array", "b", "array")
    graph.generate_graph()
    assert graph.graph.index("d") < graph.graph.index("b")


def test_self_loop_is_removed_with_its_node():
    graph = Graph()
    graph.add("a", "magnitude")
    graph.connect("a", "array", "a", "array")
    graph.rmv("a")
    graph.generate_graph()
    assert graph.graph == []
    assert graph.connections == []
