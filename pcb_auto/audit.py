"""Read-only whole-scene or explicitly scoped audit, with raw API material values."""
from collections import Counter, defaultdict
import hashlib
import json
import math
import re
from . import scene, appearance, VERSION

def in_scope(row, scope):
    path = row["tree_path"]
    return not scope or (path[:len(scope)] == scope and len(path)>len(scope))

def geometry(rows, handles, scope=None):
    failures=[]
    for row in rows:
        if not in_scope(row, scope):
            continue
        try:
            lo,hi=handles[row["node_id"]].getBoundingBox(world=True)
            a,b=appearance.xyz(lo),appearance.xyz(hi)
            if not all(math.isfinite(x) for x in a+b) or any(y<x for x,y in zip(a,b)):
                raise ValueError("无效几何数据")
            row["size"]=[y-x for x,y in zip(a,b)]
            row["center"]=[(x+y)/2 for x,y in zip(a,b)]
        except Exception as exc:
            row["blocked"]=True
            failures.append({"node_id":row["node_id"],"part":row["part"],"error":str(exc)})
    return failures

def family(part, config):
    # Entire leaf name only. A family does not specify physical subpart.
    hits=[r["id"] for r in config["families"] if re.fullmatch(r["part_regex"],part)]
    return hits[0] if len(hits)==1 else ("ambiguous" if hits else "unknown")

def signature(raw):
    """Hash readable node/parameter inventory, not shader topology or physical equivalence.
    Refuse unfinished/unreadable graphs, other than known pure sockets from the historical API.
    """
    if raw.get("errors") or not raw.get("nodes"):
        return None
    sockets={"geometry","labels","surface","bumpmap","opacitymap"}
    try:
        nodes=[]
        for node in raw["nodes"]:
            if any(q.get("value_unavailable") and q["name"] not in sockets for q in node["parameters"]):
                return None
            nodes.append(json.dumps({"type":node["type"],
                "parameters":sorted(node["parameters"],key=lambda q:q["name"])},
                sort_keys=True,ensure_ascii=False,allow_nan=False))
        return hashlib.sha256(json.dumps(sorted(nodes),ensure_ascii=False).encode("utf-8")).hexdigest()
    except (TypeError,ValueError,KeyError):
        return None

def material_data(lux, names):
    raw=scene.read_material_graphs(lux,names)
    out={}
    for name,g in raw.items():
        r={"fingerprint":signature(g),"graph":g}
        try:
            a,_=appearance.current_appearance(lux,name)
            r["simple_appearance"]=a
            # A converted graph can retain its disconnected old diffuse node.
            # When the active root can be read, do not present that node as the active shader.
            active_verified=False
            try:
                graph=lux.getMaterialGraph(name)
                edge=graph.getRoot().getInputEdge("surface")
                if edge and edge.isEnabled():
                    active_type=appearance.type_name(edge.getSourceNode())
                    r["active_surface_type"]=active_type
                    active_verified=True
            except Exception:
                pass
            r["active_surface_verified"]=active_verified
            if active_verified and r["active_surface_type"]!=a["type"]:
                r["inactive_simple_appearance"]=r.pop("simple_appearance")
                r["blue_candidate"]=False
                out[name]=r
                continue
            rgb=a.get("color",[])[:3]
            r["blue_candidate"]=bool(a["type"]=="lux_diffuse" and len(rgb)==3
                 and rgb[2]>rgb[1]+0.08 and rgb[2]>rgb[0]+0.08)
        except Exception as exc:
            r["simple_appearance_error"]=str(exc)
            r["blue_candidate"]=False
        out[name]=r
    return out

def scan(lux, classification, scope=None, project=None):
    rows,handles,warnings=scene.read_scene(lux)
    errors=geometry(rows,handles,scope)
    selected=[r for r in rows if in_scope(r,scope)]
    mats=material_data(lux, sorted({r["current_material"] for r in rows if r["current_material"]}))
    counts=Counter()
    for r in selected:
        r["family"]=family(r["part"],classification)
        counts[(r["family"],r["part"],r["current_material"])]+=1
    scope_counts=Counter(tuple(r["tree_path"][:3]) for r in rows if len(r["tree_path"])>3)
    blue=[{"material":name,"count":sum(r["current_material"]==name for r in selected)}
          for name,v in mats.items() if v["blue_candidate"] and any(r["current_material"]==name for r in selected)]
    out={"version":VERSION,"status":"audit_only","project":project,"scene":lux.getSceneInfo(),
         "keyshot_version":lux.getKeyShotVersion(),"scope_path":scope or [],
         "object_count":len(rows),"scope_count":len(selected),"material_count":len(mats),
         "scope_candidates":[{"path":list(k),"count":v} for k,v in scope_counts.most_common()],
         "family_counts":dict(Counter(r["family"] for r in selected)),
         "material_counts":dict(Counter(r["current_material"] for r in selected)),
         "blue_candidates":blue,"blocked_count":sum(r["blocked"] for r in selected),
         "materials":mats,"objects":selected,"geometry_errors":errors,"warnings":warnings,
         "units":"World coordinates from KeyShot, no unit or color-space conversion.",
         "warning":"Family and blue appearance are candidates, not confirmed physical material. Fingerprint is node/parameter inventory only."}
    return out,counts
