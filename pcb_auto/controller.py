"""One entry point; audit is the default. Mutating tasks are separate and guarded."""
import json
import ntpath
import re
from pathlib import Path
from . import VERSION, scene, appearance, visual, audit, assignments, project_ops, studio_legacy
from .config import ROOT, projects, read_json, project_config
from .report import Reporter

CHOICES=[
    ("audit","只读扫描 / 最终材质基线"),
    ("assign","已确认的项目材质关联"),
    ("visual","MS1030：LCD / USB 等 11 对象试用"),
    ("detail","MS1030：焊盘 / 边缘 / LED 等 66 对象试用"),
    ("style","MS1030：旧版粗糙度试用"),
    ("studio","摄影场景初始化（试用）"),
    ("export","导出一个现有材质 KMP"),
    ("locate","定位审计报告中的对象（仅选择）")
]
FILES={"visual":"visual_rules.json","detail":"detail_rules.json","style":"material_style_profile.json"}

def scene_path(lux):
    return str(lux.getSceneInfo().get("file") or "")

def valid_bip(path):
    # Windows KeyShot, absolute path required; actual existence of user's local file
    # is engine-side confirmation via scene info, not assumed from arbitrary text.
    return isinstance(path,str) and bool(ntpath.splitdrive(path)[0]) and ntpath.isabs(path) and path.lower().endswith(".bip")

def copy_guard(actual,original,baseline=""):
    if not valid_bip(actual) or not valid_bip(original):
        return "需要已保存的绝对 BIP 路径和原始 BIP 路径"
    if visual.normpath(actual)==visual.normpath(original):
        return "当前仍是原始 BIP，请另存测试副本"
    if baseline and visual.normpath(actual)==visual.normpath(baseline):
        return "当前是配置中记录的原始 BIP，停止"
    return None

def confirm(lux,project,before,description):
    baseline=project.get("original_bip","") if project else ""
    if not valid_bip(before):
        print("当前文件尚未保存为 BIP；请先另存测试副本。")
        return False
    if baseline and visual.normpath(before)==visual.normpath(baseline):
        print("当前是项目原始 BIP，停止。")
        return False
    opts=lux.getInputDialog(title="PCB Auto V0.5｜确认修改",
        desc=description+"\n当前文件: "+before+"\n确认你已经另存了不同的 BIP 文件。程序不会自动保存。",
        values=[
            ("original",lux.DIALOG_TEXT,"原始 BIP 的完整路径（不能是当前文件）",baseline or "NONE"),
            ("ack",lux.DIALOG_CHECK,"已另存测试 BIP，认同预览及共享材质风险",False),
            ("token",lux.DIALOG_TEXT,"输入 APPLY 执行","CANCEL")])
    if not opts or not opts.get("ack") or opts.get("token")!="APPLY":
        print("已取消，未修改。");return False
    error=copy_guard(scene_path(lux),str(opts.get("original","")).strip(),baseline)
    if error or scene_path(lux)!=before:
        print("[STOP] "+(error or "当前场景已变化"));return False
    return True

def audit_scene(lux,project,reporter,classification):
    scope=project["scope_path"] if project else None
    data,counts=audit.scan(lux,classification,scope,project["id"] if project else None)
    if project and project["id"]=="MS1030":
        p=project_config(project,"material_rules.json")
        data["historical_candidates"]=scene.candidate_summary(data["objects"],p)
    reporter.json("audit",data);reporter.csv(counts)
    print("只读扫描 | 场景对象 {} | 范围对象 {} | 当前材质 {} | 可疑蓝色材质 {} | 几何失败 {}".format(
        data["object_count"],data["scope_count"],data["material_count"],len(data["blue_candidates"]),len(data["geometry_errors"])))
    for p in data["scope_candidates"][:10]:
        print("模型路径 {} | {} 个".format(" / ".join(p["path"]),p["count"]))
    if scope and not data["scope_count"]:
        print("[STOP] 项目模型路径未匹配；请用全场景扫描取得正确路径。")
    print("Audit only. No scene changes. 此报告记录当前实际参数，不代表物理材质已确认。")
    return data

