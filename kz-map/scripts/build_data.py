# -*- coding: utf-8 -*-
"""从 位置信息汇总.xlsx 程序化生成地图数据 JSON"""
import warnings
warnings.filterwarnings("ignore")
import json
import re
from pathlib import Path

import openpyxl

SRC = Path("/Users/liam/.hermes/cache/documents/native-inputs/"
           "5815f004f6e5ffec134ca54a7bce972dd9e142cf57af939c82f4eb0f168f262d/"
           "doc_c37f9fd3e67b_位置信息汇总.xlsx")
OUT = Path.home() / "Documents" / "kz-mine-map" / "data"
OUT.mkdir(parents=True, exist_ok=True)

DEG, MIN, SEC = "\u00b0", "\u2032", "\u2033"
PAT = rf"(\d{{1,3}}){DEG}(\d{{1,2}}){MIN}(?:(\d{{1,2}}(?:\.\d+)?){SEC})?\s*([NSEW])"


def to_dec(d, m, s):
    return float(d) + float(m) / 60 + (float(s) / 3600 if s else 0.0)


def parse_coords(s):
    """返回 ([(lat,lon), ...])"""
    pts = []
    lats, lons = [], []
    for m in re.finditer(PAT, str(s or "")):
        v = to_dec(m.group(1), m.group(2), m.group(3))
        if m.group(4) in ("S", "W"):
            v = -v
        (lats if m.group(4) in ("N", "S") else lons).append(v)
    # 成对
    if lats and lons:
        if len(lats) == len(lons):
            return list(zip(lats, lons))
        # 范围型（如 43°32′44″—43°32′59″N / 68°52′37″—68°53′21″E）
        return [(sum(lats) / len(lats), sum(lons) / len(lons))]
    if lats:
        return [(sum(lats) / len(lats), None)]
    return []


def norm_cat(c):
    c = str(c or "").strip()
    if "地下工程" in c:
        return "地下工程"
    if "矿权区" in c or "许可区" in c or "勘探区" in c or "矿段" in c:
        return "矿权区"
    if "地表设施" in c or "废石场" in c:
        return "地表设施"
    if "图幅" in c:
        return "图幅"
    if "普通矿产" in c:
        return "普通矿产"
    if "矿点" in c:
        return "矿点"
    if "矿床" in c:
        return "矿床"
    return c or "其他"


wb = openpyxl.load_workbook(SRC, data_only=True)

# ---------- 表1 位置一览 ----------
ws = wb["1.位置一览"]
rows = [r for r in ws.iter_rows(values_only=True) if any(c is not None for c in r)]

located, unlocated = [], []
for r in rows[2:]:
    obj = str(r[0] or "").strip()
    if not obj:
        continue
    cat = norm_cat(r[1])
    adm = str(r[2] or "")
    coord_raw = str(r[3] or "")
    rel = str(r[4] or "")
    elev = str(r[5] or "")
    area = str(r[6] or "")
    srce = str(r[7] or "")

    rec = {
        "name": obj, "category": cat, "admin": adm,
        "coord_raw": coord_raw, "relative": rel,
        "elevation": elev, "area": area, "source": srce,
    }
    pts = parse_coords(coord_raw)
    pts = [p for p in pts if p[1] is not None]
    if pts:
        lats = [p[0] for p in pts]
        lons = [p[1] for p in pts]
        rec["lat"] = round(sum(lats) / len(lats), 6)
        rec["lon"] = round(sum(lons) / len(lons), 6)
        rec["coord_count"] = len(pts)
        if len(pts) > 1:
            rec["span_n"] = round(max(lats) - min(lats), 5)
            rec["span_e"] = round(max(lons) - min(lons), 5)
        located.append(rec)
    else:
        unlocated.append(rec)

