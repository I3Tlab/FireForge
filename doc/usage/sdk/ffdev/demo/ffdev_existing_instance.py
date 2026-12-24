import fireforgedev as ffdev


with ffdev.start_session(uid="master", pwd="master"):
    # have a project open before running this 
    ffdev.nodes()
    ffdev.connections()
    ffdev.positions()
    ffdev.list_graphs()
    ffdev.list_graphs(is_subgraph=True)
    ffdev.list_data('input')
    ffdev.list_data('output')
