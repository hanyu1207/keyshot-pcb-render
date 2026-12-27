# -*- coding: utf-8 -*-
"""PCB Auto V0.4.3: detail pass calibrated to the ultrasonic PCB.
Requires V0.4.2, V0.3.2, V0.2 in this folder. No scene save.
Scope + part + original world-space size AND center; do not widen tolerances.
The transparent LED shell is an optical approximation (solid glass, IOR 1.5),
not a claim that the physical package is made of glass. No emission.
"""
from pathlib import Path
from datetime import datetime
import importlib.util
import json
import math
import traceback

ROOT=Path(__file__).resolve().parent
OUTPUT=Path.home()/"KeyShot_PCB_Auto"
VERSION="0.4.3"
STAMP=datetime.now().strftime("%Y%m%d_%H%M%S_%f")

# Embedded profile derived from the user-supplied V032 geometry report.
# Maintain selectors by recalibrating geometry from reports, not guessing.
DETAIL_RULES = {
    "scope_path": ['lux_root', 'Default', '超声波流量计'],
    "baseline_project_file": 'E:\\work\\keyshot\\超声波流量计\\超声波流量计.bip',
    "groups": [
        {'id': 'board_edge', 'label': 'PCB 边缘及底面绿色试用', 'anchor': 'core', 'anchor_type': 'lux_plastic_simple',
         "selectors": [
            {'part': 'Board', 'source_material': 'solder_b', 'size': [10.000001907348633, 6.150002956390381, 0.15279999654740095], 'center': [0.0, 3.0750014781951904, -0.8025920526124537], 'report_node_id': '7288'},
            {'part': 'Board', 'source_material': 'solder_b', 'size': [10.000001907348633, 6.150002956390381, 0.0], 'center': [0.0, 3.0750014781951904, -0.887628048658371], 'report_node_id': '7289'},
         ]},
        {'id': 'flat_pads', 'label': '平面焊盘银灰金属', 'anchor': 'copper', 'anchor_type': 'lux_metal',
         "selectors": [
            {'part': 'D1', 'source_material': 'default', 'size': [0.08991503715515137, 0.10007596015930176, 0.00355600006878376], 'center': [2.682613492012024, 3.7446669936180115, -0.7218740535899997], 'report_node_id': '6500'},
            {'part': 'R4', 'source_material': 'default', 'size': [0.11599898338317871, 0.1470009982585907, 0.00355600006878376], 'center': [2.9390004873275757, 3.5000015050172806, -0.7218740535899997], 'report_node_id': '6506'},
            {'part': 'C3', 'source_material': 'default', 'size': [0.11599898338317871, 0.14699800312519073, 0.00355600006878376], 'center': [2.9390004873275757, 3.2500010058283806, -0.7218740535899997], 'report_node_id': '6512'},
            {'part': 'C7', 'source_material': 'default', 'size': [0.11600005626678467, 0.1470000147819519, 0.00355600006878376], 'center': [-0.6110000014305115, 2.500000983476639, -0.7218740535899997], 'report_node_id': '6516'},
            {'part': 'U3', 'source_material': 'mat_25', 'size': [0.17491501569747925, 0.0371130108833313, 0.00355600006878376], 'center': [-0.78804150223732, 2.141093522310257, -0.7218740535899997], 'report_node_id': '6538'},
            {'part': 'R3', 'source_material': 'default', 'size': [0.11599898338317871, 0.14699995517730713, 0.00355600006878376], 'center': [-0.5609995126724243, 1.350001037120819, -0.7218740535899997], 'report_node_id': '6542'},
            {'part': 'R14', 'source_material': 'default', 'size': [0.1159990131855011, 0.14700007438659668, 0.00355600006878376], 'center': [0.3109994977712631, 0.30000102519989014, -0.7218740535899997], 'report_node_id': '6548'},
            {'part': 'R15', 'source_material': 'default', 'size': [0.11599999666213989, 0.14700007438659668, 0.00355600006878376], 'center': [-0.289000004529953, 0.30000102519989014, -0.7218740535899997], 'report_node_id': '6554'},
            {'part': 'C21', 'source_material': 'default', 'size': [0.11599993705749512, 0.14699995517730713, 0.00355600006878376], 'center': [-1.9390000104904175, 1.5000010132789612, -0.7218740535899997], 'report_node_id': '6560'},
            {'part': 'R17', 'source_material': 'default', 'size': [0.11599993705749512, 0.14699995517730713, 0.00355600006878376], 'center': [-1.9390000104904175, 1.7500010132789612, -0.7218740535899997], 'report_node_id': '6564'},
            {'part': 'R9', 'source_material': 'default', 'size': [0.14699995517730713, 0.11600005626678467, 0.00355600006878376], 'center': [-1.8499999642372131, 1.0610010027885437, -0.7218740535899997], 'report_node_id': '6570'},
            {'part': 'C18', 'source_material': 'default', 'size': [0.11600005626678467, 0.14700007438659668, 0.00355600006878376], 'center': [-1.3610000014305115, 0.8000010251998901, -0.7218740535899997], 'report_node_id': '6576'},
            {'part': 'C19', 'source_material': 'default', 'size': [0.11600005626678467, 0.14699995517730713, 0.00355600006878376], 'center': [-1.5389999747276306, 1.5000010132789612, -0.7218740535899997], 'report_node_id': '6580'},
            {'part': 'Y2', 'source_material': 'mat_27', 'size': [0.12000000476837158, 0.12999999523162842, 0.00355600006878376], 'center': [-1.5350000262260437, 1.045000970363617, -0.7218740535899997], 'report_node_id': '6586'},
            {'part': 'R11', 'source_material': 'default', 'size': [0.14699983596801758, 0.11599993705749512, 0.00355600006878376], 'center': [-2.25, 0.5610009431838989, -0.7218740535899997], 'report_node_id': '6594'},
            {'part': 'C22', 'source_material': 'default', 'size': [0.14700007438659668, 0.11599993705749512, 0.00355600006878376], 'center': [-2.5500000715255737, 0.7390009164810181, -0.7218740535899997], 'report_node_id': '6600'},
            {'part': 'U5', 'source_material': 'mat_32', 'size': [0.3400001525878906, 0.3399989604949951, 0.00355600006878376], 'center': [-2.5, 1.2500004768371582, -0.7218740535899997], 'report_node_id': '6635'},
            {'part': 'C24', 'source_material': 'default', 'size': [0.11600017547607422, 0.14699995517730713, 0.00355600006878376], 'center': [-3.1610000133514404, 1.600001037120819, -0.7218740535899997], 'report_node_id': '6639'},
            {'part': 'C28', 'source_material': 'default', 'size': [0.11599993705749512, 0.14699995517730713, 0.00355600006878376], 'center': [-3.6109999418258667, 1.600001037120819, -0.7218740535899997], 'report_node_id': '6643'},
            {'part': 'C23', 'source_material': 'default', 'size': [0.14699912071228027, 0.11600005626678467, 0.00355600006878376], 'center': [-2.800000548362732, 1.8110010027885437, -0.7218740535899997], 'report_node_id': '6647'},
            {'part': 'R13', 'source_material': 'default', 'size': [0.14700007438659668, 0.11600005626678467, 0.00355600006878376], 'center': [-3.3000000715255737, 1.9890009760856628, -0.7218740535899997], 'report_node_id': '6651'},
            {'part': 'R16', 'source_material': 'default', 'size': [0.11600017547607422, 0.14699995517730713, 0.00355600006878376], 'center': [-3.3389999866485596, 1.0500009655952454, -0.7218740535899997], 'report_node_id': '6657'},
            {'part': 'C20', 'source_material': 'default', 'size': [0.11600017547607422, 0.14699995517730713, 0.00355600006878376], 'center': [-3.1610000133514404, 1.350001037120819, -0.7218740535899997], 'report_node_id': '6663'},
            {'part': 'C17', 'source_material': 'default', 'size': [0.14700031280517578, 0.11599898338317871, 0.00355600006878376], 'center': [-4.25, 1.3610005378723145, -0.7218740535899997], 'report_node_id': '6667'},
            {'part': 'R12', 'source_material': 'default', 'size': [0.14700031280517578, 0.11599993705749512, 0.00355600006878376], 'center': [-4.25, 1.1390010118484497, -0.7218740535899997], 'report_node_id': '6671'},
            {'part': 'C16', 'source_material': 'default', 'size': [0.11599898338317871, 0.14699983596801758, 0.00355600006878376], 'center': [-3.4390004873275757, 0.75, -0.7218740535899997], 'report_node_id': '6677'},
            {'part': 'R10', 'source_material': 'default', 'size': [0.11600017547607422, 0.14699983596801758, 0.00355600006878376], 'center': [-3.6610000133514404, 0.75, -0.7218740535899997], 'report_node_id': '6681'},
            {'part': 'C27', 'source_material': 'default', 'size': [0.11599993705749512, 0.14699995517730713, 0.00355600006878376], 'center': [-3.6109999418258667, 2.2000010013580322, -0.7218740535899997], 'report_node_id': '6687'},
            {'part': 'R2', 'source_material': 'default', 'size': [0.14699998497962952, 0.11599898338317871, 0.00355600006878376], 'center': [-0.5499999970197678, 5.4000004529953, -0.7218740535899997], 'report_node_id': '6691'},
            {'part': 'C1', 'source_material': 'default', 'size': [0.14699995517730713, 0.11599993705749512, 0.00355600006878376], 'center': [-0.9327999949455261, 4.1892009973526, -0.7218740535899997], 'report_node_id': '6697'},
            {'part': 'C6', 'source_material': 'default', 'size': [0.11599999666213989, 0.1470000147819519, 0.00355600006878376], 'center': [-0.3889999985694885, 2.500000983476639, -0.7218740535899997], 'report_node_id': '6719'},
            {'part': 'C5', 'source_material': 'default', 'size': [0.11599910259246826, 0.1470000147819519, 0.00355600006878376], 'center': [1.7390004992485046, 2.6000010073184967, -0.7218740535899997], 'report_node_id': '6723'},
            {'part': 'C4', 'source_material': 'default', 'size': [0.11599898338317871, 0.14699995517730713, 0.00355600006878376], 'center': [2.9390004873275757, 4.800000965595245, -0.7218740535899997], 'report_node_id': '6727'},
            {'part': 'R8', 'source_material': 'default', 'size': [0.11599898338317871, 0.14700007438659668, 0.00355600006878376], 'center': [2.76099956035614, 5.05000102519989, -0.7218740535899997], 'report_node_id': '6731'},
            {'part': 'R5', 'source_material': 'default', 'size': [0.11599898338317871, 0.14700007438659668, 0.00355600006878376], 'center': [2.76099956035614, 5.30000102519989, -0.7218740535899997], 'report_node_id': '6737'},
            {'part': 'C9', 'source_material': 'default', 'size': [0.11599922180175781, 0.1470000147819519, 0.00355600006878376], 'center': [4.789000511169434, 2.4000000059604645, -0.7218740535899997], 'report_node_id': '6743'},
            {'part': 'C8', 'source_material': 'default', 'size': [0.11599922180175781, 0.1470000147819519, 0.00355600006878376], 'center': [4.789000511169434, 2.7000010013580322, -0.7218740535899997], 'report_node_id': '6747'},
            {'part': 'C12', 'source_material': 'default', 'size': [0.14699912071228027, 0.11600005626678467, 0.00355600006878376], 'center': [2.100000500679016, 1.7110009789466858, -0.7218740535899997], 'report_node_id': '6751'},
            {'part': 'C13', 'source_material': 'default', 'size': [0.14699995517730713, 0.11600005626678467, 0.00355600006878376], 'center': [1.8000009655952454, 1.7110009789466858, -0.7218740535899997], 'report_node_id': '6755'},
            {'part': 'C14', 'source_material': 'default', 'size': [0.1470000147819519, 0.11600005626678467, 0.00355600006878376], 'center': [0.7000000178813934, 1.7110009789466858, -0.7218740535899997], 'report_node_id': '6759'},
            {'part': 'C15', 'source_material': 'default', 'size': [0.1470009684562683, 0.11600005626678467, 0.00355600006878376], 'center': [1.0000005066394806, 1.7110009789466858, -0.7218740535899997], 'report_node_id': '6763'},
            {'part': 'LDO1', 'source_material': 'mat_35', 'size': [0.11000001430511475, 0.059999942779541016, 0.00355600006878376], 'center': [1.5397010445594788, 1.7050009965896606, -0.7218740535899997], 'report_node_id': '6770'},
            {'part': 'R7', 'source_material': 'default', 'size': [0.14699912071228027, 0.11599993705749512, 0.00355600006878376], 'center': [3.850000500679016, 0.8890010118484497, -0.7218740535899997], 'report_node_id': '6776'},
            {'part': 'C11', 'source_material': 'default', 'size': [0.14699912071228027, 0.11599993705749512, 0.00355600006878376], 'center': [3.850000500679016, 0.3110009431838989, -0.7218740535899997], 'report_node_id': '6782'},
            {'part': 'C10', 'source_material': 'default', 'size': [0.14700007438659668, 0.11599993705749512, 0.00355600006878376], 'center': [2.4499999284744263, 0.3110009431838989, -0.7218740535899997], 'report_node_id': '6786'},
            {'part': 'R6', 'source_material': 'default', 'size': [0.14700007438659668, 0.11599993705749512, 0.00355600006878376], 'center': [2.4499999284744263, 0.8890010118484497, -0.7218740535899997], 'report_node_id': '6790'},
         ]},
        {'id': 'plated_holes', 'label': '镀通孔/孔壁银灰金属', 'anchor': 'copper', 'anchor_type': 'lux_metal',
         "selectors": [
            {'part': 'J1', 'source_material': 'mat_39', 'size': [0.1100001335144043, 0.10832905769348145, 0.16499200277030468], 'center': [-3.700000047683716, 1.3270004987716675, -0.8025920549407601], 'report_node_id': '6822'},
            {'part': 'P2', 'source_material': 'default', 'size': [0.08999991416931152, 0.08863306045532227, 0.16499200277030468], 'center': [-3.4229999780654907, 0.2500004768371582, -0.8025920549407601], 'report_node_id': '6830'},
            {'part': 'P1', 'source_material': 'default', 'size': [0.09000015258789062, 0.08863306045532227, 0.16499200277030468], 'center': [-4.75, 1.1230005025863647, -0.8025920549407601], 'report_node_id': '6839'},
            {'part': 'Y3', 'source_material': 'mat_42', 'size': [0.04999899864196777, 0.04923999309539795, 0.16499200277030468], 'center': [-3.4999994039535522, 1.800000011920929, -0.8025920549407601], 'report_node_id': '6848'},
            {'part': 'R1', 'source_material': 'mat_43', 'size': [0.07620000839233398, 0.0750420093536377, 0.16499200277030468], 'center': [-3.700000047683716, 4.30000102519989, -0.8025920549407601], 'report_node_id': '6861'},
            {'part': 'J3', 'source_material': 'mat_39', 'size': [0.1100001335144043, 0.10832798480987549, 0.16499200277030468], 'center': [2.243000030517578, 4.350001037120819, -0.8025920549407601], 'report_node_id': '6894'},
            {'part': 'U2', 'source_material': 'mat_46', 'size': [0.09000110626220703, 0.0886339545249939, 0.16499200277030468], 'center': [2.24299955368042, 4.031001001596451, -0.8025920549407601], 'report_node_id': '6956'},
            {'part': 'J2', 'source_material': 'mat_39', 'size': [0.1100001335144043, 0.10833100229501724, 0.16499200277030468], 'center': [2.243000030517578, 2.950000498443842, -0.8025920549407601], 'report_node_id': '6990'},
            {'part': 'D3', 'source_material': 'mat_50', 'size': [0.09143877029418945, 0.09004998207092285, 0.16499200277030468], 'center': [4.050000429153442, 5.977001070976257, -0.8025920549407601], 'report_node_id': '6998'},
            {'part': 'D2', 'source_material': 'mat_50', 'size': [0.09144091606140137, 0.09004998207092285, 0.16499200277030468], 'center': [3.4000004529953003, 5.977001070976257, -0.8025920549407601], 'report_node_id': '7006'},
            {'part': 'USB1', 'source_material': 'mat_21', 'size': [0.23000192642211914, 0.22650903463363647, 0.16499200277030468], 'center': [3.885495901107788, 4.147995501756668, -0.8025920549407601], 'report_node_id': '7026'},
            {'part': 'Y1', 'source_material': 'mat_42', 'size': [0.06000089645385742, 0.05908796191215515, 0.16499200277030468], 'center': [3.6600005626678467, 2.550001010298729, -0.8025920549407601], 'report_node_id': '7060'},
            {'part': 'LCD1', 'source_material': 'default', 'size': [0.31999993324279785, 0.3151388168334961, 0.16499200277030468], 'center': [2.90011203289032, 5.750000476837158, -0.8025920549407601], 'report_node_id': '7170'},
         ]},
        {'id': 'lcd_side', 'label': 'LCD 右侧结构深色塑料试用', 'anchor': 'mat_18', 'anchor_type': 'lux_plastic_simple',
         "selectors": [
            {'part': 'LCD1', 'source_material': 'mat_56', 'size': [0.4200000762939453, 1.2399999499320984, 0.30000007152557373], 'center': [2.8561789989471436, 4.196833997964859, 0.8634599447250366], 'report_node_id': '7171'},
         ]},
        {'id': 'led_leads', 'label': 'D2/D3 引脚结构银灰金属', 'anchor': 'mat_19', 'anchor_type': 'lux_metal',
         "selectors": [
            {'part': 'D3', 'source_material': 'mat_51', 'size': [0.039999961853027344, 0.2949848175048828, 0.7367650028318167], 'center': [4.05000114440918, 5.8486855030059814, -1.0650775553658605], 'report_node_id': '7000'},
            {'part': 'D2', 'source_material': 'mat_51', 'size': [0.039999961853027344, 0.2949848175048828, 0.7367650028318167], 'center': [3.400001049041748, 5.8486855030059814, -1.0650775553658605], 'report_node_id': '7008'},
         ]},
    ],
    "lenses": [
        {'part': 'D3', 'source_material': 'mat_51', 'size': [0.38000011444091797, 0.3425900936126709, 0.5199989918619394], 'center': [4.05000114440918, 5.831246018409729, -0.4366955580189824], 'report_node_id': '6999'},
        {'part': 'D2', 'source_material': 'mat_51', 'size': [0.37999892234802246, 0.3425900936126709, 0.5199989918619394], 'center': [3.4000004529953003, 5.831246018409729, -0.4366955580189824], 'report_node_id': '7007'},
    ],
    "lens_glass": {'color': [1.0, 1.0, 1.0], 'ior': 1.5, 'roughness': 0.035},
}

