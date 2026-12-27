from contextlib import redirect_stderr, redirect_stdout
import io
import json
import sys
import types
import unittest
from unittest.mock import patch

from shows import machine
from shows.core import demonstration, sample, snapshot
from shows.main import main


def counters(**options):
    return types.SimpleNamespace(**options)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.psutil = counters(
            cpu_percent=lambda interval, percpu: [0.0, 12.5],
            virtual_memory=lambda: counters(total=4 << 20, used=2 << 20),
            disk_usage=lambda path: counters(total=8 << 20, used=3 << 20),
            net_io_counters=lambda: counters(bytes_recv=9 << 20, bytes_sent=1 << 20),
        )

    def test_one_line_without_queries(self):
        out = io.StringIO()
        with patch.dict(sys.modules, psutil=None, gpustat=None, cpuinfo=None), redirect_stdout(out):
            self.assertEqual(main(["--demo", "--json"]), 0)
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        self.assertEqual(json.loads(out.getvalue()), snapshot(demonstration(), "demo"))

    def test_optional_gpu(self):
        with patch.dict(sys.modules, psutil=self.psutil, gpustat=None):
            self.assertEqual(sample()["gpu_status"], "unavailable")
            data = snapshot(sample(gpu=False))
        self.assertEqual(data["gpu_status"], "skipped")
        self.assertEqual(data["network_mib"], {"received": 9, "sent": 1})
        self.assertEqual(data["memory_mib"]["used"], 2)
        self.assertNotIn("host_name", data)

    def test_gpu_values(self):
        device = {"name": "private", "temperature.gpu": 48, "memory.used": 231,
                  "memory.total": 2048, "utilization.gpu": None}
        query = counters(jsonify=lambda: {"gpus": [device]})
        gpu = counters(GPUStatCollection=counters(new_query=lambda: query))
        with patch.dict(sys.modules, psutil=self.psutil, gpustat=gpu):
            data = snapshot(sample())
        self.assertEqual(data["gpu_status"], "ok")
        self.assertEqual(data["gpus"][0]["temperature_celsius"], 48)
        self.assertIsNone(data["gpus"][0]["usage_percent"])
        self.assertNotIn("private", json.dumps(data))

    def test_failed_sample(self):
        out, err = io.StringIO(), io.StringIO()
        with patch("shows.main.sample", side_effect=OSError("private")):
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["--json"]), 1)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("private", err.getvalue())
        self.assertIn("OSError", err.getvalue())

    def test_background_compatibility(self):
        cpuinfo = counters(get_cpu_info=lambda: {"brand_raw": "cpu"})
        with patch.dict(sys.modules, psutil=self.psutil, cpuinfo=cpuinfo):
            monitor = machine("test", gpu=False)
            try:
                info = monitor.get_state()
                self.assertEqual(info["host_name"], "test")
                self.assertEqual(info["cpus"][1]["usage"], 12.5)
                self.assertTrue(info["is_alive"])
            finally:
                monitor.close()
            self.assertFalse(monitor._thread.is_alive())
