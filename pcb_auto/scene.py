"""Scene reader and read-only material graph inventory, extracted from v0.2."""
import collections
import re
import math

def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": str(value)}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def scope_matches(row, config):
    prefix = config["scope_path"]
    return row["tree_path"][:len(prefix)] == prefix and len(row["tree_path"]) > len(prefix)


def matches(row, rule, config):
    return (scope_matches(row, config)
            and row["current_material"] == rule["source_material"]
            and re.fullmatch(rule["part_regex"], row["part"]) is not None)


def candidate_summary(rows, config):
    result = []
    for rule in config["rules"]:
        matched = [x for x in rows if matches(x, rule, config)]
        result.append({
            "id": rule["id"], "label": rule["label"],
            "source_material": rule["source_material"], "part_regex": rule["part_regex"],
            "matched_objects": len(matched),
            "eligible_objects": sum(not x.get("blocked", False) for x in matched),
            "references": dict(collections.Counter(x["part"] for x in matched)),
            "enabled": rule["enabled"],
            "target_material": rule["target_material"],
        })
    return result


def read_scene(lux):
    rows = []
    handles = {}
    warnings = []
    # Inherit hidden/locked/deleted state from all ancestors.
    stack = [(lux.getSceneTree(), [], False)]
    while stack:
        node, parents, inherited = stack.pop()
        name = str(node.getName())
        path = parents + [name]
        blocked = inherited
        for method in ("isHidden", "isLocked", "isDeleted"):
            try:
                blocked = bool(getattr(node, method)()) or blocked
            except Exception as ex:
                blocked = True
                warnings.append("状态读取失败 {}; {}: {}".format(path, method, ex))
        if node.isObject():
            ident = str(node.getID())
            if ident in handles:
                raise RuntimeError("重复节点 ID，停止: " + ident)
            mat = node.getMaterial()
            if not isinstance(mat, str) or not mat:
                blocked = True
                warnings.append("无法识别当前材质: " + str(path))
            rows.append({"node_id": ident, "part": name, "tree_path": path,
                         "current_material": str(mat) if mat is not None else "",
                         "blocked": blocked})
            handles[ident] = node
        else:
            children = node.getChildren() or []
            stack.extend((child, path, blocked) for child in reversed(list(children)))
    return rows, handles, warnings


def read_material_graphs(lux, names):
    """Read-only diagnostics; graphs are not compared as physical equivalence."""
    graphs = {}
    for name in names:
        result = {"nodes": [], "errors": []}
        try:
            graph = lux.getMaterialGraph(name)
            for node in graph.getNodes():
                record = {"type": safe(node.getType()), "parameters": []}
                for param in node.getParameters():
                    try:
                        p = {"name": str(param.getName()), "type": safe(param.getType())}
                        try:
                            p["value"] = safe(param.getValue())
                        except Exception:
                            try:
                                p["color"] = safe(param.getColor())
                            except Exception:
                                p["value_unavailable"] = True
                        record["parameters"].append(p)
                    except Exception as ex:
                        result["errors"].append(str(ex))
                result["nodes"].append(record)
        except Exception as ex:
            result["errors"].append(str(ex))
        graphs[name] = result
    return graphs


def choice(value, options):
    # KeyShot returns [zero-based index, displayed text]; also tolerate text.
    if isinstance(value, (tuple, list)) and len(value) == 2:
        idx, label = value
        if type(idx) is int and 0 <= idx < len(options) and str(label) == options[idx]:
            return idx
        raise ValueError("无法辨认 KeyShot 返回的下拉菜单值: " + repr(value))
    if isinstance(value, str) and value in options:
        return options.index(value)
    raise ValueError("无效选项: " + repr(value))