def locate(lux,project):
    rows,handles,_=scene.read_scene(lux)
    scope=project["scope_path"] if project else None
    opts=lux.getInputDialog(title="定位对象",
        desc="输入当前审计报告中的 node_id；只改变选择，不改材质或几何。重新导入后 ID 可能变化，先重新扫描。",
        values=[("node",lux.DIALOG_TEXT,"node_id","NONE"),
                ("ack",lux.DIALOG_CHECK,"确认定位",False)])
    if not opts or not opts.get("ack"):return
    ident=str(opts.get("node","")).strip()
    hits=[r for r in rows if r["node_id"]==ident and audit.in_scope(r,scope) and not r["blocked"]]
    if len(hits)!=1:
        print("[STOP] 对象不存在、越界或隐藏/锁定，请重新扫描");return
    for node in lux.getSceneTree().getSelected():node.deselect()
    handles[ident].select();lux.sync()
    print("已尝试选择: "+"/".join(hits[0]["tree_path"])+" | "+hits[0]["current_material"])
    return hits[0]

def export_one(lux,reporter):
    # Output files only; no material or scene modifications.
    names=sorted(set(str(x) for x in lux.getSceneMaterials()))
    if not names:print("无可导出材质");return
    opts=lux.getInputDialog(title="导出标准材质候选",
        desc="仅导出一个当前场景材质到本机用户日志目录；请自行检查纹理及素材许可。不会改动 BIP。",
        values=[("name",lux.DIALOG_ITEM,"材质名称",names[0],names),
                ("ack",lux.DIALOG_CHECK,"确认导出所选材质",False)])
    if not opts or not opts.get("ack"):print("取消导出");return
    name=names[scene.choice(opts["name"],names)]
    if name not in lux.getSceneMaterials():raise ValueError("材质已变化")
    folder=reporter.folder/("materials_"+reporter.stamp)
    folder.mkdir(parents=True,exist_ok=False)
    stem=re.sub(r"[^A-Za-z0-9_-]+","_",name).strip("_")[:50] or "material"
    path=folder/("PCB_"+stem+".kmp")
    try:
        ret=lux.saveMaterialPackage(name,str(path))
        if ret is False or not path.is_file() or path.stat().st_size<=0:
            raise RuntimeError("无法验证 KMP 文件")
        status="exported"
    except Exception as exc:
        reporter.json("result",{"status":"export_failed","error":str(exc),"material":name})
        return
    reporter.json("capture",{"status":status,"name":name,"path":str(path),"bytes":path.stat().st_size,
                              "materials":audit.material_data(lux,[name])})
    print("导出文件: "+str(path))

