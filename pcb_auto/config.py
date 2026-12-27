"""Read JSON and validate project selection before touching the scene."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read_json(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("无效 schema_version: " + str(path))
    return data

def projects(root=ROOT):
    out = {}
    for directory in sorted((root / "projects").iterdir()):
        if not directory.is_dir() or directory.name == "TEMPLATE":
            continue
        if not (directory / "project.json").is_file():
            continue
        p = read_json(directory / "project.json")
        if p.get("id") != directory.name or not re.fullmatch(r"[A-Za-z0-9_-]+", p["id"]):
            raise ValueError("项目 ID 与目录不一致: " + directory.name)
        if not isinstance(p.get("label"), str) or not isinstance(p.get("original_bip"), str):
            raise ValueError("项目元数据无效: " + directory.name)
        scope = p.get("scope_path")
        if not isinstance(scope, list) or not all(isinstance(s,str) and s.strip() for s in scope):
            raise ValueError("无效 scope_path: " + directory.name)
        if scope and len(scope) < 3:
            raise ValueError("修改范围至少三级: " + directory.name)
        if type(p.get("project_specific_operations")) is not bool:
            raise ValueError("项目操作开关无效")
        out[p["id"]] = p
    return out

def project_config(project, filename, root=ROOT):
    p = read_json(root / "projects" / project["id"] / filename)
    if "scope_path" in p and p["scope_path"] != project["scope_path"]:
        raise ValueError("项目与规则的 scope_path 不一致")
    return p
