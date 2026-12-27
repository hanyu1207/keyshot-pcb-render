"""Offline capture of an audited PCB's observed material inventory.
No lux, scene access, network or active rule writes. Output has no world geometry,
node IDs, scene paths or net names. Review before publishing (material/ref names).
"""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pcb_auto.audit import signature

REF = re.compile(r"(?:R|C|U|D|Y|LDO|J|P|USB|SW|LCD)\d+")
FAMILIES = {"resistor","capacitor","ic","diode","crystal","ldo","connector","usb","switch","lcd"}

def count_rows(rows):
    return Counter((r["family"],r["part"],r["current_material"]) for r in rows)

def read_csv(path):
    out=Counter()
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            key=tuple(row[k] for k in ("family","part","current_material"))
            count=int(row["object_count"])
            if count<=0 or key in out:
                raise ValueError("CSV count invalid or duplicate")
            out[key]=count
    return out

def numeric(value):
    if type(value) is bool or value is None:
        return True
    if type(value) in (int,float):
        return math.isfinite(value)
    if type(value) is list:
        return all(numeric(v) for v in value)
    return False

def clean_graph(graph):
    # Preserve API numeric values and missing-socket markers; explicitly omit
    # free-text values, which might contain local paths or texture filenames.
    nodes=[]
    for node in graph["nodes"]:
        params=[]
        for param in node["parameters"]:
            p={k:param[k] for k in ("name","type") if k in param}
            if "value" in param:
                if numeric(param["value"]):
                    p["value"]=param["value"]
                else:
                    p["value_redacted"]=True
            if param.get("value_unavailable"):
                p["value_unavailable"]=True
            params.append(p)
        nodes.append({"type":node["type"],"parameters":params})
    return {"nodes":nodes,"error_count":len(graph.get("errors",[]))}

def capture(a, csv_counts=None):
    if a.get("status")!="audit_only" or not str(a.get("version","")).startswith("0.5."):
        raise ValueError("requires PCB Auto 0.5 audit_only report")
    rows=a["objects"]
    if len(rows)!=a["scope_count"] or not rows or a.get("geometry_errors") or a.get("warnings") or a.get("blocked_count"):
        raise ValueError("incomplete/blocked audit; check original report")
    if len({r["node_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate object ID")
    if any(r.get("blocked") for r in rows):
        raise ValueError("blocked object")
    counts=count_rows(rows)
    if csv_counts is not None and counts!=csv_counts:
        raise ValueError("JSON/CSV mismatch")
    material_counts=Counter(r["current_material"] for r in rows)
    family_counts=Counter(r["family"] for r in rows)
    if material_counts!=a["material_counts"] or family_counts!=a["family_counts"]:
        raise ValueError("audit count mismatch")
    blue=Counter({m:n for m,n in material_counts.items() if a["materials"][m].get("blue_candidate")})
    if blue!=Counter({x["material"]:x["count"] for x in a["blue_candidates"]}):
        raise ValueError("blue candidate count mismatch")
    mats={}
    for name,n in sorted(material_counts.items()):
        rec=a["materials"][name]; graph=rec["graph"]
        fp=signature(graph)
        if not fp or rec["fingerprint"]!=fp:
            raise ValueError("missing/changed graph fingerprint: "+name)
        clean=clean_graph(graph)
        known=[n for n in clean["nodes"] if n["type"]["name"] not in ("__root","lux_const_color")]
        # Only call a type active if the originating scanner verified the root.
        observed=rec.get("active_surface_type") if rec.get("active_surface_verified") else (known[0]["type"]["name"] if len(known)==1 else None)
        params={p["name"]:p["value"] for node in known if node["type"]["name"]==observed for p in node["parameters"] if "value" in p} if sum(node["type"]["name"]==observed for node in known)==1 else {}
        mats[name]={"object_count":n,"fingerprint":fp,"surface_type_observed":observed,
                    "active_surface_verified":bool(rec.get("active_surface_verified")),
                    "blue_candidate":bool(rec.get("blue_candidate")),
                    "parameters":params,"graph":clean}
    # Reference designators are kept only for explicit device families;
    # unknown/nonmatching leaf names are aggregated to avoid publishing net names.
    usage=Counter()
    for (family,part,material),n in counts.items():
        ref=part if family in FAMILIES and REF.fullmatch(part) else None
        usage[(family,ref or "",material)]+=n
    return {"schema_version":1,"status":"observed_reference_only","audit_version":a["version"],
            "keyshot_version":a["keyshot_version"],"object_count":len(rows),
            "material_count":len(mats),"geometry_error_count":len(a["geometry_errors"]),
            "csv_cross_checked":csv_counts is not None,
            "blue_material_count":len(blue),"blue_object_count":sum(blue.values()),
            "family_counts":dict(sorted(family_counts.items())),
            "materials":mats,
            "usage":[{"family":f,"ref":p or None,"material":m,"object_count":n} for (f,p,m),n in sorted(usage.items())],
            "notes":["Observed scene data only; not an executable set of rules.",
                     "Parameter values are raw API values; color space and units not converted.",
                     "Fingerprint refers to original readable node inventory, not graph topology.",
                     "No coordinates, node IDs, scene path, net names or source CSV retained; review names before publishing.",
                     "A blue candidate is not a verified error; physical subpart roles require review."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit",type=Path)
    parser.add_argument("--csv",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    a=json.loads(args.audit.read_text(encoding="utf-8-sig"))
    result=capture(a,read_csv(args.csv) if args.csv else None)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n")
    print("Captured {} objects / {} materials; {} blue candidates; {}".format(result["object_count"],result["material_count"],result["blue_object_count"],args.out))

if __name__=="__main__":
    main()
