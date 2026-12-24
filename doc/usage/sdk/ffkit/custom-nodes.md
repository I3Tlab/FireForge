# Writing custom nodes

A custom node has two parts: a Python function that processes values, and a
`Node` class that declares ports, parameters, and the function call to generate.
This example adds an image gain control.

## Write the engine

Create `gain_engine.py` in a directory you will keep available to FireForge:

```python
def apply_gain(img, gain):
    return img * gain
```

Register it from an activated terminal in that directory:

```sh
ffkit load engine gain_engine.py gain_demo
```

This registers it for the built-in `master` account; for another one, use `ffkit --user <uid> load ...`.
It makes the function importable as
`fireforgekit.engines.gain_demo.apply_gain`. Engine registration also accepts
a package directory for larger implementations.

## Declare the node

Create `gain_node.py` beside the engine:

```python
from fireforgekit import (
    IMAGE, Field, FireForgeOperation, Input, Node,
    Output, Param, ParamMap, Port, PortMap,
)


class ImageGain(Node):
    NAME = "image_gain"

    INPUTS = PortMap(Port("img", IMAGE))
    OUTPUTS = PortMap(Port("img", IMAGE))
    PARAMS = ParamMap(Field("gain", "float", default=1.0))

    OPERATION = FireForgeOperation(
        spec="fireforgekit.engines.gain_demo:apply_gain",
        args=(Input("img"), Param("gain")),
        kwargs={},
        targets=(Output("img"),),
    )
```

`Input("img")` supplies the connected value. `Param("gain")` inserts the
node's configured gain into the generated call. `Output("img")` receives
the result. The parameter's default becomes an instance attribute when the
node is created.

## Register and use it

```sh
ffkit load node gain_node.py "Custom"
```

Restart FireForge and add `image_gain` from the **Custom** palette section.
In the [first reconstruction](../../../start.md), insert it between RSS and
OutputImg, set `gain` to `2.0`, and compile and simulate the graph again.
The function doubles the image values. Image display scaling may hide the
brightness change; use **Tools > Debugging > DebugTool** to inspect captured values.

Registration records absolute source paths in the manifest; it does not copy
the files. After editing a node declaration, restart FireForge and recompile
the graph. Restart running servers after editing an engine so they load the
new implementation.

To remove this example's registrations:

```sh
ffkit unload node image_gain
ffkit unload engine gain_demo
```

For optional inputs, multiple return values, and registration functions, see
the [ffkit API reference](ffkit.md).
