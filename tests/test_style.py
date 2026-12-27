import importlib.util,json,unittest,tempfile,copy
from pathlib import Path
SPEC=importlib.util.spec_from_file_location("v03",Path(__file__).resolve().parents[1]/"PCB_KeyShot_Auto_v0_3.py")
m=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(m)
PROFILE=json.loads(m.PROFILE.read_text(encoding="utf-8"))
class Param:
    def __init__(self,val): self.val=val
    def getValue(self): return self.val
    def setValue(self,val): self.val=val
    def isPure(self): return False
class Node:
    def __init__(self,t,params=None): self.t=t;self.params=params or {};self.edge=None
    def getType(self):return {"name":self.t}
    def getParameter(self,p):return self.params[p]
    def getInputEdge(self,p):return self.edge
class Graph:
    def __init__(self,k):
        self.surface=Node(k["type"],{"roughness":Param(k["roughness"]),("color" if k["type"]=="lux_metal" else "diffuse"):Param(k["color"])})
        self.nodes=[self.surface]+[Node(t) for t in k["node_types"] if t!=k["type"]]
    def getNodes(self):return self.nodes
class Lux:
    def __init__(self):
        self.g={x["material"]:Graph(x) for x in PROFILE["known_appearances"]}
    def getMaterialGraph(self,n):return self.g[n]
    def getSceneInfo(self):return {"file":"test.bip"}
    def sync(self):pass
class Module:
    def __init__(self,rows): self.rows=rows
    def read_scene(self,lux):return self.rows,{},[]
def rows():
    all_rows=[]
    for k in PROFILE["known_appearances"]:
        for i in range(k["count"]):
            all_rows.append({"node_id":str(len(all_rows)),"part":"X","tree_path":PROFILE["scope_path"]+["X"],"current_material":k["material"],"blocked":False})
    return all_rows
class Tests(unittest.TestCase):
    def setUp(self):self.lux=Lux(); self.rows=rows();self.p=copy.deepcopy(PROFILE)
    def plan(self):return m.inspect_styles(self.lux,self.rows,self.p)
    def test_profile(self):
        m.validate_profile(self.p)
        self.assertEqual(len(self.p["known_appearances"]),15)
        self.assertEqual(sum(x["count"] for x in self.p["unresolved"]),115)
    def test_plan(self):
        p=self.plan();self.assertFalse(p["errors"])
        self.assertEqual(p["object_count"],1488)
        self.assertEqual(len(p["changes"]),2)
    def test_global_sharing_rejected(self):
        self.rows[0]["tree_path"]=["different"]
        self.assertTrue(self.plan()["errors"])
    def test_count_change_rejected(self):
        self.rows.pop(0)
        self.assertTrue(self.plan()["errors"])
    def test_linked_param_rejected(self):
        self.lux.g["copper"].surface.edge=object()
        self.assertTrue(self.plan()["errors"])
    def test_manual_edit_preserved(self):
        self.lux.g["copper"].surface.params["roughness"].val=.56
        self.assertTrue(self.plan()["errors"])
    def test_changed_color_rejected(self):
        self.lux.g["copper"].surface.params["color"].val=[1,0,0,1]
        self.assertTrue(self.plan()["errors"])
    def test_apply_and_idempotence(self):
        p=self.plan()
        out=m.apply_styles(self.lux,Module(self.rows),p,self.p,{"file":"test.bip"})
        self.assertEqual(out["status"],"complete")
        self.assertEqual(len(out["changed"]),2)
        self.assertEqual(self.plan()["object_count"],0)
    def test_stale_scene_stops(self):
        p=self.plan()
        self.assertEqual(m.apply_styles(self.lux,Module(self.rows),p,self.p,{"file":"other.bip"})["status"],"stopped")
    def test_stale_plan_stops(self):
        p=self.plan()
        self.rows[0]["blocked"]=True
        self.assertEqual(m.apply_styles(self.lux,Module(self.rows),p,self.p,{"file":"test.bip"})["status"],"stopped")
    def test_bbox(self):
        class Handle:
            def getBoundingBox(self,world=False):return (1,2,3),(2,5,7)
        row={"node_id":"a","part":"Board","tree_path":self.p["scope_path"]+["Board"],"current_material":"solder_b","blocked":False}
        result=m.geometry_report([row],{"a":Handle()},self.p)
        self.assertEqual(result["records"][0]["size"],[1,3,4])
        self.assertFalse(result["errors"])
if __name__=="__main__":unittest.main()
