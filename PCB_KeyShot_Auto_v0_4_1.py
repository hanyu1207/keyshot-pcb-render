# -*- coding: utf-8 -*-
"""PCB Render Automation v0.4.1: targeted linked-material visual pilot for this PCB.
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
VERSION="0.4.1"

def load(name,filename):
    spec=importlib.util.spec_from_file_location(name,ROOT/filename)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def save(kind,data):
    OUTPUT.mkdir(parents=True,exist_ok=True)
    path=OUTPUT/("PCB_V041_"+STAMP+"_"+kind+".json")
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

def matches(row,s,p):
    return (inscope(row,p) and row["part"]==s["part"] and row["current_material"]==s["source_material"]
        and "size" in row and all(math.isclose(a,b,abs_tol=p["size_abs_tolerance"],rel_tol=p["size_rel_tolerance"])
        for a,b in zip(row["size"],s["size"])))

def build_plan(rows,p,available):
    errors=[]; groups=[]; screens=[]; used=set()
    available=set(available)
    def find(s,label):
        hits=[r for r in rows if matches(r,s,p)]
        if len(hits)!=1:
            errors.append("{}: {} / {} 尺寸命中 {} 个（必须唯一）".format(label,s["part"],s["source_material"],len(hits)))
            return None
        r=hits[0]
        if r["blocked"] or str(r["node_id"]) in used:
            errors.append("{}: 对象隐藏、锁定、重复或状态未知".format(label));return None
        used.add(str(r["node_id"]))
        return {"node_id":str(r["node_id"]),"part":r["part"],"source":r["current_material"],"size":r["size"],"path":r["tree_path"]}
    for g in p["appearance_groups"]:
        if not g["enabled"]:continue
        if g["anchor_material"] not in available:
            errors.append("缺少基准材质: "+g["anchor_material"]);continue
        entries=[]
        for s in g["selectors"]:
            e=find(s,g["id"])
            if e:entries.append(e)
        if len(entries)==len(g["selectors"]):
            groups.append({"id":g["id"],"label":g["label"],"anchor":g["anchor_material"],
                           "anchor_type":g["anchor_type"],"entries":entries})
    source_names={e["source"] for g in groups for e in g["entries"]}
    if source_names & {g["anchor"] for g in groups}:
        errors.append("本批次的基准材质和源材质重叠")
    for g in p["screen_colors"]:
        if not g["enabled"]:continue
        e=find(g["selector"],g["id"])
        if not e:continue
        material=e["source"]
        all_users=[r for r in rows if r["current_material"]==material]
        if len(all_users)!=1 or str(all_users[0]["node_id"])!=e["node_id"]:
            errors.append("屏幕材质不是独立使用，拒绝全局改色: "+material);continue
        screens.append({"id":g["id"],"label":g["label"],"entry":e,"expected":g["expected_rgba"],"target":g["target_rgba"]})
    return {"groups":groups,"screens":screens,"errors":errors,
            "planned_objects":sum(len(g["entries"]) for g in groups)+len(screens)}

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

def screen_param(lux,v3,g):
    material=g["entry"]["source"]
    appearance,node=v3.current_appearance(lux,material)
    if appearance["type"]!="lux_diffuse" or appearance["node_types"]!=["__root","lux_diffuse"]:
        raise ValueError("屏幕表面类型或图节点已变化")
    if not closecolor(appearance["color"],g["expected"]):
        raise ValueError("屏幕颜色已修改，保留人工设置")
    param=node.getParameter("diffuse")
    if param.isPure() or v3.has_input_edge(node,"diffuse"):
        raise ValueError("屏幕颜色不可直接调整或已连接纹理")
    return param

def preflight(lux,m,v3,p):
    rows,handles,warnings=snapshot(lux,m,v3,p)
    plan=build_plan(rows,p,lux.getSceneMaterials())
    for g in plan["groups"]:
        try:
            appearance,_=v3.current_appearance(lux,g["anchor"])
            if appearance["type"]!=g["anchor_type"]:raise ValueError("基准材质类型已变化")
            g["anchor_appearance"]=appearance
        except Exception as ex:plan["errors"].append(g["id"]+": "+str(ex))
    for g in plan["screens"]:
        try:screen_param(lux,v3,g)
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

def assign_group(lux,v3,g,handles):
    """Explicitly link ONLY selected leaf objects to existing anchors.
    No cloning or writes to anchor/source shader parameters. Roles using
    the same anchor share its material; independent fine tuning requires
    unlinking first. Verify all object assignments after each operation.
    """
    changes=[]; error=None
    target=g["anchor"]
    for e in g["entries"]:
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
            expected=dict(before);expected[e["node_id"]]=target
            delta=mapping_delta(expected,after)
            if delta:attempt["mapping_mismatches"]=delta
            if ret is False:raise RuntimeError("setMaterial 返回 False")
            if delta:raise RuntimeError("材质关联回读不符合预期")
            aa,_=v3.current_appearance(lux,actual)
            attempt["actual_appearance"]=aa
            if aa!=g["anchor_appearance"]:
                raise RuntimeError("关联材质外观与基准不一致")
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
            "assignment":"linked_existing_material","changes":changes,
            "error":error,"status":"complete" if error is None else "partial_or_failed"}

def apply_screen(lux,v3,g):
    try:
        param=screen_param(lux,v3,g)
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
            "assignment_mode":"linked_existing_material"}
    # Explicit target-only links; stop on first unexpected result.
    for g in fresh["groups"]:
        out=assign_group(lux,v3,g,handles)
        result["groups"].append(out)
        print(g["label"]+": "+out["status"])
        if out["status"]!="complete":
            result["status"]="partial_or_failed";return result
    for g in fresh["screens"]:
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
    return result

def main(lux):
    if not lux.hasContents():print("请打开 PCB 测试工程");return
    p=validate(json.loads(CONFIG.read_text(encoding="utf-8-sig")))
    m=load("pcb_v02_helper","PCB_KeyShot_Auto_v0_2.py")
    v3=load("pcb_v032_helper","PCB_KeyShot_Auto_v0_3_2.py")
    scene=lux.getSceneInfo()
    plan,_,warnings=preflight(lux,m,v3,p)
    path=save("preview",{"version":VERSION,"scene":scene,"plan":plan,"warnings":warnings})
    print("PCB Auto "+VERSION+" | 按零件关联现有材质（不复制）")
    print("预计修改对象: "+str(plan["planned_objects"]))
    for g in plan["groups"]:print("{} | {} 个 | 关联现有材质 {}".format(g["label"],len(g["entries"]),g["anchor"]))
    for g in plan["screens"]:print("{} | {} -> RGBA {}".format(g["label"],g["entry"]["source"],g["target"]))
    for e in plan["errors"]:print("[STOP] "+e)
    if plan["errors"] or not plan["planned_objects"]:return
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
        opts=lux.getInputDialog(title="PCB Auto V0.4.1 外观试用",
            desc="LCD 绿色板 / 深色外框 / 试用绿色屏幕，USB 银灰外部结构，SW1 与 LDO1 深色。"
                 "试用版关联现有材质；同基准角色共享材质，局部精调前需解除关联。不会自动保存 BIP。",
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
