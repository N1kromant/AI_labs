"""Сохраняет вывод команд `lms ls` и `lms ps` в картинку results/lms_models.png.

LM Studio на этом компьютере работает как фоновый сервис без окна, поэтому
«скриншот» списка моделей — это реальный вывод CLI, отрисованный моноширинным шрифтом.
Запуск: python src/cli_snapshot.py
"""
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LAB = Path(__file__).resolve().parents[1]
LMS = os.getenv("LMS_PATH", str(Path.home() / ".lmstudio" / "bin" / "lms.exe"))


def run(*args) -> str:
    out = subprocess.run([LMS, *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    return re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", out).strip("\n")


def main():
    text = (f"PS> lms ls        ({datetime.now():%d.%m.%Y %H:%M})\n{run('ls')}\n\n"
            f"PS> lms ps\n{run('ps')}")
    lines = text.replace("✓ ", "").splitlines()  # в Consolas нет галочки
    font = ImageFont.truetype("consola.ttf", 16)
    w = max(font.getlength(l) for l in lines) + 40
    img = Image.new("RGB", (int(w), 24 * len(lines) + 40), (12, 12, 12))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        color = (120, 200, 255) if line.startswith("PS>") else (220, 220, 220)
        d.text((20, 20 + 24 * i), line, font=font, fill=color)
    img.save(LAB / "results" / "lms_models.png")
    print(text)


if __name__ == "__main__":
    main()
