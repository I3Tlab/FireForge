from fireforge.filesystem.load import load_graph, load_nodes
import json

import pytest

from fireforge.graph.graph import Graph, GraphError
from fireforge.nodelib.registry import REGISTRY


pytestmark = pytest.mark.core


def test_new_graph_has_independent_storage():
    graph = Graph()
    other = Graph(is_subgraph=True)
    graph.add("a", "magnitude")
    assert other.nodes == {}
    assert graph.connections == []
    assert not graph.is_subgraph
    assert other.is_subgraph


def test_add_unknown_node_does_not_mutate_graph():
    graph = Graph()
    with pytest.raises(GraphError, match="not found in registry"):
        graph.add("a", "unknown_node")
    assert graph.nodes == {}


def test_duplicate_id_preserves_original_node():
    graph = Graph()
    graph.add("a", "crop")
    original = graph.nodes["a"]
    with pytest.raises(GraphError, match="already exists"):
        graph.add("a", "rss")
    assert graph.nodes["a"] is original


def test_parameter_values_are_independent_between_instances():
    graph = Graph()
    graph.add("a", "crop")
    graph.add("b", "crop")
    graph.nodes["a"].width = 7
    assert graph.nodes["b"].width == REGISTRY["crop"].PARAMS["width"].default


@pytest.mark.parametrize("connection, message", [
    (("missing", "kspace", "ifft", "kspace"), "does not exist"),
    (("acq", "kspace", "missing", "kspace"), "does not exist"),
    (("acq", "missing", "ifft", "kspace"), "Output Port"),
    (("acq", "kspace", "ifft", "missing"), "Input Port"),
    (("acq", "kspace", "ifft", "kspace"), "already exists"),
])
def test_invalid_connection_is_atomic(recon, connection, message):
    original = list(recon.connections)
    with pytest.raises(GraphError, match=message):
        recon.connect(*connection)
    assert recon.connections == original


def test_output_can_fan_out(recon):
    recon.add("other", "ifft2c")
    recon.connect("acq", "kspace", "other", "kspace")
    assert len(recon.connections) == 4


@pytest.mark.parametrize("by_index", [False, True])
def test_remove_connection(recon, by_index):
    remaining = recon.connections[:1] + recon.connections[2:]
    connection = recon.connections[1]
    recon.rmv_connection(1 if by_index else connection)
    assert recon.connections == remaining


def test_remove_unknown_connection_is_noop(recon):
    original = list(recon.connections)
    recon.rmv_connection(("missing", "a", "other", "b"))
    recon.rmv_connection(99)
    assert recon.connections == original


def test_remove_node_and_missing_node(recon):
    recon.rmv("rss")
    recon.rmv("missing")
    assert set(recon.nodes) == {"acq", "ifft", "out"}
    assert recon.connections == [("acq", "kspace", "ifft", "kspace")]


@pytest.mark.parametrize("count", [0, 1, 2, 20, 100])
def test_topological_order_for_reverse_inserted_chain(count):
    graph = Graph()
    for index in reversed(range(count)):
        graph.add(f"n{index}", "magnitude")
    for index in range(count - 1):
        graph.connect(f"n{index}", "array", f"n{index + 1}", "array")
    graph.generate_graph()
    assert graph.graph == [f"n{index}" for index in range(count)]


def test_topological_order_for_diamond_and_disconnected_node():
    graph = Graph()
    for nid in ("end", "right", "left", "start", "isolated"):
        graph.add(nid, "magnitude")
    for src, dst in (("start", "left"), ("start", "right"),
                     ("left", "end"), ("right", "end")):
        graph.connect(src, "array", dst, "array")
    graph.generate_graph()
    order = {nid: index for index, nid in enumerate(graph.graph)}
    assert set(order) == set(graph.nodes)
    assert all(order[src] < order[dst] for src, _, dst, _ in graph.connections)


@pytest.mark.parametrize("self_loop", [False, True])
def test_cycles_are_rejected(self_loop):
    graph = Graph()
    graph.add("a", "magnitude")
    if self_loop:
        graph.connect("a", "array", "a", "array")
    else:
        graph.add("b", "magnitude")
        graph.connect("a", "array", "b", "array")
        graph.connect("b", "array", "a", "array")
    with pytest.raises(GraphError, match="cycle"):
        graph.generate_graph()


def test_repeated_sort_does_not_accumulate_nodes(recon):
    recon.generate_graph()
    recon.generate_graph()
    assert recon.graph == ["acq", "ifft", "rss", "out"]


def test_load_nodes_restores_parameters_and_legacy_empty_parameters():
    nodes = load_nodes({
        "a": {"type": "crop", "params": {"width": 17, "height": 19}},
        "b": {"type": "magnitude", "params": {"params": {}}},
    })
    assert (nodes["a"].width, nodes["a"].height) == (17, 19)
    assert vars(nodes["b"]) == {}


@pytest.mark.parametrize("contents, error", [("{", json.JSONDecodeError), ("{}", KeyError)])
def test_malformed_graph_files(tmp_path, contents, error):
    path = tmp_path / "invalid.ffg"
    path.write_text(contents)
    with pytest.raises(error):
        load_graph(path)



def test_add_instance_preserves_parameters_and_rejects_replacement():
    graph = Graph()
    node = REGISTRY["crop"]()
    node.width = 37
    graph.add_instance("custom_12", node)
    with pytest.raises(GraphError, match="already exists"):
        graph.add_instance("custom_12", REGISTRY["crop"]())
    assert graph.nodes["custom_12"] is node
    assert node.width == 37
    assert graph.next_node_id() == "node_13"
    assert graph.next_node_id(start=20) == "node_21"


def test_failed_project_open_preserves_entire_session(recon, tmp_path):
    from fireforge.filesystem.load import open_project
    from fireforge.state import state

    state.graph = recon
    state.set_project_name("current")
    state.node_pos = {"acq": [10, 20]}
    path = tmp_path / "broken.ffg"
    path.write_text(json.dumps({
        "metadata": {"projtype": "fireforge.graph"},
        "nodes": {"a": {"type": "magnitude"}},
        "connections": [["a", "array", "missing", "array"]],
    }))
    with pytest.raises(GraphError, match="does not exist"):
        open_project(path)
    assert state.graph is recon
    assert state.project_name == "current"
    assert state.node_pos == {"acq": [10, 20]}
