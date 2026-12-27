# -*- coding: utf-8 -*-
"""
PCB KeyShot Auto v0.1 | Hardware project
Run INSIDE KeyShot's Window > Scripting Console > Scripts.
First run: leave all checkboxes off for a read-only inventory.
Before applying anything, manually Save As to a separate .bip file.
No automatic save, export, render, delete, regroup or geometry transforms.
API baseline: KeyShot Studio 2026.4 GUI (older versions require verification).
Docs: https://media.keyshot.com/scripting/doc/2026.4/lux.html
"""
import json
import traceback
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

try:
    import lux
except ImportError:
    raise SystemExit("Run this script inside KeyShot, not in PowerShell/Python.")

OUTPUT_DIR = Path.home() / "KeyShot_PCB_Auto"
TAG = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
ERRORS = []
ACTIONS = []


def read(label, func, fallback=None):
    try:
        return func()
    except Exception as exc:
        ERRORS.append("{}: {}".format(label, exc))
        return fallback


def action(label, func):
    try:
        result = func()
        if result is False:
            raise RuntimeError("API returned False")
        ACTIONS.append(label)
        print("[OK] " + label)
        return True
    except Exception as exc:
        message = "{}: {}".format(label, exc)
        ERRORS.append(message)
        print("[SKIP/ERROR] " + message)
        return False


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (tuple, list, set)):
        return [json_safe(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def inventory():
    parts = []
    root = lux.getSceneTree()
    stack = [(root, [])]
    while stack:
        node, parents = stack.pop()
        name = str(read("node name", node.getName, "?"))
        path = parents + [name]
        if read("isObject " + name, node.isObject, False):
            material = read("material " + name, node.getMaterial, None)
            parts.append({
                "part": name,
                "tree_path": path,
                "current_material": str(material) if material is not None else None,
            })
        else:
            children = read("children " + name, node.getChildren, []) or []
            stack.extend((child, path) for child in reversed(list(children)))
    counts = Counter(p["current_material"] or "(unreadable)" for p in parts)
    examples = defaultdict(list)
    for p in parts:
        k = p["current_material"] or "(unreadable)"
        if len(examples[k]) < 5:
            examples[k].append(" / ".join(p["tree_path"]))
    return {
        "object_count": len(parts),
        "material_groups": [
            {"current_material": name, "object_count": count, "examples": examples[name]}
            for name, count in counts.most_common()
        ],
        "objects": parts,
    }


def snapshot():
    data = {"version": read("version", lambda: lux.getKeyShotVersion()),
            "scene": read("scene", lambda: lux.getSceneInfo()),
            "engine": read("render engine", lambda: lux.getRenderEngine()),
            "lighting": read("lighting", lambda: lux.getLightingPreset()),
            "lighting_presets": read("lighting presets", lambda: lux.getLightingPresets(), []),
            "scene_materials": read("scene materials", lambda: lux.getSceneMaterials(), []),
            "material_templates": read("templates", lambda: lux.getMaterialTemplates(), []),
            "cameras": read("cameras", lambda: lux.getCameras(), []),
            "environments": read("environments", lambda: lux.getEnvironments(), []),
            "image_styles": read("image styles", lambda: lux.getImageStyles(), []),
            "camera_spherical": read("camera spherical", lambda: lux.getSphericalCamera()),
            "camera_lens": read("camera lens", lambda: lux.getCameraLens())}
    env = read("active environment", lambda: lux.getActiveEnvironment())
    if env is not None:
        data["active_environment"] = {
            k: read("environment " + k, lambda m=m: getattr(env, m)())
            for k, m in {"name": "getName", "brightness": "getBrightness",
                         "rotation": "getRotation", "hdri": "getLightingEnvironment",
                         "ground_shadows": "getGroundShadows",
                         "ground_reflections": "getGroundReflections"}.items()
        }
    data.update(inventory())
    return data


def write_report(suffix, report):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / ("PCB_" + TAG + "_" + suffix + ".json")
    with path.open("x", encoding="utf-8") as f:
        json.dump(json_safe(report), f, indent=2, ensure_ascii=False)
    print("Report: " + str(path))
    return path


def create_cameras():
    # Standard views assume PCB is correctly oriented. Preserve existing cameras.
    valid = read("existing cameras", lambda: lux.getCameras())
    if valid is None:
        return
    known = set(valid)
    for name, view in [("PCB_AUTO_TOP", "VIEW_TOP"),
                       ("PCB_AUTO_BOTTOM", "VIEW_BOTTOM"),
                       ("PCB_AUTO_HERO", "VIEW_ISOMETRIC")]:
        if name in known:
            print("[KEEP] existing camera " + name)
            continue
        if action("create camera " + name, lambda: lux.newCamera(name)):
            if action("camera view " + name, lambda: lux.setStandardView(getattr(lux, view))):
                action("save camera " + name, lambda: lux.saveCamera())
    if "PCB_AUTO_HERO" in (read("camera refresh", lambda: lux.getCameras(), []) or []):
        action("activate PCB_AUTO_HERO", lambda: lux.setCamera("PCB_AUTO_HERO"))


def create_environment(hdri):
    # Clone active HDRI; never overwrite an existing tuned environment.
    known = read("environments", lambda: lux.getEnvironments())
    if known is None:
        return
    if hdri and not Path(hdri).is_file():
        print("[SKIP] HDRI file does not exist: " + hdri)
        return
    name = "PCB_AUTO_STUDIO"
    if name in known:
        print("[KEEP] existing environment " + name + "; no parameters overwritten")
        action("activate " + name, lambda: lux.setActiveEnvironment(name))
        return
    if not action("clone current environment", lambda: lux.newEnvironment(name, activate=True, clone=True)):
        return
    env = read("cloned environment", lambda: lux.getActiveEnvironment())
    if env is None or read("cloned env name", lambda: env.getName()) != name:
        print("[SKIP] Cannot confirm cloned environment. Original not edited.")
        return
    if hdri:
        action("load custom HDRI", lambda: env.setLightingEnvironment(hdri))
    action("enable ground shadows", lambda: env.setGroundShadows(True))
    action("disable ground reflections", lambda: env.setGroundReflections(False))


def create_style():
    name = "PCB_AUTO_PREVIEW"
    known = read("image styles", lambda: lux.getImageStyles())
    if known is None:
        return
    if name in known:
        print("[KEEP] existing image style " + name)
        action("activate " + name, lambda: lux.setActiveImageStyle(name))
        return
    if not action("create image style", lambda: lux.newImageStyle(name, kind=lux.IMAGE_STYLE_BASIC, activate=True)):
        return
    style = read("active image style", lambda: lux.getActiveImageStyle())
    if style is None or read("image style name", lambda: style.getName()) != name:
        return
    for method, enabled in [("setDenoise", True), ("setBloom", False),
                            ("setVignette", False), ("setChromaticAberration", False)]:
        action(method, lambda method=method, enabled=enabled: getattr(style, method)(enabled))


def main():
    if not lux.hasContents():
        print("Import one PCB and open its scene first.")
        return
    report = snapshot()
    report["errors"] = list(ERRORS)
    path = write_report("before", report)
    groups = report["material_groups"]
    print("Objects: {}, distinct current materials: {}".format(report["object_count"], len(groups)))
    for g in groups[:30]:
        print("{:5d}  {}".format(g["object_count"], g["current_material"]))
    print("This is the current material, not necessarily the original CAD material name.")
    print("Before applying, save a separate copy of the BIP.")
    # Default is read-only; cancel has no scene effects. Headless is audit only.
    if read("headless", lambda: lux.isHeadless(), False):
        return
    opts = read("options dialog", lambda: lux.getInputDialog(
        title="PCB Auto v0.1",
        desc="Default = audit only. Apply only after Save As to a separate BIP. "
             "Existing named auto cameras/environments/styles are not overwritten.",
        values=[
            ("confirm", lux.DIALOG_CHECK, "I have saved a SEPARATE test copy; allow scene changes", False),
            ("camera", lux.DIALOG_CHECK, "Create top, bottom and isometric cameras", False),
            ("env", lux.DIALOG_CHECK, "Clone current HDRI, shadows on, reflections off", False),
            ("hdri", lux.DIALOG_TEXT, "Optional local HDRI full path (blank = keep HDRI)", ""),
            ("style", lux.DIALOG_CHECK, "Create preview style (denoise on)", False),
            ("lighting", lux.DIALOG_TEXT, "Exact lighting preset name (blank = keep)", ""),
            ("gpu", lux.DIALOG_CHECK, "Try Product GPU render engine (optional)", False),
            ("template", lux.DIALOG_TEXT, "Exact VERIFIED material template name (blank = keep)", ""),
        ]))
    if not opts or not opts.get("confirm"):
        print("Audit only. No scene changes.")
        return
    # Validate named choices before changing anything.
    lighting = str(opts.get("lighting") or "").strip()
    template = str(opts.get("template") or "").strip()
    if lighting and lighting not in (report.get("lighting_presets") or []):
        print("[STOP] Unrecognized lighting preset. See audit report.")
        return
    if template and template not in (report.get("material_templates") or []):
        print("[STOP] Unrecognized material template. See audit report.")
        return
    if template:
        # Use KeyShot's native part selection dialog; the template must be
        # calibrated for the actual CAD export, not inferred from color alone.
        action("apply verified template " + template,
               lambda: lux.setMaterialTemplate(template, showSel=True))
    if lighting:
        action("lighting preset " + lighting, lambda: lux.setLightingPreset(lighting))
    if opts.get("gpu"):
        action("product GPU engine", lambda: lux.setRenderEngine(lux.RENDER_ENGINE_PRODUCT_GPU))
    if opts.get("env"):
        create_environment(str(opts.get("hdri") or "").strip())
    if opts.get("style"):
        create_style()
    if opts.get("camera"):
        create_cameras()
    action("sync scene", lambda: lux.sync())
    after = snapshot()
    after.update({"before_report": str(path), "actions": ACTIONS, "errors": ERRORS})
    write_report("after", after)
    print("Done. Review the scene and log. No auto-save or rendering was performed.")


if __name__ == "__main__" or __name__ == "__console__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        print("Stopped. Review any partial changes in your test copy before saving.")
