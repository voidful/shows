"""Show CPU, memory, disk, network and optional GPU usage."""

import argparse
import json
import sys
from time import sleep

from .core import demonstration, machine, sample, snapshot


def parse_args(args):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--once", action="store_true", help="print one sample and exit")
    parser.add_argument("--json", action="store_true", help="print one JSON object (implies --once)")
    parser.add_argument("--no-gpu", action="store_true", help="skip all GPU queries")
    parser.add_argument("--demo", action="store_true", help="show one synthetic sample without reading hardware")
    return parser.parse_args(args)


def live(gpu):
    from rich.live import Live
    from .component import header, layout, table

    mac = machine(gpu=gpu)
    try:
        console_layout = layout()
        console_layout["header"].update(header())
        console_layout["body"].update(table(mac.get_state()))
        with Live(console_layout, refresh_per_second=10, screen=True, transient=True):
            while True:
                console_layout["body"].update(table(mac.get_state()))
                sleep(0.1)
    finally:
        mac.close()


def main(arg=None):
    args = parse_args(arg)
    try:
        if not (args.once or args.json or args.demo):
            live(not args.no_gpu)
            return 0
        state = demonstration() if args.demo else sample(gpu=not args.no_gpu)
        if args.json:
            print(json.dumps(snapshot(state, "demo" if args.demo else "system"), allow_nan=False))
        else:
            from rich.console import Console
            from .component import table

            console = Console()
            if args.demo:
                console.print("Demo (synthetic data)")
            console.print(table(state))
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        print(f"shows: could not collect or display counters ({type(error).__name__})", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
