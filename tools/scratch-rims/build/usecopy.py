"""every import that would come from src/vehicle-forge comes from src/vehicle-forge-rims instead (helper scripts in tools/scripts put the original on the path themselves)"""
import sys
from pathlib import Path
from importlib.machinery import PathFinder
ROOT = Path(__file__).resolve().parents[3]; OLD, NEW = ROOT/"src/vehicle-forge", ROOT/"src/vehicle-forge-rims"
def turn(p):
    try: q = Path(p or ".").resolve()
    except OSError: return p
    return str(NEW/q.relative_to(OLD)) if q.is_relative_to(OLD) else p
class Finder:
    @staticmethod
    def find_spec(name, path=None, target=None): return PathFinder.find_spec(name, [turn(p) for p in (sys.path if path is None else path)], target)
sys.meta_path.insert(0, Finder)
def check():
    bad = sorted(n for n, m in list(sys.modules.items()) if getattr(m, "__file__", None) and Path(m.__file__).resolve().is_relative_to(OLD))
    if bad: raise SystemExit("taken from the original instead of the copy: "+", ".join(bad))
