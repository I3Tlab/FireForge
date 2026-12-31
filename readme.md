# FireForge

[![arXiv](https://img.shields.io/badge/arXiv-2612.43046-B31B1B)](https://arxiv.org/abs/2612.43046)

[![Watch the FireForge demo](https://img.shields.io/badge/Watch_the_FireForge_demo-8B4040?style=flat&logo=youtube&logoColor=white)](https://youtu.be/2CHoZteeTPU)

**FireForge is a visual, node-based framework for developing and deploying MRI reconstruction and processing algorithms through reproducible, shareable workflows.** Algorithms are packaged as reusable nodes with typed inputs and outputs and configurable parameters, which researchers can combine in a visual editor or programmatically using Python. FireForge validates these workflows and automatically compiles them into Python modules with a common MRD interface. The generated modules follow the same execution path offline through ModuleSimu and online through Siemens FIRE, allowing workflows to move from development and validation to scanner-integrated deployment without modification.

![FireForge walkthrough](doc/assets/walkthrough.gif)

## Scientific applications

### MRI reconstruction

[![Online axial T2-weighted brain reconstructions returned to the scanner console by GRAPPA and MAX, alongside their FireForge workflows.](doc/assets/mri-reconstruction-results-and-workflow.png)](doc/assets/mri-reconstruction-results-and-workflow.png)

FireForge modules reconstructed prospectively undersampled T2-weighted brain data online through Siemens FIRE and returned the images to the 3 T Prisma scanner console. GRAPPA (R = 3) and MAX (R = 4) used acquisitions from different volunteers.

### MRI segmentation

[![Two sagittal knee MR images with white cartilage contours marked by yellow arrows alongside the FATE-SAM reconstruction and segmentation workflow.](doc/assets/mri-segmentation-results-and-workflow.png)](doc/assets/mri-segmentation-results-and-workflow.png)

The online workflow reconstructed sagittal T2-weighted fat-suppressed knee images, then used FATE-SAM, a few-shot adaptation of SAM 2, to segment cartilage from annotated support images. The scanner displayed the cartilage as white contours (yellow arrows). The bundled graph separates model loading, orientation, segmentation, and restoration into individual nodes.

### Online quantitative susceptibility mapping (QSM)

[![Two axial susceptibility maps returned to the scanner console through Siemens FIRE alongside the published QSM workflow.](doc/assets/online-qsm-results-and-workflow.png)](doc/assets/online-qsm-results-and-workflow.png)

A FireForge-generated module processed four-echo 3D GRE brain data through Siemens FIRE. In this demonstration, it returned susceptibility maps to the scanner console 13 s after logging the acquisition geometry.

## What you can do

- Design MRI reconstruction and processing pipelines using a visual graph editor with a searchable node palette, typed ports, configurable parameters, a minimap and reusable subgraphs.
- Validate graph connections and compile pipelines into Python reconstruction modules.
- Reconstruct 2D slices, 2D volumes and 3D volumes using dedicated compiler templates.
- Generate synthetic Shepp-Logan datasets and simulate client/server reconstruction workflows.
- Visualize reconstruction results, browse slices and evaluate image quality using NMSE, PSNR and SSIM.
- Debug pipelines through intermediate node outputs, compilation and validation logs, live execution state and server/client logs.
- Run an ISMRMRD server for online reconstruction.
- Extend the node library with FFKit or automate graph construction and execution with FFDev.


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
console. It uses Dear PyGui 2.0.0. Ten dedicated tools cover organization, compilation, simulation, data,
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

### Research workflow architecture

The desktop editor and [FFDev](doc/usage/sdk/ffdev/ffdev.md) connect to the same backend. Researchers can design and inspect workflows on a local workstation or connect to a shared GPU-equipped server through [SSH](doc/install/install.md#connect-to-a-remote-backend-over-ssh). Each FireForge account has its own workspace and backend session, which the editor and FFDev can both access. FFDev supports scripted experiments, and [FFKit](doc/usage/sdk/ffkit/ffkit.md) lets researchers add algorithms as reusable nodes.

```mermaid
flowchart TD
    GUI[Desktop editor] <--> Backend[FireForge backend]
    FFDev[FFDev Python scripts] <--> Backend
    Backend --> Module[Generated Python module]
    Module --> Offline[Offline testing with ModuleSimu]
    Module --> Online[Online processing through Siemens FIRE]
```

For workflows that require a separate computing environment, the editor can also [connect to a remote backend over SSH](doc/install/install.md#connect-to-a-remote-backend-over-ssh).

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