# ---------- 表2 拐点坐标 ----------
ws2 = wb["2.拐点坐标"]
rows2 = [r for r in ws2.iter_rows(values_only=True) if any(c is not None for c in r)]
polys = {}
for r in rows2[2:]:
    if len(r) < 4 or not r[0] or r[2] is None:
        continue
    name = str(r[0]).strip()
    lat_s, lon_s = str(r[2]), str(r[3])
    lm = re.search(rf"(\d{{1,3}}){DEG}(\d{{1,2}}){MIN}(?:(\d{{1,2}}(?:\.\d+)?){SEC})?", lat_s)
    om = re.search(rf"(\d{{1,3}}){DEG}(\d{{1,2}}){MIN}(?:(\d{{1,2}}(?:\.\d+)?){SEC})?", lon_s)
    if not lm or not om:
        continue
    lat = to_dec(lm.group(1), lm.group(2), lm.group(3))
    lon = to_dec(om.group(1), om.group(2), om.group(3))
    note = str(r[4] or "") if len(r) > 4 else ""
    p = polys.setdefault(name, {"name": name, "points": [], "note": note})
    p["points"].append([round(lat, 6), round(lon, 6)])

boundaries = []
for name, p in polys.items():
    lats = [q[0] for q in p["points"]]
    lons = [q[1] for q in p["points"]]
    boundaries.append({
        "name": name,
        "points": p["points"],
        "center": [round(sum(lats) / len(lats), 6), round(sum(lons) / len(lons), 6)],
        "note": p["note"],
        "point_count": len(p["points"]),
    })

# ---------- 表3 洞口位置（含精度等级） ----------
PORTS = [
    {"name": "三号洞", "work": "3号平硐（主通风机装置建筑）", "level": "第 3 水平",
     "lat": 43.5485, "lon": 68.8810, "precision": "估算", "source": "01批03号",
     "note": "位于阿奇赛村第 3 水平；按工业广场一带估算，待 GPS 实测"},
    {"name": "五号洞", "work": "5号平硐（原主生产系统）", "level": "第 5 水平",
     "lat": 43.55444, "lon": 68.88778, "precision": "借用邻近地物", "source": "01批03号＋04批",
     "note": "资料载「洞口紧邻废石堆」，此处采用阿奇赛矿废石场实测坐标，误差可控"},
    {"name": "八号洞", "work": "8号平硐（供矿与排水通道）", "level": "第 8 水平",
     "lat": 43.5500, "lon": 68.8880, "precision": "估算", "source": "01批03号；01批07号",
     "note": "位于阿奇赛矿第 8 水平；按采矿权范围东南侧估算，待 GPS 实测"},
    {"name": "新井", "work": "«Новая» 竖井（提升与安全出口）", "level": "第 5—8 水平",
     "lat": 43.5474, "lon": 68.8832, "precision": "借用邻近地物", "source": "01批03号",
     "note": "采用图尔兰采矿权 №437 拐点中心坐标；井筒贯通第 5、6、8 水平"},
    {"name": "图硐01—04", "work": "图尤克平硐群（4 条，均未编号）", "level": "2000—2400 m",
     "lat": 43.07500, "lon": 79.39167, "precision": "借用邻近地物", "source": "03批图尤克项目",
     "note": "采用图尤克许可区 14-ML 四角中心；许可区仅约 1.8×1.4 km，偏差有限；4 条平硐编号/标高/断面全缺"},
]

# ---------- 写盘 ----------
meta = {
    "title": "哈萨克斯坦矿点分布图",
    "generated_from": SRC.name,
    "basemap": "Esri World Imagery (WGS-84, maxZoom 16 原生分辨率)",
    "counts": {
        "located_points": len(located),
        "boundaries": len(boundaries),
        "portals": len(PORTS),
        "unlocated": len(unlocated),
    },
    "bbox": None,
}
alllat = [x["lat"] for x in located] + [p[0] for b in boundaries for p in b["points"]] + [p["lat"] for p in PORTS]
alllon = [x["lon"] for x in located] + [p[1] for b in boundaries for p in b["points"]] + [p["lon"] for p in PORTS]
meta["bbox"] = [round(min(alllat), 4), round(min(alllon), 4), round(max(alllat), 4), round(max(alllon), 4)]

for fn, obj in [("locations.json", located), ("boundaries.json", boundaries),
                ("portals.json", PORTS), ("unlocated.json", unlocated),
                ("meta.json", meta)]:
    (OUT / fn).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  ✓ {fn:<18} {len(obj) if isinstance(obj, list) else '—':>3} 条")

print()
print(f"  包络 bbox: {meta['bbox']}")
print(f"  可落图点 {len(located)} / 多边形 {len(boundaries)} / 洞口 {len(PORTS)} / 无坐标 {len(unlocated)}")
wb.close()
