"""Pure-Python ASCII DXF parser, CNC/laser cut-length & hole BOM extractor, DXF generator, and SVG renderer."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

ACI_HEX = {
    1: "#f87171", 2: "#facc15", 3: "#4ade80", 4: "#22d3ee",
    5: "#60a5fa", 6: "#e879f9", 7: "#e2e8f0", 8: "#94a3b8", 9: "#cbd5e1",
}


def aci_hex(c: int) -> str:
    return ACI_HEX.get(c, "#e2e8f0")


def generate_dxf(shapes: list[dict[str, Any]], units: str = "Millimeters") -> str:
    unit_code = {"Millimeters": 4, "Inches": 1, "Meters": 6}.get(units, 4)
    layers: dict[str, int] = {"0": 7}
    for s in shapes:
        lay = str(s.get("layer") or "0")
        col = max(1, min(255, int(s.get("color", 7))))
        layers.setdefault(lay, col)

    out: list[str] = []
    def pair(code: int, val: Any):
        out.append(str(code))
        out.append(f"{val:.6f}".rstrip("0").rstrip(".") if isinstance(val, float) else str(val))

    pair(0, "SECTION"); pair(2, "HEADER")
    pair(9, "$ACADVER"); pair(1, "AC1009")
    pair(9, "$INSUNITS"); pair(70, unit_code)
    pair(0, "ENDSEC")

    pair(0, "SECTION"); pair(2, "TABLES")
    pair(0, "TABLE"); pair(2, "LAYER"); pair(70, len(layers))
    for lname, lcol in layers.items():
        pair(0, "LAYER"); pair(2, lname); pair(70, 0); pair(62, lcol); pair(6, "CONTINUOUS")
    pair(0, "ENDTAB"); pair(0, "ENDSEC")

    pair(0, "SECTION"); pair(2, "ENTITIES")
    for s in shapes:
        st = str(s.get("type", "")).lower()
        lay = str(s.get("layer") or "0")
        col = max(1, min(255, int(s.get("color", layers.get(lay, 7)))))
        if st == "line":
            pair(0, "LINE"); pair(8, lay); pair(62, col)
            pair(10, float(s["x1"])); pair(20, float(s["y1"])); pair(30, 0.0)
            pair(11, float(s["x2"])); pair(21, float(s["y2"])); pair(31, 0.0)
        elif st == "rectangle":
            x, y = float(s.get("x", 0)), float(s.get("y", 0))
            w, h = float(s["width"]), float(s["height"])
            pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
            pair(0, "POLYLINE"); pair(8, lay); pair(62, col); pair(66, 1); pair(70, 1)
            for px, py in pts:
                pair(0, "VERTEX"); pair(8, lay); pair(10, px); pair(20, py); pair(30, 0.0)
            pair(0, "SEQEND")
        elif st == "polyline":
            pts = s.get("points") or []
            closed = 1 if s.get("closed") else 0
            if len(pts) >= 2:
                pair(0, "POLYLINE"); pair(8, lay); pair(62, col); pair(66, 1); pair(70, closed)
                for pt in pts:
                    pair(0, "VERTEX"); pair(8, lay); pair(10, float(pt[0])); pair(20, float(pt[1])); pair(30, 0.0)
                pair(0, "SEQEND")
        elif st == "circle":
            pair(0, "CIRCLE"); pair(8, lay); pair(62, col)
            pair(10, float(s.get("cx", 0))); pair(20, float(s.get("cy", 0))); pair(30, 0.0)
            pair(40, float(s["r"]))
        elif st == "arc":
            pair(0, "ARC"); pair(8, lay); pair(62, col)
            pair(10, float(s.get("cx", 0))); pair(20, float(s.get("cy", 0))); pair(30, 0.0)
            pair(40, float(s["r"])); pair(50, float(s.get("startAngle", 0))); pair(51, float(s.get("endAngle", 90)))
        elif st == "text":
            pair(0, "TEXT"); pair(8, lay); pair(62, col)
            pair(10, float(s.get("x", 0))); pair(20, float(s.get("y", 0))); pair(30, 0.0)
            pair(40, float(s.get("height", 5.0))); pair(1, str(s.get("text", "")))
            pair(50, float(s.get("rotation", 0.0)))
    pair(0, "ENDSEC"); pair(0, "EOF")
    return "\r\n".join(out) + "\r\n"


def parse_dxf(dxf_text: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in dxf_text.splitlines()]
    pairs: list[tuple[int, str]] = []
    i = 0
    while i + 1 < len(lines):
        try:
            code = int(lines[i])
        except ValueError:
            i += 1
            continue
        pairs.append((code, lines[i + 1]))
        i += 2

    in_entities = False
    entities: list[dict[str, Any]] = []
    idx = 0
    while idx < len(pairs):
        code, val = pairs[idx]
        if code == 0 and val == "SECTION" and idx + 1 < len(pairs) and pairs[idx + 1] == (2, "ENTITIES"):
            in_entities = True
            idx += 2
            continue
        if code == 0 and val == "ENDSEC" and in_entities:
            in_entities = False
            idx += 1
            continue
        if not in_entities:
            idx += 1
            continue

        if code == 0 and val in ("LINE", "CIRCLE", "ARC", "TEXT", "MTEXT", "POINT", "LWPOLYLINE", "POLYLINE"):
            etype = val
            idx += 1
            data: dict[str, Any] = {"type": etype, "layer": "0", "color": 7}
            pts: list[list[float]] = []
            cur_x: float | None = None
            closed = False
            while idx < len(pairs):
                c2, v2 = pairs[idx]
                if c2 == 0:
                    if etype == "POLYLINE" and v2 == "VERTEX":
                        idx += 1
                        vx = vy = 0.0
                        while idx < len(pairs) and pairs[idx][0] != 0:
                            vc, vv = pairs[idx]
                            if vc == 10: vx = float(vv)
                            elif vc == 20: vy = float(vv)
                            idx += 1
                        pts.append([vx, vy])
                        continue
                    if etype == "POLYLINE" and v2 == "SEQEND":
                        idx += 1
                        break
                    break
                if c2 == 8: data["layer"] = v2
                elif c2 == 62: data["color"] = int(v2)
                elif c2 == 70: closed = bool(int(v2) & 1)
                elif c2 == 10:
                    if etype == "LWPOLYLINE": cur_x = float(v2)
                    else: data["x1" if etype == "LINE" else ("cx" if etype in ("CIRCLE", "ARC") else "x")] = float(v2)
                elif c2 == 20:
                    if etype == "LWPOLYLINE" and cur_x is not None:
                        pts.append([cur_x, float(v2)]); cur_x = None
                    else: data["y1" if etype == "LINE" else ("cy" if etype in ("CIRCLE", "ARC") else "y")] = float(v2)
                elif c2 == 11: data["x2"] = float(v2)
                elif c2 == 21: data["y2"] = float(v2)
                elif c2 == 40: data["r" if etype in ("CIRCLE", "ARC") else "height"] = float(v2)
                elif c2 == 50: data["startAngle" if etype == "ARC" else "rotation"] = float(v2)
                elif c2 == 51: data["endAngle"] = float(v2)
                elif c2 == 1: data["text"] = v2
                idx += 1
            if etype in ("POLYLINE", "LWPOLYLINE"):
                data["points"] = pts
                data["closed"] = closed
            entities.append(data)
        else:
            idx += 1

    # Compute extents, CNC cut path length, hole schedule, layer breakdown & text annotations
    min_x = min_y = float("inf")
    max_x = max_y = float("-inf")
    def upd(x: float, y: float):
        nonlocal min_x, min_y, max_x, max_y
        min_x = min(min_x, x); min_y = min(min_y, y)
        max_x = max(max_x, x); max_y = max(max_y, y)

    by_type: Counter[str] = Counter()
    by_layer: Counter[str] = Counter()
    hole_diameters: Counter[float] = Counter()
    texts: list[dict[str, Any]] = []
    cut_length = 0.0

    for e in entities:
        t = e["type"]
        by_type[t] += 1
        by_layer[e.get("layer", "0")] += 1
        if t == "LINE":
            x1, y1, x2, y2 = e.get("x1", 0.0), e.get("y1", 0.0), e.get("x2", 0.0), e.get("y2", 0.0)
            upd(x1, y1); upd(x2, y2)
            cut_length += math.hypot(x2 - x1, y2 - y1)
        elif t == "CIRCLE":
            cx, cy, r = e.get("cx", 0.0), e.get("cy", 0.0), e.get("r", 0.0)
            upd(cx - r, cy - r); upd(cx + r, cy + r)
            cut_length += 2.0 * math.pi * r
            hole_diameters[round(r * 2.0, 3)] += 1
        elif t == "ARC":
            cx, cy, r = e.get("cx", 0.0), e.get("cy", 0.0), e.get("r", 0.0)
            upd(cx - r, cy - r); upd(cx + r, cy + r)
            sweep = (e.get("endAngle", 90.0) - e.get("startAngle", 0.0)) % 360.0
            if sweep <= 0: sweep = 360.0
            cut_length += 2.0 * math.pi * r * (sweep / 360.0)
        elif t in ("POLYLINE", "LWPOLYLINE"):
            pts = e.get("points") or []
            for p in pts: upd(p[0], p[1])
            for k in range(len(pts) - 1):
                cut_length += math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
            if e.get("closed") and len(pts) >= 2:
                cut_length += math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1])
        elif t in ("TEXT", "MTEXT"):
            upd(e.get("x", 0.0), e.get("y", 0.0))
            texts.append({"layer": e.get("layer", "0"), "text": e.get("text", ""), "x": e.get("x", 0.0), "y": e.get("y", 0.0)})
        elif t == "POINT":
            upd(e.get("x", 0.0), e.get("y", 0.0))

    has_bounds = math.isfinite(min_x)
    extents = {
        "minX": round(min_x, 4) if has_bounds else 0.0,
        "minY": round(min_y, 4) if has_bounds else 0.0,
        "maxX": round(max_x, 4) if has_bounds else 0.0,
        "maxY": round(max_y, 4) if has_bounds else 0.0,
        "width": round(max_x - min_x, 4) if has_bounds else 0.0,
        "height": round(max_y - min_y, 4) if has_bounds else 0.0,
    }
    hole_schedule = [{"diameter": d, "count": c} for d, c in sorted(hole_diameters.items())]
    return {
        "entityCount": len(entities),
        "layerCount": len(by_layer),
        "byType": dict(by_type),
        "byLayer": dict(by_layer),
        "totalCutLength": round(cut_length, 3),
        "holeCount": sum(hole_diameters.values()),
        "holeSchedule": hole_schedule,
        "textAnnotations": texts,
        "extents": extents,
        "entities": entities,
    }


def render_svg(parsed: dict[str, Any], width_px: int = 960, height_px: int = 640) -> str:
    ex = parsed["extents"]
    bw = max(10.0, ex["width"])
    bh = max(10.0, ex["height"])
    scale = min((width_px * 0.82) / bw, (height_px * 0.82) / bh)
    cx_w = (ex["minX"] + ex["maxX"]) / 2.0
    cy_w = (ex["minY"] + ex["maxY"]) / 2.0

    def tx(x: float) -> float: return width_px / 2.0 + (x - cx_w) * scale
    def ty(y: float) -> float: return height_px / 2.0 - (y - cy_w) * scale

    els = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_px}" height="{height_px}" viewBox="0 0 {width_px} {height_px}">',
        f'<rect width="100%" height="100%" fill="#0b111c"/>',
    ]
    for e in parsed["entities"]:
        col = aci_hex(int(e.get("color", 7)))
        t = e["type"]
        if t == "LINE":
            els.append(f'<line x1="{tx(e["x1"]):.2f}" y1="{ty(e["y1"]):.2f}" x2="{tx(e["x2"]):.2f}" y2="{ty(e["y2"]):.2f}" stroke="{col}" stroke-width="1.6"/>')
        elif t == "CIRCLE":
            els.append(f'<circle cx="{tx(e["cx"]):.2f}" cy="{ty(e["cy"]):.2f}" r="{max(1.0, e["r"]*scale):.2f}" fill="none" stroke="{col}" stroke-width="1.6"/>')
        elif t in ("POLYLINE", "LWPOLYLINE"):
            pts = e.get("points") or []
            if len(pts) >= 2:
                pstr = " ".join(f"{tx(p[0]):.2f},{ty(p[1]):.2f}" for p in pts)
                tag = "polygon" if e.get("closed") else "polyline"
                els.append(f'<{tag} points="{pstr}" fill="none" stroke="{col}" stroke-width="1.6"/>')
        elif t in ("TEXT", "MTEXT"):
            txt = str(e.get("text", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            els.append(f'<text x="{tx(e.get("x",0)):.2f}" y="{ty(e.get("y",0)):.2f}" fill="{col}" font-family="Segoe UI,sans-serif" font-size="12">{txt}</text>')
    els.append(f'<text x="14" y="{height_px - 12}" fill="#94a3b8" font-family="Consolas,monospace" font-size="12">Entities: {parsed["entityCount"]} | Cut Length: {parsed["totalCutLength"]} | Holes: {parsed["holeCount"]} | Box: {ex["width"]}x{ex["height"]}</text>')
    els.append("</svg>")
    return "\n".join(els)
