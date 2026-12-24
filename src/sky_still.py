# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Save stills of the dashboard's torn sky for the PDF report. Run once; the images are kept in docs/assets."""
import base64
import io
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image
from pipeline import ROOT

sys.path.insert(0, str(ROOT / "app"))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SHOTS = {"sky_chart": (1400, 600, .25, .62, .50), "sky_banner": (1400, 270, .74, .80, .5)}  # width, height, gap, sweep, knee


def still(name, w, h, gap, sweep, knee):
    src = (ROOT / "app/sky.py").read_text()
    js = re.search(r'JS = r"""(.*?)export default', src, re.S)[1]
    page = f"""<!DOCTYPE html><body style="margin:0"><div id="r"><canvas style="width:{w}px;height:{h}px;display:block"></canvas></div><pre id="o"></pre><script>{js}
      const S = {{gap: {gap}, sweep: {sweep}, knee: {knee}, mx: 0, my: 0, tears: []}}, r = document.getElementById("r"); paint(r, S)(3);
      document.getElementById("o").textContent = r.querySelector("canvas").toDataURL("image/png");</script>"""
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "s.html"; f.write_text(page)
        out = subprocess.run([CHROME, "--headless=new", "--enable-unsafe-swiftshader", "--force-device-scale-factor=1.5", f"--user-data-dir={t}/p", "--virtual-time-budget=4000", "--dump-dom", f.as_uri()],
                             check=True, capture_output=True, text=True, timeout=90).stdout
    img = Image.open(io.BytesIO(base64.b64decode(re.search(r"base64,([A-Za-z0-9+/=]+)", out)[1]))).convert("RGB")
    (ROOT / "docs/assets").mkdir(parents=True, exist_ok=True)
    img.save(ROOT / f"docs/assets/{name}.jpg", quality=88)
    print(name, img.size)


if __name__ == "__main__":
    for k, v in SHOTS.items():
        still(k, *v)
