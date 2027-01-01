"""Turns the 10 shortest contracts into pictures (150 DPI, grey, a little turned and blurred), as a real scan.

uv run --with pillow python make_scans.py
"""
import re, subprocess, tempfile
from pathlib import Path

from PIL import Image, ImageFilter

import fetch, reader

chosen = sorted(fetch.sample(), key=lambda c: max(b.page for b in reader.parse(str(c[2]))))[:10]
for title, _, path in chosen:
    target = fetch.DATA / "scans" / path.name
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([reader.LIT, "screenshot", str(path), "--dpi", "150", "-o", folder, "-q"], check=True)
        files = sorted(Path(folder).glob("*.png"), key=lambda f: int(re.findall(r"\d+", f.stem)[-1]))
        pages = [Image.open(f).convert("L").rotate(0.6, fillcolor=255, resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.6)) for f in files]
        pages[0].save(target, save_all=True, append_images=pages[1:], resolution=150)
    print(len(files), "pages", title[:70])
