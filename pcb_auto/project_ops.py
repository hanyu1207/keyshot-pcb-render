"""Opt-in MS1030 trial passes. Exact legacy selectors are separate project files."""
from . import scene, appearance, visual, details

def check_context(project,p):
    if p.get("scope_path")!=project["scope_path"]:
        raise ValueError("项目模型树与规则不同")
    if p.get("baseline_project_file") and visual.normpath(p["baseline_project_file"])!=visual.normpath(project["original_bip"]):
        raise ValueError("原始 BIP 保护路径与规则不同")

def guard_legacy_appearances(lux,plan,profile):
    """Conservative opt-in guard for the original blue placeholder pass.
    Historical selectors do not capture source graph fingerprints. Reject non-blue
    pending source material and changed anchor appearance, rather than overwriting.
    This does not prove that an unchanged-name/source was never manually adjusted.
    """
    known={x["material"]:x for x in profile["known_appearances"]}
    targets={x["material"]:x["target"] for x in profile["style_changes"]}
    for g in plan.get("groups",[]):
        anchor=g["anchor"]
        try:
            actual,_=appearance.current_appearance(lux,anchor)
            k=known[anchor]
            rough=actual["roughness"]
            if (actual["type"]!=k["type"] or actual["node_types"]!=k["node_types"] or
                not appearance.close_color(actual["color"],k["color"]) or
                not (appearance.close(rough,k["roughness"]) or
                     (anchor in targets and appearance.close(rough,targets[anchor])))):
                raise ValueError("基准外观已经人工调整")
        except Exception as ex:
            plan["errors"].append(g["id"]+" 基准材质检查: "+str(ex))
        for e in g["entries"]:
            if e["state"]!="pending":continue
            try:
                a,_=appearance.current_appearance(lux,e["source"])
                if a["type"]!="lux_diffuse" or not appearance.close_color(a["color"],[.2,.3,.5,1.0]):
                    raise ValueError("源材质并非校准的简单蓝色漫反射，保留")
            except Exception as ex:
                plan["errors"].append(g["id"]+" "+e["node_id"]+": "+str(ex))

def prepare(lux, operation, p, profile=None):
    if operation=="style":
        appearance.validate_profile(p)
        rows,_,warnings=scene.read_scene(lux)
        return {"plan":appearance.inspect_styles(lux,rows,p),"warnings":warnings}
    if operation=="visual":
        visual.validate(p)
        plan,_,warnings=visual.preflight(lux,scene,appearance,p)
        if profile is not None:guard_legacy_appearances(lux,plan,profile)
        return {"plan":plan,"warnings":warnings}
    if operation=="detail":
        validate_details(p)
        plan,_=details.build_plan(lux,scene,appearance,visual,p)
        if profile is not None:guard_legacy_appearances(lux,plan,profile)
        return {"plan":plan}
    raise ValueError("未知项目操作")

def validate_details(p):
    if len(p.get("scope_path",[]))<3 or p.get("schema_version")!=1 or not p.get("baseline_project_file"):
        raise ValueError("细节项目范围或版本无效")
    seen=set(); selector_ids=set()
    for g in p["groups"]:
        if not isinstance(g.get("id"),str) or g["id"] in seen or not g.get("anchor") or g.get("anchor_type") not in ("lux_metal","lux_plastic_simple","lux_diffuse") or not g["selectors"]:
            raise ValueError("细节分组无效")
        seen.add(g["id"])
        for s in g["selectors"]:
            detail_selector(s,selector_ids)
            if s["source_material"]==g["anchor"]:
                raise ValueError("源和基准相同")
    if len(p["lenses"])!=2 or {x["source_material"] for x in p["lenses"]}!={"mat_51"}:
        raise ValueError("此旧板灯罩模块必须保留两个 mat_51 精确选择器")
    for s in p["lenses"]:detail_selector(s,selector_ids)
    settings=p["lens_glass"]
    if set(settings)!={"color","ior","roughness"} or len(settings["color"])!=3 or not all(type(x) in (float,int) and 0<=x<=1 for x in settings["color"]) or not 1<=settings["ior"]<=3 or not 0<=settings["roughness"]<=1:
        raise ValueError("玻璃参数无效")

def detail_selector(s,ids):
    import math
    visual.valid_select(s)
    ident=str(s.get("report_node_id",""))
    if not ident or ident in ids:
        raise ValueError("细节选择器报告 ID 重复或为空")
    ids.add(ident)
    if len(s["center"])!=3 or not all(type(x) in (float,int) and math.isfinite(x) for x in s["center"]):
        raise ValueError("中心坐标无效")

def apply(lux,operation,p,expected,scene_before,profile=None):
    if lux.getSceneInfo().get("file")!=scene_before.get("file"):
        return {"status":"stopped","error":"场景文件变化"}
    if profile is not None and operation in ("visual","detail"):
        fresh=prepare(lux,operation,p,profile)["plan"]
        if fresh!=expected or fresh["errors"]:
            return {"status":"stopped","error":"保护预检已变化","plan":fresh}
    if operation=="style":
        return appearance.apply_styles(lux,scene,expected,p,scene_before)
    if operation=="visual":
        return visual.apply(lux,scene,appearance,p,expected,scene_before)
    if operation=="detail":
        return apply_details(lux,p,expected)
    raise ValueError("未知项目操作")

def apply_details(lux,p,expected):
    fresh,handles=details.build_plan(lux,scene,appearance,visual,p)
    if fresh!=expected or fresh["errors"]:
        return {"status":"stopped","plan":fresh,"error":"预览变化或存在冲突"}
    result={"status":"complete","groups":[]}
    for group in fresh["groups"]:
        out=visual.assign_group(lux,scene,appearance,group,handles)
        result["groups"].append(out)
        print(group["label"]+": "+out["status"])
        if out["status"]!="complete":
            result["status"]="partial_or_failed"
            return result
    final,handles=details.build_plan(lux,scene,appearance,visual,p)
    if final["errors"] or final["pending"]:
        result.update(status="partial_or_failed",final_check=final)
    elif final["lens_error"]:
        result.update(status="details_complete_led_pending",led={"error":final["lens_error"]})
    else:
        out=details.convert_lenses(lux,scene,appearance,visual,p,final,handles)
        result["led"]=out
        if out["status"] not in ("complete","already_correct"):
            result["status"]="details_complete_led_pending" if out.get("rollback")=="restored" else "partial_or_failed"
        else:
            check,_=details.build_plan(lux,scene,appearance,visual,p)
            result["final_check"]=check
            if check["pending"] or check["errors"] or check["lens_error"] or not all(e["state"]=="already_correct" for e in check["lenses"]):
                result["status"]="partial_or_failed"
    return result