def load(name,filename):
    spec=importlib.util.spec_from_file_location(name,ROOT/filename)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def save(kind,data):
    OUTPUT.mkdir(parents=True,exist_ok=True)
    path=OUTPUT/("PCB_V043_"+STAMP+"_"+kind+".json")
    with path.open("x",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2,default=str)
    print("报告: "+str(path))
    return path

def near(a,b,tol=.0005,rel=.002):
    return len(a)==len(b)==3 and all(math.isclose(float(x),float(y),abs_tol=tol,rel_tol=rel) for x,y in zip(a,b))

def snapshot(lux,m,v3,cfg):
    rows,handles,warnings=m.read_scene(lux)
    parts={s["part"] for g in cfg["groups"] for s in g["selectors"]}|{s["part"] for s in cfg["lenses"]}
    scope=cfg["scope_path"]
    for r in rows:
        if r["tree_path"][:len(scope)]!=scope or len(r["tree_path"])<=len(scope) or r["part"] not in parts:continue
        try:
            lo,hi=handles[str(r["node_id"])].getBoundingBox(world=True)
            a,b=v3.xyz(lo),v3.xyz(hi)
            r["size"]=[y-x for x,y in zip(a,b)]
            r["center"]=[(x+y)/2 for x,y in zip(a,b)]
            if not all(math.isfinite(x) for x in r["size"]+r["center"]) or any(x<0 for x in r["size"]):
                raise ValueError("无效几何")
        except Exception as ex:
            r["blocked"]=True
            warnings.append("几何读取失败 {}: {}".format(r["node_id"],ex))
    return rows,handles,warnings