def run(lux,mode="dialog",reporter=None):
    reporter=reporter or Reporter()
    if not lux.hasContents():
        print("请先打开 PCB 工程");return
    classification=read_json(ROOT/"config/classification.json")
    available=projects()
    print("PCB Auto v"+VERSION+" | 默认只读，任何材质修改必须确认")
    if mode=="audit" or lux.isHeadless():
        return audit_scene(lux,None,reporter,classification)
    if mode!="dialog":
        raise ValueError("仅支持 dialog 或 audit；禁止无人值守写入")
    ids=[None]+list(available)
    labels=["新 PCB / 全场景（推荐首次扫描）"]+[i+" | "+available[i]["label"] for i in ids[1:]]
    actions=[x[1] for x in CHOICES]
    opts=lux.getInputDialog(title="PCB Auto V0.5 工具",
       desc="首次使用或已手动精调的工程请选择只读扫描。MS1030 旧规则不能用于新板。",
       values=[("project",lux.DIALOG_ITEM,"项目",labels[0],labels),
               ("operation",lux.DIALOG_ITEM,"操作",actions[0],actions)])
    if not opts:print("已取消");return
    pid=ids[scene.choice(opts["project"],labels)]
    p=available[pid] if pid else None
    operation=CHOICES[scene.choice(opts["operation"],actions)][0]
    if operation=="audit":
        return audit_scene(lux,p,reporter,classification)
    if operation=="export":
        return export_one(lux,reporter)
    if operation=="locate":
        return locate(lux,p)
    before=scene_path(lux)
    if operation=="studio":
        preset=read_json(ROOT/"config/render_presets.json")["studio_trial"]
        reporter.json("preview",{"operation":"studio","scene":lux.getSceneInfo(),"preset":preset})
        if not confirm(lux,p,before,"摄影场景试用：保留已有命名相机/环境/样式；可能激活它们。全场景照明会改变，材质不改。"):
            return
        try:
            result=studio_legacy.configure(lux,preset)
        except Exception as exc:
            result={"status":"partial_or_failed","error":str(exc)}
        reporter.json("result",result);print("执行结果: "+result["status"])
        return result
    if not p or not p["scope_path"]:
        print("[STOP] 当前操作需要已配置项目，请先只读扫描并设置明确 scope_path。");return
    if operation=="assign":
        rules=project_config(p,"assignments.json")
        assignments.validate(rules,p["scope_path"])
        plan,_,diag=assignments.preflight(lux,rules,p["scope_path"])
        pending,already=plan["pending"],plan["already"]
        extras=diag
    else:
        if p["id"]!="MS1030" or not p["project_specific_operations"]:
            print("[STOP] 旧项目规则仅允许 MS1030。");return
        rules=project_config(p,FILES[operation]);project_ops.check_context(p,rules)
        profile=project_config(p,"material_style_profile.json")
        prepared=project_ops.prepare(lux,operation,rules,profile);plan=prepared["plan"]
        extras={k:v for k,v in prepared.items() if k!="plan"}
        if operation=="style":
            pending=plan["object_count"]
            already=sum(x["objects"] for x in plan["changes"] if x["status"]=="already_target")
        elif operation=="visual":
            pending=plan["planned_objects"];already=len(plan["already_correct"])
        else:
            pending=plan["pending"]+sum(x["state"]=="pending" for x in plan["lenses"]) if not plan["lens_error"] else plan["pending"]
            already=plan["already"]+sum(x["state"]=="already_correct" for x in plan["lenses"])
            if plan["lens_error"]:print("[LED 待核查] "+plan["lens_error"])
        for g in plan.get("groups",[]):
            print("{} | 待改 {} / {}".format(g["label"],sum(e["state"]=="pending" for e in g["entries"]),len(g["entries"])))
    preview=reporter.json("preview",{"version":VERSION,"project":pid,"operation":operation,"scene":lux.getSceneInfo(),"plan":plan,"diagnostics":extras})
    print("待修改: {}；已确认目标: {}；冲突: {}".format(pending,already,len(plan["errors"])))
    for error in plan["errors"]:print("[STOP]",error)
    if plan["errors"] or not pending:
        print("仅预览；无可安全修改的对象或已有冲突。")
        return
    if not confirm(lux,p,before,"操作："+operation+"，待修改约 "+str(pending)+" 个；预览报告："+str(preview)):
        return
    try:
        if scene_path(lux)!=before:
            result={"status":"stopped","error":"场景文件已变化"}
        elif operation=="assign":
            result=assignments.apply(lux,rules,p["scope_path"],plan)
        else:
            result=project_ops.apply(lux,operation,rules,plan,{"file":before},profile)
    except Exception as exc:
        # Mutation may already have started: never report an exception as no changes.
        result={"status":"partial_or_failed","error":str(exc)}
    result.update(version=VERSION,operation=operation,project=pid,preview=str(preview))
    reporter.json("result",result)
    print("执行结果: "+result["status"])
    if result["status"]!="complete":
        print("检查报告，勿覆盖测试前版本。")
    else:
        print("请核对正反面和共享材质后手动保存 BIP。")
    return result
