# FFDev API reference

```python
import fireforgedev as ff

with ff.start_session(uid="master", pwd="master"):
    ff.new_project("example_recon")
    for node_id, node_type in (("source", "input_recon"), ("inverse", "ifft2c"),
                               ("combine", "rss"), ("sink", "output_img")):
        ff.add_node(node_id, node_type)
    ff.connect("source", "kspace", "inverse", "kspace")
    ff.connect("inverse", "coil_img", "combine", "coil_img")
    ff.connect("combine", "img", "sink", "img")
    ff.save_graph()
    compiled = ff.compile_graph("example_recon.py")
    print(compiled["path"])
```

## Calling conventions and results

Start the FireForge master with `fireforge` before running the example.
`start_session` authenticates and starts or reuses your user daemon; exiting the context leaves it
running. All operation functions are exported from `fireforgedev` and require a
running session. They return the server's decoded JSON result; they do not
initialize a local graph/state worker.

All operations target the connected daemon's active project, shared with its
other clients and GUI. Paths returned by the API
belong to the server filesystem. Managed project names cannot contain path
separators or `:` and cannot be blank, `.` or `..`. Managed module/data/capture
paths must remain inside their selected server storage roots.

`*` in a signature makes the following arguments keyword-only. `**params` or
`**options` forwards additional named arguments. Node IDs/types and parameter
names are strings; parameter values use the declared node schema.

Graph snapshots contain `name`, `is_subgraph`, `nodes`, `connections`, and
`positions`. Node entries have `type` and current values under `parameters`.
Connections are `[source_id, output_port, target_id, input_port]`; positions are
`[x, y]`. Node inspection instead puts parameter schemas under `parameters` and
current/default values under `values`. Returned objects are detached from state.

Without a session, operations raise `RuntimeError` asking for `start_session`.
Server failures become `RuntimeError("TypeName: message")`; the errors listed
below describe those server failures. Connection/timeouts/JSON errors can also
propagate. Local argument binding, indexing, or lookup may raise `TypeError`, `ValueError`, `IndexError`, or `KeyError`
before a request is sent. Server activity output is printed to the caller.

Editor history and other presentation state are owned by clients.
The underlying [API reference](../../../development/api.md) documents every registered syscall,
including operations that FFDev does not wrap.

## Configuration

Configuration is available as `ff.sconfig`, the `fireforgedev.config` module.
Set it before starting a session; changing it does not reconnect an active session.

| Setting | Default | Meaning |
| --- | --- | --- |
| `sconfig.host` | `'127.0.0.1'` | Host of the master. |
| `sconfig.port` | `65431` | Master port used when the session's `port` argument is zero. |

## Session API

### `ff.start_session(uid, pwd, *, port=0)`

Requires UID and password explicitly; scripts never prompt for credentials.
Calls `FireForgeClient.login()` to start or find the user's daemon, then
uses that authenticated client for every operation.
Zero selects `sconfig.port`; a nonzero argument overrides it. The host comes
from `sconfig.host`. The master owns daemon processes; closing FFDev leaves them running.

Reuses an active session with the same credentials and master port (or zero).
Different credentials or a different nonzero master port raise `ValueError`;
stop the session before changing its connection. Login errors propagate and
failed login closes the local session.

### `ff.stop_session()`

Closes and clears the active session. Returns `None`; does nothing if there is
no session. Leaves the daemon running.

### `fireforgedev.session.get_session()`

Returns the active `Session`. Raises `RuntimeError` if none exists or its
`running` property is false. Does not create a session. This function is exposed
by the session module, not by the top-level `fireforgedev` export list.

### `fireforgedev.session.Session(port=0)`

Constructs an unstarted session object; use `ff.start_session` to connect.
Call `Session.start(uid, pwd)` to authenticate a directly constructed session.
Public attributes are `master_port`, `port` (the discovered daemon port), `host`, and `client`
(a `FireForgeClient` after connection).

### `Session.running`

Read-only property. True when a client exists and the session has not been
closed. This is a local state check; it does not probe the network or guarantee
the daemon is reachable.

### `Session.close()`

Marks the local session closed and leaves the daemon running. Repeated calls
are harmless. Returns `None`. Unlike `ff.stop_session`, does not itself clear
the process-wide session reference.

### `Session.__enter__()`

Returns this session; does not start it. The example uses `with ff.start_session(uid, pwd)`
so the object has already been started before context entry.

### `Session.__exit__(*args)`

