"""Verified project-specific exact selectors; the generic engine has no PCB ID assumptions."""
import math
import re
from collections import Counter
from . import scene, audit, visual

def vector(x, nonnegative=False):
    return (isinstance(x,list) and len(x)==3 and all(type(v) in (int,float) and
       math.isfinite(v) and (not nonnegative or v>=0) for v in x))

def validate(data, scope):
    if data.get("schema_version")!=1 or not isinstance(data.get("rules"),list):
        raise ValueError("assignments.json schema/rules 无效")
    if len(scope)<3 or not all(isinstance(x,str) and x.strip() for x in scope):
        raise ValueError("请先填项目明确的 scope_path（至少三级）")
    seen=set()
    for r in data["rules"]:
        if not isinstance(r,dict) or not isinstance(r.get("id"),str) or not r["id"].strip() or r["id"] in seen or type(r.get("enabled")) is not bool:
            raise ValueError("规则 ID 或开关无效")
        seen.add(r["id"])
        if not r["enabled"]:
            continue
        for k in ("source_material","target_material"):
            if not isinstance(r.get(k),str) or not r[k].strip():
                raise ValueError(r["id"]+" 缺少 "+k)
        if r["source_material"]==r["target_material"]:
            raise ValueError(r["id"]+" 源和目标材质相同")
        for k in ("source_fingerprint","target_fingerprint"):
            if not isinstance(r.get(k),str) or not re.fullmatch(r"[a-f0-9]{64}",r[k]):
                raise ValueError(r["id"]+" 需要审核报告中的 "+k)
        sels=r.get("selectors")
        if not isinstance(sels,list) or not sels:
            raise ValueError(r["id"]+" selectors 不能为空")
        for s in sels:
            p=s.get("tree_path")
            if not isinstance(p,list) or p[:len(scope)]!=scope or len(p)<=len(scope) or not all(isinstance(x,str) and x for x in p):
                raise ValueError(r["id"]+" 精确路径不在项目范围")
            if not vector(s.get("size"),True) or not vector(s.get("center")):
                raise ValueError(r["id"]+" 几何无效")
    return data

def geo_match(row, sel):
    return (row["tree_path"]==sel["tree_path"] and vector(row.get("size"),True) and vector(row.get("center"))
            and all(math.isclose(a,b,abs_tol=.0005,rel_tol=.002) for a,b in zip(row["size"],sel["size"]))
            and all(math.isclose(a,b,abs_tol=.001,rel_tol=0) for a,b in zip(row["center"],sel["center"])))

def build_plan(rows, fingerprints, data, scope):
    validate(data,scope)
    errors=[]; entries=[]; used=set()
    for rule in data["rules"]:
        if not rule["enabled"]:continue
        source,target=rule["source_material"],rule["target_material"]
        if fingerprints.get(target)!=rule["target_fingerprint"]:
            errors.append(rule["id"]+" 目标基准材质缺失或参数已变化")
            continue
        for sel in rule["selectors"]:
            hits=[r for r in rows if geo_match(r,sel)]
            if len(hits)!=1:
                errors.append(rule["id"]+" 几何命中 {} 个，必须唯一: ".format(len(hits))+str(sel["tree_path"]))
                continue
            row=hits[0]; ident=row["node_id"]
            if row["blocked"] or ident in used:
                errors.append(rule["id"]+" 隐藏/锁定/重复/未知状态: "+ident)
                continue
            used.add(ident)
            current=row["current_material"]
            if current==target and fingerprints.get(target)==rule["target_fingerprint"]:
                state="already_correct"
            elif current==source and fingerprints.get(source)==rule["source_fingerprint"]:
                state="pending"
            else:
                errors.append(rule["id"]+" 当前材质/参数与原值或目标不同，保留人工设置: "+ident)
                continue
            entries.append({"rule_id":rule["id"],"node_id":ident,"tree_path":row["tree_path"],
                "size":row["size"],"center":row["center"],"source":source,
                "source_fingerprint":rule["source_fingerprint"],"target":target,
                "target_fingerprint":rule["target_fingerprint"],"state":state})
    pending=[r for r in entries if r["state"]=="pending"]
    moving={r["node_id"] for r in pending}
    target_set={r["target"] for r in pending}
    if {r["source"] for r in pending}&target_set:
        errors.append("源/目标链式重叠；拆为独立批次")
    anchors={r["current_material"] for r in rows if r["node_id"] not in moving and not r["blocked"]}
    if target_set-anchors:
        errors.append("目标基准未被保留的可用对象使用: "+repr(sorted(target_set-anchors)))
    return {"entries":entries,"errors":errors,"pending":len(pending),
            "already":len(entries)-len(pending),"scope_count":sum(audit.in_scope(r,scope) for r in rows)}

def preflight(lux,data,scope):
    validate(data,scope)
    rows,handles,warnings=scene.read_scene(lux)
    geo_errors=audit.geometry(rows,handles,scope)
    names={r[k] for r in data["rules"] if r["enabled"] for k in ("source_material","target_material")}
    available=set(lux.getSceneMaterials())
    fingerprints={k:audit.signature(v) for k,v in scene.read_material_graphs(lux,sorted(names&available)).items()}
    plan=build_plan(rows,fingerprints,data,scope)
    return plan,handles,{"geometry_errors":geo_errors,"warnings":warnings}

def apply(lux,data,scope,expected):
    fresh,handles,diagnostics=preflight(lux,data,scope)
    if fresh!=expected or fresh["errors"]:
        return {"status":"stopped","error":"预览或场景已改变","plan":fresh}
    result={"status":"complete","changes":[],"diagnostics":diagnostics}
    for entry in fresh["entries"]:
        if entry["state"]!="pending":continue
        attempt={"entry":entry}
        result["changes"].append(attempt)
        try:
            before=visual.material_map(handles)
            ident,source,target=entry["node_id"],entry["source"],entry["target"]
            if before.get(ident)!=source:
                raise RuntimeError("源材质变化")
            raw=scene.read_material_graphs(lux,[source,target])
            if audit.signature(raw[source])!=entry["source_fingerprint"] or audit.signature(raw[target])!=entry["target_fingerprint"]:
                raise RuntimeError("执行前材质参数变化")
            node=handles[ident]
            if not node.isObject():raise RuntimeError("不是叶子对象")
            ret=node.setMaterial(target,link=True)
            lux.sync()
            # Re-read whole tree: detect unexpected object mapping changes.
            _,after_handles,_=scene.read_scene(lux)
            after=visual.material_map(after_handles)
            attempt["actual_material"]=after.get(ident)
            desired=dict(before);desired[ident]=target
            attempt["mapping_delta"]=visual.mapping_delta(desired,after)
            if ret is False or attempt["mapping_delta"]:
                raise RuntimeError("关联回读失败或其他对象变化")
            remain=[target]+([source] if source in after.values() else [])
            reread=scene.read_material_graphs(lux,remain)
            if audit.signature(reread[target])!=entry["target_fingerprint"] or (source in reread and audit.signature(reread[source])!=entry["source_fingerprint"]):
                raise RuntimeError("关联后基准或其他共享源材质参数变化")
            attempt["status"]="complete"
            handles=after_handles
        except Exception as exc:
            attempt["status"]="partial_or_failed"
            attempt["error"]=str(exc)
            result["status"]="partial_or_failed"
            return result
    final,_,_=preflight(lux,data,scope)
    result["final_check"]=final
    if final["errors"] or final["pending"]:
        result["status"]="partial_or_failed"
    return result
