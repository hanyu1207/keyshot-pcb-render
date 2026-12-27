"""New uniquely named reports. No scene writes."""
import csv
import json
from datetime import datetime
from pathlib import Path
from .scene import safe
from . import VERSION

OUTPUT = Path.home() / "KeyShot_PCB_Auto"

class Reporter:
    def __init__(self, path=None):
        self.folder = Path(path) if path is not None else OUTPUT
        self.stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    def json(self, kind, data):
        self.folder.mkdir(parents=True, exist_ok=True)
        p = self.folder / ("PCB_V050_" + self.stamp + "_" + kind + ".json")
        with p.open("x",encoding="utf-8") as f:
            json.dump(safe(data), f, ensure_ascii=False, indent=2, allow_nan=False)
        print("报告: " + str(p))
        return p

    def csv(self, counts):
        self.folder.mkdir(parents=True, exist_ok=True)
        p = self.folder / ("PCB_V050_"+self.stamp+"_part_material.csv")
        with p.open("x",encoding="utf-8-sig",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(["family","part","current_material","object_count"])
            for (family,part,material),count in sorted(counts.items()):
                writer.writerow([family,part,material,count])
        print("统计: "+str(p))
        return p
