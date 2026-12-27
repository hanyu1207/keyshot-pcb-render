"""Experimental scene setup retained from v0.1. Not KeyShot 2025 validated.
Use configure() only inside confirmed test BIP.
"""
from pathlib import Path
lux = None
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

def configure(api, preset):
    """Run retained v0.1 scene helpers; all changes require user confirmation.
    No material parameter edits, save, or automatic render.
    """
    global lux, ERRORS, ACTIONS
    lux=api; ERRORS=[]; ACTIONS=[]
    hdri=preset.get("hdri_path","")
    if hdri and not Path(hdri).is_file():
        return {"status":"stopped","errors":["HDRI 路径不存在"],"actions":[]}
    presets=read("lighting presets",lambda:lux.getLightingPresets(),[])
    available=[x for x in preset["lighting_candidates"] if x in presets]
    if available:
        action("lighting preset "+available[0],lambda:lux.setLightingPreset(available[0]))
    else:
        ERRORS.append("未发现指定照明预设；保留原照明")
    create_environment(hdri)
    create_style()
    create_cameras()
    action("sync",lambda:lux.sync())
    return {"status":"partial_or_failed" if ERRORS else "complete_unverified_visual","errors":ERRORS,"actions":ACTIONS,
            "note":"视角方向、相机取景、灯光及渲染效果需人工检查。"}
