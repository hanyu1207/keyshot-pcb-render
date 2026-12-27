"""Readback and guarded roughness adjustment, extracted from v0.3.2."""
import math
import re
import collections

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
