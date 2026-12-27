import copy
import json
import tempfile
import unittest
from pathlib import Path
from collections import Counter
from pcb_auto.audit import signature
from tools.capture_material_baseline import capture, read_csv

def fixture():
    graph={"nodes":[{"type":{"name":"lux_glass_simple","display_name":"glass"},"parameters":[
        {"name":"roughness","type":4,"value":0.1},
        {"name":"color","type":13,"value":[0.9,0.9,0.9]},
        {"name":"texture_file","type":8,"value":"E:/secret/path.png"}
    ]}],"errors":[]}
    rows=[{"node_id":"7","family":"diode","part":"D2","current_material":"glass","blocked":False,
           "tree_path":["root","secret"],"size":[1,2,3],"center":[3,2,1]},
          {"node_id":"8","family":"unknown","part":"secret_net","current_material":"glass","blocked":False}]
    return {"status":"audit_only","version":"0.5.0","keyshot_version":[14,0,0,176],"objects":rows,
            "scope_count":2,"geometry_errors":[],"warnings":[],"blocked_count":0,
            "material_counts":{"glass":2},"family_counts":{"diode":1,"unknown":1},"blue_candidates":[],
            "materials":{"glass":{"graph":graph,"fingerprint":signature(graph),"blue_candidate":False}}}

class TestCapture(unittest.TestCase):
    def test_capture_glass_and_redaction(self):
        a=fixture(); b=capture(a)
        self.assertEqual(b["materials"]["glass"]["surface_type_observed"],"lux_glass_simple")
        self.assertFalse(b["materials"]["glass"]["active_surface_verified"])
        self.assertEqual(b["materials"]["glass"]["parameters"]["roughness"],0.1)
        self.assertEqual(b["object_count"],2)
        output=json.dumps(b)
        for s in ["secret","node_id","tree_path","center"]:
            self.assertNotIn(s,output)
        self.assertIn("value_redacted",output)
        self.assertEqual({r["ref"] for r in b["usage"]},{"D2",None})
    def test_csv_mismatch(self):
        with self.assertRaises(ValueError):capture(fixture(),Counter())
    def test_csv_agreement(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"count.csv"
            p.write_text("family,part,current_material,object_count\ndiode,D2,glass,1\nunknown,secret_net,glass,1\n",encoding="utf-8-sig")
            self.assertTrue(capture(fixture(),read_csv(p))["csv_cross_checked"])
    def test_duplicate_id(self):
        a=fixture();a["objects"][1]["node_id"]="7"
        with self.assertRaises(ValueError):capture(a)
    def test_blocked(self):
        a=fixture();a["objects"][0]["blocked"]=True
        with self.assertRaises(ValueError):capture(a)
    def test_inconsistent_graph(self):
        a=fixture();a["materials"]["glass"]["fingerprint"]="bogus"
        with self.assertRaises(ValueError):capture(a)
    def test_inconsistent_counts(self):
        a=fixture();a["material_counts"]["glass"]=3
        with self.assertRaises(ValueError):capture(a)
    def test_checked_in_baseline(self):
        root=Path(__file__).resolve().parents[1]
        b=json.loads((root/"projects/MS1030/material_baseline.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(x["object_count"] for x in b["materials"].values()),2426)
        self.assertEqual(sum(x["object_count"] for x in b["usage"]),2426)
        self.assertEqual(len(b["materials"]),28)
        self.assertEqual(b["blue_object_count"],24)
        self.assertTrue(b["csv_cross_checked"])
        self.assertAlmostEqual(b["materials"]["mat_51"]["parameters"]["roughness"],0.1)
        self.assertEqual(b["materials"]["mat_37"]["surface_type_observed"],"lux_metal")
        self.assertEqual(b["materials"]["copper"]["parameters"]["roughness"],0)

if __name__=="__main__":unittest.main()