Calls `close()` and returns `None`. Exceptions from the context body are not
suppressed; cleanup exceptions can propagate.

## Operation methods

Each entry gives the FFDev signature and underlying syscalls. Convenience methods can extract or format results locally; they are not separate server operations.

### `ff.new_project(name, *, is_subgraph=False)`

**Uses:** `project.new`

**Parameters and effect:** `name`: nonblank project name, without a path; `is_subgraph`: keyword-only mode flag. Replaces the active project and clears positions. Does not stop the reconstruction server.

**Returns:** Graph snapshot: opaque `id`, `name`, `is_subgraph`, `nodes`, `connections`, `positions`. Node entries include opaque `id`, `type`, and `parameters`.

**Errors:** Invalid name or server setup errors.

### `ff.open_project(name, *, is_subgraph=False)`

**Uses:** `project.open`

**Parameters and effect:** `name`: saved project name, bare or with its matching suffix; `is_subgraph`: keyword-only choice of `.ffsg` instead of `.ffg` storage. Loads nodes, connections, and positions.

**Returns:** Loaded graph snapshot.

**Errors:** Invalid/missing file, invalid JSON, unknown node type, or graph error.

### `ff.save_graph(name=None)`

**Uses:** `project.save`

**Parameters and effect:** `name`: optional new saved name; `None` uses the active project name. Chooses the suffix from the current mode, writes the graph/positions, and updates the active name. The previous name is restored if saving fails.

**Returns:** `{"name": saved_name, "path": absolute_saved_path}`.

**Errors:** Missing/invalid name or write/serialization error.

### `ff.list_graphs(*, is_subgraph=False)`

**Uses:** `file.list`

**Parameters and effect:** `is_subgraph`: keyword-only flag selecting subgraph storage. Does not change the active project.

**Returns:** List of `{"name": project_stem, "path": absolute_path}`.

**Errors:** Filesystem errors.

### `ff.rename_graph(old, new, *, is_subgraph=False)`

**Uses:** `file.rename`

**Parameters and effect:** `old`, `new`: saved source/destination names; `is_subgraph`: keyword-only storage selection. Updates the active project name if it matches the renamed file.

**Returns:** `{"name": new_name, "path": destination_path}`.

**Errors:** Invalid names, existing destination, missing source, or filesystem error.

### `ff.delete_graph(name, *, is_subgraph=False)`

**Uses:** `file.delete`

**Parameters and effect:** `name`: saved project name; `is_subgraph`: keyword-only storage selection. Deletes the file without unloading the current graph.

**Returns:** `None`.

**Errors:** Invalid name, missing file, or filesystem error.

### `ff.nodes()`

**Uses:** `graph.read`

**Parameters and effect:** No arguments. Reads nodes from the current server graph.

**Returns:** Mapping of node IDs to `{"type": type_name, "parameters": current_parameter_values}`.

**Errors:** Server must have an active graph.

### `ff.registry()`

**Uses:** `registry.read`

**Parameters and effect:** No arguments.

**Returns:** Sorted registered node-type names.

**Errors:** Shared session/transport errors apply.

### `ff.inspect_node(name)`

**Uses:** `graph.read, registry.read`

**Parameters and effect:** `name`: active node ID or registered type name. An active node takes precedence over a type with the same name.

**Returns:** Node description: `type`, port metadata under `inputs`/`outputs`, parameter schemas under `parameters`, current/default `values`, `is_subgraph`, and RGB `color` or `None`. Each port has `type`, `dtype`, and `shape` fields.

**Errors:** Unknown node/type name.

### `ff.add_node(nid, node_type, **params)`

**Uses:** `graph.node.add`

**Parameters and effect:** `nid`: unique node ID; `node_type`: registered type name; `**params`: node parameter overrides as keywords. Omitted parameters use defaults. Does not allocate an ID or add editor history.

**Returns:** `{"node_id": nid}`.

**Errors:** Duplicate ID, unknown node type, or unknown parameter.

### `ff.set_params(nid, **params)`

**Uses:** `graph.node.set_parameters`

**Parameters and effect:** `nid`: current node ID; `**params`: named parameter updates. Unspecified parameters retain their values. Names are validated before assignment; widget types/ranges are not enforced here.

**Returns:** Dictionary of all resulting parameter values.

**Errors:** Unknown node or parameter name.

### `ff.set_position(nid, x, y)`

**Uses:** `graph.node.set_position`

**Parameters and effect:** `nid`: node ID; `x`, `y`: coordinates convertible to floats.

**Returns:** `[float(x), float(y)]`.

