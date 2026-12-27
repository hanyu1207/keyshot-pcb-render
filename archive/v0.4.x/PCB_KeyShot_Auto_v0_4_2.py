# -*- coding: utf-8 -*-
"""PCB Render Automation v0.4.2: resumable targeted visual pilot for this PCB.
Run inside KeyShot 2025. Requires installed v0.2 and v0.3.2 sibling scripts.
No BIP save, geometry modification or global source-name replacement.
Default = preview + explicit confirmation; shared anchors in this trial.
"""
import importlib.util
import json
import math
import ntpath
import traceback
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CONFIG=ROOT/"visual_rules.json"
OUTPUT=Path.home()/"KeyShot_PCB_Auto"
STAMP=datetime.now().strftime("%Y%m%d_%H%M%S_%f")
VERSION="0.4.2"

def load(name,filename):
    spec=importlib.util.spec_from_file_location(name,ROOT/filename)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def save(kind,data):
    OUTPUT.mkdir(parents=True,exist_ok=True)
    path=OUTPUT/("PCB_V042_"+STAMP+"_"+kind+".json")
    with path.open("x",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2,default=str)
    print("报告: "+str(path))
    return path

def normpath(s):
    return ntpath.normcase(ntpath.normpath(str(s)))

def is_test_copy(scene,p):
    path=scene.get("file") or ""
    return bool(path and str(path).lower().endswith(".bip") and normpath(path)!=normpath(p["baseline_project_file"]))

def closecolor(a,b):
    return len(a)==len(b) and all(math.isclose(float(x),float(y),abs_tol=1e-5,rel_tol=1e-6) for x,y in zip(a,b))

def inscope(row,p):
    prefix=p["scope_path"]
    return row["tree_path"][:len(prefix)]==prefix and len(row["tree_path"])>len(prefix)

def valid_select(s):
    if not all(isinstance(s.get(k),str) and s[k] for k in ("part","source_material")):
        raise ValueError("规则需明确零件和源材质名称")
    if len(s["size"])!=3 or not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in s["size"]):
        raise ValueError("尺寸必须是三个有限非负数")

def validate(p):
    if p.get("schema_version")!=1 or len(p.get("scope_path",[]))<3 or not p.get("baseline_project_file"):
        raise ValueError("无效配置范围")
    if not 0<p["size_abs_tolerance"]<=0.002 or not 0<p["size_rel_tolerance"]<=0.01:
        raise ValueError("尺寸校验容差超出允许范围")
    seen=set()
    for group in p["appearance_groups"]+p["screen_colors"]:
        if group["id"] in seen or type(group["enabled"]) is not bool:
            raise ValueError("重复 ID 或无效启用状态")
        seen.add(group["id"])
        if "selectors" in group:
            if not group["selectors"] or not group["anchor_material"] or group["anchor_type"] not in ("lux_plastic_simple","lux_metal","lux_diffuse"):
                raise ValueError("无效材质组")
            for s in group["selectors"]:
                valid_select(s)
                if s["source_material"]==group["anchor_material"]:
                    raise ValueError("基准与源材质相同")
        else:
            valid_select(group["selector"])
            for key in ("expected_rgba","target_rgba"):
                if len(group[key])!=4 or not all(type(x) in (int,float) and 0<=x<=1 for x in group[key]):
                    raise ValueError("颜色须为有效 RGBA")
    return p

def geometry_matches(row,s,p):
    return (inscope(row,p) and row["part"]==s["part"]
        and "size" in row and len(row["size"])==3
        and all(math.isclose(a,b,abs_tol=p["size_abs_tolerance"],rel_tol=p["size_rel_tolerance"])
        for a,b in zip(row["size"],s["size"])))

def matches(row,s,p):
    return geometry_matches(row,s,p) and row["current_material"]==s["source_material"]

def graph_signature(lux,m,name):
    """Conservative read-only comparison of the node/parameter inventory.
    Used only to skip equal-looking already configured objects, never to
    mutate an unknown material. Names and node order can differ.
    """
    raw=m.read_material_graphs(lux,[name])[name]
    if raw["errors"] or not raw["nodes"]:
        raise ValueError("材质图信息不完整: "+name)
    nodes=[]
    for n in raw["nodes"]:
        # These known socket-only inputs are reported by KeyShot as
        # value_unavailable even on the real baseline anchors. Compare
        # their markers; do not reject the whole graph for pure sockets.
        known_sockets={"geometry","labels","surface","bumpmap","opacitymap"}
        if any(q.get("value_unavailable") and q["name"] not in known_sockets for q in n["parameters"]):
            raise ValueError("材质参数读取不完整: "+name)
        nodes.append({"type":n["type"],"parameters":sorted(n["parameters"],key=lambda q:q["name"])})
    return sorted(json.dumps(n,sort_keys=True,ensure_ascii=False,default=str) for n in nodes)

