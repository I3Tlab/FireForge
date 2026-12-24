# ffkit API reference

Import the extension API from `fireforgekit`. The `ffkit` executable provides
[registration commands](#registration-commands). For a complete example, see
[Writing custom nodes](custom-nodes.md).

## Node declarations

```python
from fireforgekit import Node, Port, PortMap, Field, ParamMap, IMAGE
```

| API | Purpose |
| --- | --- |
| `Node()` | Base class for node declarations. Initializes parameter attributes from their defaults. |
| `Port(alias, ptype)` | Name and type of an input or output port. |
| `PortMap(*ports)` | Ordered mapping of port aliases to `Port` objects. |
| `Field(name, ptype, default, options=None)` | Parameter name, editor control type, default value, and optional choices. |
| `ParamMap(*fields)` | Ordered mapping of parameter names to `Field` objects. |

Define these class attributes on a `Node` subclass:

| Attribute | Value |
| --- | --- |
| `NAME` | Node identifier used in saved graphs and the registry. |
| `INPUTS` / `OUTPUTS` | `PortMap` declarations. Use `PortMap()` when empty. |
| `PARAMS` | `ParamMap` declaration. Use `ParamMap()` when empty. |
| `OPERATION` | A `FireForgeOperation` describing the generated function call. |

Supported field types are `int`, `float`, `bool`, `str`, `path`, and `choice`.
Use `options` for a choice control:

```python
fields = ParamMap(
    Field("iterations", "int", default=30),
    Field("mode", "choice", default="hard", options=["hard", "soft"]),
)
```

The exported port types are `ANY`, `KSPACE`, `CSM`, `SAMPLE_MASK`, `COIL_IMAGE`,
`IMAGE`, `NOISE`, `AUXILIARY_DATA`, `ACQUISITION_HEADERS`, `MRD_HEADER`,
`COIL_TRANSFORM`, `NOISE_COVARIANCE`, `RECON_RESIDUAL`, `EIGENVALUE_MAPS`,
`STRING`, and `MISC`. Validation matches type names; `ANY` connects to any type.

## Operations

```text
FireForgeOperation(
    *, spec, args, kwargs, targets,
    log_before=None, log_after=None,
)
```

`spec` identifies an importable function as `"package.module:function"`.
Registered engines use `"fireforgekit.engines.<alias>:<function>"`;
`"($kit).<alias>:<function>"` is equivalent.

`args` and `kwargs` describe the function's positional and keyword arguments.
`targets` describes where its return values are assigned. Supply all three,
using `()`, `{}`, and `()` when empty. Optional log strings generate
`logging.debug` calls before or after the operation.

### `args` and `kwargs`

`args` passes values by position, in the order listed. `kwargs` passes values
by the called function's parameter names. For an engine function
`apply_gain(img, gain)`, these two configurations are equivalent:

```python
# Positional: apply_gain(image_value, gain_value)
args=(Input("img"), Param("gain"))
kwargs={}

# Mixed: apply_gain(image_value, gain=gain_value)
args=(Input("img"),)
kwargs={"gain": Param("gain")}
```

Use either pair in a `FireForgeOperation` declaration. The keys in `kwargs`
must match the engine function's parameter names. The names inside `Input`
and `Param` refer to the node's ports and fields, so they can differ from the
function's parameter names. Both collections accept the same argument bindings.
Use keyword arguments for a function's keyword-only parameters.

### Bindings

| Binding | Meaning |
| --- | --- |
| `Input(name)` | Value connected to a required input port. |
| `Input(name, default=value)` | Connected value, or a literal default when disconnected. Makes the input optional. |
| `Param(name, converter=None)` | Parameter value embedded at compile time. An optional callable converts it before embedding. |
| `Literal(value)` | Constant argument. Supports scalar values, `None`, and nested lists, tuples, and dictionaries. |
| `Connected(name)` | Boolean indicating whether an input port has a connection. |
| `Global(name)` | Variable in the generated function's scope; can also be an assignment target. |
| `Output(name)` | Assignment target for a declared output port. |
| `Discard()` | Assignment target for a return value that is not used. |

Arguments accept `Input`, `Param`, `Literal`, `Connected`, and `Global`.
Targets accept `Output`, `Global`, and `Discard`.

For an optional mask and a function returning an image plus diagnostics:

```python
from fireforgekit import Discard, FireForgeOperation, Input, Output

operation = FireForgeOperation(
    spec="my_package.processing:reconstruct",
    args=(Input("kspace"),),
    kwargs={"mask": Input("mask", default=None)},
    targets=(Output("img"), Discard()),
)
```

The node would declare `kspace` and `mask` inputs and an `img` output. Two targets
unpack two return values in order. One target receives the entire result;
empty targets call the function without assigning its result.

`Global` refers to a local variable in the generated function, rather than a
Python `global` declaration. For example, InputRecon reads `pipeline_inputs`
and OutputImg assigns `data` in the reconstruction templates.

### Compilation hooks

`node.compile(input_vars, output_vars)` uses the instance's parameter values
and returns `CompiledFireForgeOperation(imports, operation)`. Both fields contain
Python AST statements. The underlying
`operation.compile(input_vars, output_vars, params=None)` accepts mappings from
port names to generated variable names and a mapping of parameter values.

`operation.optional_inputs` lists inputs with defaults, excluding any also used
as a required `Input`. Invalid declarations or missing operation values raise
`OperationError`, a `ValueError` subclass. `Expression` is the base type for bindings.

## Node registration

All functions below are available from `fireforgekit`:

| Signature | Return value / effect |
| --- | --- |
| `load_node_module(path, section="Custom", *, mname=None)` | Register all locally defined node classes in a Python file; return a tuple of node names. |
| `unload_node_module(node, section=None, *, mname=None)` | Remove the node registration and its palette entries; return whether anything was removed. A section limits palette removal to that section. |
| `define_pallete_location(node, section="Custom", *, mname=None)` | Add a palette placement; return the node name. |
| `remove_pallete_location(node, section="Custom", *, mname=None)` | Remove a palette placement; return whether it was removed. |

`node` accepts a node name, class, or instance. `load_node` and `unload_node`
are aliases for `load_node_module` and `unload_node_module`.
`DEFAULT_PALLETE_SECTION` is `"Custom"`. The spelling `pallete` is part of the API.

`mname=None` selects the managed `manifest.ffm`; it is the only supported
managed manifest name. Registrations persist across sessions and store absolute
source paths. Restart FireForge to load node registrations into the editor.

## Engine registration

| Signature | Return value / effect |
| --- | --- |
| `load_engine_module(path, name)` | Register a Python file or package directory; return `"fireforgekit.engines.<name>"`. |
| `unload_engine_module(name)` | Remove the registration and its imports cached in this process; return whether a registration was removed. |
| `list_engines()` | Return a dictionary of engine names and absolute source paths. |

`load_engine` and `unload_engine` are aliases for the corresponding module
functions. Names must be Python identifiers, excluding keywords and names
starting with `_`. Re-registering the same name and path is allowed; unload
before assigning the name to a different source.

Registration imports engines on demand. A package can use relative imports
and submodules. Restart other running processes to discard their cached engine imports.

## Registration commands

Run these in the operating-system terminal, in a separate terminal.
`python -m fireforgekit` is equivalent to `ffkit`.

| Command | Action |
| --- | --- |
| `ffkit load node <path.py> [section]` | Register nodes from a Python file. Section defaults to `Custom`. |
| `ffkit unload node <node-name> [section]` | Remove a node registration and palette entries. |
| `ffkit load engine <path> <name>` | Register an engine file or package directory. |
| `ffkit unload engine <name>` | Remove an engine registration. |
| `ffkit list nodes` | Print registered node names and source paths. |
| `ffkit list engines` | Print registered engine aliases and source paths. |

These change the built-in `master` account. For another account, put `--user` before the command:
`ffkit --user alice load node gain_node.py`.

Quote paths and section names containing spaces:

```sh
ffkit load engine "my nodes/gain_engine.py" gain_demo
ffkit load node "my nodes/gain_node.py" "Image Tools"
```

For a batch, repeat `-c` or supply a UTF-8 file containing one command per line:

```sh
ffkit -c "load engine gain_engine.py gain_demo" -c "load node gain_node.py Custom"
ffkit --file registrations.txt
```

Batch files allow blank lines and full-line `#` comments. Execution stops on the
first failed command. The exit code is `0` on success, `1` on command failure,
and `130` on interruption; argument parsing errors use `2`. A bare `ffkit`
prints usage. See [Writing custom nodes](custom-nodes.md) for the full workflow.
