import argparse
import sys

from fireforge.api import client as api


def main(argv=None, *, prog="simu", run_command="run", request=None):
    parser = argparse.ArgumentParser(prog=prog, description="Run FireForge ModuleSimu from the command line.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("modules", help="List compiled FireForge modules")
    commands.add_parser("data", help="List FireForge test data")
    run = commands.add_parser(run_command, help="Simulate a local client-server reconstruction")
    run.add_argument("module", help="Compiled module name, with or without .py")
    run.add_argument("infile", help="Filename relative to the user's input data directory")
    run.add_argument("-o", "--outfile", default="output.h5")
    run.add_argument("--port", type=int, default=0, help="Reconstruction port; 0 selects an available port")
    run.add_argument("--in-group")
    run.add_argument("--out-group")
    args = parser.parse_args(argv)


    try:
        if args.command in ("modules", "data"):
            entries = (api.compilation.list_modules(request=request) if args.command == "modules"
                       else [entry["name"] for entry in api.data.list_data(request=request)])
            for name in entries:
                print(name)
            return 0
        result = api.execution.reconstruct(args.module, args.infile, args.outfile, verbose=True,
                                port=args.port,
                                in_group=args.in_group, out_group=args.out_group, request=request)
        print(f"SIMUSTATUS: [{'PASS' if result['passed'] else 'FAIL'}] {result['message']}")
        if result['passed']:
            print(f"Output: {result['output']}")
        return 0 if result['passed'] else 1
    except KeyboardInterrupt:
        print("Simulation stopped.", file=sys.stderr)
        return 130
    except (OSError, ValueError, RuntimeError) as error:
        print(f"simu: {error}", file=sys.stderr)
        return 1