def build_plan(rows,p,available,same_appearance):
    errors=[]; groups=[]; screens=[]; used=set(); already=[]
    available=set(available)
    # Reserve exact source matches for enabled selectors before considering
    # already configured candidates of equal geometry.
    selectors=[s for g in p["appearance_groups"] if g["enabled"] for s in g["selectors"]]
    selectors += [g["selector"] for g in p["screen_colors"] if g["enabled"]]
    reserved={str(r["node_id"]) for s in selectors for r in rows if matches(r,s,p)}
    def find(s,label,anchor=None):
        hits=[r for r in rows if matches(r,s,p)]
        state="pending"
        candidates=[r for r in rows if geometry_matches(r,s,p)]
        if not hits and anchor is not None:
            valid=[]
            for r in candidates:
                ident=str(r["node_id"])
                if ident in used or ident in reserved or r["blocked"]:continue
                if same_appearance(r["current_material"],anchor):
                    valid.append(r)
            # Use ID only after checking part, scope, size and current appearance.
            by_id=[r for r in valid if str(r["node_id"])==str(s.get("report_node_id",""))]
            if len(by_id)==1:hits=by_id
            elif len(valid)==1:hits=valid
            else:hits=[]
            state="already_correct"
        if len(hits)!=1:
            details=", ".join("{}:{}".format(r["node_id"],r["current_material"]) for r in candidates) or "无"
            errors.append("{}: {} / {} 无法唯一确认（{} 个源命中；同尺寸对象: {}）".format(
                label,s["part"],s["source_material"],len(hits),details))
            return None
        r=hits[0]
        if r["blocked"] or str(r["node_id"]) in used:
            errors.append("{}: 对象隐藏、锁定、重复或状态未知".format(label));return None
        used.add(str(r["node_id"]))
        if anchor is not None and state=="pending" and same_appearance(r["current_material"],anchor):
            state="already_correct"
        return {"node_id":str(r["node_id"]),"part":r["part"],"source":r["current_material"],
                "original_source":s["source_material"],"size":r["size"],"path":r["tree_path"],"state":state}
    for g in p["appearance_groups"]:
        if not g["enabled"]:continue
        if g["anchor_material"] not in available:
            errors.append("缺少基准材质: "+g["anchor_material"]);continue
        entries=[]
        for s in g["selectors"]:
            e=find(s,g["id"],g["anchor_material"])
            if e:entries.append(e)
        if len(entries)==len(g["selectors"]):
            group={"id":g["id"],"label":g["label"],"anchor":g["anchor_material"],
                   "anchor_type":g["anchor_type"],"entries":entries}
            groups.append(group)
            already.extend({"id":g["id"],"label":g["label"],"entry":e,"target":group["anchor"]}
                           for e in entries if e["state"]=="already_correct")
    source_names={e["source"] for g in groups for e in g["entries"] if e["state"]=="pending"}
    if source_names & {g["anchor"] for g in groups}:
        errors.append("本批次的基准材质和待修改源材质重叠")
    for g in p["screen_colors"]:
        if not g["enabled"]:continue
        e=find(g["selector"],g["id"])
        if not e:continue
        material=e["source"]
        all_users=[r for r in rows if r["current_material"]==material]
        if len(all_users)!=1 or str(all_users[0]["node_id"])!=e["node_id"]:
            errors.append("屏幕材质不是独立使用，拒绝全局改色: "+material);continue
        screens.append({"id":g["id"],"label":g["label"],"entry":e,"expected":g["expected_rgba"],"target":g["target_rgba"]})
    return {"groups":groups,"screens":screens,"errors":errors,"already_correct":already,
            "planned_objects":sum(e["state"]=="pending" for g in groups for e in g["entries"])+len(screens)}

