from collections import deque
import socket
import threading


def bytes2MB(bytes):
    """Legacy name. The original API reports whole binary megabytes."""
    return int(bytes / 1024 / 1024)


def _gpus(enabled):
    if not enabled:
        return [], "skipped"
    try:
        from gpustat import GPUStatCollection

        devices = GPUStatCollection.new_query().jsonify()["gpus"]
        gpus = [
            {"name": gpu.get("name", "GPU"),
             "usage": gpu.get("utilization.gpu"),
             "men_used": gpu.get("memory.used"),
             "men_total": gpu.get("memory.total"),
             "temp": gpu.get("temperature.gpu")}
            for gpu in devices
        ]
        return gpus, "ok" if gpus else "unavailable"
    except Exception:
        # Drivers and their Python bindings raise different errors when absent.
        return [], "unavailable"


def sample(gpu=True, interval=0.1, cpu_name="CPU"):
    """Take one blocking sample. No background thread or host lookup."""
    import psutil

    cpus = psutil.cpu_percent(interval=interval, percpu=True)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    network = psutil.net_io_counters()
    if not cpus or network is None:
        raise OSError("CPU or network counters unavailable")
    devices, status = _gpus(gpu)
    return {
        "is_alive": True,
        "type": "gpu" if devices else "cpu",
        "cpus": [{"name": cpu_name, "usage": percent} for percent in cpus],
        "mem": {"total": bytes2MB(memory.total), "used": bytes2MB(memory.used)},
        "disk": [{"total": bytes2MB(disk.total), "used": bytes2MB(disk.used)}],
        "net": {"in": bytes2MB(network.bytes_recv), "out": bytes2MB(network.bytes_sent)},
        "gpus": devices,
        "gpu_status": status,
    }


def demonstration():
    """A deterministic fixture that does not access hardware."""
    return {
        "is_alive": True, "type": "cpu",
        "cpus": [{"name": "CPU", "usage": 12.5}, {"name": "CPU", "usage": 25.0}],
        "mem": {"total": 8192, "used": 3072},
        "disk": [{"total": 102400, "used": 51200}],
        "net": {"in": 48, "out": 16},
        "gpus": [], "gpu_status": "skipped",
    }


def snapshot(state, source="system"):
    """Project only the documented counters, without device or host names."""
    return {
        "source": source,
        "cpu_percent": [cpu["usage"] for cpu in state["cpus"]],
        "memory_mib": state["mem"],
        "disk_mib": state["disk"][0],
        "network_mib": {"received": state["net"]["in"], "sent": state["net"]["out"]},
        "gpu_status": state["gpu_status"],
        "gpus": [
            {"usage_percent": gpu["usage"], "temperature_celsius": gpu["temp"],
             "memory_used_mib": gpu["men_used"], "memory_total_mib": gpu["men_total"]}
            for gpu in state["gpus"]
        ],
    }


class machine:
    def __init__(self, name=None, gpu=True):
        from cpuinfo import get_cpu_info

        self.name = name if name is not None else socket.gethostname()
        self.cpu_info = get_cpu_info()
        self.status = deque(maxlen=10000)
        self._stop = threading.Event()
        self._gpu = gpu
        self._update(0.1)
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _update(self, interval):
        try:
            state = sample(self._gpu, interval, self.cpu_info.get("brand_raw", "CPU"))
        except Exception:
            if not self.status:
                raise
            state = dict(self.status[-1], is_alive=False)
        self.status.append(dict(state, host_name=self.name))

    def _loop(self):
        while not self._stop.wait(0.5):
            self._update(1)

    def get_state(self):
        return self.status[-1]

    def close(self):
        self._stop.set()
        self._thread.join(timeout=2)
