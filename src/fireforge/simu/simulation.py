from pathlib import Path
import re
import subprocess
import tempfile
import time

from fireforge import constants
from fireforge.data.input_data_manager import input_data_manager
from fireforge.filesystem.managers.modules.module_manager import module_manager
from fireforge.server.client import open_client
from fireforge.server.server import open_server

__all__ = ["list_modules", "list_data", "run_simulation"]

def list_modules():
    return module_manager.get_files()

def list_data():
    return input_data_manager.get_files()

def stop(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    if proc and getattr(proc, "log_thread", None) is not None:
        proc.log_thread.join()

def resolve_input(path):
    path = Path(path).expanduser()
    if not path.is_file() and not path.is_absolute():
        path = Path(constants.INPUT_DATA_PATH) / path

    if not path.is_file():
        raise FileNotFoundError(path)

    return path.resolve()

def prepare_inputs(module, infile, outfile):
    name = str(module).removesuffix(".py").replace("\\", "/")
    name = name.removeprefix("fireforge.")

    modules = {m.removesuffix(".py").replace("\\", "/") for m in list_modules()}
    if name not in modules:
        raise ValueError(f"Unknown FireForge module: {module}")

    source = resolve_input(infile)
    output = Path(outfile).expanduser().resolve()

    if source == output:
        raise ValueError("Input and output files must be different")

    output.parent.mkdir(parents=True, exist_ok=True)
    return name, source, output


def refresh_logs(paths, logs, on_output):
    for key, path in paths.items():
        if not path.exists():
            continue

        text = path.read_text(errors="replace")
        if on_output and len(text) > len(logs[key]):
            on_output(key, text[len(logs[key]):])

        logs[key] = text


def run_simulation(
    module,
    infile,
    outfile="output.h5",
    *,
    port=0,
    in_group=None,
    out_group=None,
    on_output=None,
    cancel=None,
):
    name, source, output = prepare_inputs(module, infile, outfile)

    server = client = None
    logs = {"server": "", "client": ""}

    with tempfile.TemporaryDirectory(prefix="fireforge-simu-") as tmp:
        paths = {
            key: Path(tmp) / f"{key}.log"
            for key in logs
        }

        try:
            server = open_server(
                port,
                background=True,
                log_path=paths["server"],
            )

            while True:
                if cancel is not None and cancel.is_set():
                    break
                refresh_logs(paths, logs, on_output)

                if server.poll() is not None:
                    break

                ready = re.search(r"Serving on port (\d+)\r?\n", logs["server"])
                if client is None and ready is not None:
                    client = open_client(
                        str(source),
                        port=int(ready.group(1)),
                        background=True,
                        outfile=str(output),
                        config=name.replace("/", "."),
                        in_group=in_group,
                        out_group=out_group,
                        address="127.0.0.1",
                        log_path=paths["client"],
                    )

                if client and client.poll() is not None:
                    break

                time.sleep(0.05)

        finally:
            stop(server)
            stop(client)
            refresh_logs(paths, logs, on_output)

    passed = bool(
        client
        and not (cancel is not None and cancel.is_set())
        and client.returncode == 0
        and "Session complete" in logs["client"]
        and re.search(r"Received\s+[1-9]\d* images\b", logs["client"]) is not None
        and output.is_file()
        and "Traceback (most recent call last)" not in logs["server"]
    )

    return {
        "passed": passed,
        "output": output,
        "server_log": logs["server"],
        "client_log": logs["client"],
        "message": "Simulation completed" if passed else "Simulation failed",
    }