def geometry(r,s,cfg):
    scope=cfg["scope_path"]
    return (r["tree_path"][:len(scope)]==scope and len(r["tree_path"])>len(scope) and r["part"]==s["part"]
            and "size" in r and "center" in r and near(r["size"],s["size"])
            and near(r["center"],s["center"],tol=.001,rel=0))

def record(r,s,state):
    return {"node_id":str(r["node_id"]),"part":r["part"],"source":r["current_material"],
            "original_source":s["source_material"],"size":r["size"],"center":r["center"],
            "path":r["tree_path"],"state":state}

def build_plan(lux,m,v3,v42,cfg):
    rows,handles,warnings=snapshot(lux,m,v3,cfg)
    errors=[]; groups=[]; used=set(); cache={}; graphs={}
    available=set(lux.getSceneMaterials())
    def appearance(name):
        if name not in cache:cache[name]=v3.current_appearance(lux,name)[0]
        return cache[name]
    def graph_sig(name):
        if name not in graphs:graphs[name]=v42.graph_signature(lux,m,name)
        return graphs[name]
    def same(name,anchor):
        try:
            if name==anchor:return bool(appearance(anchor))
            return appearance(name)==appearance(anchor) and graph_sig(name)==graph_sig(anchor)
        except Exception:return False
    def choose(s,anchor=None):
        geo=[r for r in rows if geometry(r,s,cfg)]
        src=[r for r in geo if r["current_material"]==s["source_material"]]
        if len(src)==1:
            hit=src[0];state="already_correct" if anchor and same(hit["current_material"],anchor) else "pending"
        elif not src and anchor:
            candidates=[r for r in geo if same(r["current_material"],anchor)]
            saved=[r for r in candidates if str(r["node_id"])==str(s["report_node_id"])]
            if len(saved)==1:hit=saved[0]
            elif len(candidates)==1:hit=candidates[0]
            else:hit=None
            state="already_correct"
        else:hit=None;state="pending"
        if hit is None or hit["blocked"] or str(hit["node_id"]) in used:
            raise ValueError("{} {} #{}：无法唯一验证；同几何对象={}".format(s["part"],s["source_material"],s["report_node_id"],
                [(r["node_id"],r["current_material"]) for r in geo]))
        used.add(str(hit["node_id"]))
        return record(hit,s,state)
    for g in cfg["groups"]:
        try:
            if g["anchor"] not in available:raise ValueError("缺少基准材质 "+g["anchor"])
            aa=appearance(g["anchor"])
            if aa["type"]!=g["anchor_type"]:raise ValueError("基准材质类型变化")
            entries=[choose(s,g["anchor"]) for s in g["selectors"]]
            if any(e["state"]=="pending" and e["source"] in {x["anchor"] for x in cfg["groups"]} for e in entries):
                raise ValueError("待改源材质与基准重叠")
            groups.append({"id":g["id"],"label":g["label"],"anchor":g["anchor"],"anchor_appearance":aa,"entries":entries})
        except Exception as ex:
            errors.append(g["label"]+": "+str(ex))
    # Lenses are separate, because switching a material shader must never
    # affect any LCD or lead geometry sharing the original mat_51.
    lenses=[]; lens_error=None
    try:
        lenses=[choose(s) for s in cfg["lenses"]]
        if {x["source"] for x in lenses}!={"mat_51"}:raise ValueError("灯罩材质已人工修改")
        lens_ids={e["node_id"] for e in lenses}
        planned_leads={e["node_id"] for g in groups if g["id"]=="led_leads" for e in g["entries"]
                       if e["state"]=="pending" and e["source"]=="mat_51"}
        users={str(r["node_id"]) for r in rows if r["current_material"]=="mat_51"}
        if users!=lens_ids | planned_leads:
            raise ValueError("mat_51 仍被灯罩及计划引脚以外对象共享: "+str(sorted(users-lens_ids-planned_leads)))
        graph,root,active=active_surface(lux,v3,"mat_51")
        active_type=v3.type_name(active)
        if active_type=="lux_glass_simple":
            verify_glass(v3,active,cfg["lens_glass"])
            for e in lenses:e["state"]="already_correct"
        elif active_type=="lux_diffuse":
            aa,_=v3.current_appearance(lux,"mat_51")
            if aa["node_types"]!=["__root","lux_diffuse"] or not v42.closecolor(aa["color"],[.2,.3,.5,1]):
                raise ValueError("灯罩现有材质并非已确认的蓝色简单漫反射")
            if not hasattr(lux,"SHADER_TYPE_GLASS_SOLID"):
                raise ValueError("此 KeyShot 未公开实体玻璃节点常量")
        else:raise ValueError("灯罩已有非预期材质 "+active_type)
    except Exception as ex:
        lens_error=str(ex)
    return {"groups":groups,"errors":errors,"lenses":lenses,"lens_error":lens_error,
            "pending":sum(e["state"]=="pending" for g in groups for e in g["entries"]),
            "already":sum(e["state"]=="already_correct" for g in groups for e in g["entries"]),
            "warnings":warnings},handles