def snapshot(lux,m,v3,p):
    rows,handles,warnings=m.read_scene(lux)
    parts={s["part"] for g in p["appearance_groups"] if g["enabled"] for s in g["selectors"]}|{g["selector"]["part"] for g in p["screen_colors"] if g["enabled"]}
    for r in rows:
        if inscope(r,p) and r["part"] in parts:
            try:
                lo,hi=handles[str(r["node_id"])].getBoundingBox(world=True)
                a,b=v3.xyz(lo),v3.xyz(hi)
                size=[y-x for x,y in zip(a,b)]
                if not all(math.isfinite(x) and x>=0 for x in size):raise ValueError("无效尺寸")
                r["size"]=size
            except Exception as ex:
                warnings.append("尺寸读取失败 {}: {}".format(r["node_id"],ex))
    return rows,handles,warnings

def screen_param(lux,v3,g,allow_target=False):
    material=g["entry"]["source"]
    appearance,node=v3.current_appearance(lux,material)
    if appearance["type"]!="lux_diffuse" or appearance["node_types"]!=["__root","lux_diffuse"]:
        raise ValueError("屏幕表面类型或图节点已变化")
    at_target=closecolor(appearance["color"],g["target"])
    if not closecolor(appearance["color"],g["expected"]) and not (allow_target and at_target):
        raise ValueError("屏幕颜色与原值/目标值不同，保留人工设置")
    param=node.getParameter("diffuse")
    if param.isPure() or v3.has_input_edge(node,"diffuse"):
        raise ValueError("屏幕颜色不可直接调整或已连接纹理")
    return param,at_target

def preflight(lux,m,v3,p):
    rows,handles,warnings=snapshot(lux,m,v3,p)
    appearance_cache={}
    graph_cache={}
    def appearance(name):
        if name not in appearance_cache:
            appearance_cache[name]=v3.current_appearance(lux,name)[0]
        return appearance_cache[name]
    def signature(name):
        if name not in graph_cache:
            graph_cache[name]=graph_signature(lux,m,name)
        return graph_cache[name]
    def same(name,anchor):
        try:
            if name==anchor:return bool(appearance(anchor))
            return appearance(name)==appearance(anchor) and signature(name)==signature(anchor)
        except Exception:
            return False
    plan=build_plan(rows,p,lux.getSceneMaterials(),same)
    for g in plan["groups"]:
        try:
            aa=appearance(g["anchor"])
            if aa["type"]!=g["anchor_type"]:raise ValueError("基准材质类型已变化")
            g["anchor_appearance"]=aa
        except Exception as ex:plan["errors"].append(g["id"]+": "+str(ex))
    for g in plan["screens"]:
        try:
            _,at_target=screen_param(lux,v3,g,allow_target=True)
            if at_target:
                g["entry"]["state"]="already_correct"
                plan["already_correct"].append({"id":g["id"],"label":g["label"],"entry":g["entry"],"target":g["target"]})
                plan["planned_objects"]-=1
        except Exception as ex:plan["errors"].append(g["id"]+": "+str(ex))

    return plan,handles,warnings

def material_map(handles):
    """Reread the named material assigned to every scene object."""
    result={}
    for ident,node in handles.items():
        result[ident]=node.getMaterial()
    return result

def mapping_delta(expected,actual):
    return [{"node_id":k,"expected":expected.get(k),"actual":actual.get(k)}
            for k in sorted(set(expected)|set(actual))
            if expected.get(k)!=actual.get(k)]

