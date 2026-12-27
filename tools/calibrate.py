"""Offline helper to create project config and disabled, reviewable exact rule drafts from V0.5 audit JSON.
No KeyShot or network dependencies. Never writes a BIP.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pcb_auto.audit import in_scope
from pcb_auto.assignments import validate

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def write_new(path,obj):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2);f.write("\n")

def valid_id(i):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",i):raise ValueError("ID 仅允许数字、字母、下划线、连字符")
    return i

def load_audit(path):
    a=read(path)
    if a.get("status")!="audit_only" or "materials" not in a or "objects" not in a:
        raise ValueError("需要 V0.5 只读 audit.json")
    return a

def new_project(root,a,project,scope_index,original,label):
    from pcb_auto.controller import valid_bip
    valid_id(project)
    if project in ("TEMPLATE","MS1030"):raise ValueError("保留项目 ID")
    scopes=a["scope_candidates"]
    if not 1<=scope_index<=len(scopes):raise ValueError("模型路径序号无效")
    scope=scopes[scope_index-1]["path"]
    if len(scope)<3 or not any(in_scope(r,scope) for r in a["objects"]):
        raise ValueError("报告内未包含选择的范围；请使用全场景报告")
    if not valid_bip(original):raise ValueError("请填写原始 BIP 的绝对路径")
    folder=root/"projects"/project
    folder.mkdir(parents=True,exist_ok=False)
    write_new(folder/"project.json",{"schema_version":1,"id":project,"label":label or project,"scope_path":scope,"original_bip":original,
                                   "project_specific_operations":False})
    write_new(folder/"assignments.json",{"schema_version":1,"rules":[]})
    print("项目已创建: "+str(folder))

def draft_rule(root,a,project,rule_id,node_ids,target):
    valid_id(project);valid_id(rule_id)
    folder=root/"projects"/project
    p=read(folder/"project.json")
    if p["id"]!=project:raise ValueError("项目 ID 不一致")
    if not node_ids or len(set(node_ids))!=len(node_ids):raise ValueError("选择器 ID 为空或重复")
    rows={r["node_id"]:r for r in a["objects"]}
    selected=[rows[n] for n in node_ids]
    if any(r["blocked"] or not in_scope(r,p["scope_path"]) for r in selected):
        raise ValueError("节点隐藏/锁定/越界")
    sources={r["current_material"] for r in selected}
    if len(sources)!=1:raise ValueError("每组只能有一个源材质")
    source=next(iter(sources))
    if source==target:raise ValueError("源和目标相同")
    fp=a["materials"][source]["fingerprint"];tp=a["materials"][target]["fingerprint"]
    draft={"id":rule_id,"enabled":True,"source_material":source,"target_material":target,
            "source_fingerprint":fp,"target_fingerprint":tp,
            "selectors":[{"tree_path":r["tree_path"],"size":r["size"],"center":r["center"]} for r in selected]}
    validate({"schema_version":1,"rules":[draft]},p["scope_path"])
    # Validate uniqueness using the captured scene; cannot use node ID alone to target writes.
    from pcb_auto.assignments import geo_match
    for s in draft["selectors"]:
        if sum(geo_match(r,s) for r in a["objects"])!=1:
            raise ValueError("报告中几何选择器不唯一")
    draft["enabled"]=False
    # No rewrite of active configuration. Review and copy into assignments.json manually.
    path=folder/(rule_id+".draft.json")
    write_new(path,draft)
    print("草稿（默认禁用；不修改现有配置）: "+str(path))
    return path

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("audit",type=Path,help="V0.5 audit.json path")
    sub=ap.add_subparsers(dest="command",required=True)
    sub.add_parser("scopes")
    init=sub.add_parser("new-project");init.add_argument("project");init.add_argument("--scope",type=int,required=True)
    init.add_argument("--original",required=True);init.add_argument("--label")
    draft=sub.add_parser("draft");draft.add_argument("project");draft.add_argument("rule_id")
    draft.add_argument("--nodes",nargs="+",required=True);draft.add_argument("--target",required=True)
    args=ap.parse_args()
    a=load_audit(args.audit)
    if args.command=="scopes":
        for ix,p in enumerate(a["scope_candidates"],1):
            print(ix," / ".join(p["path"]),p["count"])
    elif args.command=="new-project":
        new_project(ROOT,a,args.project,args.scope,args.original,args.label)
    else:draft_rule(ROOT,a,args.project,args.rule_id,args.nodes,args.target)

if __name__=="__main__":main()
