"""axletest.py: moves the axles of the base car's three files in memory and checks every table still fits together (writes nothing)"""
import sys,glob; sys.path[:0]=["src/vehicle-forge","src/vehicle-forge/compiler","src/vehicle-forge/research","src/vehicle-forge/studio"]
import numpy as np,struct
from pathlib import Path
from reference_fragment import ReferenceFragment
import reference_data
from axle_width import widen
from native_preflight import verify_pose
for p in sorted(glob.glob("appdata/Local/VehicleForge/References/*/phoenix*.zft")):
    r=reference_data.extract(Path(p)); F=ReferenceFragment(Path(p)); F.v=F.v if isinstance(F.v,bytearray) else bytearray(F.v); widen(F,r,(.02,.05)); v=F.v
    sk=F.ptr(F.draw+24); n,=struct.unpack_from("<H",v,sk+108); st=F.ptr(sk+40); M=lambda f: np.frombuffer(bytes(v),"<f4",n*16,F.ptr(sk+f)).reshape(n,4,4)[:,:,:3]
    par=[struct.unpack_from("<H",v,st+80*j+70)[0] for j in range(n)]; w=verify_pose(par,M(56),M(48))
    ix={b["name"]:b["index"] for b in r["drawable"]["skeleton"]}; old={b["name"]:b["pivot"] for b in r["drawable"]["skeleton"]}
    moved=[k for k in ix if abs(np.asarray(w[ix[k]]).reshape(4,-1)[3,0]-old[k][0])>1e-4]
    print(p[-16:],{k:[round(float(x),4) for x in np.asarray(w[ix[k]]).reshape(4,-1)[3,:3]] for k in ("wheel_lf","wheel_rf","wheel_lr","wheel_rr","hub_rr","chassis")},"moved",len(moved),[m for m in moved if "wheel" not in m and "link" not in m and "sus" not in m and "hub" not in m and "brake" not in m and "cal" not in m and "camber" not in m][:12])
