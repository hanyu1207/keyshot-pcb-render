# -*- coding: utf-8 -*-
"""KeyShot 2025 entry. Run via runpy.run_path(..., run_name="__main__")."""
from pathlib import Path
import sys
import traceback

def main():
    # runpy.run_path is not guaranteed to add the file's parent to sys.path.
    root=str(Path(__file__).resolve().parent)
    if root not in sys.path:sys.path.insert(0,root)
    try:
        import lux
        from pcb_auto.controller import run
        return run(lux,mode=globals().get("PCB_MODE","dialog"))
    except Exception:
        traceback.print_exc()
        print("PCB Auto 停止；若已开始写入，不要覆盖测试前 BIP。")

if __name__ in ("__main__","__console__"):
    main()