def active_surface(lux,v3,name):
    graph=lux.getMaterialGraph(name)
    root=graph.getRoot()
    if v3.type_name(root)!="__root":raise ValueError("材质根节点异常")
    edge=root.getInputEdge("surface")
    if not edge or not edge.isEnabled():raise ValueError("根节点表面未连接")
    node=edge.getSourceNode()
    return graph,root,node

def read_parameter(v3,node,name):
    p=node.getParameter(name)
    if p.isPure() or v3.has_input_edge(node,name):
        raise ValueError("参数纯连接/被纹理控制: "+name)
    return p,p.getValue()

def set_parameter(v3,node,name,value):
    p,old=read_parameter(v3,node,name)
    if isinstance(value,(list,tuple)):
        n=len(old)
        if n not in (3,4):raise ValueError("颜色通道数异常: "+name)
        value=tuple(value[:3])+((1.0,) if n==4 else ())
    ret=p.setValue(value)
    if ret is False:raise RuntimeError("setValue 返回 False: "+name)
    _,actual=read_parameter(v3,node,name)
    if isinstance(value,tuple):
        if len(actual)!=len(value) or not all(math.isclose(float(a),float(b),abs_tol=1e-5) for a,b in zip(actual,value)):
            raise RuntimeError("颜色回读失败: "+name)
    elif not math.isclose(float(actual),float(value),abs_tol=1e-5):
        raise RuntimeError("参数回读失败: "+name)

