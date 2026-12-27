import copy
import json
import tempfile
import unittest
from pathlib import Path
from pcb_auto import audit, assignments, appearance, details, project_ops, scene, visual
from pcb_auto.config import ROOT, projects, read_json
from pcb_auto.controller import run, copy_guard, valid_bip
from pcb_auto.report import Reporter

SCOPE=["lux_root","Default","BOARD_A"]
CLASSIFICATION=read_json(ROOT/"config/classification.json")

class Param:
    def __init__(self,val,name):self.val=val;self.name=name
    def getName(self):return self.name
    def getType(self):return "readable"
    def getValue(self):return self.val
    def isPure(self):return False
    def setValue(self,x):self.val=x;return True

class Surface:
    def __init__(self,kind,color,roughness=.3):
        self.kind=kind
        k="color" if kind=="lux_metal" else "diffuse"
        self.params={k:Param(color,k),"roughness":Param(roughness,"roughness")}
    def getType(self):return {"name":self.kind}
    def getParameters(self):return list(self.params.values())
    def getParameter(self,k):return self.params[k]
    def getInputEdge(self,k):raise RuntimeError("No input edge with parameter name: "+k)

class Graph:
    def __init__(self,s):self.s=s
    def getNodes(self):return [self.s]

class Node:
    def __init__(self,name,id="",material=None,center=(0,0,0),size=(1,1,1),children=None):
        self.name=name;self.ident=id;self.material=material;self.center=center;self.size=size
        self.children=children or [];self.hidden=False;self.locked=False;self.deleted=False
        self.writes=0;self.fail=False;self.other=None
    def getName(self):return self.name
    def getID(self):return self.ident
    def isObject(self):return self.material is not None
    def isHidden(self):return self.hidden
    def isLocked(self):return self.locked
    def isDeleted(self):return self.deleted
    def getChildren(self):return self.children
    def getMaterial(self):return self.material
    def getBoundingBox(self,world=True):
        return [c-s/2 for c,s in zip(self.center,self.size)],[c+s/2 for c,s in zip(self.center,self.size)]
    def setMaterial(self,n,link=True):
        self.writes+=1
        if self.fail:return False
        self.material=n
        if self.other:self.other.material=n
        return True

class Lux:
    DIALOG_ITEM=1;DIALOG_TEXT=2;DIALOG_CHECK=3
    def __init__(self):
        self.a=Node("R2","a","default",(1,2,3))
        self.b=Node("R2","b","default",(4,2,3))
        self.anchor=Node("U1","c","black",(5,5,5))
        self.unknown=Node("C9","d","white",(8,8,8))
        self.model=Node("BOARD_A",children=[self.a,self.b,self.anchor,self.unknown])
        self.root=Node("lux_root",children=[Node("Default",children=[self.model])])
        self.g={"default":Graph(Surface("lux_diffuse",[.2,.3,.5,1])),
                "black":Graph(Surface("lux_plastic_simple",[.02,.02,.02,1],.4)),
                "white":Graph(Surface("lux_diffuse",[.9,.9,.9,1]))}
        self.file=r"E:\project\test.bip";self.dialogs=[];self.headless=False
    def hasContents(self):return True
    def isHeadless(self):return self.headless
    def getSceneTree(self):return self.root
    def getSceneInfo(self):return {"file":self.file}
    def getKeyShotVersion(self):return "mock 2025"
    def getSceneMaterials(self):return sorted({n.material for n in self.model.children})
    def getMaterialGraph(self,n):return self.g[n]
    def getInputDialog(self,**kwargs):
        if not self.dialogs:raise AssertionError("unexpected dialog")
        return self.dialogs.pop(0)
    def sync(self):pass

