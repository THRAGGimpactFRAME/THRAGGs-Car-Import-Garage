"""airlines.py <list file> [--write]: puts the height for bought intakes (airfit.py) into the fifth field of the "pane" lines of a list that was made before 31 Dec 2026. Touches nothing else."""
import json,sys; from pathlib import Path
P=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(P/"tools/scripts"),str(P/"launcher")]
import steps
def table():
    up={}
    for l in (P/"tools/logs/airfit.txt").read_text(encoding="utf-8").replace("\t","\n").splitlines():
        c=l.split()
        if len(c)>2: up[steps.model_hash(json.loads((P/"cars"/c[0]/"body.vehicle").read_text(encoding="utf-8-sig"))["model"])]=(float(c[2]),c[0])
    return up
if __name__=="__main__":
    f=Path(sys.argv[1]); up=table(); raw=f.read_text(encoding="utf-8"); rows=raw.splitlines(); n=0; miss=[]
    for i,r in enumerate(rows):
        c=r.split("|")
        if c[0]!="pane": continue
        if c[1] not in up: miss.append(c[1]); continue
        rows[i]="|".join(c[:4]+[f"{up[c[1]][0]:.3f}"]); n+=1
    print(f.name,n,"heights in, without:",miss)
    if "--write" in sys.argv: f.write_text("\n".join(rows)+"\n",encoding="utf-8",newline="\n")
