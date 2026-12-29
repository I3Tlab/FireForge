# FireForge

[![arXiv](https://img.shields.io/badge/arXiv-2612.43046-B31B1B)](https://arxiv.org/abs/2612.43046)

### **FireForge**: a visual, node-based toolbox for deploying online MRI reconstruction and processing pipelines 

[![Watch the FireForge demo](https://img.shields.io/badge/Watch_the_FireForge_demo-8B4040?style=flat&logo=youtube&logoColor=white)](https://youtu.be/2CHoZteeTPU)

![FireForge walkthrough](doc/assets/walkthrough.gif)

FireForge is a modular toolbox for constructing and deploying MRI processing
workflows through a graphical, node-based interface. It provides a library of
reusable nodes for fundamental MRI operations and allows user-defined algorithms,
including deep learning methods, to be encapsulated as custom nodes through a
standardized interface.

Users assemble processing nodes and connect their inputs and outputs to define the
flow of data. FireForge validates the resulting graph and compiles it into a
readable Python processing module. By automating code generation and handling
MRD input and output, FireForge allows users to focus on algorithm design while
facilitating code reuse and modularity.

The generated modules use the same MRD-based interface for offline and online
processing. Workflows can be tested and debugged on previously acquired MRI data,
with intermediate outputs inspected at individual nodes, and then deployed through
Siemens FIRE for scanner-integrated processing without modifying the generated
module.

FireForge is written in Python (version 3.12 or later) and uses Dear PyGui (version 2.0.0) for
its graphical interface.

## What you can do

- Design MRI reconstruction graphs with a searchable node palette, typed ports,
  editable parameters, a minimap and reusable subgraphs.
- Validate connections and compile graphs into Python reconstruction modules.
- Work with 2D volumes, individual 2D slices and 3D volumes using compiler templates.
- Generate synthetic Shepp-Logan datasets and simulate client/server reconstruction.
- Inspect output images, browse slices and compare reconstructions with NMSE, PSNR and SSIM.
- Diagnose pipelines using intermediate debug captures, compilation and validation logs,
  live state and server/client output.
- Run an ISMRMRD server for online reconstruction.
- Extend the node library using FFKit or automate graph construction and execution using FFDev.

## Quick start

Use Python 3.12 or newer. From the repository root, create and activate a virtual
environment as shown in the [installation guide](doc/install/install.md), then run:

```sh
python -m pip install -r requirements/requirements.txt
python scripts/install.py
fireforge
```

In a second terminal with the same environment activated:

```sh
gui
```

Sign in with the initial local `master` account (`master` password). See the
[account setup instructions](doc/install/install.md#accounts) to learn more about accounts.

1. Open `fft.ffg` using **File > Open**.
2. Choose **Run > Validate**, then **Run > Compile**.
3. Generate a dataset using **Data > Generate Shepp-Logan Phantom**.
4. Open **Tools > Compilation > ModuleSimu**, select the module and dataset, and start simulation.
5. Inspect the result using **Tools > Data & Results > SimuViewer**.

[Follow the complete first reconstruction tutorial](doc/start.md).

## Graphical editor


The editor combines the node palette, canvas, graph and subgraph libraries, and
console. Ten dedicated tools cover organization, compilation, simulation, data,
metrics and debugging. The [GUI reference](doc/usage/gui.md) explains each menu,
tool, shortcut and workflow.

## Bundled reconstructions

| Graph | Method |
| --- | --- |
| `reference`, `fft` | Coil images and root-sum-of-squares |
| `grappa`, `sense`, `compressed_sensing` | Parallel imaging and compressed sensing |
| `max` | MAX, scan-specific reconstruction guided by a registered reference image |
| `fate_sam` | FATE-SAM segmentation from support examples |

The ZS-SSL and QSM workflows shown in the paper are not included in this repository because they
depend on third-party code that we cannot redistribute.

MAX and FATE-SAM need extra packages and a manifest. BART is needed for relevant
calibration and compressed sensing operations. See [bundled projects](doc/install/install.md#bundled-projects).

## Packages

| Package | Purpose |
| --- | --- |
| FireForge | Master, account daemons, graph state, validation and compilation |
| GUI | Desktop graph editor and diagnostics |
| FireForgeServer | ISMRMRD client/server reconstruction runtime |
| FireForgeDev (FFDev) | Python session and automation SDK |
| FireForgeKit (FFKit) | Custom node and engine development SDK |

## Documentation

| Guide | Contents |
| --- | --- |
| [Installation](doc/install/install.md) | Environment, prerequisites, accounts and manifests |
| [First reconstruction](doc/start.md) | Open, validate, compile, and simulate |
| [GUI reference](doc/usage/gui.md) | Every menu and tool |
| [Built-in nodes](doc/usage/nodes.md) | Node types, ports and parameters |
| [FFDev](doc/usage/sdk/ffdev/ffdev.md) / [example](doc/usage/sdk/ffdev/demo.md) | Programmatic graph workflows |
| [FFKit](doc/usage/sdk/ffkit/ffkit.md) / [custom nodes](doc/usage/sdk/ffkit/custom-nodes.md) | Develop and register nodes |
| [Client API](doc/development/api.md) | Backend operations |

## License

FireForge is under the [BSD 2-Clause license](LICENSE).
