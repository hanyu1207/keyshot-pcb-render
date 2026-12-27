"""MS1030 exact geometry + LED trial engine extracted from v0.4.3.
This engine is project-specific; currently the isolated LED shader uses mat_51.
"""
import math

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
