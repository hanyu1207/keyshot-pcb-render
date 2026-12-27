# -*- coding: utf-8 -*-
"""PCB Render Automation v0.2 - KeyShot Studio 2025 / Python 3.12.
Run via runpy.run_path(..., run_name="__main__") in KeyShot's console.
Material rules match the CURRENT material and full part name, not original CAD.
Default is read only. Apply only in a separate saved BIP copy.
"""
import collections
import csv
import datetime
import json
import re
import traceback
from pathlib import Path

VERSION = "0.2.0"
ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "material_rules.json"
OUTPUT = Path.home() / "KeyShot_PCB_Auto"
STAMP = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [safe(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def write_json(kind, value):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    path = OUTPUT / ("PCB_V02_" + STAMP + "_" + kind + ".json")
    with path.open("x", encoding="utf-8") as f:
        json.dump(safe(value), f, indent=2, ensure_ascii=False)
    print("报告: " + str(path))
    return path


def load_rules(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("规则 schema_version 必须是 1")
    prefix = data.get("scope_path")
    if not isinstance(prefix, list) or len(prefix) < 3 or not all(isinstance(x, str) and x.strip() for x in prefix):
        raise ValueError("scope_path 必须是明确的模型路径（至少三级）")
    rules = data.get("rules")
    if not isinstance(rules, list) or not rules:
        raise ValueError("rules 不能为空")
    seen = set()
    for r in rules:
        if not isinstance(r, dict):
            raise ValueError("规则必须为对象")
        for field in ("id", "label", "part_regex", "source_material", "target_material"):
            if not isinstance(r.get(field), str) or (field != "target_material" and not r[field].strip()):
                raise ValueError("规则字段无效: " + field)
        if r["id"] in seen:
            raise ValueError("重复规则 ID: " + r["id"])
        seen.add(r["id"])
        if type(r.get("enabled")) is not bool:
            raise ValueError("enabled 必须为 true/false: " + r["id"])
        re.compile(r["part_regex"])
        if r["enabled"] and not r["target_material"].strip():
            raise ValueError("已启用规则缺少目标材质: " + r["id"])
        if r["enabled"] and r["target_material"] == r["source_material"]:
            raise ValueError("源和目标相同: " + r["id"])
    return data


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


def build_plan(rows, config, rules, available):
    """Pure preflight. No scene mutation. Fail closed on ambiguity/chains."""
    available = set(available)
    errors = []
    entries = []
    skipped = []
    counts = collections.Counter()
    active = [r for r in rules if r["enabled"]]
    for rule in active:
        if not rule["target_material"] or rule["target_material"] not in available:
            errors.append("目标材质不在当前场景: " + rule["id"] + " -> " + repr(rule["target_material"]))
        if rule["source_material"] == rule["target_material"]:
            errors.append("源和目标相同: " + rule["id"])
    for row in rows:
        candidates = [r for r in active if matches(row, r, config)]
        if len(candidates) > 1:
            errors.append("重叠规则，停止: {} -> {}".format(row["tree_path"], [r["id"] for r in candidates]))
            continue
        if not candidates:
            continue
        r = candidates[0]
        counts[r["id"]] += 1
        entry = {"node_id": row["node_id"], "part": row["part"], "tree_path": row["tree_path"],
                 "source": row["current_material"], "target": r["target_material"], "rule_id": r["id"]}
        if row.get("blocked"):
            entry["reason"] = "hidden/locked/deleted/unknown status"
            skipped.append(entry)
            continue
        entries.append(entry)
    for r in active:
        if counts[r["id"]] == 0:
            errors.append("规则无匹配对象，检查场景/规则: " + r["id"])
    ids = [str(e["node_id"]) for e in entries]
    if len(ids) != len(set(ids)):
        errors.append("计划中节点 ID 重复")
    old = {e["source"] for e in entries}
    targets = {e["target"] for e in entries}
    if old & targets:
        errors.append("本批次存在源/目标链式替换，请拆成独立批次: " + repr(sorted(old & targets)))
    # A true linked scene target must already be assigned to at least one unaffected object.
    moving_ids = set(ids)
    anchors = {r["current_material"] for r in rows if str(r["node_id"]) not in moving_ids}
    for t in targets - anchors:
        errors.append("目标材质没有保留的场景对象作为关联锚点: " + t)
    return {"entries": entries, "skipped": skipped, "errors": errors,
            "scope_objects": sum(scope_matches(r, config) for r in rows),
            "rule_counts": dict(collections.Counter(e["rule_id"] for e in entries)),
            "matched_objects": sum(counts.values()),
            "change_count": len(entries)}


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


def write_csv(rows, config):
    path = OUTPUT / ("PCB_V02_" + STAMP + "_part_material.csv")
    counts = collections.Counter((r["part"], r["current_material"]) for r in rows if scope_matches(r, config))
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["part", "current_material", "object_count"])
        for (name, material), count in sorted(counts.items()):
            writer.writerow([name, material, count])
    print("零件材质统计: " + str(path))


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


def apply_plan(lux, plan, config):
    # Scan again after confirmation; exact IDs, path, material, visibility.
    rows, handles, warnings = read_scene(lux)
    fresh = build_plan(rows, config, plan["rules"], lux.getSceneMaterials())
    if fresh["errors"] or fresh["entries"] != plan["entries"] or fresh["skipped"] != plan["skipped"]:
        return {"status": "stopped_before_apply", "errors": fresh["errors"] + ["场景与预览不一致"], "changed": []}
    changed = []
    attempted = []
    errors = []
    for e in fresh["entries"]:
        try:
            node = handles[str(e["node_id"])]
            if node.getMaterial() != e["source"]:
                raise RuntimeError("节点源材质变化")
            attempted.append(e)
            result = node.setMaterial(e["target"], link=True)
            if result is False:
                raise RuntimeError("setMaterial 返回 False")
            if node.getMaterial() != e["target"]:
                # Some KeyShot versions enqueue scene operations.
                lux.sync()
                if node.getMaterial() != e["target"]:
                    raise RuntimeError("回读材质不等于目标名称")
            changed.append(e)
        except Exception as ex:
            errors.append({"node": e, "error": str(ex)})
            break
    try:
        lux.sync()
    except Exception as ex:
        errors.append({"error": "sync: " + str(ex)})
    # Verify every previously successful assignment after sync.
    for e in changed:
        try:
            if handles[str(e["node_id"])].getMaterial() != e["target"]:
                errors.append({"node": e, "error": "最终回读不一致"})
        except Exception as ex:
            errors.append({"node": e, "error": "最终回读失败: " + str(ex)})
    return {"status": "complete" if not errors and len(changed) == len(plan["entries"]) else "partial_or_failed",
            "changed": changed, "attempted": attempted, "planned": len(plan["entries"]),
            "errors": errors, "warnings": warnings}


def main(lux):
    if not lux.hasContents():
        print("请先打开一个 PCB 工程。")
        return
    config = load_rules(CONFIG)
    rows, _, warnings = read_scene(lux)
    available = sorted(set(str(x) for x in lux.getSceneMaterials()))
    summary = candidate_summary(rows, config)
    candidates = [r for r in summary if r["matched_objects"] > 0]
    scope_count = sum(scope_matches(r, config) for r in rows)
    print("PCB Auto v" + VERSION)
    print("场景部件 {}，当前模型范围 {}，材质 {}".format(len(rows), scope_count, len(available)))
    for x in candidates:
        print("{:5d} | {} | {}".format(x["matched_objects"], x["id"], x["source_material"]))
    if warnings:
        print("状态读取警告 {} 条；相关对象已排除。".format(len(warnings)))
    # Graph diagnostics before any actions, no assumptions from material names.
    report = write_json("analysis", {
        "version": VERSION, "keyshot_version": lux.getKeyShotVersion(),
        "scene": lux.getSceneInfo(), "config_path": str(CONFIG),
        "scope_path": config["scope_path"], "scope_objects": scope_count,
        "scene_materials": available, "candidates": summary,
        "material_graphs": read_material_graphs(lux, available), "warnings": warnings, "objects": rows,
    })
    write_csv(rows, config)
    if not scope_count:
        print("配置模型路径和当前工程不匹配；仅扫描，不允许替换。")
        return
    if not candidates or lux.isHeadless():
        return
    rule_choices = ["仅扫描 / 预览配置中的已启用规则"] + [
        "{} | {} | {} 个对象".format(x["id"], x["label"], x["matched_objects"]) for x in candidates]
    target_choices = ["使用配置中的目标材质"] + available
    opts = lux.getInputDialog(
        title="PCB Auto v0.2 — 材质规则",
        desc="默认仅分析。建议先对很小的一组试运行，目标必须是当前场景已存在的材质。"
             "本脚本不会自动保存工程。",
        values=[
            ("rule", lux.DIALOG_ITEM, "候选规则", rule_choices[0], rule_choices),
            ("target", lux.DIALOG_ITEM, "目标材质（当前场景）", target_choices[0], target_choices),
            ("apply", lux.DIALOG_CHECK, "已另存 BIP 测试副本，允许进入修改确认", False),
        ])
    if not opts:
        print("已取消；未修改场景。")
        return
    ri = choice(opts["rule"], rule_choices)
    ti = choice(opts["target"], target_choices)
    if ri == 0:
        if ti:
            print("批量模式不允许单一目标覆盖全部规则；请编辑 JSON 后重试。")
            return
        rules = [dict(r) for r in config["rules"] if r["enabled"]]
    else:
        selected = next(r for r in config["rules"] if r["id"] == candidates[ri-1]["id"])
        rule = dict(selected)
        if ti:
            rule["target_material"] = target_choices[ti]
        rule["enabled"] = True
        rules = [rule]
    if not rules:
        print("仅分析完成；没有启用规则。")
        return
    plan = build_plan(rows, config, rules, available)
    plan["rules"] = rules
    plan["analysis_report"] = str(report)
    plan_path = write_json("plan", plan)
    print("预览: 预计改 {}，跳过 {}，异常 {}。".format(plan["change_count"], len(plan["skipped"]), len(plan["errors"])))
    for e in plan["errors"]:
        print("[STOP] " + e)
    for r in rules:
        print("{}: {} -> {} ({})".format(r["id"], r["source_material"], r["target_material"],
                                       plan["rule_counts"].get(r["id"], 0)))
    if plan["errors"] or not plan["entries"] or not opts.get("apply"):
        print("仅预览；未修改场景。")
        return
    details = "\n".join("{}: {} → {} | {} 个".format(r["id"], r["source_material"],
              r["target_material"], plan["rule_counts"].get(r["id"], 0)) for r in rules)
    confirm = lux.getInputDialog(
        title="确认批量关联材质",
        desc=details + "\n合计 {} 个，跳过 {} 个；不自动保存。".format(plan["change_count"], len(plan["skipped"])),
        values=[("ack", lux.DIALOG_CHECK, "确认已另存测试副本且已检查计划", False),
                ("token", lux.DIALOG_TEXT, "输入 APPLY 确认；取消或留空则不修改", "")])
    if not confirm or not confirm.get("ack") or confirm.get("token") != "APPLY":
        print("已取消；未修改场景。")
        return
    result = apply_plan(lux, plan, config)
    result["plan_report"] = str(plan_path)
    write_json("result", result)
    print("结果: {}，确认修改 {} 个。".format(result["status"], len(result["changed"])))
    if result["status"] != "complete":
        print("请检查报告，不要保存有部分修改的工程；必要时关闭测试副本并重新打开。")
    else:
        print("请检查材质与效果后手动保存；单次试运行不会写入规则 JSON。")


if __name__ == "__main__" or __name__ == "__console__":
    try:
        import lux
        main(lux)
    except Exception:
        traceback.print_exc()
        print("PCB Auto 已停止。若出现部分修改，请不要保存测试工程。")
