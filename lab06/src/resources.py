"""Сбор сведений о компьютере и замер ресурсов (RAM, CPU, VRAM, GPU) во время работы модели."""
import platform
import shutil
import subprocess
import threading
import time

import psutil
import pynvml

pynvml.nvmlInit()
_GPU = pynvml.nvmlDeviceGetHandleByIndex(0)


def snapshot() -> dict:
    vm = psutil.virtual_memory()
    mem = pynvml.nvmlDeviceGetMemoryInfo(_GPU)
    util = pynvml.nvmlDeviceGetUtilizationRates(_GPU)
    return {"ram_used_gb": round((vm.total - vm.available) / 1024**3, 2),
            "cpu_percent": psutil.cpu_percent(interval=0.2),
            "vram_used_gb": round(mem.used / 1024**3, 2),
            "gpu_util_percent": util.gpu}


class Sampler:
    """Фоновый опрос ресурсов во время генерации; сохраняем максимум и среднее."""

    def __init__(self, period: float = 0.3):
        self.period, self.samples, self._stop = period, [], threading.Event()

    def _run(self):
        while not self._stop.is_set():
            self.samples.append(snapshot())
            time.sleep(self.period)

    def __enter__(self):
        self._t = threading.Thread(target=self._run, daemon=True)
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join()

    def summary(self) -> dict:
        if not self.samples:
            return {}
        keys = self.samples[0].keys()
        return {**{f"{k}_max": max(s[k] for s in self.samples) for k in keys},
                **{f"{k}_avg": round(sum(s[k] for s in self.samples) / len(self.samples), 2) for k in keys}}


def system_info() -> dict:
    cpu_name = subprocess.run(["powershell", "-NoProfile", "-Command",
                               "(Get-CimInstance Win32_Processor).Name"],
                              capture_output=True, text=True).stdout.strip()
    total, used, free = shutil.disk_usage("C:\\")
    mem = pynvml.nvmlDeviceGetMemoryInfo(_GPU)
    return {"os": f"{platform.system()} {platform.release()} ({platform.version()})",
            "cpu": cpu_name, "cores": psutil.cpu_count(logical=False), "threads": psutil.cpu_count(),
            "ram_gb": round(psutil.virtual_memory().total / 1024**3, 1),
            "gpu": pynvml.nvmlDeviceGetName(_GPU), "vram_gb": round(mem.total / 1024**3, 1),
            "gpu_driver": pynvml.nvmlSystemGetDriverVersion(),
            "disk_free_gb": round(free / 1024**3, 1), "python": platform.python_version()}
