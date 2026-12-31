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

## Connect to a remote backend over SSH

Use a local desktop editor or FFDev client with a FireForge backend on a remote research server. The master and per-account daemon both listen on `127.0.0.1` on the server, so the client needs two SSH local port forwards. The master handles sign-in and returns the account's daemon port. The client then connects to that port.

1. SSH into the server, activate the FireForge environment, and run `fireforge`. Leave it running. The examples use the default master port, `65431`.

2. In another SSH session on the same server, activate the environment and open a Python prompt. Start or reuse the daemon for the FireForge account you plan to use locally and read its port. Closing this FFDev session leaves the daemon running.

   ```python
   from getpass import getpass
   import fireforgedev as ff

   session = ff.start_session(input("FireForge username: "), getpass("FireForge password: "))
   print(session.port)
   ff.stop_session()
   ```

3. On your workstation, forward both ports in one SSH connection. Replace `49160` in **both** positions with the port printed above, and replace `user@gpu-server` with your SSH login and host. Keep the SSH connection open while you work.

   ```sh
   ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:65431:127.0.0.1:65431 -L 127.0.0.1:49160:127.0.0.1:49160 user@gpu-server
   ```

4. Launch the desktop editor on your workstation and sign in with the same FireForge account used in step 2.

   ```sh
   gui --host 127.0.0.1 --master-port 65431
   ```

   For [FFDev](../usage/sdk/ffdev/ffdev.md), set `ff.sconfig.host` to `"127.0.0.1"` and `ff.sconfig.port` to the local master port before starting the session. If `65431` is already in use on your workstation, choose another local master port in the first `-L` argument and use it in the client. The local daemon port must match the remote daemon port returned to the client.

Keep datasets and workflow dependencies in the server environment, where compilation and simulation run. If the master or daemon restarts, repeat steps 2 and 3 to pick up any change in the daemon port. For forwarding syntax, see the [OpenSSH manual](https://man.openbsd.org/ssh#L).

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
