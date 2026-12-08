"""Interactive single-file HTML/SVG Visual Adjudication Dashboard & Markdown Summary writer.

Renders pure vector SVG overlays of R1 (cyan) vs R2 (amber) boxes & Pose 17 skeletons on the
960x640 cabin coordinate frame — ZERO JPEG image bytes are embedded, keeping the report 100%
compliant with SVIRO CC BY-NC-SA 4.0 and course data-governance rules.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Any


def _fmt(val: float | None, pct: bool = False) -> str:
    if val is None:
        return "N/A"
    return f"{val * 100:.1f}%" if pct else f"{val:.4f}"


def render_markdown_summary(
    iaa: dict[str, Any] | None,
    extra_qc: dict[str, Any] | None,
) -> str:
    """Produce concise Markdown tables ready to embed into ``report/team/group_report.md``."""
    lines: list[str] = ["# Day 22 OMS — Bonus R2 IAA & Cross-Task QC Summary", ""]

    if iaa is not None:
        sc = iaa["scope"]
        oms = iaa["oms"]
        pose = iaa["pose"]
        lines.extend([
            "## 1. Đồng thuận độc lập R1 vs R2 (Hungarian Optimal Matching)",
            "",
            f"- **Phạm vi OMS:** {sc['oms_images_compared']} ảnh ({', '.join(sc['oms_files']) or 'N/A'})",
            f"- **Phạm vi Pose 17:** {sc['pose_images_compared']} ảnh ({', '.join(sc['pose_files']) or 'N/A'})",
            f"- **Box F1:** `{_fmt(oms['box_f1'])}` · **Mean IoU:** `{_fmt(oms['mean_iou'])}` · **Pass IoU (0.70/0.85):** `{_fmt(oms['iou_threshold_pass_rate'], pct=True)}` ({oms['iou_threshold_support']} box)",
            f"- **Matched / R1-only / R2-only:** `{oms['matched_pairs']} / {oms['r1_only']} / {oms['r2_only']}`",
            f"- **Critical Child Alerts:** `{len(iaa['critical_child_alerts'])}`",
            "",
            "### 1A. Đồng thuận thuộc tính OMS (Cohen's κ & Krippendorff's α)",
            "",
            "| Thuộc tính | Support (n) | Exact Agreement | Cohen's κ | Krippendorff's α |",
            "|---|---:|---:|---:|---:|",
        ])
        for attr, stat in oms["attributes"].items():
            lines.append(
                f"| `{attr}` | {stat['n']} | {_fmt(stat['agreement'], pct=True)} | "
                f"{_fmt(stat['cohen_kappa'])} | {_fmt(stat['krippendorff_alpha'])} |"
            )

        lines.extend([
            "",
            "### 1B. Đồng thuận Pose 17",
            "",
            f"- **Matched / R1-only / R2-only skeletons:** `{pose['matched_skeletons']} / {pose['r1_only']} / {pose['r2_only']}`",
            f"- **PCK@5px (visible):** `{_fmt(pose['visible_pck_5px'], pct=True)}` (n={pose['visible_support']}) · **PCK@20px (occluded):** `{_fmt(pose['occluded_pck_20px'], pct=True)}` (n={pose['occluded_support']})",
            f"- **Mean OKS:** `{_fmt(pose['mean_oks'])}` · **Joint State κ:** `{_fmt(pose['joint_state_agreement']['cohen_kappa'])}`",
            "",
        ])
        if iaa["disagreements"]:
            lines.extend([
                "### 1C. Danh sách bất đồng cần phân xử",
                "",
                "| Ảnh | Mức độ | Loại | Chi tiết |",
                "|---|---|---|---|",
            ])
            for d in iaa["disagreements"]:
                lines.append(f"| `{d['image']}` | **{d['severity']}** | `{d['kind']}` | {d['details']} |")
            lines.append("")

    if extra_qc is not None:
        s = extra_qc["summary"]
        lines.extend([
            "## 2. Kiểm tra hình học & liên tác vụ bổ sung (`X_*`, chỉ đọc)",
            "",
            f"- **Ảnh / Box / Pose kiểm tra:** `{s['n_images']} / {s['n_boxes']} / {s['n_poses']}` · **Tổng cờ `X_*`:** `{s['n_extra_flags']}`",
            "",
        ])
        if extra_qc["issues"]:
            lines.extend([
                "| Ảnh | Rule | IDs | Mô tả |",
                "|---|---|---|---|",
            ])
            for row in extra_qc["issues"]:
                ids = ", ".join(row.get("annotation_uids") or []) or "—"
                lines.append(f"| `{row['file_name']}` | `{row['rule_id']}` | `{ids}` | {row['description']} |")
            lines.append("")

    return "\n".join(lines)


def write_adjudication_dashboard(
    out_html: Path,
    iaa: dict[str, Any] | None,
    extra_qc: dict[str, Any] | None,
    seat_map: dict[str, Any],
) -> None:
    """Write a self-contained interactive HTML5/SVG visual adjudication dashboard."""
    payload = {
        "iaa": iaa,
        "extra_qc": extra_qc,
        "seat_map": seat_map,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    oms_f1 = _fmt(iaa["oms"]["box_f1"]) if iaa else "—"
    mean_iou = _fmt(iaa["oms"]["mean_iou"]) if iaa else "—"
    age_k = _fmt(iaa["oms"]["attributes"]["age"]["cohen_kappa"]) if iaa else "—"
    pose_pck = _fmt(iaa["pose"]["visible_pck_5px"], pct=True) if iaa else "—"
    pose_oks = _fmt(iaa["pose"]["mean_oks"]) if iaa else "—"
    crit_cnt = str(len(iaa["critical_child_alerts"])) if iaa else "0"
    extra_cnt = str(extra_qc["summary"]["n_extra_flags"]) if extra_qc else "0"

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Day 22 OMS · R2 Visual Adjudication &amp; Extra QC Dashboard</title>
<style>
  :root {{
    --bg:#0b1220; --card:#111a2e; --border:#23314f; --text:#e2e8f0; --muted:#94a3b8;
    --r1:#38bdf8; --r2:#f59e0b; --crit:#f43f5e; --ok:#22c55e; --accent:#818cf8;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.45; }}
  header {{ padding:18px 24px; border-bottom:1px solid var(--border); background:#0f172a; display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:12px; }}
  header h1 {{ margin:0; font-size:1.25rem; }}
  .badge {{ font-size:0.78rem; padding:4px 10px; border-radius:999px; border:1px solid var(--border); background:#172554; color:#bfdbfe; }}
  main {{ max-width:1360px; margin:0 auto; padding:20px; display:grid; gap:18px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; }}
  .kpi .lbl {{ font-size:0.76rem; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
  .kpi .val {{ font-size:1.45rem; font-weight:700; margin-top:4px; }}
  .kpi.crit .val {{ color:var(--crit); }}
  .panel {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; }}
  .panel h2 {{ margin:0 0 12px 0; font-size:1.05rem; display:flex; align-items:center; gap:8px; }}
  .toolbar {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-bottom:12px; }}
  select, button, input {{ background:#0f172a; color:var(--text); border:1px solid var(--border); border-radius:8px; padding:6px 10px; font-size:0.86rem; }}
  button {{ cursor:pointer; }}
  button.active {{ border-color:var(--accent); background:#1e1b4b; }}
  .svg-wrap {{ background:#060b16; border:1px solid var(--border); border-radius:10px; overflow:hidden; position:relative; }}
  svg {{ width:100%; height:auto; display:block; }}
  table {{ width:100%; border-collapse:collapse; font-size:0.85rem; }}
  th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--border); vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; background:#0f172a; }}
  .sev-CRITICAL {{ color:#fda4af; font-weight:700; }}
  .sev-REVIEW {{ color:#fde68a; font-weight:600; }}
  .legend {{ display:flex; gap:16px; font-size:0.82rem; color:var(--muted); flex-wrap:wrap; }}
  .dot {{ width:10px; height:10px; border-radius:50%; display:inline-block; margin-right:5px; }}
  .note {{ font-size:0.82rem; color:var(--muted); }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Day 22 OMS · R2 Visual Adjudication &amp; Cross-Task QC Dashboard</h1>
    <div class="note">Read-only vector overlay (0 embedded SVIRO image bytes · SVIRO CC BY-NC-SA 4.0 compliant)</div>
  </div>
  <span class="badge">oms_qc_suite v1.0 · Nhom0775</span>
</header>
<main>
  <section class="kpis">
    <div class="kpi"><div class="lbl">OMS Box F1</div><div class="val">{escape(oms_f1)}</div></div>
    <div class="kpi"><div class="lbl">Mean Box IoU</div><div class="val">{escape(mean_iou)}</div></div>
    <div class="kpi"><div class="lbl">Age Cohen's κ</div><div class="val">{escape(age_k)}</div></div>
    <div class="kpi"><div class="lbl">Pose PCK@5px</div><div class="val">{escape(pose_pck)}</div></div>
    <div class="kpi"><div class="lbl">Pose Mean OKS</div><div class="val">{escape(pose_oks)}</div></div>
    <div class="kpi crit"><div class="lbl">Child Alerts</div><div class="val">{escape(crit_cnt)}</div></div>
    <div class="kpi"><div class="lbl">Extra X_* Flags</div><div class="val">{escape(extra_cnt)}</div></div>
  </section>

  <section class="panel" id="viewer-panel">
    <h2>Interactive Vector Overlay (R1 vs R2 · Seat Map zoe_rear_v1)</h2>
    <div class="toolbar">
      <label>Ảnh: <select id="img-select"></select></label>
      <button id="btn-r1" class="active">Show R1 (Cyan)</button>
      <button id="btn-r2" class="active">Show R2 (Amber)</button>
      <button id="btn-pose" class="active">Show Pose 17</button>
      <button id="btn-bands" class="active">Show Seat Bands S3/S4/S5</button>
    </div>
    <div class="legend">
      <span><i class="dot" style="background:var(--r1)"></i>R1 (Primary)</span>
      <span><i class="dot" style="background:var(--r2)"></i>R2 (Independent)</span>
      <span>Dashed = occluded · Solid = visible</span>
    </div>
    <div class="svg-wrap" style="margin-top:10px">
      <svg id="canvas" viewBox="0 0 960 640" xmlns="http://www.w3.org/2000/svg"></svg>
    </div>
  </section>

  <section class="panel">
    <h2>R1 vs R2 Disagreements &amp; Adjudication Queue</h2>
    <div class="toolbar">
      <input id="diff-search" placeholder="Lọc theo tên ảnh / loại / chi tiết..." style="min-width:260px">
      <button id="btn-copy-csv">Copy review_log.csv rows</button>
    </div>
    <table>
      <thead><tr><th>Ảnh</th><th>Mức độ</th><th>Loại</th><th>R1 UID</th><th>R2 UID</th><th>Chi tiết</th></tr></thead>
      <tbody id="diff-body"></tbody>
    </table>
  </section>

  <section class="panel">
    <h2>Cross-Task &amp; Biomechanical Extra QC Flags (X_*)</h2>
    <table>
      <thead><tr><th>Ảnh</th><th>Rule</th><th>Annotation IDs</th><th>Mô tả</th></tr></thead>
      <tbody id="extra-body"></tbody>
    </table>
  </section>
</main>
<script>
const DATA = {data_json};
const EDGES = [[1,2],[1,3],[2,4],[3,5],[6,7],[6,8],[8,10],[7,9],[9,11],[6,12],[7,13],[12,13],[12,14],[14,16],[13,15],[15,17]];
const state = {{ r1:true, r2:true, pose:true, bands:true }};

const visual = (DATA.iaa && DATA.iaa.visual_data) ? DATA.iaa.visual_data : {{}};
const imgNames = Object.keys(visual).sort();
const sel = document.getElementById("img-select");
imgNames.forEach(n => {{
  const o = document.createElement("option");
  o.value = n; o.textContent = n + ((visual[n].diffs && visual[n].diffs.length) ? ` (${{visual[n].diffs.length}} diffs)` : " (clean)");
  sel.appendChild(o);
}});

function svgEl(tag, attrs, text) {{
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k,v] of Object.entries(attrs || {{}})) el.setAttribute(k, String(v));
  if (text !== undefined) el.textContent = text;
  return el;
}}

function drawBoxes(svg, boxes, color, tag) {{
  (boxes || []).forEach(b => {{
    const [x1,y1,x2,y2] = b.bbox;
    svg.appendChild(svgEl("rect", {{
      x:x1, y:y1, width:Math.max(1,x2-x1), height:Math.max(1,y2-y1),
      fill:color, "fill-opacity":0.09, stroke:color, "stroke-width":2.2,
      "stroke-dasharray": b.occluded ? "6,4" : ""
    }}));
    const lbl = `${{tag}}:${{b.label}}[${{b.seat || ""}}${{b.age ? ","+b.age : ""}}${{b.belt ? ","+b.belt : ""}}]`;
    svg.appendChild(svgEl("text", {{ x:x1+4, y:Math.max(14, y1+(tag==="R1"?14:28)), fill:color, "font-size":12, "font-weight":600 }}, lbl));
  }});
}}

function drawPoses(svg, poses, color) {{
  (poses || []).forEach(sk => {{
    const byId = {{}};
    (sk.points || []).forEach(p => {{ byId[p.id] = p; }});
    EDGES.forEach(([a,b]) => {{
      const pa = byId[a], pb = byId[b];
      if (!pa || !pb || pa.state==="outside" || pb.state==="outside" || pa.x==null || pb.x==null) return;
      svg.appendChild(svgEl("line", {{ x1:pa.x, y1:pa.y, x2:pb.x, y2:pb.y, stroke:color, "stroke-width":1.8, "stroke-opacity":0.85 }}));
    }});
    (sk.points || []).forEach(p => {{
      if (p.state==="outside" || p.x==null) return;
      svg.appendChild(svgEl("circle", {{
        cx:p.x, cy:p.y, r:p.state==="visible"?4.2:3.4,
        fill: p.state==="visible"?color:"#0b1220", stroke:color, "stroke-width":1.6
      }}));
      svg.appendChild(svgEl("text", {{ x:p.x+5, y:p.y-4, fill:color, "font-size":10 }}, String(p.id)));
    }});
  }});
}}

function renderCanvas() {{
  const svg = document.getElementById("canvas");
  svg.innerHTML = "";
  const fname = sel.value;
  if (!fname || !visual[fname]) {{
    svg.appendChild(svgEl("text", {{ x:480, y:320, fill:"#94a3b8", "text-anchor":"middle", "font-size":16 }}, "No R1/R2 visual data loaded"));
    return;
  }}
  const item = visual[fname];
  const W = item.width || 960, H = item.height || 640;
  svg.setAttribute("viewBox", `0 0 ${{W}} ${{H}}`);
  if (state.bands && DATA.seat_map && DATA.seat_map.bands_x_fraction) {{
    const cols = {{ S3:"#1e293b", S4:"#0f172a", S5:"#1e293b" }};
    for (const [seat, [lo,hi]] of Object.entries(DATA.seat_map.bands_x_fraction)) {{
      svg.appendChild(svgEl("rect", {{ x:lo*W, y:0, width:(hi-lo)*W, height:H, fill:cols[seat]||"#111827", "fill-opacity":0.45, stroke:"#334155", "stroke-dasharray":"4,4" }}));
      svg.appendChild(svgEl("text", {{ x:(lo+hi)*0.5*W, y:24, fill:"#64748b", "text-anchor":"middle", "font-size":15, "font-weight":700 }}, seat));
    }}
  }}
  if (state.r1) drawBoxes(svg, item.r1_boxes, "#38bdf8", "R1");
  if (state.r2) drawBoxes(svg, item.r2_boxes, "#f59e0b", "R2");
  if (state.pose) {{
    if (state.r1) drawPoses(svg, item.r1_poses, "#38bdf8");
    if (state.r2) drawPoses(svg, item.r2_poses, "#f59e0b");
  }}
}}

function bindToggle(id, key) {{
  const btn = document.getElementById(id);
  btn.addEventListener("click", () => {{ state[key] = !state[key]; btn.classList.toggle("active", state[key]); renderCanvas(); }});
}}
bindToggle("btn-r1","r1"); bindToggle("btn-r2","r2"); bindToggle("btn-pose","pose"); bindToggle("btn-bands","bands");
sel.addEventListener("change", renderCanvas);
renderCanvas();

const diffs = (DATA.iaa && DATA.iaa.disagreements) ? DATA.iaa.disagreements : [];
function renderDiffs(q) {{
  const tb = document.getElementById("diff-body");
  tb.innerHTML = "";
  const term = (q || "").toLowerCase();
  const rows = diffs.filter(d => !term || `${{d.image}} ${{d.kind}} ${{d.details}}`.toLowerCase().includes(term));
  if (!rows.length) {{
    tb.innerHTML = '<tr><td colspan="6" style="color:#94a3b8">Không có bất đồng khớp bộ lọc.</td></tr>';
    return;
  }}
  rows.forEach(d => {{
    const tr = document.createElement("tr");
    tr.innerHTML = `<td><code>${{d.image}}</code></td><td class="sev-${{d.severity}}">${{d.severity}}</td><td><code>${{d.kind}}</code></td><td><code>${{d.r1_uid||"—"}}</code></td><td><code>${{d.r2_uid||"—"}}</code></td><td>${{d.details}}</td>`;
    tb.appendChild(tr);
  }});
}}
renderDiffs("");
document.getElementById("diff-search").addEventListener("input", e => renderDiffs(e.target.value));
document.getElementById("btn-copy-csv").addEventListener("click", () => {{
  const cands = (DATA.iaa && DATA.iaa.review_candidates) ? DATA.iaa.review_candidates : [];
  const csvText = ["image,issue,status,reason,reviewer"].concat(cands.map(r =>
    [r.image, r.issue, r.status, r.reason, r.reviewer].map(v => `"${{String(v||"").replace(/"/g,'""')}}"`).join(",")
  )).join("\\n");
  navigator.clipboard.writeText(csvText).then(() => alert(`Copied ${{cands.length}} candidate rows!`));
}});

const extra = (DATA.extra_qc && DATA.extra_qc.issues) ? DATA.extra_qc.issues : [];
const eb = document.getElementById("extra-body");
if (!extra.length) {{
  eb.innerHTML = '<tr><td colspan="4" style="color:#22c55e">0 extra X_* flags.</td></tr>';
}} else {{
  extra.forEach(r => {{
    const tr = document.createElement("tr");
    tr.innerHTML = `<td><code>${{r.file_name}}</code></td><td><code>${{r.rule_id}}</code></td><td><code>${{(r.annotation_uids||[]).join(", ")||"—"}}</code></td><td>${{r.description}}</td>`;
    eb.appendChild(tr);
  }});
}}
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
