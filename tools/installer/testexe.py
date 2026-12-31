"""testexe.py <package folder "app"> <out folder> [version]: setup programs for tests out of a finished package, compiled with TESTING (/TESTSTOP=, /PICTURES=)"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); import pack
app, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); print(pack.setup(app, out, sys.argv[3] if len(sys.argv) > 3 else "1.0.0", testing=True))