def verify_glass(v3,node,settings):
    if v3.type_name(node)!="lux_glass_simple":raise ValueError("非实体玻璃着色器")
    values={}
    for name in ("color","ior","roughness"):
        _,actual=read_parameter(v3,node,name)
        expected=settings[name]
        if isinstance(expected,list):
            a=list(actual)
            if len(a) not in (3,4) or any(not math.isclose(x,y,abs_tol=1e-5) for x,y in zip(a[:3],expected)) or (len(a)==4 and not math.isclose(a[3],1,abs_tol=1e-5)):
                raise ValueError("透明壳颜色不符合目标")
            values[name]=a
        else:
            if not math.isclose(float(actual),float(expected),abs_tol=1e-5):
                raise ValueError("透明壳参数不符合目标: "+name)
            values[name]=actual
    return values

def restore_graph(lux,v3,graph,root,old_node,new_node):
    """Best-effort restore; only invoked on isolated mat_51. Verify active node."""
    try:
        if v3.has_input_edge(root,"surface"):
            edge=root.getInputEdge("surface")
            if edge.getSourceNode().getID()!=old_node.getID():graph.removeEdge(edge)
        if not v3.has_input_edge(root,"surface"):
            graph.newEdge(old_node,root,"surface")
        if root.getInputEdge("surface").getSourceNode().getID()!=old_node.getID():
            raise RuntimeError("原表面连接未恢复")
        if new_node is not None and new_node.getID()!=old_node.getID():
            graph.removeNode(new_node)
        lux.sync()
        _,_,now=active_surface(lux,v3,"mat_51")
        if now.getID()!=old_node.getID() or v3.type_name(now)!="lux_diffuse":raise RuntimeError("原表面复查失败")
        return "restored"
    except Exception as ex:return "rollback_failed: "+str(ex)

