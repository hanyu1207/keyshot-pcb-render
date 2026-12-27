import copy,importlib.util,json,unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("v04",P/"PCB_KeyShot_Auto_v0_4.py")
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
cfg=json.loads((P/"visual_rules.json").read_text(encoding="utf-8"))
def rows():
    all=[]
    for g in cfg["appearance_groups"]:
        for r in g["selectors"]:
            all.append({"part":r["part"],"current_material":r["source_material"],"size":r["size"],"node_id":r["report_node_id"],"tree_path":cfg["scope_path"]+[r["part"]],"blocked":False})
    for g in cfg["screen_colors"]:
        r=g["selector"]
        all.append({"part":r["part"],"current_material":r["source_material"],"size":r["size"],"node_id":r["report_node_id"],"tree_path":cfg["scope_path"]+[r["part"]],"blocked":False})
    all.append({"part":"D2","current_material":"mat_51","size":[.38,.3426,.52],"node_id":"unrelated","tree_path":cfg["scope_path"]+["D2"],"blocked":False})
    for mat in ("core","mat_18","mat_40"):
        all.append({"part":"ANCHOR","current_material":mat,"size":[1,1,1],"node_id":mat,"tree_path":cfg["scope_path"]+["ANCHOR"],"blocked":False})
    return all
class Param:
    def __init__(self,g):self.g=g
    def isPure(self):return False
    def getValue(self):return self.g["color"]
    def setValue(self,val):self.g["color"]=list(val)
class Surface:
    def __init__(self,g):self.g=g
    def getParameter(self,p):return Param(self.g)
class Geo:
    def __init__(self,r,lux):self.r=r;self.lux=lux
    def getMaterial(self):return self.r["current_material"]
    def getBoundingBox(self,world=True):return [0,0,0],self.r["size"]
    def setMaterial(self,material,link=False):
        if not link:
            name=material+"_clone"+str(len(self.lux.g))
            self.lux.g[name]=copy.deepcopy(self.lux.g[material]);material=name
        self.r["current_material"]=material
        return True
class Lux:
    def __init__(self):
        self.g={}
        for m,t,c in [("core","lux_plastic_simple",[.01,.13,.04,1]),("mat_18","lux_plastic_simple",[.02,.02,.02,1]),("mat_40","lux_metal",[.53,.54,.57,1]),("mat_55","lux_diffuse",[.2,.3,.5,1]),("mat_58","lux_diffuse",[.2,.3,.5,1])]:
            self.g[m]={"type":t,"node_types":["__root",t],"color":c,"roughness":.2}
        self.rows=rows()
        self.handles={r["node_id"]:Geo(r,self) for r in self.rows}
    def sync(self):pass
    def getSceneMaterials(self):return sorted({r["current_material"] for r in self.rows})
    def getSceneInfo(self):return {"file":r"E:\\work\\keyshot\\超声波流量计\\超声波流量计_外观测试.bip"}
class V3:
    def current_appearance(self,lux,name):
        g=lux.g[name];return copy.deepcopy(g),Surface(g)
    def has_input_edge(self,node,p):return False
    def xyz(self,a):return list(a)
class M:
    def read_scene(self,lux):return copy.deepcopy(lux.rows),lux.handles,[]
class Tests(unittest.TestCase):
    def setUp(self):
        self.lux=Lux();self.m=M();self.v3=V3();self.p=copy.deepcopy(cfg)
    def plan(self):return v.preflight(self.lux,self.m,self.v3,self.p)[0]
    def test_config(self):v.validate(self.p)
    def test_plan_all_eleven(self):
        p=self.plan();self.assertFalse(p["errors"]);self.assertEqual(p["planned_objects"],11)
        self.assertNotIn("unrelated",[e["node_id"] for g in p["groups"] for e in g["entries"]])
    def test_wrong_size(self):
        self.lux.rows[0]["size"]=[1,2,3]
        self.assertTrue(self.plan()["errors"])
    def test_shared_screen_material_blocked(self):
        a=copy.deepcopy(self.lux.rows[9]);a["part"]="OTHER";a["node_id"]="extra";a["tree_path"]=self.p["scope_path"]+["OTHER"]
        self.lux.rows.append(a)
        self.assertTrue(self.plan()["errors"])
    def test_duplicate_matches_blocked(self):
        r=copy.deepcopy(self.lux.rows[0]);r["node_id"]="duplicate";self.lux.rows.append(r)
        self.lux.handles["duplicate"]=Geo(r,self.lux)
        self.assertTrue(self.plan()["errors"])
    def test_apply_clones_role_and_keeps_anchor(self):
        p=self.plan();r=v.apply(self.lux,self.m,self.v3,self.p,p,self.lux.getSceneInfo())
        self.assertEqual(r["status"],"complete")
        self.assertEqual(len(r["groups"]),6)
        self.assertEqual(sum(len(g["changes"]) for g in r["groups"]),9)
        clones=[x["clone"] for x in r["groups"]];self.assertEqual(len(set(clones)),6)
        self.assertEqual(self.lux.handles["7172"].getMaterial(),self.lux.handles["7177"].getMaterial())
        self.assertEqual(self.lux.handles["unrelated"].getMaterial(),"mat_51")
        self.assertEqual(self.lux.handles["mat_18"].getMaterial(),"mat_18")
        self.assertEqual(self.lux.g["mat_55"]["color"],[.28,.4,.2,1.0])
    def test_original_rejected(self):
        self.assertFalse(v.is_test_copy({"file":self.p["baseline_project_file"]},self.p))
        self.assertEqual(v.apply(self.lux,self.m,self.v3,self.p,self.plan(),{"file":self.p["baseline_project_file"]})["status"],"stopped")
    def test_stale_plan_blocked(self):
        p=self.plan();self.lux.rows[0]["blocked"]=True
        self.assertEqual(v.apply(self.lux,self.m,self.v3,self.p,p,self.lux.getSceneInfo())["status"],"stopped")
if __name__=="__main__":unittest.main()
