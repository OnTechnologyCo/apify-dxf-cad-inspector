"""Apify Pay-Per-Event Actor + MCP Server entrypoint for DXF CAD Inspector & Generator."""
from __future__ import annotations

import asyncio
import json
import sys
import urllib.request
from typing import Any

from .dxf_engine import generate_dxf, parse_dxf, render_svg


DEFAULT_SHAPES = [
    {"type": "rectangle", "x": 0, "y": 0, "width": 200, "height": 120, "layer": "PLATE", "color": 4},
    {"type": "circle", "cx": 20, "cy": 20, "r": 5, "layer": "HOLES", "color": 2},
    {"type": "circle", "cx": 180, "cy": 20, "r": 5, "layer": "HOLES", "color": 2},
    {"type": "circle", "cx": 20, "cy": 100, "r": 5, "layer": "HOLES", "color": 2},
    {"type": "circle", "cx": 180, "cy": 100, "r": 5, "layer": "HOLES", "color": 2},
    {"type": "text", "x": 0, "y": 130, "text": "MOUNTING PLATE 200x120", "height": 6, "layer": "NOTES"},
]


def run_core(actor_input: dict[str, Any]) -> tuple[dict[str, Any], str | None, str | None]:
    has_inspect_input = bool(actor_input.get("dxfContent") or actor_input.get("dxfUrl"))
    default_mode = "inspect" if has_inspect_input else "generate"
    mode = str(actor_input.get("mode", default_mode)).lower()
    units = str(actor_input.get("units", "Millimeters"))
    include_svg = bool(actor_input.get("includeSvg", True))

    dxf_out: str | None = None
    if mode == "generate":
        shapes = actor_input.get("shapes") or DEFAULT_SHAPES
        if not isinstance(shapes, list) or not shapes:
            shapes = DEFAULT_SHAPES
        dxf_out = generate_dxf(shapes, units=units)
        parsed = parse_dxf(dxf_out)
    else:
        raw = actor_input.get("dxfContent")
        if not raw:
            url = actor_input.get("dxfUrl")
            if not url:
                raise ValueError("Provide either dxfUrl or dxfContent in 'inspect' mode.")
            req = urllib.request.Request(url, headers={"User-Agent": "OnTech-DXF-Inspector/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        parsed = parse_dxf(str(raw))

    svg_out = render_svg(parsed) if include_svg else None
    summary = {
        "mode": mode,
        "units": units,
        "entityCount": parsed["entityCount"],
        "layerCount": parsed["layerCount"],
        "byType": parsed["byType"],
        "byLayer": parsed["byLayer"],
        "totalCutLength": parsed["totalCutLength"],
        "holeCount": parsed["holeCount"],
        "holeSchedule": parsed["holeSchedule"],
        "textAnnotations": parsed["textAnnotations"],
        "extents": parsed["extents"],
    }
    return summary, dxf_out, svg_out


async def main() -> None:
    from apify import Actor

    async with Actor:
        actor_input = await Actor.get_input() or {}
        summary, dxf_out, svg_out = run_core(actor_input)

        kvs = await Actor.open_key_value_store()
        if dxf_out is not None:
            await kvs.set_value("drawing.dxf", dxf_out, content_type="application/dxf")
            try:
                summary["dxfDownloadUrl"] = await kvs.get_public_url("drawing.dxf")
            except Exception:
                pass
        if svg_out is not None:
            await kvs.set_value("preview.svg", svg_out, content_type="image/svg+xml")
            try:
                summary["svgPreviewUrl"] = await kvs.get_public_url("preview.svg")
            except Exception:
                pass

        # Pay-Per-Event billing ($0.01 per DXF processed)
        try:
            await Actor.charge(event_name="dxf-processed", count=1)
        except Exception:
            pass

        await Actor.push_data(summary)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sample_shapes = [
            {"type": "rectangle", "x": 0, "y": 0, "width": 200, "height": 120, "layer": "PLATE", "color": 4},
            {"type": "circle", "cx": 20, "cy": 20, "r": 5, "layer": "HOLES", "color": 2},
            {"type": "circle", "cx": 180, "cy": 20, "r": 5, "layer": "HOLES", "color": 2},
            {"type": "circle", "cx": 20, "cy": 100, "r": 5, "layer": "HOLES", "color": 2},
            {"type": "circle", "cx": 180, "cy": 100, "r": 5, "layer": "HOLES", "color": 2},
            {"type": "text", "x": 0, "y": 130, "text": "MOUNTING PLATE 200x120", "height": 6, "layer": "NOTES"},
        ]
        gen_sum, gen_dxf, gen_svg = run_core({"mode": "generate", "shapes": sample_shapes, "includeSvg": True})
        assert gen_dxf and "EOF" in gen_dxf and "POLYLINE" in gen_dxf
        assert gen_svg and "<svg" in gen_svg and "<circle" in gen_svg
        ins_sum, _, _ = run_core({"mode": "inspect", "dxfContent": gen_dxf, "includeSvg": True})
        assert ins_sum["entityCount"] == 6, ins_sum
        assert ins_sum["holeCount"] == 4, ins_sum
        assert ins_sum["extents"]["width"] == 200.0 and ins_sum["extents"]["height"] == 130.0, ins_sum["extents"]
        print("APIFY_DXF_SELFTEST_PASS:", json.dumps(ins_sum, indent=2))
    else:
        asyncio.run(main())
