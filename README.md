# DXF CAD Drawing Inspector, BOM Extractor & Generator (MCP Ready)

A fast, zero-dependency **Pay-Per-Event Apify Actor & MCP Tool** built for AI agents (`Claude`, `Cursor`, `ChatGPT`, `n8n`, `Make`), laser-cutting/CNC quoting pipelines, and CAD engineering workflows.

## What It Does
1. **Inspect Mode (`mode: "inspect"`):** Pass any ASCII `.dxf` URL or raw DXF text to extract:
   - Exact bounding box (`extents`: `minX`, `minY`, `maxX`, `maxY`, `width`, `height`)
   - **Total CNC / Laser Cut Path Length** (`totalCutLength`)
   - **Hole / Circle Diameter Schedule** (`holeSchedule`: exact diameters + counts)
   - Entity breakdown by type (`byType`) and layer (`byLayer`)
   - All `TEXT` / `MTEXT` drawing annotations
   - Clean dark-blueprint **SVG preview** (`preview.svg`)
2. **Generate Mode (`mode: "generate"`):** Pass structured JSON shapes (`rectangle`, `circle`, `line`, `arc`, `polyline`, `text`) to generate a standard AutoCAD **AC1009 `.dxf` file** (`drawing.dxf`) + **SVG preview** (`preview.svg`) compatible with AutoCAD, LibreCAD, QCAD, Fusion 360, and FreeCAD.

## Pricing (Pay-Per-Event)
- **`$0.01` per drawing inspected or generated** (`dxf-processed`). Zero monthly subscription, zero proxy overhead.

## Works with AI Agents via Apify MCP (`mcp.apify.com`)
Connect your AI agent to `https://mcp.apify.com` and call this Actor directly to inspect customer DXF files for automated quoting or generate clean DXF CAD drawings from natural language.

---

### Want Full Desktop AutoCAD 2024 Integration (122 Tools + Built-in 2D Simulator)?
Check out **[AutoCadAgent v0.3.0 (OnTech)](https://ontech.bytesell.app/products/autocadagent-v0-2-1-122-ai-cad-tools-for-autocad-2024-codex-claude-code-gemini-cli)** — 100% local Windows desktop AI CAD bridge with 122 JSON-Schema tools and a built-in 2D CAD simulator.
