# -*- coding: utf-8 -*-
"""把 data/*.json 转成 data/*.js（window 变量），使 file:// 直接打开也能用"""
import json
from pathlib import Path

D = Path.home() / "Documents" / "kz-mine-map" / "data"
MAP = {
    "locations.json": "DATA_LOCATIONS",
    "boundaries.json": "DATA_BOUNDARIES",
    "portals.json": "DATA_PORTALS",
    "unlocated.json": "DATA_UNLOCATED",
    "meta.json": "DATA_META",
}
for fn, var in MAP.items():
    p = D / fn
    if not p.exists():
        print(f"  ✗ {fn} 不存在")
        continue
    obj = json.loads(p.read_text(encoding="utf-8"))
    out = D / fn.replace(".json", ".js")
    out.write_text(f"window.{var} = " + json.dumps(obj, ensure_ascii=False, indent=1) + ";\n",
                   encoding="utf-8")
    print(f"  ✓ {out.name:<22} window.{var}")
