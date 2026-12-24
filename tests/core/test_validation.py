import pytest

from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.graph.compiler.validator import GraphValidator, ValidationError
from fireforge.graph.graph import Graph, GraphError
from fireforge.nodelib.node import Node
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY, IMAGE, KSPACE


pytestmark = pytest.mark.core


def test_empty_graph():
    with pytest.raises(ValidationError, match="empty"):
        GraphValidator(Graph()).validate()


def test_missing_input(recon):
    recon.nodes.pop("acq")
    with pytest.raises(ValidationError, match="No Input"):
        GraphValidator(recon).validate_input_node()


def test_missing_output(recon):
    recon.nodes.pop("out")
    with pytest.raises(ValidationError, match="No Output"):
        GraphValidator(recon).validate_output_node()


def test_input_recon_is_rejected_inside_subgraph(recon):
    recon.is_subgraph = True
    with pytest.raises(ValidationError, match="InputRecon in a subgraph"):
        GraphValidator(recon).validate_nodes()


@pytest.mark.parametrize("kind", ["output_img", "output_kspace"])
def test_reconstruction_outputs_are_rejected_inside_subgraphs(subgraph, kind):
    subgraph.add("invalid", kind)
    with pytest.raises(ValidationError, match="Use OutputSubgraph"):
        GraphValidator(subgraph).validate_output_node()


def test_subgraph_requires_subgraph_output(subgraph):
    subgraph.nodes.pop("out")
    with pytest.raises(ValidationError, match="requires an OutputSubgraph"):
        GraphValidator(subgraph).validate_output_node()


@pytest.mark.parametrize("source_type, destination_type, valid", [
    (KSPACE, KSPACE, True), (IMAGE, KSPACE, False),
    (ANY, IMAGE, True), (KSPACE, ANY, True),
    ("img", IMAGE, True), ("kspace", "img", False),
])
def test_port_type_compatibility(source_type, destination_type, valid):
    graph = Graph()
    source, destination = Node(), Node()
    source.OUTPUTS = PortMap(Port("out", source_type))
    destination.INPUTS = PortMap(Port("in", destination_type))
    graph.nodes = {"source": source, "destination": destination}
    graph.connect("source", "out", "destination", "in")
    validator = GraphValidator(graph)
    if valid:
        validator.validate_connections()
    else:
        with pytest.raises(ValidationError, match="Mismatch between source.out"):
            validator.validate_connections()


def test_multiple_producers_on_one_input_are_rejected(recon):
    recon.add("second", "input_recon")
    recon.connect("second", "kspace", "ifft", "kspace")
    with pytest.raises(ValidationError, match="Overpopulated destination port.*ifft.kspace"):
        GraphValidator(recon).validate_destination_ports()


def test_subgraph_output_accepts_multiple_distinct_outputs(subgraph):
    subgraph.connect("ifft", "coil_img", "out", "node")
    GraphValidator(subgraph).validate_destination_ports()


def test_orphan_is_reported_with_node_id(recon):
    recon.add("orphan", "magnitude")
    with pytest.raises(ValidationError, match="Orphaned Node orphan"):
        GraphValidator(recon).validate()


def test_missing_required_input_on_connected_node(recon):
    recon.add("combine", "coil_combine")
    recon.connect("ifft", "coil_img", "combine", "coil_img")
    with pytest.raises(ValidationError, match="combine.*missing a connection.*csm"):
        GraphValidator(recon).validate()


def test_optional_unconnected_input_is_allowed(recon):
    node = Node()
    node.INPUTS = PortMap(Port("required", ANY), Port("optional", ANY))
    node.OPERATION = FireForgeOperation(
        spec="builtins:abs", args=(Input("required"),),
        kwargs={"unused": Input("optional", default=None)}, targets=(Output("out"),),
    )
    recon.nodes["optional"] = node
    recon.connect("ifft", "coil_img", "optional", "required")
    GraphValidator(recon).validate()


def test_cycle_surfaces_as_graph_error(recon):
    recon.add("loop", "magnitude")
    recon.connect("loop", "array", "loop", "array")
    with pytest.raises(GraphError, match="cycle"):
        GraphValidator(recon).validate()


@pytest.mark.parametrize("kind, source, source_port, destination_port", [
    ("output_img", "rss", "img", "img"),
    ("output_kspace", "acq", "kspace", "kspace"),
    ("output_subgraph", "rss", "img", "node"),
])
def test_reconstruction_rejects_multiple_output_nodes(recon, kind, source, source_port, destination_port):
    recon.add("second_output", kind)
    recon.connect(source, source_port, "second_output", destination_port)
    with pytest.raises(ValidationError, match="exactly one output"):
        GraphValidator(recon).validate()


def test_disconnected_component_is_rejected_with_one_output(recon):
    recon.add("other_input", "input_recon")
    recon.add("other_ifft", "ifft2c")
    recon.connect("other_input", "kspace", "other_ifft", "kspace")
    with pytest.raises(ValidationError, match="disconnected components"):
        GraphValidator(recon).validate()


def test_connected_branches_can_merge_multiple_inputs_into_one_output(recon):
    recon.add("other_input", "input_recon")
    recon.add("other_ifft", "ifft2c")
    recon.add("other_rss", "rss")
    recon.add("merge", "complex_from_mag_phase")
    recon.connect("other_input", "kspace", "other_ifft", "kspace")
    recon.connect("other_ifft", "coil_img", "other_rss", "coil_img")
    recon.connect("rss", "img", "merge", "magnitude")
    recon.connect("other_rss", "img", "merge", "phase")
    recon.rmv_connection(("rss", "img", "out", "img"))
    recon.connect("merge", "array", "out", "img")
    GraphValidator(recon).validate()


def test_subgraph_can_collect_multiple_output_nodes(subgraph):
    subgraph.add("other_output", "output_subgraph")
    subgraph.connect("ifft", "coil_img", "other_output", "node")
    GraphValidator(subgraph).validate()


def test_validation_summary_matches_callback_and_log(recon, ff):
    messages = []
    GraphValidator(recon, stdout=messages.append).validate(verbose=True)
    assert len(messages) == 6
    assert messages[0] == "[Validator] Validating graph (4 nodes, 3 connections)"
    assert "(3/3 connections)" in messages[2]
    assert " -> ".join(recon.graph) in messages[3]
    assert "(4/4 nodes)" in messages[4]
    assert messages[-1] == "[Validator] Validation successful"
    assert messages == (ff.tmp / "logs" / "validation_log.log").read_text().splitlines()


def test_validation_failure_keeps_node_context_in_log(recon):
    recon.add("orphan", "magnitude")
    messages = []
    with pytest.raises(ValidationError, match="Orphaned"):
        GraphValidator(recon, stdout=messages.append).validate(verbose=True)
    assert "Validation failed:" in messages[-1]
    assert "orphan" in messages[-1]
    assert not any("Validation successful" in message for message in messages)


def test_nodes_sharing_a_variable_name_are_rejected(ff):
    graph = Graph()
    for nid, kind in (("acq", "input_recon"), ("recon", "ifft2c"), ("recon_coil", "rss"), ("out", "output_img")):
        graph.add(nid, kind)
    graph.connect("acq", "kspace", "recon", "kspace")
    graph.connect("recon", "coil_img", "recon_coil", "coil_img")
    graph.connect("recon_coil", "img", "out", "img")
    with pytest.raises(ValidationError, match="recon_coil_img"):
        GraphValidator(graph).validate()
