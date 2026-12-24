# Syscall API

Clients send these operations to an account's daemon. `fireforge.api.client` wraps them for
Python clients, and `session.client.request(operation, arguments)` in FFDev calls any of them directly.

A `?` marks an optional argument, shown with its default. `root` names a managed folder and `path` is
relative to it; paths outside that folder are rejected. Server errors are returned as `TypeName: message`.

## Project

| Operation | Arguments |
| --- | --- |
| `project.new` | `name=None`?, `is_subgraph=False`? |
| `project.open` | `root`, `path` |
| `project.save` | `name=None`? |
| `project.configure` | `is_subgraph=None`?, `name=None`? |
| `project.validate` | `verbose=False`? |
| `project.compile` | `output=None`?, `template='template_2d_volume.py'`?, `class_name=None`?, `debug=False`?, `color=None`?, `verbose=False`? |

## Graph

| Operation | Arguments |
| --- | --- |
| `graph.read` | — |
| `graph.replace` | `nodes`, `connections=None`?, `positions=None`? |
| `graph.insert` | `nodes`, `connections=None`?, `positions=None`?, `offset=None`? |
| `graph.node.add` | `node_id`, `node_type`, `params=None`? |
| `graph.node.remove` | `node_id=None`?, `node_ids=None`? |
| `graph.node.set_parameters` | `node_id`, `params` |
| `graph.node.set_position` | `node_id`, `x`, `y` |
| `graph.nodes.set_parameters` | `parameters` |
| `graph.nodes.set_positions` | `positions` |
| `graph.connection.add` | `source`, `output`, `target`, `input` |
| `graph.connection.remove` | `source=None`?, `output=None`?, `target=None`?, `input=None`?, `connections=None`? |

## Registry

| Operation | Arguments |
| --- | --- |
| `registry.read` | — |
| `registry.refresh` | — |

## File

| Operation | Arguments |
| --- | --- |
| `file.list` | `root`, `path=''`?, `recursive=False`? |
| `file.stat` | `root`, `path` |
| `file.read` | `root`, `path` |
| `file.copy` | `root`, `path`, `destination_root`, `destination` |
| `file.rename` | `root`, `path`, `new_path` |
| `file.delete` | `root`, `path`, `recursive=False`? |

## Data

| Operation | Arguments |
| --- | --- |
| `data.metrics` | `reference`, `target` |
| `data.phantom.generate` | `name='phantom.h5'`?, [phantom options](../usage/sdk/ffdev/ffdev.md#phantom-options) |

## Execution

| Operation | Arguments |
| --- | --- |
| `reconstruction.run` | `module`, `infile`, `outfile='output.h5'`?, `port=0`?, `in_group=None`?, `out_group=None`?, `verbose=False`? |
| `reconstruction.cancel` | — |
| `server.start` | `port`, `config=None`? |
| `server.stop` | — |
| `server.status` | — |

## Diagnostics

| Operation | Arguments |
| --- | --- |
| `capture.inspect` | `name` |
| `capture.save` | `infile`, `capture`, `variable` |

## Daemon

| Operation | Arguments |
| --- | --- |
| `daemon.status` | — |
| `daemon.stop` | — |