def assign_group(lux,m,v3,g,handles):
    """Explicitly link ONLY selected leaf objects to existing anchors.
    No cloning or writes to anchor/source shader parameters. Roles using
    the same anchor share its material; independent fine tuning requires
    unlinking first. Verify all object assignments after each operation.
    """
    changes=[]; error=None
    skipped=[e for e in g["entries"] if e["state"]=="already_correct"]
    target=g["anchor"]
    for e in g["entries"]:
        if e["state"]=="already_correct":continue
        attempt={"node":e,"target":target,"link":True}
        before=None
        try:
            node=handles[e["node_id"]]
            before=material_map(handles)
            if not node.isObject():raise RuntimeError("目标不是叶子零件")
            if before[e["node_id"]]!=e["source"]:raise RuntimeError("源材质已变化")
            source=e["source"]
            shared=sum(x==source for x in before.values())>1
            source_appearance=v3.current_appearance(lux,source)[0] if shared else None
            anchor_appearance=v3.current_appearance(lux,target)[0]
            if anchor_appearance!=g["anchor_appearance"]:
                raise RuntimeError("基准材质外观已变化")
            attempt["before_material"]=before[e["node_id"]]
            ret=node.setMaterial(target,link=True)
            attempt["api_return"]=repr(ret)
            lux.sync()
            after=material_map(handles)
            actual=after[e["node_id"]]
            attempt["actual_material"]=actual
            expected=dict(before);expected[e["node_id"]]=actual
            delta=mapping_delta(expected,after)
            if delta:attempt["mapping_mismatches"]=delta
            if ret is False:raise RuntimeError("setMaterial 返回 False")
            if delta:raise RuntimeError("材质关联回读不符合预期")
            aa,_=v3.current_appearance(lux,actual)
            attempt["actual_appearance"]=aa
            if aa!=g["anchor_appearance"]:
                raise RuntimeError("关联材质外观与基准不一致")
            if actual!=target:
                if graph_signature(lux,m,actual)!=graph_signature(lux,m,target):
                    raise RuntimeError("名称不同，且材质图与基准不一致")
                attempt["verification"]="appearance_and_graph_match; material_link_not_confirmed"
            else:
                attempt["verification"]="linked_name_confirmed"
            if shared and v3.current_appearance(lux,source)[0]!=source_appearance:
                raise RuntimeError("其他对象仍使用的源材质外观发生变化")
            changes.append(attempt)
        except Exception as ex:
            attempt["error"]=str(ex)
            try:
                attempt["actual_material"]=handles[e["node_id"]].getMaterial()
                attempt["materials_now"]=list(lux.getSceneMaterials())
                if before is not None:
                    attempt["observed_changes"]=mapping_delta(before,material_map(handles))
            except Exception as read_ex:
                attempt["readback_error"]=str(read_ex)
            error=attempt
            print("[STOP] {} | {} -> {} | 实际: {} | {}".format(
                e["part"],e["source"],target,attempt.get("actual_material"),ex))
            break
    return {"id":g["id"],"label":g["label"],"anchor":target,
            "assignment":"linked_existing_material","changes":changes,"skipped":skipped,
            "error":error,"status":"complete" if error is None else "partial_or_failed"}

def apply_screen(lux,v3,g):
    try:
        param,_=screen_param(lux,v3,g)
        target=tuple(float(x) for x in g["target"])
        try:
            result=param.setValue(target)
            if result is False:raise RuntimeError("setValue 返回 False")
        except Exception as ex:
            # Only fallback if KeyShot explicitly requests RGB length 3 and
            # confirms original RGBA is still present.
            msg=str(ex).lower()
            if "size 3" not in msg or not closecolor(list(param.getValue()),g["expected"]):
                raise
            result=param.setValue(target[:3])
            if result is False:raise RuntimeError("setValue RGB 返回 False")
        lux.sync()
        aa,_=v3.current_appearance(lux,g["entry"]["source"])
        if not closecolor(aa["color"],g["target"]):
            raise RuntimeError("颜色回读未匹配预期")
        return {"id":g["id"],"status":"complete","material":g["entry"]["source"],"color":aa["color"]}
    except Exception as ex:
        return {"id":g["id"],"status":"partial_or_failed","error":str(ex)}

def apply(lux,m,v3,p,expected,scene):
    if lux.getSceneInfo().get("file")!=scene.get("file") or not is_test_copy(scene,p):
        return {"status":"stopped","error":"未确认独立测试 BIP 或路径变化"}
    fresh,handles,warnings=preflight(lux,m,v3,p)
    if fresh!=expected or fresh["errors"]:
        return {"status":"stopped","error":"预览计划已变化","preflight":fresh}
    result={"version":VERSION,"status":"complete","groups":[],"screens":[],"warnings":warnings,
            "assignment_mode":"linked_existing_material","already_correct":fresh["already_correct"]}
    # Explicit target-only links; stop on first unexpected result.
    for g in fresh["groups"]:
        out=assign_group(lux,m,v3,g,handles)
        result["groups"].append(out)
        print(g["label"]+": "+out["status"])
        if out["status"]!="complete":
            result["status"]="partial_or_failed";return result
    for g in fresh["screens"]:
        if g["entry"]["state"]=="already_correct":
            result["screens"].append({"id":g["id"],"status":"already_correct"})
            print(g["label"]+": already_correct")
            continue
        try:
            before=material_map(handles)
            users=[k for k,val in before.items() if val==g["entry"]["source"]]
            if users!=[g["entry"]["node_id"]]:
                out={"id":g["id"],"status":"partial_or_failed","error":"屏幕材质使用范围变化","users":users}
            else:
                out=apply_screen(lux,v3,g)
                delta=mapping_delta(before,material_map(handles))
                if delta:
                    out.update(status="partial_or_failed",mapping_mismatches=delta)
        except Exception as ex:
            out={"id":g["id"],"status":"partial_or_failed","error":str(ex)}
        if out["status"]!="complete":
            print("[STOP] {} | {}".format(g["label"],out.get("error","材质映射变化，请查看报告")))
        result["screens"].append(out)
        print(g["label"]+": "+out["status"])
        if out["status"]!="complete":
            result["status"]="partial_or_failed";return result
    final,_,_=preflight(lux,m,v3,p)
    result["final_check"]={"planned_objects":final["planned_objects"],"already_correct":len(final["already_correct"]),"errors":final["errors"]}
    if final["errors"] or final["planned_objects"]:
        result["status"]="partial_or_failed"
        print("[STOP] 最终复查还有未完成或冲突规则，请查看结果报告")
    return result

