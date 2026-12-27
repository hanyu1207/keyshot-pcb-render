# -*- coding: utf-8 -*-
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("pcb_auto", Path(__file__).resolve().parents[1] / "PCB_KeyShot_Auto_v0_2.py")
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)

def row(i, part, material, blocked=False, model="PCB"):
    return {"node_id": str(i), "part": part, "current_material": material,
            "tree_path": ["lux_root", "Default", model, part], "blocked": blocked}

def rule(i="R", part=r"R[0-9]+", source="mat_23", target="STD", enabled=True):
    return {"id": i, "label": i, "enabled": enabled, "part_regex": part,
            "source_material": source, "target_material": target}

class Node:
    def __init__(self, name, i, mat=None, children=None, blocked=False):
        self.name, self.i, self.mat, self.children, self.blocked = name, i, mat, children or [], blocked
        self.assignments = []
    def getName(self): return self.name
    def getID(self): return self.i
    def getMaterial(self): return self.mat
    def getChildren(self): return self.children
    def isObject(self): return self.mat is not None
    def isHidden(self): return self.blocked
    def isDeleted(self): return False
    def isLocked(self): return False
    def setMaterial(self, value, link=False):
        self.assignments.append((value, link))
        self.mat = value
        return True

class FakeLux:
    def __init__(self, nodes):
        self.nodes = nodes
        self.root = Node("lux_root", 90, children=[Node("Default",91,children=[Node("PCB",92,children=nodes)])])
    def getSceneTree(self): return self.root
    def getSceneMaterials(self): return sorted({x.mat for x in self.nodes})
    def sync(self): pass

class Tests(unittest.TestCase):
    def setUp(self):
        self.rules = [rule()]
        self.config = {"scope_path": ["lux_root","Default","PCB"], "rules": self.rules}
        self.rows = [row(1,"R1","mat_23"),row(2,"R2","mat_23"),row(3,"J1","mat_23"),
                     row(4,"R3","mat_23",True),row(5,"R1","mat_23",model="other"),row(6,"ANCHOR","STD")]
        self.available = ["mat_23","STD"]
    def preview(self, rules=None, rows=None, available=None):
        return m.build_plan(rows if rows is not None else self.rows, self.config,
                            rules if rules is not None else self.rules,
                            available if available is not None else self.available)
    def test_scope_and_hidden(self):
        p = self.preview()
        self.assertFalse(p["errors"])
        self.assertEqual([e["node_id"] for e in p["entries"]], ["1","2"])
        self.assertEqual([e["node_id"] for e in p["skipped"]], ["4"])
    def test_disabled_never_changes(self):
        p = self.preview([rule(enabled=False)])
        self.assertEqual(p["change_count"], 0)
        self.assertFalse(p["errors"])
    def test_missing_target(self):
        self.assertTrue(self.preview(available=["mat_23"])["errors"])
    def test_overlap(self):
        self.assertTrue(self.preview([rule("A"),rule("B")])["errors"])
    def test_no_match(self):
        self.assertTrue(self.preview([rule(part="X[0-9]+")])["errors"])
    def test_no_anchor(self):
        self.assertTrue(self.preview(rows=self.rows[:-1])["errors"])
    def test_chain(self):
        p=self.preview([rule(),rule("back","ANCHOR","STD","mat_23")])
        self.assertTrue(p["errors"])
    def test_duplicate_ids(self):
        self.assertTrue(self.preview(rows=self.rows+[self.rows[0]])["errors"])
    def test_choice(self):
        self.assertEqual(m.choice([1,"B"],["A","B"]),1)
        self.assertEqual(m.choice("A",["A","B"]),0)
        with self.assertRaises(ValueError): m.choice([0,"B"],["A","B"])
    def test_seed_rules_disabled(self):
        cfg=m.load_rules(m.CONFIG)
        self.assertTrue(all(not r["enabled"] and not r["target_material"] for r in cfg["rules"]))
        self.assertEqual(len(cfg["rules"]),20)
    def test_apply_linked_and_revalidate(self):
        nodes=[Node("R1",1,"mat_23"),Node("R2",2,"mat_23"),Node("J1",3,"mat_23"),
               Node("R3",4,"mat_23",blocked=True),Node("ANCHOR",6,"STD")]
        lux=FakeLux(nodes)
        rows,_,warnings=m.read_scene(lux)
        self.assertFalse(warnings)
        p=self.preview(rows=rows,available=lux.getSceneMaterials())
        p["rules"]=self.rules
        result=m.apply_plan(lux,p,self.config)
        self.assertEqual(result["status"],"complete")
        self.assertEqual(nodes[0].assignments,[("STD",True)])
        self.assertEqual(nodes[1].assignments,[("STD",True)])
        self.assertFalse(nodes[2].assignments)
        self.assertFalse(nodes[3].assignments)
        self.assertEqual(m.apply_plan(lux,p,self.config)["status"],"stopped_before_apply")
    def test_stale_plan_rejected(self):
        nodes=[Node("R1",1,"mat_23"),Node("ANCHOR",6,"STD")]
        lux=FakeLux(nodes)
        rows,_,_=m.read_scene(lux)
        p=self.preview(rows=rows,available=lux.getSceneMaterials())
        p["rules"]=self.rules
        nodes[0].blocked=True
        self.assertEqual(m.apply_plan(lux,p,self.config)["status"],"stopped_before_apply")
        self.assertFalse(nodes[0].assignments)
    def test_partial_failure_stops(self):
        nodes=[Node("R1",1,"mat_23"),Node("R2",2,"mat_23"),Node("R3",3,"mat_23"),Node("ANCHOR",6,"STD")]
        lux=FakeLux(nodes)
        nodes[1].setMaterial=lambda *a,**k: False
        rows,_,_=m.read_scene(lux)
        p=self.preview(rows=rows,available=lux.getSceneMaterials())
        p["rules"]=self.rules
        result=m.apply_plan(lux,p,self.config)
        self.assertEqual(result["status"],"partial_or_failed")
        self.assertEqual(len(result["changed"]),1)
        self.assertFalse(nodes[2].assignments)

if __name__ == "__main__":
    unittest.main()