**Errors:** Unknown node or invalid coordinates.

### `ff.positions()`

**Uses:** `graph.read`

**Parameters and effect:** No arguments.

**Returns:** Mapping of node IDs to stored `[x, y]` coordinates. Nodes without stored positions are absent.

**Errors:** Shared session/transport errors apply.

### `ff.remove_node(nid)`

**Uses:** `graph.node.remove`

**Parameters and effect:** `nid`: node ID. Removes the node, incident connections, and stored position. Missing IDs raise `ValueError`.

**Returns:** `None`.

**Errors:** Shared session/transport errors apply.

### `ff.connections()`

**Uses:** `graph.read`

**Parameters and effect:** No arguments.

**Returns:** Connection arrays in stored order: `[source_id, output_port, target_id, input_port]`. This order defines zero-based connection indices.

**Errors:** Server must have an active graph.

### `ff.connect(source, output, target, input)`

**Uses:** `graph.connection.add`

**Parameters and effect:** `source`, `target`: current node IDs; `output`, `input`: port names. Adds a directed connection; call `validate` for full graph/type/cycle validation.

**Returns:** The added four-element connection array.

**Errors:** Missing node/port or duplicate connection.

### `ff.disconnect(*connection)`

**Uses:** `graph.read (index form), graph.connection.remove`

**Parameters and effect:** Supply either one positional argument (a nonnegative, zero-based connection index), or four positional arguments (`source`, `output`, `target`, `input`). No keyword form is supported by this wrapper. Missing endpoint tuples are a no-op.

**Returns:** `None`.

**Errors:** Wrong local argument count; non-integer/negative or out-of-range index on the server.

### `ff.validate(*, verbose=False)`

**Uses:** `project.validate`

**Parameters and effect:** `verbose`: keyword-only flag enabling activity output and detailed validation logs. Does not generate output code.

**Returns:** `{"valid": True}` on success; invalid graphs raise rather than returning false.

**Errors:** Graph validation errors.

### `ff.compile_graph(output=None, *, template='template_2d_volume.py', class_name=None, debug=None, verbose=False, color=None)`

**Uses:** `project.compile`

**Parameters and effect:** `output`: optional filename/path. Graphs use `template`; subgraphs require `class_name` and accept optional RGB `color`. `debug` is a graph capture name or false; `verbose` streams activity. The backend chooses the compiler from project mode.

**Returns:** Graph: `{"path": absolute_compiled_path}`. Subgraph: `{"node_path": absolute_wrapper_path, "engine_path": absolute_engine_path}`. Compiled subgraphs are registered for reuse.

**Errors:** Debug captures on a subgraph, color on a graph, invalid/unnamed graph, missing template, compiler, registry-refresh, or write errors.

### `ff.list_modules(*, is_subgraph=False)`

**Uses:** `file.list`

**Parameters and effect:** `is_subgraph`: keyword-only output-storage selection.

**Returns:** Absolute module paths. Graph listing filters for `FIREFORGE = True`; subgraph listing returns `.py` files under subgraph output storage.

**Errors:** Filesystem errors.

### `ff.reconstruct(module, infile, outfile='output.h5', *, port=0, in_group=None, out_group=None)`

**Uses:** `reconstruction.run`

**Parameters and effect:** `module`: compiled graph module within managed graph output; `infile`: managed input filename; `outfile`: managed output filename, default `output.h5`; keyword-only `port`: service port; `in_group`, `out_group`: optional HDF5 group names. Blocks until completion and cleans up its server/client processes.

**Returns:** Dictionary with `passed`, absolute `output`, `message`, `server_log`, and `client_log`. A reconstruction that finishes unsuccessfully returns `passed=False`.

**Errors:** Invalid/out-of-root paths, unknown module, missing input, identical input/output, launch, or filesystem errors.

### `ff.list_data(kind='input')`

**Uses:** `file.list`

**Parameters and effect:** `kind`: `input` (default), `output`, or `None` for both. Recursively lists managed files without extension filtering.

**Returns:** List of `{"name": relative_filename, "path": absolute_path}`. Combined results list input files first.

**Errors:** Unknown kind or filesystem error.

### `ff.run_metric(reference, target)`

**Uses:** `data.metrics`

**Parameters and effect:** `reference`, `target`: managed output HDF5 filenames. Compares image magnitudes using the reference data range for SSIM.

**Returns:** Dictionary with `NMSE`, `PSNR (dB)`, and `SSIM`. Identical images yield infinite PSNR; zero reference energy can also yield non-finite values.