def convert_lenses(lux,m,v3,v42,cfg,plan,handles):
    lens_ids={e["node_id"] for e in plan["lenses"]}
    out={"material":"mat_51","node_ids":sorted(lens_ids)}
    graph=root=old_node=new_node=None
    try:
        if plan["lens_error"]:raise ValueError(plan["lens_error"])
        if len(lens_ids)!=2:raise ValueError("必须精确命中两个灯罩")
        before=v42.material_map(handles)
        if {k for k,val in before.items() if val=="mat_51"}!=lens_ids:
            raise ValueError("mat_51 未完全隔离为两个灯罩")
        graph,root,old_node=active_surface(lux,v3,"mat_51")
        if v3.type_name(old_node)=="lux_glass_simple":
            out.update(status="already_correct",values=verify_glass(v3,old_node,cfg["lens_glass"]))
            return out
        if v3.type_name(old_node)!="lux_diffuse":raise ValueError("原材质不是简单漫反射")
        # Create and edit the new shader BEFORE disconnecting the old one.
        old_ids={n.getID() for n in graph.getNodes()}
        created=graph.newNode(lux.SHADER_TYPE_GLASS_SOLID)
        if hasattr(created,"getType"):
            new_node=created
        else:
            # API variants may return a node ID or no handle. Discover
            # exactly one newly created glass shader from the graph.
            found=[n for n in graph.getNodes() if n.getID() not in old_ids and v3.type_name(n)=="lux_glass_simple"]
            if len(found)!=1:raise ValueError("不能唯一定位新透明着色器")
            new_node=found[0]
        out["new_node_type"]=v3.type_name(new_node)
        out["new_parameters"]=[p.getName() for p in new_node.getParameters()]
        if out["new_node_type"]!="lux_glass_simple":raise ValueError("创建的着色器类型不符合预期")
        for name,value in cfg["lens_glass"].items():set_parameter(v3,new_node,name,value)
        verify_glass(v3,new_node,cfg["lens_glass"])
        if root.getInputEdge("surface").getSourceNode().getID()!=old_node.getID():raise RuntimeError("原表面连接意外变化")
        graph.removeEdge(root.getInputEdge("surface"))
        graph.newEdge(new_node,root,"surface")
        lux.sync()
        _,_,active=active_surface(lux,v3,"mat_51")
        if active.getID()!=new_node.getID():raise RuntimeError("透明节点连接回读失败")
        out["values"]=verify_glass(v3,active,cfg["lens_glass"])
        if before!=v42.material_map(handles):raise RuntimeError("材质映射发生非预期变化")
        out["status"]="complete"
        # Disconnected legacy diffuse node is harmless. Keep it for simple
        # recovery/inspection rather than deleting it in this first graph trial.
        out["legacy_diffuse_disconnected"]=True
        return out
    except Exception as ex:
        out.update(status="partial_or_failed",error=str(ex))
        if graph is not None and old_node is not None and v3.type_name(old_node)=="lux_diffuse":
            out["rollback"]=restore_graph(lux,v3,graph,root,old_node,new_node)
        print("[STOP] LED 灯罩: "+str(ex))
        return out

