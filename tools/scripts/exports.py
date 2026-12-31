"""exports.py <dll>...: the names a DLL offers to others (reads the file only)"""
import sys, pefile
for f in sys.argv[1:]:
    p=pefile.PE(f,fast_load=True); p.parse_data_directories([0]); print(f.replace("\\","/").split("/")[-1], sorted(e.name.decode() for e in getattr(getattr(p,"DIRECTORY_ENTRY_EXPORT",None),"symbols",[]) if e.name)[:200])
