"""pages.py <test-setup.exe> <out.png>: all pages of the setup and remove window on one sheet, never shown (needs a program compiled with TESTING)"""
import subprocess, sys, tempfile; from pathlib import Path; from PIL import Image
exe, out = Path(sys.argv[1]), sys.argv[2]
with tempfile.TemporaryDirectory(dir=Path(out).parent) as t:
    t = Path(t); d = t/"THRAGGs Car Import Garage"; subprocess.run([str(exe), f"/PICTURES={t}"], timeout=30); subprocess.run([str(exe), "/S", "/NOREGISTRY", "/NOSHORTCUTS", f"/D={d}"], timeout=60, capture_output=True)
    r = t/"remove.exe"; r.write_bytes((d/"THRAGGs Car Import Garage.exe").read_bytes()); (d/"setup.json").write_text("{}"); subprocess.run([str(r), "/uninstall", f"/PICTURES={t}", f"/D={d}"], timeout=30)
    i = [Image.open(x).convert("RGB") for x in sorted(t.glob("*.png"))]; w, h = i[0].size; s = Image.new("RGB", (2*w+10, (len(i)+1)//2*(h+10)), "white")
    for k, x in enumerate(i): s.paste(x, (k % 2*(w+10), k//2*(h+10)))
    s.save(out)