class Tests(unittest.TestCase):
    def setUp(self):
        self.lux=Lux()
        self.rows, self.handles,_=scene.read_scene(self.lux)
        audit.geometry(self.rows,self.handles,SCOPE)
        self.fps={k:audit.signature(v) for k,v in scene.read_material_graphs(self.lux,self.lux.getSceneMaterials()).items()}
        def selector(row):return {k:row[k] for k in ("tree_path","size","center")}
        self.rule={"id":"r2_body","enabled":True,"source_material":"default","target_material":"black",
                   "source_fingerprint":self.fps["default"],"target_fingerprint":self.fps["black"],
                   "selectors":[selector(self.rows[0]),selector(self.rows[1])]}
        self.data={"schema_version":1,"rules":[self.rule]}
    def plan(self):
        return assignments.preflight(self.lux,self.data,SCOPE)[0]
    def test_audit_count_and_geometry(self):
        report,counts=audit.scan(self.lux,CLASSIFICATION)
        self.assertEqual(report["scope_count"],4)
        self.assertEqual(report["family_counts"],{"resistor":2,"ic":1,"capacitor":1})
        self.assertEqual(report["blue_candidates"],[{"material":"default","count":2}])
        self.assertEqual(report["objects"][0]["center"],[1,2,3])
        self.assertEqual(sum(counts.values()),4)
        self.assertEqual(self.lux.a.writes,0)
    def test_audit_wrong_scope(self):
        report,_=audit.scan(self.lux,CLASSIFICATION,["lux_root","Default","OTHER"])
        self.assertEqual(report["scope_count"],0)
    def test_headless_and_audit_flag_are_read_only(self):
        for mode,headless in (("audit",False),("dialog",True)):
            with tempfile.TemporaryDirectory() as d:
                self.lux.headless=headless
                r=run(self.lux,mode,Reporter(d))
                self.assertEqual(r["status"],"audit_only")
                self.assertEqual(len(list(Path(d).glob("*audit.json"))),1)
                self.assertEqual(self.lux.a.writes,0)
    def test_cancel_menu_read_only(self):
        self.lux.dialogs=[None]
        self.assertIsNone(run(self.lux))
        self.assertEqual(self.lux.a.writes,0)
    def test_default_menu_audit(self):
        opts={"project":"新 PCB / 全场景（推荐首次扫描）","operation":"只读扫描 / 最终材质基线"}
        with tempfile.TemporaryDirectory() as d:
            self.lux.dialogs=[opts]
            r=run(self.lux,reporter=Reporter(d))
            self.assertEqual(r["status"],"audit_only")
            self.assertEqual(self.lux.a.writes,0)
    def test_legacy_operation_rejected_without_project(self):
        self.lux.dialogs=[{"project":"新 PCB / 全场景（推荐首次扫描）","operation":"MS1030：LCD / USB 等 11 对象试用"}]
        self.assertIsNone(run(self.lux));self.assertEqual(self.lux.a.writes,0)
    def test_plan_then_repeat(self):
        plan=self.plan()
        self.assertEqual(plan["pending"],2);self.assertFalse(plan["errors"])
        result=assignments.apply(self.lux,self.data,SCOPE,plan)
        self.assertEqual(result["status"],"complete")
        self.assertEqual(self.lux.a.material,"black")
        self.assertEqual(self.lux.unknown.material,"white")
        again=self.plan()
        self.assertEqual(again["pending"],0)
        self.assertEqual(again["already"],2)
        self.assertEqual(self.lux.a.writes,1)
    def test_partial_resume(self):
        self.lux.a.material="black"
        plan=self.plan();self.assertEqual(plan["already"],1);self.assertEqual(plan["pending"],1)
        self.assertEqual(assignments.apply(self.lux,self.data,SCOPE,plan)["status"],"complete")
        self.assertEqual(self.lux.a.writes,0)
    def test_same_name_manual_parameter_preserved(self):
        self.lux.g["default"].s.getParameter("diffuse").val=[.1,.2,.3,1]
        self.assertTrue(self.plan()["errors"]);self.assertEqual(self.lux.a.writes,0)
    def test_different_material_preserved(self):
        self.lux.a.material="white"
        self.assertTrue(self.plan()["errors"])
    def test_target_manual_edit_preserved(self):
        self.lux.g["black"].s.getParameter("roughness").val=.7
        self.assertTrue(self.plan()["errors"])
    def test_repeat_changed_geometry(self):
        self.lux.a.center=(9,9,9)
        self.assertTrue(self.plan()["errors"])
    def test_hidden_parent(self):
        self.lux.model.hidden=True
        self.assertTrue(self.plan()["errors"])
    def test_duplicate_geo(self):
        self.lux.model.children.append(Node("R2","new","white",(1,2,3)))
        self.assertTrue(self.plan()["errors"])
    def test_rule_overlap(self):
        r=copy.deepcopy(self.rule);r["id"]="duplicate"
        self.data["rules"].append(r);self.assertTrue(self.plan()["errors"])
    def test_stale_plan(self):
        p=self.plan();self.lux.a.material="white"
        self.assertEqual(assignments.apply(self.lux,self.data,SCOPE,p)["status"],"stopped")
        self.assertEqual(self.lux.b.writes,0)
    def test_failure_stop(self):
        self.lux.a.fail=True
        r=assignments.apply(self.lux,self.data,SCOPE,self.plan())
        self.assertEqual(r["status"],"partial_or_failed")
        self.assertEqual(self.lux.b.writes,0)
    def test_unintended_change_detected(self):
        self.lux.a.other=self.lux.unknown
        r=assignments.apply(self.lux,self.data,SCOPE,self.plan())
        self.assertEqual(r["status"],"partial_or_failed")
        self.assertTrue(r["changes"][0]["mapping_delta"])
        self.assertEqual(self.lux.b.writes,0)
    def test_disabled(self):
        self.rule["enabled"]=False
        p=self.plan();self.assertEqual(p["pending"],0);self.assertFalse(p["errors"])
    def test_target_missing(self):
        self.lux.anchor.material="white"
        self.assertTrue(self.plan()["errors"])
    def test_bad_fingerprint(self):
        self.rule["target_fingerprint"]="not hash"
        with self.assertRaises(ValueError):self.plan()
    def test_scope_mismatch(self):
        with self.assertRaises(ValueError):assignments.validate(self.data,["lux_root","Default","OTHER"])
    def test_project_rules_are_explicit(self):
        self.assertEqual(list(projects()),["MS1030"])
        p=projects()["MS1030"]
        for n in ("visual_rules.json","detail_rules.json","material_style_profile.json"):
            cfg=read_json(ROOT/"projects/MS1030"/n);project_ops.check_context(p,cfg)
        cfg=read_json(ROOT/"projects/MS1030/detail_rules.json")
        project_ops.validate_details(cfg)
        self.assertEqual(sum(len(g["selectors"]) for g in cfg["groups"])+len(cfg["lenses"]),66)
    def test_style_copper_and_core(self):
        cfg=read_json(ROOT/"projects/MS1030/material_style_profile.json")
        appearance.validate_profile(cfg)
        self.assertEqual(len(cfg["known_appearances"]),15)
        self.assertEqual([x["target"] for x in cfg["style_changes"]],[.18,.35])
        self.assertFalse(appearance.has_input_edge(self.lux.g["default"].s,"roughness"))
    def test_original_bip_guards(self):
        self.assertIsNotNone(copy_guard(r"E:\project\orig.bip",r"E:\project\orig.bip"))
        self.assertIsNotNone(copy_guard(r"E:\project\orig.bip",r"E:\project\other.bip",r"e:/project/orig.bip"))
        self.assertIsNone(copy_guard(r"E:\project\test.bip",r"E:\project\orig.bip"))
        self.assertFalse(valid_bip("test.bip"));self.assertFalse(valid_bip(r"\test.bip"))
    def test_lens_config_validation(self):
        cfg=read_json(ROOT/"projects/MS1030/detail_rules.json")
        cfg["lenses"][0]["source_material"]="other"
        with self.assertRaises(ValueError):project_ops.validate_details(cfg)
    def test_v042_plan_preserves_exact_geometry_resume(self):
        p=read_json(ROOT/"projects/MS1030/visual_rules.json")
        rows=[]
        for g in p["appearance_groups"]:
            for s in g["selectors"]:
                rows.append({"node_id":s["report_node_id"],"part":s["part"],"tree_path":p["scope_path"]+[s["part"]],
                             "current_material":s["source_material"],"size":s["size"],"blocked":False})
        for g in p["screen_colors"]:
            s=g["selector"];rows.append({"node_id":s["report_node_id"],"part":s["part"],"tree_path":p["scope_path"]+[s["part"]],
                                         "current_material":s["source_material"],"size":s["size"],"blocked":False})
        available=set(r["current_material"] for r in rows)|{g["anchor_material"] for g in p["appearance_groups"]}
        same=lambda a,b:a==b
        plan=visual.build_plan(rows,p,available,same)
        self.assertFalse(plan["errors"]);self.assertEqual(plan["planned_objects"],11)
        rows[0]["current_material"]="core"
        plan=visual.build_plan(rows,p,available,same)
        self.assertFalse(plan["errors"]);self.assertEqual(plan["planned_objects"],10)
    def test_confirm_rejects_cancel_and_original(self):
        from pcb_auto.controller import confirm
        self.lux.dialogs=[{"original":self.lux.file,"ack":True,"token":"APPLY"}]
        self.assertFalse(confirm(self.lux,None,self.lux.file,"check"))
        self.lux.dialogs=[{"original":r"E:\project\original.bip","ack":False,"token":"APPLY"}]
        self.assertFalse(confirm(self.lux,None,self.lux.file,"check"))
        self.lux.dialogs=[{"original":r"E:\project\original.bip","ack":True,"token":"APPLY"}]
        self.assertTrue(confirm(self.lux,None,self.lux.file,"check"))
    def test_legacy_assign_group_link(self):
        anchor,_=appearance.current_appearance(self.lux,"black")
        g={"id":"g","label":"group","anchor":"black","anchor_appearance":anchor,
           "entries":[{"node_id":"a","part":"R2","source":"default","state":"pending"}]}
        result=visual.assign_group(self.lux,scene,appearance,g,self.handles)
        self.assertEqual(result["status"],"complete")
        self.assertEqual(self.lux.a.material,"black")
        self.assertEqual(self.lux.b.material,"default")
    def test_legacy_guard_changed_source(self):
        a,_=appearance.current_appearance(self.lux,"black")
        p={"known_appearances":[dict(a,material="black")],"style_changes":[]}
        plan={"groups":[{"id":"g","anchor":"black","entries":[{"node_id":"a","source":"default","state":"pending"}]}],"errors":[]}
        project_ops.guard_legacy_appearances(self.lux,plan,p)
        self.assertFalse(plan["errors"])
        self.lux.g["default"].s.getParameter("diffuse").val=[1,0,0,1]
        project_ops.guard_legacy_appearances(self.lux,plan,p)
        self.assertTrue(plan["errors"])
    def test_detail_geometry_exact_counts(self):
        p=read_json(ROOT/"projects/MS1030/detail_rules.json")
        entries=[s for group in p["groups"] for s in group["selectors"]]+p["lenses"]
        for selector in entries:
            r={"tree_path":p["scope_path"]+[selector["part"]],"part":selector["part"],"size":selector["size"],"center":selector["center"]}
            self.assertTrue(details.geometry(r,selector,p))
            bad=copy.deepcopy(r);bad["center"][0]+=1
            self.assertFalse(details.geometry(bad,selector,p))
    def test_locate_only_selects(self):
        from pcb_auto.controller import locate
        selected=[]
        self.lux.root.getSelected=lambda:[]
        self.lux.a.select=lambda:selected.append("a")
        self.lux.dialogs=[{"node":"a","ack":True}]
        self.assertEqual(locate(self.lux,None)["node_id"],"a")
        self.assertEqual(selected,["a"])
        self.assertEqual(self.lux.a.writes,0)
    def test_export_one_file_only(self):
        from pcb_auto.controller import export_one
        self.lux.dialogs=[{"name":"black","ack":True}]
        self.lux.saveMaterialPackage=lambda name,p:Path(p).write_bytes(b"mock kmp")
        with tempfile.TemporaryDirectory() as d:
            export_one(self.lux,Reporter(d))
            self.assertEqual(len(list(Path(d).rglob("*.kmp"))),1)
            self.assertEqual(len(list(Path(d).glob("*capture.json"))),1)
        self.assertEqual(self.lux.a.writes,0)
    def test_fingerprint_stable_if_node_param_order_changes(self):
        raw=scene.read_material_graphs(self.lux,["default"])["default"]
        rev=copy.deepcopy(raw);rev["nodes"][0]["parameters"].reverse()
        self.assertEqual(audit.signature(raw),audit.signature(rev))
        rev["nodes"][0]["parameters"][0]["value"]=.99
        self.assertNotEqual(audit.signature(raw),audit.signature(rev))
    def test_bad_graph_fingerprint_unavailable(self):
        self.assertIsNone(audit.signature({"errors":["x"],"nodes":[]}))
    def test_assign_draft(self):
        import sys
        sys.path.insert(0,str(ROOT/"tools"))
        import calibrate
        a,_=audit.scan(self.lux,CLASSIFICATION)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"projects").mkdir()
            calibrate.new_project(root,a,"B1",1,r"E:\project\orig.bip","Board 1")
            path=calibrate.draft_rule(root,a,"B1","R2",["a","b"],"black")
            drafted=json.loads(path.read_text())
            self.assertFalse(drafted["enabled"])
            self.assertEqual(len(drafted["selectors"]),2)
            self.assertFalse(json.loads((root/"projects/B1/assignments.json").read_text())["rules"])

if __name__=="__main__":unittest.main()
