# Installing FireForge

Use Python 3.12 or newer. Run these commands from the repository root.

## Create an environment

```sh
python -m venv .venv
```

Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or in bash on Linux:

```sh
source .venv/bin/activate
```

## Install the packages

```sh
python -m pip install -r requirements/requirements.txt
python scripts/install.py
```

The installer registers FireForgeServer, FireForge, FireForgeKit, FireForgeDev,
and GUI in editable mode, then writes the built-in account's node manifest. Run commands from this activated environment.

## Bundled projects

MAX and FATE-SAM live in `src/fireforge/usr/master/custom` and need extra packages
and an NVIDIA GPU:

```sh
python -m pip install -r requirements/requirements_extern.txt
```

- **MAX** needs [tinycudann](https://github.com/NVlabs/tiny-cuda-nn), built from source, and a
  reference image registered to the scan, saved as
  `src/fireforge/usr/master/data/MAX/Mprage2Flair.mat` or set as `path` on the graph's
  `mprage_reference` node.
- **FATE-SAM** needs a SAM 2 checkpoint and support images; see the README files in its
  `models` and `support` folders.
- Coil sensitivity estimation and compressed sensing use
  [BART](https://mrirecon.github.io/bart/), built from source. Set `BART_TOOLBOX_PATH` to its
  folder and add its `python` folder to `PYTHONPATH`.

### Register the nodes

Each account has its own manifest, `src/fireforge/usr/<uid>/manifests/manifest.ffm`, listing the
custom nodes it can use. It holds absolute paths, so it is generated on your machine and is not
in Git. The installer does this for the built-in `master` account; to do it yourself:

```sh
python scripts/manifest/setup_manifest.py --user master
```

This registers the bundled projects, plus any `<project>/engine` with node files in that
account's own `custom` folder. Without `--user` it sets up `master`. Registrations you added with
`ffkit` are kept. Run it once for each account, again after moving the repository, and restart
FireForge afterwards. `scripts/manifest/clear_manifest.py --user <uid>` empties a manifest.

The bundled graphs and subgraphs belong to `master`. To use them from another account, copy
`usr/master/graphs` and `usr/master/subgraphs` into that account's folder.

## Start the master and a client

Start the master in one terminal:

```sh
fireforge
```

Leave it running. In another activated terminal, launch the [GUI client](../usage/gui.md)
and sign in with username `master` and password `master`:

```sh
gui
```

FireForge creates its log, data, and debug folders when they are needed.

## Accounts

The first start creates `src/fireforge/usr/accounts.json` with the built-in `master` account.
Edit it to change that password or add accounts:

```json
{
    "users": {
        "master": {"password": "master"},
        "alice": {"password": "alices_cool_password"}
    }
}
```

Then run `python scripts/manifest/setup_manifest.py --user alice` to register the custom nodes for that account. 

## Optional verification

To run the test suite yourself:

```sh
pytest
```