def main(lux):
    if not lux.hasContents():print("请打开 PCB 测试工程");return
    p=validate(json.loads(CONFIG.read_text(encoding="utf-8-sig")))
    m=load("pcb_v02_helper","PCB_KeyShot_Auto_v0_2.py")
    v3=load("pcb_v032_helper","PCB_KeyShot_Auto_v0_3_2.py")
    scene=lux.getSceneInfo()
    plan,_,warnings=preflight(lux,m,v3,p)
    path=save("preview",{"version":VERSION,"scene":scene,"plan":plan,"warnings":warnings})
    print("PCB Auto "+VERSION+" | 断点续跑 / 保留已完成对象")
    print("已确认完成: "+str(len(plan["already_correct"])))
    for a in plan["already_correct"]:
        print("[SKIP] {} | {} / {} | 已达到目标".format(a["label"],a["entry"]["node_id"],a["entry"]["source"]))
    print("预计剩余修改对象: "+str(plan["planned_objects"]))
    for g in plan["groups"]:
        print("{} | 待修改 {} 个 | 关联现有材质 {}".format(g["label"],sum(e["state"]=="pending" for e in g["entries"]),g["anchor"]))
    for g in plan["screens"]:
        if g["entry"]["state"]=="pending":print("{} | {} -> RGBA {}".format(g["label"],g["entry"]["source"],g["target"]))
    for e in plan["errors"]:print("[STOP] "+e)
    if plan["errors"]:
        print("预检冲突，未执行修改；请检查 [STOP] 中的同尺寸零件及实际材质名称。")
        return
    if not plan["planned_objects"]:
        print("所有启用规则已经符合目标，无需重复修改。")
        save("result",{"version":VERSION,"status":"complete","already_correct":plan["already_correct"],"changes":[],"preview":str(path)})
        print("执行结果: complete")
        return
    if not is_test_copy(scene,p):
        print("当前仍是原始 BIP 或未保存文件。请先另存为不同文件，例如 超声波流量计_外观测试.bip。")
        return
    if lux.isHeadless():return
    mode=globals().get("PCB_MODE","dialog")
    if mode=="preview":return
    if mode=="apply":
        exp=globals().get("PCB_TEST_BIP","")
        if not exp or normpath(exp)!=normpath(scene["file"]) or globals().get("PCB_CONFIRM")!="APPLY_TEST_COPY":
            print("直接执行确认或当前 BIP 路径不一致");return
    elif mode=="dialog":
        opts=lux.getInputDialog(title="PCB Auto V0.4.2 断点续跑",
            desc="LCD 绿色板 / 深色外框 / 试用绿色屏幕，USB 银灰外部结构，SW1 与 LDO1 深色。"
                 "自动跳过已确认外观，继续剩余对象；同基准角色可能共享材质，局部精调前需解除关联。不会自动保存 BIP。",
            values=[("ack",lux.DIALOG_CHECK,"确认测试 BIP，接受共享材质试用",False),
                    ("token",lux.DIALOG_TEXT,"将 CANCEL 改为 APPLY 执行","CANCEL")])
        if not opts or not opts.get("ack") or opts.get("token")!="APPLY":
            print("仅预览，未修改场景。");return
    else:print("无效模式");return
    result=apply(lux,m,v3,p,plan,scene)
    result["preview"]=str(path)
    save("result",result)
    print("执行结果: "+result["status"])
    if result["status"]!="complete":
        print("检测到执行异常。不要保存本测试副本；查看结果报告。")
    else:
        print("已完成外观试用。请检查屏幕、外框、USB、SW1 后手动决定是否保存该副本。")

if __name__=="__main__" or __name__=="__console__":
    try:
        import lux
        main(lux)
    except Exception:
        print(traceback.format_exc())
        print("停止；若产生部分变化，不保存测试副本。")