def main(lux):
    if not lux.hasContents():print("请打开 PCB 工程");return
    v42=load("pcb_detail_engine","PCB_KeyShot_Auto_v0_4_2.py")
    m=load("pcb_detail_scene","PCB_KeyShot_Auto_v0_2.py")
    v3=load("pcb_detail_material","PCB_KeyShot_Auto_v0_3_2.py")
    cfg=DETAIL_RULES
    scene=lux.getSceneInfo()
    plan,handles=build_plan(lux,m,v3,v42,cfg)
    path=save("preview",{"version":VERSION,"scene":scene,"plan":plan})
    print("PCB Auto "+VERSION+" | 材质细节补齐")
    for g in plan["groups"]:
        print("{} | 待修改 {} / {}".format(g["label"],sum(e["state"]=="pending" for e in g["entries"]),len(g["entries"])))
    print("已确认的细节对象: {} | 剩余关联对象: {}".format(plan["already"],plan["pending"]))
    print("透明 LED 灯罩: "+("待处理 / 已确认" if not plan["lens_error"] else "未就绪: "+plan["lens_error"]))
    for error in plan["errors"]:print("[STOP] "+error)
    if plan["errors"]:return
    if not v42.is_test_copy(scene,cfg):
        print("请先另存当前 BIP 为独立细节测试文件。");return
    if lux.isHeadless():return
    if globals().get("PCB_MODE")=="preview":return
    if not plan["pending"] and not plan["lens_error"] and all(e["state"]=="already_correct" for e in plan["lenses"]):
        print("执行结果: complete（细节已完成，无需重复操作）");return
    opts=lux.getInputDialog(title="PCB Auto V0.4.3 材质细节",
        desc="补齐 PCB 绿边/底面、银灰焊盘/孔壁、LCD 深色侧件和透明 LED 灯罩。"
             "透明壳使用无发光实体玻璃近似；仅在确认两个灯罩独占原材质后转换。不会自动保存 BIP。",
        values=[("ack",lux.DIALOG_CHECK,"确认独立测试 BIP，接受试用材质",False),
                ("token",lux.DIALOG_TEXT,"将 CANCEL 改为 APPLY 执行","CANCEL")])
    if not opts or not opts.get("ack") or opts.get("token")!="APPLY":print("仅预览，未修改");return
    fresh,handles=build_plan(lux,m,v3,v42,cfg)
    if lux.getSceneInfo().get("file")!=scene.get("file") or fresh!=plan:
        print("预检状态变化，停止");return
    result={"version":VERSION,"preview":str(path),"status":"complete","groups":[]}
    for g in fresh["groups"]:
        out=v42.assign_group(lux,m,v3,g,handles)
        result["groups"].append(out)
        print("{}: {}".format(g["label"],out["status"]))
        if out["status"]!="complete":
            result["status"]="partial_or_failed"
            save("result",result);print("执行结果: partial_or_failed；不要覆盖测试前文件");return
    final,handles=build_plan(lux,m,v3,v42,cfg)
    if final["errors"] or final["pending"]:
        result.update(status="partial_or_failed",final_check=final)
    elif final["lens_error"]:
        result.update(status="details_complete_led_pending",led={"error":final["lens_error"]})
        print("[LED] "+final["lens_error"])
    else:
        out=convert_lenses(lux,m,v3,v42,cfg,final,handles)
        result["led"]=out
        print("D2/D3 透明灯罩: "+out["status"])
        if out["status"] not in ("complete","already_correct"):
            result["status"]="details_complete_led_pending" if out.get("rollback")=="restored" else "partial_or_failed"
        else:
            check,_=build_plan(lux,m,v3,v42,cfg)
            result["final_check"]={"pending":check["pending"],"already":check["already"],"lens_error":check["lens_error"],
                                   "lenses":check["lenses"],"errors":check["errors"]}
            if check["pending"] or check["errors"] or check["lens_error"] or not all(e["state"]=="already_correct" for e in check["lenses"]):
                result["status"]="partial_or_failed"
    save("result",result)
    print("执行结果: "+result["status"])
    if result["status"]=="complete":print("请检查边缘、焊盘、LCD 侧件和两个透明灯罩，再决定是否保存测试 BIP。")
    elif result["status"]=="details_complete_led_pending":print("焊盘/边缘/侧件已完成；LED 待处理，请发报告。")
    else:print("有未确认的改动，不要覆盖测试前文件，查看报告。")

if __name__ in ("__main__","__console__"):
    try:
        import lux
        main(lux)
    except Exception:
        print(traceback.format_exc())
        print("停止；不覆盖原工程。")
