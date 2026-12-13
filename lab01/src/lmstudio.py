"""Управление загрузкой моделей в LM Studio через CLI lms.

В 8 ГБ видеопамяти две модели одновременно не помещаются: LM Studio начинает
вытеснять данные в общую память и генерация замедляется в десятки раз.
Поэтому перед работой с локальной моделью выгружаем всё и грузим только её.
"""
import os
import subprocess
from pathlib import Path

LMS = os.getenv("LMS_PATH", str(Path.home() / ".lmstudio" / "bin" / "lms.exe"))


def ensure_only(model: str, context: int = 8192) -> None:
    subprocess.run([LMS, "unload", "--all"], capture_output=True)
    subprocess.run([LMS, "load", model, "--gpu", "max", "--context-length", str(context), "-y"],
                   capture_output=True, check=True)
