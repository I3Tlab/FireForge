def var_name(node_id, port_name):
    if port_name == 'data': return 'data'
    return f"{node_id}_{port_name}"

def get_input_vars_u(graph, nid):
    input_vars = {}
    for src, src_port, dst, dst_port in graph.connections:
        if dst == nid:
            input_vars[dst_port] = var_name(src, src_port)

    return input_vars