**Errors:** Missing/invalid image files, unequal shapes, empty/non-finite images, or spatial images smaller than 3 × 3.

### `ff.save_capture(infile, capture, variable)`

**Uses:** `capture.save`

**Parameters and effect:** `infile`: managed input `.npy` filename; `capture`: destination folder under the debug root; `variable`: capture variable name without path separators. Loads arrays with `allow_pickle=False` and creates the capture folder if needed.

**Returns:** `{"path": absolute_path_to_variable_npy}`.

**Errors:** Invalid variable/path, missing/invalid `.npy` input, or write error.

### `ff.list_captures()`

**Uses:** `file.list`

**Parameters and effect:** No arguments.

**Returns:** Sorted capture-folder records with `name` and absolute `path`.

**Errors:** Missing/unreadable debug root or filesystem error.

### `ff.debug(capture)`

**Uses:** `capture.inspect`

**Parameters and effect:** `capture`: capture folder under the debug root. Inspects it against the current graph in topological order.

**Returns:** List of records with `nid`, `node_name`, `port`, `type` (`input`/`output`), `shape`, `dtype`, and `path`. Missing/unreadable individual arrays have `shape`, `dtype`, and `path` set to `None`.

**Errors:** Invalid graph, incomplete graph inputs, missing folder, invalid path, or filesystem error.

### `ff.viewlog(kind)`

**Uses:** `file.read`

**Parameters and effect:** `kind`: `validate` or `validation`, `compilation`, `subgraph-compilation`, `server`, `client`. The `validate` alias is translated to `validation`.

**Returns:** Log text, or `"File not found."` when the selected log is absent.

**Errors:** Unknown log kind or filesystem error.

### `ff.generate_phantom(name='phantom.h5', **options)`

**Uses:** `data.phantom.generate`

**Parameters and effect:** `name`: managed input dataset filename, default `phantom.h5`; `**options`: [phantom options](#phantom-options). Uses the filename as supplied, without appending an extension. Creates the parent directory if necessary.

**Returns:** `{"path": absolute_input_dataset_path}`.

**Errors:** Existing output, invalid/out-of-root path, invalid generator settings, unsupported keyword option, or generation/write error.

## Phantom options

`ff.generate_phantom` forwards these keyword arguments to the native dataset
generator. `name` supplies the managed output filename.

| Option | Default | Meaning |
| --- | --- | --- |
| `matrix_size` | `256` | Matrix size; positive. |
| `coils` | `8` | Coil count; positive. |
| `oversampling` | `2` | Readout oversampling; positive. |
| `repetitions` | `1` | Repetition count; positive. |
| `acceleration` | `1` | Acceleration factor; positive. |
| `noise_level` | `0.05` | Noise level. |
| `acs_lines` | `24` | ACS line count, between zero and `matrix_size`. |
| `noise_scans` | `32` | Noise acquisitions; nonnegative. |
| `phasecorr_readouts` | `3` | Phase-correction readouts; nonnegative. |
| `navigator_readouts` | `1` | Navigator readouts; nonnegative. |

## Low-level access

### `session.client.request(operation, arguments=None, on_output=None)`

Calls any registered syscall, including ones without an FFDev convenience
function. `operation` is its string name and `arguments` its keyword dictionary;
`None` sends an empty dictionary. Optional `on_output(text)` receives streamed
output chunks instead of printing them. Returns the decoded result; server
errors become `RuntimeError`, and connection/protocol errors propagate. See
[the complete syscall reference](../../../development/api.md).

Daemon controls use `session.client.request('daemon.status')` and
`session.client.request('daemon.stop')`. They return zero on success and
propagate connection and syscall errors.
To start a fresh environment, stop the daemon, close the session, and start a
new authenticated session after the daemon exits. There is no restart operation.

### `fireforgedev.api.handler(operation)`

Decorator factory for defining additional FFDev operation wrappers. `operation` is a registered
syscall name. The decorated argument-builder function must return its keyword
dictionary. Calling the wrapper obtains `get_session()`, builds that dictionary,
and calls `session.client.request`. Returns the decoded syscall result and
propagates session, argument-builder, and transport errors. This helper is not
exported from top-level `fireforgedev`.

### `fireforgedev.api.request(operation, arguments=None)`

Uses the active session client to send one structured syscall request. Returns
its decoded result and propagates session/transport errors. It is an internal
adapter for the Python convenience methods, not a registered syscall or top-level
FFDev export.
