import argparse

from fireforge.init.start import start


def main(args=None):
    parser = argparse.ArgumentParser(description="Start the FireForge master.")
    parser.parse_args(args)
    return start()


if __name__ == "__main__":
    raise SystemExit(main())
