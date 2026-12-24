# GUI reference

## Launch and connect

Start `fireforge` in one activated terminal and `gui` in another. Sign in using
an account configured in the [installation guide](../install/install.md#accounts).
To connect to a different master:

```sh
gui --host 127.0.0.1 --master-port 65431
```

## Editor workspace


- **Nodes**: Search by node name and click an entry to add it. Categories include
  input/output, k-space, calibration/coils, Fourier/encoding, reconstruction,
  complex math, image processing and registered custom nodes. See the [node reference](nodes.md).
- **Node Editor**: Drag nodes into position, connect compatible output and input
  ports, edit parameter controls directly, and use the bottom-right minimap to orient yourself.
- **Graph Manager**: Browse saved `.ffg` files by category. Select a file to see
  node and connection counts, size and modification time, then load, rename or delete it.
- **Subgraph Manager**: The equivalent library for `.ffsg` reusable graphs.
  Unload an active project before renaming or deleting its file.
- **Console**: Status messages, validation errors and command prompt. Drag the
  panel splitters to resize the workspace. CLEAR removes console messages.

## Menus and graph editing

| Menu | Command | Purpose |
| --- | --- | --- |
| File | New | Start a fresh graph. Handle the save/discard prompt when present. |
| File | Save | Save the current project and edited parameters. |
| File | Save As | Save under a different name. |
| File | Open | Load a graph or subgraph from the library. |
| File | Save Manifest | Export the node manifest to a chosen location and filename. |
| Mode | Toggle SubGraph Mode | Switch a fresh project into or out of reusable subgraph mode. |
| Run | Validate | Check the current graph and read the result in the console. |
| Run | Compile | Generate a reconstruction module or compiled subgraph. |
| Run | Run ISMRMRD Server | Choose a port and configuration, launch and monitor the server. |
| Edit | Clear Graph | Remove nodes and links from the editor. |
| Edit | Rename Graph | Change the current project name. |
| Edit | Delete Selected Nodes | Remove selected nodes and their incident links. |
| Edit | Delete Selected Links | Remove selected connections. |
| Edit | Copy Selected Nodes | Copy selected nodes, parameters and their internal connections. |
| Edit | Paste | Insert independent copies of the copied nodes and links. |
| Data | Generate Shepp-Logan Phantom | Create a synthetic ISMRMRD dataset. |

## Compile and run

Choose Run > Validate before compilation. Address missing or incompatible links
and invalid parameters reported by the validator. Under Run > Compile, select the
[template](../start.md#choosing-a-template) and output filename. Enable Debug Mode
and enter a debug folder name when intermediate captures are needed. Compiled
reconstruction modules appear in ModuleViewer and ModuleSimu.

For online execution, choose Run > Run ISMRMRD Server, enter the server port
(default 9002), select a configuration and click Launch Server. The server window
shows output and provides STOP SERVER. Use ModuleSimu for offline datasets.

### Reusable subgraphs

Create a new project, toggle SubGraph Mode, and build a graph with `input_subgraph`
and `output_subgraph` nodes defining its interface. Save the `.ffsg` project,
validate, and compile it using the node class name, output filename and node color.
The compiled subgraph is available through the node palette and ModuleViewer.

## Tools


### Organizer

**Tools > Usage > Organizer.** Organize saved graphs, subgraphs and compiled
subgraphs into sections. Add, rename or delete sections and drag items to move
them. Organization is a local GUI preference and is reflected in the library
panels or compiled-subgraph palette.

### ModuleViewer

**Tools > Compilation > ModuleViewer.** Browse compiled reconstruction modules
and subgraphs. Select a file to inspect its summary. View opens numbered Python
source, Rename changes its filename, and Delete opens a confirmation dialog.

### ModuleSimu

**Tools > Compilation > ModuleSimu.** Select a compiled module and input `.h5`
dataset, enter an output filename (default `output.h5`), and click Start Simulation.
Monitor simulation status and the server/client output panes. Stop requests
cancellation. When finished, open SimuViewer to inspect the output.

### DataManager

**Tools > Data & Results > DataManager.** Browse managed input datasets, inspect
file metadata, rename a dataset or delete it after confirmation. Place compatible
ISMRMRD input files in the account's managed data location or generate a phantom.

### SimuViewer

**Tools > Data & Results > SimuViewer.** Select a simulation output, then choose
View Image to display it. Multi-slice outputs have previous/next buttons and a
slice slider. Rename and Delete manage saved output files.

### RunMetric

**Tools > Data & Results > RunMetric.** Select a reference and target output and
click Compute Metrics. The report presents NMSE (lower is better), PSNR in dB
(higher is better) and SSIM (1 is best). Matching image previews use a common
reference intensity range. For volumes, the slice slider updates both previews.
Use compatible images with matching dimensions.

### DebugTool

**Tools > Debugging > DebugTool.** Select a debug capture folder produced by a
module compiled in debug mode. Run Debug Trace to inspect each captured node's
port, shape and dtype. Delete Captures removes the selected capture folder after confirmation.

### DebugViewer

**Tools > Debugging > DebugViewer.** Choose a debug folder, capture and variable,
then View Capture to visualize intermediate data. Use the slice controls when
multiple images are available. Unsupported shapes are reported in the console.

### LogViewer

**Tools > Debugging > LogViewer.** Choose Server Output, Client Output, Console
Output, Graph Compilation Log, Subgraph Compilation Log or Validation Log.
Read the numbered log to identify failures and progress.

### StateViewer

**Tools > Debugging > StateViewer.** Inspect current live project and daemon state.
Use Reload to refresh the displayed values after changes.

## Generate synthetic data

Open Data > Generate Shepp-Logan Phantom, then configure the desired dataset.

| Field | Default |
| --- | --- |
| File Name | `phantom.h5` |
| Matrix Size | 256 |
| Coils | 8 |
| Oversampling | 2 |
| Repetitions | 1 |
| Acceleration | 1 |
| Noise Level | 0.05 |

Click Generate Phantom and check the console for completion. The resulting input
file can be selected in ModuleSimu.

## Shortcuts and console commands

| Shortcut | Action |
| --- | --- |
| Ctrl+O | Open |
| Ctrl+S | Save |
| Ctrl+Shift+S | Save As |
| Ctrl+C | Copy selected nodes |
| Ctrl+V | Paste |
| Delete | Delete selected nodes and links when focus is outside input widgets |
| Tab | Focus console command input |

Type a command in the console and press Enter.

| Command | Action |
| --- | --- |
| `clear` | Clear console |
| `rl` | Reset panel layout |
| `rebuild` | Rebuild editor UI |
| `leave` | Exit GUI |

## Troubleshooting

- Empty node palette or missing custom nodes: check the account manifest and
  [registration instructions](../install/install.md#register-the-nodes).
- Compilation failure: validate first and inspect the compilation log in LogViewer.
- Missing simulation input: generate a phantom or check DataManager.
- Missing output: inspect ModuleSimu status and server/client output.
- Unexpected intermediate data: enable debug mode, rerun the module, and inspect
  DebugTool and DebugViewer.

Continue with [your first reconstruction](../start.md) or the
[FFDev example](sdk/ffdev/demo.md) for programmatic workflows.
