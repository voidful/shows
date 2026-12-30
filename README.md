# shows

A live terminal monitor and a single-sample JSON command for CPU, memory, disk, network and optional NVIDIA GPU counters.

[Python package](setup.py) · [Dependencies](requirements.txt) · [Tests](tests) · [License](LICENSE)

## Get one reading

Install this checkout with `python -m pip install .` (Python 3.8+). These flags describe this source tree. If you have an older release installed, check `shows --help`.

```sh
shows --once --no-gpu --json
```

`--no-gpu` skips GPU queries entirely. `--json` implies `--once` and prints one JSON object followed by a newline. No background sampler, screen refresh, host name or device names are included. Use `python -m shows.main` in place of `shows` to run from the repository.

**Try the output without reading your machine.** Run `python -m shows.main --demo --json` to see this fixed sample. It also works with just the Python standard library.

```json
{"source": "demo", "cpu_percent": [12.5, 25.0], "memory_mib": {"total": 8192, "used": 3072}, "disk_mib": {"total": 102400, "used": 51200}, "network_mib": {"received": 48, "sent": 16}, "gpu_status": "skipped", "gpus": []}
```

| Field | Meaning |
| --- | --- |
| `source` | `system` for local counters, `demo` for the synthetic example |
| `cpu_percent` | Usage from 0 to 100 for each logical CPU, measured over 0.1 seconds |
| `memory_mib`, `disk_mib` | Total and used RAM and root filesystem space in whole MiB (1,048,576 bytes) |
| `network_mib` | Cumulative system-wide received and sent counters in whole MiB. Take two samples for a rate |
| `gpu_status` | `skipped` when disabled, `unavailable` when the query fails or finds no devices, `ok` when devices are reported |
| `gpus` | Empty when skipped or unavailable. Otherwise each item has `usage_percent`, `temperature_celsius`, `memory_used_mib` and `memory_total_mib`. Missing individual metrics can be `null` |

Exit 0 indicates success, including CPU-only operation. A sampling error returns 1 with a diagnostic on stderr and no JSON. Invalid arguments return 2.

## Read it from another tool

```sh
python -m shows.main --demo --json | python -c 'import json, sys; d = json.load(sys.stdin); print(d["source"], d["memory_mib"]["used"])'
```

This prints `demo 3072`. To sample real counters, replace `--demo` with `--no-gpu`. Use `shows --once` for a single table or `shows` for a live display. Press Ctrl+C to close it.

## Python

```python
from shows.core import sample, snapshot

reading = snapshot(sample(gpu=False))
print(reading["cpu_percent"])
```

The original background API retains its own dictionary schema and includes the host and CPU names. Close the worker when you finish.

```python
import shows

monitor = shows.machine(gpu=False)
try:
    state = monitor.get_state()
finally:
    monitor.close()
```

Run `python -m unittest discover -s tests` for offline tests with simulated counters.
