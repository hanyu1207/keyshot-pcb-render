# -*- coding: utf-8 -*-
"""PCB KeyShot Auto v0.3.2: guarded style preset, geometry inspection and KMP export.
For KeyShot Studio 2025 (API 14.0, Python 3.12).
Requires the previously installed v0.1/v0.2 scripts in the same directory.
All modifications opt-in. Never saves BIP automatically or merges uncertain materials.
"""
import collections
import importlib.util
import json
import math
import ntpath
import re
import runpy
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILE = ROOT / "material_style_profile.json"
OUTPUT = Path.home() / "KeyShot_PCB_Auto"
STAMP = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
VERSION = "0.3.2"


def load_module():
    path = ROOT / "PCB_KeyShot_Auto_v0_2.py"
    spec = importlib.util.spec_from_file_location("pcb_auto_v02", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def save(kind, data):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / ("PCB_V032_" + STAMP + "_" + kind + ".json")
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    print("报告: " + str(path))
    return path


def close(a, b):
    return isinstance(a, (int, float)) and not isinstance(a, bool) and math.isclose(a, b, abs_tol=1e-5, rel_tol=1e-6)


def close_color(a,b):
    return isinstance(a,(list,tuple)) and isinstance(b,(list,tuple)) and len(a)==len(b) and all(close(x,y) for x,y in zip(a,b))


def type_name(node):
    t = node.getType()
    return str(t["name"])


def current_appearance(lux, name):
    nodes = list(lux.getMaterialGraph(name).getNodes())
    surfaces = [n for n in nodes if type_name(n) in ("lux_metal", "lux_plastic_simple", "lux_diffuse")]
    if len(surfaces) != 1:
        raise ValueError("未找到唯一简单材质表面")
    s = surfaces[0]
    t = type_name(s)
    col = s.getParameter("color" if t=="lux_metal" else "diffuse").getValue()
    rough = s.getParameter("roughness").getValue()
    return {"type":t,"node_types":sorted(type_name(n) for n in nodes),
            "color":list(col),"roughness":rough},s


def validate_profile(p):
    if p.get("schema_version") != 1 or len(p.get("scope_path",[])) < 3:
        raise ValueError("配置版本或 scope_path 无效")
    if not all(isinstance(x,str) and x for x in p["scope_path"]):
        raise ValueError("scope_path 无效")
    known=p["known_appearances"]
    names=[x["material"] for x in known]
    stems=[x["file_stem"] for x in known]
    if len(names)!=len(set(names)) or len(stems)!=len(set(stems)):
        raise ValueError("重复材质或 KMP 名称")
    if not all(re.fullmatch(r"[A-Za-z0-9_.-]+",s) and not s.startswith(".") for s in stems):
        raise ValueError("KMP 文件名不安全")
    changes=p["style_changes"]
    targets=[x["material"] for x in changes]
    if len(targets)!=len(set(targets)):
        raise ValueError("多条粗糙度规则引用同一材质")
    for r in changes:
        if r["material"] not in names or type(r["enabled"]) is not bool or r["parameter"]!="roughness":
            raise ValueError("样式规则无效")
        for key in ("expected","target"):
            if not isinstance(r[key],(int,float)) or isinstance(r[key],bool) or not 0<=r[key]<=1:
                raise ValueError("粗糙度超出 0–1")
    return p


def within(row,p):
    scope=p["scope_path"]
    return row["tree_path"][:len(scope)]==scope and len(row["tree_path"])>len(scope)


def scoped_material(rows,p,name,expected_count):
    matched=[r for r in rows if r["current_material"]==name]
    if len(matched)!=expected_count:
        raise ValueError("模型当前材质使用数 {} != 校准数量 {}".format(len(matched),expected_count))
    if any(not within(r,p) or r["blocked"] for r in matched):
        raise ValueError("材质被范围外或隐藏/锁定/未知状态对象共享")
    if not matched:
        raise ValueError("材质没有对象")
    return matched


def has_input_edge(node, parameter):
    """KeyShot 14.0 throws an explicit no-edge error instead of returning None."""
    try:
        edge = node.getInputEdge(parameter)
    except Exception as exc:
        # Only accept the exact verified absent-edge message. Unexpected API
        # errors remain blockers, as do actual connected shader inputs.
        if str(exc).strip() == "No input edge with parameter name: " + parameter:
            return False
        raise
    return edge is not None and edge is not False


def inspect_styles(lux,rows,p):
    """Pure scene read; checks physical type, shape of shader graph, color and count."""
    known={x["material"]:x for x in p["known_appearances"]}
    changes=[]
    errors=[]
    for r in p["style_changes"]:
        if not r["enabled"]:
            continue
        key=r["material"]
        k=known[key]
        try:
            matched=scoped_material(rows,p,key,k["count"])
            actual,s=current_appearance(lux,key)
            if actual["type"]!=k["type"] or actual["node_types"]!=k["node_types"] or not close_color(actual["color"],k["color"]):
                raise ValueError("材质图类型/节点结构/颜色已变化")
            raw=actual["roughness"]
            if close(raw,r["target"]):
                status="already_target"
            elif close(raw,r["expected"]):
                status="ready"
            else:
                raise ValueError("粗糙度已手工修改，保留当前值 {}".format(raw))
            param=s.getParameter("roughness")
            if param.isPure():
                raise ValueError("粗糙度不可直接编辑")
            # Fail closed if any texture or other node drives roughness.
            if has_input_edge(s, "roughness"):
                raise ValueError("粗糙度连接了材质图节点")
            changes.append({"material":key,"parameter":"roughness","before":raw,
                            "target":float(r["target"]),"status":status,"objects":len(matched),
                            "node_ids":sorted(str(x["node_id"]) for x in matched)})
        except Exception as ex:
            errors.append({"material":key,"error":str(ex)})
    return {"changes":changes,"errors":errors,"object_count":sum(x["objects"] for x in changes if x["status"]=="ready")}


def apply_styles(lux, module, expected,p,scene_before):
    if lux.getSceneInfo().get("file")!=scene_before.get("file"):
        return {"status":"stopped","errors":["场景文件改变"],"changed":[]}
    rows,_,_=module.read_scene(lux)
    fresh=inspect_styles(lux,rows,p)
    if fresh!=expected or fresh["errors"]:
        return {"status":"stopped","errors":fresh["errors"]+["预览已变化"],"changed":[]}
    changed=[]; attempted=[]; errors=[]
    for r in fresh["changes"]:
        if r["status"]!="ready":
            continue
        try:
            actual,s=current_appearance(lux,r["material"])
            if not close(actual["roughness"],r["before"]) or has_input_edge(s, "roughness"):
                raise RuntimeError("写入前发现参数变化或连接")
            attempted.append(r)
            ok=s.getParameter("roughness").setValue(float(r["target"]))
            if ok is False:
                raise RuntimeError("setValue 返回 False")
            lux.sync()
            actual_after,_=current_appearance(lux,r["material"])
            if not close(actual_after["roughness"],r["target"]):
                raise RuntimeError("粗糙度回读失败")
            changed.append(r)
        except Exception as ex:
            errors.append({"material":r["material"],"error":str(ex)})
            break
    return {"status":"complete" if not errors else "partial_or_failed","changed":changed,"attempted":attempted,"errors":errors}


def xyz(v):
    try:
        return [float(v[i]) for i in range(3)]
    except Exception:
        out=[]
        for k in ("x","y","z"):
            a=getattr(v,k)
            out.append(float(a() if callable(a) else a))
        return out


def geometry_report(rows,handles,p):
    """Record original geometry extents, never transform or modify geometry."""
    unknown={x["material"] for x in p["unresolved"]}
    # Include siblings by complete part name to compare sub-part proportions.
    parts={x["part"] for x in rows if within(x,p) and x["current_material"] in unknown}
    output=[]; failures=[]
    for r in rows:
        if not within(r,p) or r["part"] not in parts:
            continue
        try:
            lo,hi=handles[str(r["node_id"])].getBoundingBox(world=True)
            low,high=xyz(lo),xyz(hi)
            if not all(math.isfinite(x) for x in low+high) or any(b<a for a,b in zip(low,high)):
                raise ValueError("包围盒数值无效")
            output.append({"node_id":r["node_id"],"part":r["part"],"material":r["current_material"],
                           "unresolved":r["current_material"] in unknown,"min":low,"max":high,
                           "size":[b-a for a,b in zip(low,high)],
                           "center":[(a+b)/2 for a,b in zip(low,high)]})
        except Exception as ex:
            failures.append({"node_id":r["node_id"],"part":r["part"],"material":r["current_material"],"error":str(ex)})
    return {"records":output,"errors":failures,"units":"KeyShot world coordinates as returned; no unit conversion applied"}


def export_kmp(lux,rows,p):
    folder=ROOT/"materials"/("snapshot_"+STAMP)
    folder.mkdir(parents=True,exist_ok=False)
    results=[]; errors=[]
    for k in p["known_appearances"]:
        key=k["material"]
        try:
            scoped_material(rows,p,key,k["count"])
            actual,_=current_appearance(lux,key)
            if actual["type"]!=k["type"] or actual["node_types"]!=k["node_types"] or not close_color(actual["color"],k["color"]):
                raise ValueError("材质外观与校准档不同，不导出")
            path=folder/(k["file_stem"]+".kmp")
            if path.exists(): raise ValueError("目标文件已存在")
            ok=lux.saveMaterialPackage(key,str(path))
            if ok is False or not path.is_file() or path.stat().st_size==0:
                raise RuntimeError("KMP 写入未获文件验证")
            results.append({"material":key,"path":str(path),"appearance":actual,"bytes":path.stat().st_size})
        except Exception as ex:
            errors.append({"material":key,"error":str(ex)})
    data={"folder":str(folder),"files":results,"errors":errors,"status":"complete" if not errors else "partial"}
    (folder/"manifest.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    return data


def select_representative(lux,rows,handles,p,material,part):
    matches=[r for r in rows if within(r,p) and not r["blocked"] and r["current_material"]==material and (not part or r["part"]==part)]
    if not matches:
        raise ValueError("没有可选对象，检查零件名和材质")
    r=matches[0]
    # Only visual selection, not material or geometry changes.
    for node in lux.getSceneTree().getSelected():
        node.deselect()
    handles[str(r["node_id"])].select()
    lux.sync()
    print("已尝试定位代表对象: {} / {} / ID {}，匹配共 {} 个".format(r["part"],material,r["node_id"],len(matches)))
    return r


def setup_scene(lux,p):
    # Use existing v0.1 module without executing its main dialog.
    path=ROOT/"PCB_KeyShot_Auto_v0_1.py"
    funcs=runpy.run_path(str(path),run_name="pcb_auto_v01")
    if p["lighting_preset"] in lux.getLightingPresets():
        funcs["action"]("lighting preset "+p["lighting_preset"],lambda:lux.setLightingPreset(p["lighting_preset"]))
    else:
        funcs["ERRORS"].append("产品照明预设未发现；保留当前照明")
    funcs["create_environment"]("")
    funcs["create_style"]()
    funcs["create_cameras"]()
    funcs["action"]("sync",lambda:lux.sync())
    return {"actions":funcs["ACTIONS"],"errors":funcs["ERRORS"]}


def main(lux):
    if not lux.hasContents():
        print("请先打开 PCB 场景")
        return
    p=validate_profile(json.loads(PROFILE.read_text(encoding="utf-8-sig")))
    m=load_module()
    rows,handles,warnings=m.read_scene(lux)
    scene=lux.getSceneInfo()
    scoped=[r for r in rows if within(r,p)]
    counts=collections.Counter(r["current_material"] for r in scoped)
    unresolved=[x for x in p["unresolved"] if counts[x["material"]]]
    plan=inspect_styles(lux,rows,p)
    geom=geometry_report(rows,handles,p)
    available=set(lux.getSceneMaterials())
    visible_options=[x["material"] for x in unresolved if x["material"] in available]
    report=save("preview",{"version":VERSION,"scene":scene,"scope":p["scope_path"],"scope_count":len(scoped),
        "material_counts":dict(counts),"style_plan":plan,"unresolved":unresolved,
        "geometry":geom,"scan_warnings":warnings})
    print("模型范围 {}；待识别材质 {} 种；几何信息 {} 条，失败 {}；样式预览 {} 个对象".format(
        len(scoped),len(unresolved),len(geom["records"]),len(geom["errors"]),plan["object_count"]))
    for x in plan["changes"]:
        print("{} {} -> {} [{}]".format(x["material"],x["before"],x["target"],x["status"]))
    for e in plan["errors"]: print("[STOP]",e)
    if not scoped or lux.isHeadless(): return
    print("待识别材质名称: " + ", ".join(visible_options))
    mode=globals().get("PCB_MODE","dialog")
    if mode=="preview":
        print("仅预览完成，场景原样。");return
    direct=mode=="apply"
    if mode not in ("dialog","apply"):
        print("未知运行模式；未修改场景。");return
    if direct:
        # Explicit command mode only on an exact separate saved BIP path.
        expected=globals().get("PCB_TEST_BIP","")
        actual=scene.get("file","")
        original=r"E:\work\keyshot\超声波流量计\超声波流量计.bip"
        normalize=lambda s:ntpath.normcase(ntpath.normpath(str(s)))
        if (globals().get("PCB_CONFIRM")!="APPLY_TEST_COPY" or not expected
            or not actual or normalize(expected)!=normalize(actual)
            or normalize(actual)==normalize(original)
            or not str(actual).lower().endswith(".bip")):
            print("直接执行要求 PCB_CONFIRM=APPLY_TEST_COPY 且当前路径与独立测试 BIP 完全一致。")
            print("当前场景文件: " + str(actual));return
        opts={"styles":True,"scene":bool(globals().get("PCB_SCENE_INIT",False)),
              "export":False,"inspect":"NONE","part":"ANY","copy":True}
        print("已使用明确确认的测试副本直接执行模式。")
    else:
        opts=lux.getInputDialog(title="PCB Auto v0.3.2 基础样式与材质库",
        desc="默认仅生成预览；开始调整前请另存 BIP 测试副本。所有蓝色候选保留独立材质。",
        values=[
            ("styles",lux.DIALOG_CHECK,"应用粗糙度基础预设（铜相关材质/绿色板体）",False),
            ("scene",lux.DIALOG_CHECK,"应用 V0.1 产品照明、相机、环境和预览风格",False),
            ("export",lux.DIALOG_CHECK,"导出 15 个已识别外观到独立 KMP 材质库快照",False),
            ("inspect",lux.DIALOG_TEXT,"定位待识别材质名称（NONE = 不定位）","NONE"),
            ("part",lux.DIALOG_TEXT,"可选精确零件名称（ANY = 任选代表）","ANY"),
            ("copy",lux.DIALOG_CHECK,"已另存 BIP 测试副本，可以进行变更",False)])
    if not opts: return
    selected=str(opts.get("inspect") or "").strip()
    if selected.upper()=="NONE": selected=""
    modifying=any(opts.get(x) for x in ["styles","scene","export"])
    if selected:
        if selected not in visible_options:
            print("未找到该待识别材质，请输入控制台列出的精确名称: " + selected);return
        if modifying:
            print("定位模式与批量变更请分开运行。");return
        part=str(opts.get("part") or "").strip()
        if part.upper()=="ANY": part=""
        select_representative(lux,rows,handles,p,selected,part)
        return
    if not modifying: print("仅预览完成，场景原样。");return
    if not opts.get("copy"): print("未确认测试副本，停止。");return
    if opts.get("styles") and plan["errors"]: print("样式预检失败；停止。");return
    # Explicit confirmation after numerical preview.
    detail="\n".join("{}: {} → {} | {} 个".format(x["material"],x["before"],x["target"],x["objects"])
                      for x in plan["changes"] if opts.get("styles"))
    if direct:
        confirm={"ack":True,"token":"APPLY"}
    else:
        confirm=lux.getInputDialog(title="确认 V0.3.2 操作",
            desc=detail+"\n场景初始化: {}；KMP 导出: {}；不会自动保存 BIP。".format(bool(opts.get("scene")),bool(opts.get("export"))),
            values=[("ack",lux.DIALOG_CHECK,"确认已检查预览并另存测试副本",False),
                    ("token",lux.DIALOG_TEXT,"将 CANCEL 改为 APPLY 执行","CANCEL")])
    if not confirm or not confirm.get("ack") or confirm.get("token")!="APPLY":
        print("已取消");return
    result={"preview":str(report),"style":None,"scene":None,"library":None}
    if lux.getSceneInfo().get("file")!=scene.get("file"):
        print("场景已改变，停止。");return
    if opts.get("styles"):
        result["style"]=apply_styles(lux,m,plan,p,scene)
        if result["style"]["status"]!="complete":
            save("result",result);print("部分改动或预检失败，勿保存测试副本。");return
    if opts.get("scene"):
        try: result["scene"]=setup_scene(lux,p)
        except Exception as ex: result["scene"]={"errors":[str(ex)]}
    if opts.get("export"):
        try:
            fresh,_,_=m.read_scene(lux)
            result["library"]=export_kmp(lux,fresh,p)
        except Exception as ex: result["library"]={"errors":[str(ex)]}
    save("result",result)
    print("操作结束，请检查结果报告与外观；手动保存通过审查的测试副本。")


if __name__=="__main__" or __name__=="__console__":
    try:
        import lux
        main(lux)
    except Exception:
        print(traceback.format_exc())
        print("停止。若变更中断，不要保存测试副本。")
