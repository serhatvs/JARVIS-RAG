"""Build a polished ~2m45s HD walkthrough MP4 from live rag_prototype.py runs and Edge Neural TTS."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import html
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import edge_tts


REPO_ROOT = Path(__file__).resolve().parent.parent
ROUND1_DIR = REPO_ROOT / "round1"
PYTHON_EXE = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
OUT_MP4 = ROUND1_DIR / "JARVIS_RAG_Round1_Walkthrough.mp4"

EVAL_JSON = ROUND1_DIR / "eval_results.json"
SWEEP_JSON = ROUND1_DIR / "threshold_sensitivity.json"
NEURAL_VOICE = "en-US-AndrewNeural"

FORBIDDEN_PATTERNS = [
    re.compile(r"C:\\Users\\", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{16,}"),
]

CHAPTER_NAMES = [
    "01 / Problem & Goal",
    "02 / Architecture & CLI Scope",
    "03 / Live CLI Lookup",
    "04 / Safe Refusal & Action Gate",
    "05 / Evaluation Suite (T1–T4)",
    "06 / Honest Failure (T6) & Sweep",
    "07 / Round 2 Roadmap",
]


def run_prototype(args: list[str]) -> str:
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    proc = subprocess.run(
        [str(PYTHON_EXE), "rag_prototype.py", *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    output = proc.stdout.strip()
    for pat in FORBIDDEN_PATTERNS:
        if pat.search(output):
            raise RuntimeError(f"Sensitive pattern {pat.pattern!r} detected in prototype output!")
    return output


async def _write_edge_tts(text: str, out_mp3: Path, voice: str, rate: str) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_mp3))


def synthesize_all_audio(
    scenes: list[dict], work_dir: Path, rate: str
) -> list[float]:
    """Synthesize all scene MP3s concurrently with Edge Neural TTS and return durations."""
    async def _run_batch() -> None:
        tasks = [
            _write_edge_tts(
                s["narration"],
                work_dir / f"scene_{s['idx']}.mp3",
                NEURAL_VOICE,
                rate,
            )
            for s in scenes
        ]
        await asyncio.gather(*tasks)

    asyncio.run(_run_batch())

    durations: list[float] = []
    for s in scenes:
        audio_path = work_dir / f"scene_{s['idx']}.mp3"
        if not audio_path.exists() or audio_path.stat().st_size == 0:
            raise RuntimeError(f"Edge Neural TTS produced empty audio at {audio_path}")
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        durations.append(float(probe.stdout.strip()))
    return durations


def colorize_terminal(text: str) -> str:
    lines_out: list[str] = []
    for line in text.splitlines():
        esc = html.escape(line)
        if line.startswith("$ "):
            lines_out.append(f'<span class="t-cmd">{esc}</span>')
        elif "[PASS]" in line or "validation: PASS" in line or "gate: PASS" in line:
            esc = esc.replace("[PASS]", '<span class="t-pass">[PASS]</span>')
            esc = esc.replace(": PASS", ': <span class="t-pass">PASS</span>')
            lines_out.append(esc)
        elif "[FAIL" in line:
            idx = esc.find("[FAIL")
            lines_out.append(esc[:idx] + f'<span class="t-fail">{esc[idx:]}</span>')
        elif line.startswith("Status: FOUND"):
            lines_out.append(f'Status: <span class="t-pass">{html.escape(line[8:])}</span>')
        elif line.startswith("Status: ABSTAIN"):
            lines_out.append(f'Status: <span class="t-warn">{html.escape(line[8:])}</span>')
        elif line.startswith("Status: STORE_ERROR"):
            lines_out.append(f'Status: <span class="t-info">{html.escape(line[8:])}</span>')
        elif line.startswith("Safety Gate:"):
            lines_out.append(f'<span class="t-warn">{esc}</span>')
        elif re.match(r"^T[1-8]\s+-", line) or line.startswith("Test summary:"):
            lines_out.append(f'<span class="t-hdr">{esc}</span>')
        else:
            lines_out.append(esc)
    return "\n".join(lines_out)


def render_frame(
    chapter_idx: int,
    progress_pct: float,
    title: str,
    subtitle: str,
    body_html: str,
    out_png: Path,
) -> None:
    chapter_label = CHAPTER_NAMES[chapter_idx]
    page = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    width: 1280px;
    height: 720px;
    overflow: hidden;
    background: #060b16;
    color: #e2e8f0;
    font-family: "Segoe UI", Arial, sans-serif;
  }}
  .frame {{
    width: 1280px;
    height: 720px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 20px 32px 16px 32px;
    background:
      radial-gradient(900px 420px at 88% -5%, rgba(37, 99, 235, 0.20), transparent 65%),
      radial-gradient(700px 380px at 10% 100%, rgba(14, 165, 233, 0.12), transparent 60%),
      #060b16;
  }}
  .topbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.10em;
    color: #38bdf8;
    text-transform: uppercase;
  }}
  .brand-dot {{
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: #38bdf8;
    box-shadow: 0 0 10px #38bdf8;
  }}
  .meta {{
    font-size: 12.5px;
    color: #94a3b8;
    letter-spacing: 0.02em;
  }}
  .headline {{
    margin: 10px 0 12px 0;
  }}
  .headline h1 {{
    margin: 0;
    font-size: 27px;
    font-weight: 700;
    color: #f8fafc;
    line-height: 1.15;
  }}
  .headline p {{
    margin: 4px 0 0 0;
    font-size: 14px;
    color: #94a3b8;
  }}
  .main {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: center;
    overflow: hidden;
  }}
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 18px;
  }}
  .grid-main-side {{
    display: grid;
    grid-template-columns: 2.15fr 1fr;
    gap: 16px;
    align-items: stretch;
  }}
  .card {{
    background: rgba(15, 23, 42, 0.88);
    border: 1px solid rgba(71, 85, 105, 0.55);
    border-radius: 10px;
    padding: 16px 20px;
  }}
  .card.warn-card {{
    border-color: rgba(245, 158, 11, 0.65);
    background: rgba(120, 53, 15, 0.22);
  }}
  .card.ok-card {{
    border-color: rgba(34, 197, 94, 0.55);
    background: rgba(20, 83, 45, 0.20);
  }}
  .card.err-card {{
    border-color: rgba(248, 113, 113, 0.65);
    background: rgba(127, 29, 29, 0.24);
  }}
  .card.info-card {{
    border-color: rgba(56, 189, 248, 0.55);
    background: rgba(12, 74, 110, 0.22);
  }}
  .card h2 {{
    margin: 0 0 9px 0;
    font-size: 16.5px;
    color: #93c5fd;
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .card ul {{
    margin: 0;
    padding-left: 18px;
    font-size: 14.5px;
    line-height: 1.48;
  }}
  .card li {{ margin-bottom: 6px; }}
  .pill {{
    display: inline-block;
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .pill-blue {{ background: rgba(37, 99, 235, 0.28); color: #93c5fd; border: 1px solid rgba(59, 130, 246, 0.45); }}
  .pill-amber {{ background: rgba(217, 119, 6, 0.28); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.5); }}
  .pill-green {{ background: rgba(22, 163, 74, 0.28); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.5); }}
  .pill-red {{ background: rgba(220, 38, 38, 0.28); color: #fca5a5; border: 1px solid rgba(248, 113, 113, 0.5); }}
  .terminal {{
    background: #0b1220;
    border: 1px solid #334155;
    border-radius: 10px;
    overflow: hidden;
    box-shadow: 0 14px 28px rgba(0, 0, 0, 0.5);
  }}
  .term-bar {{
    background: #162032;
    padding: 7px 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid #334155;
    font-size: 12px;
    color: #cbd5e1;
  }}
  .term-dots {{ display: flex; align-items: center; gap: 6px; }}
  .dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
  .r {{ background: #ef4444; }}
  .y {{ background: #f59e0b; }}
  .g {{ background: #22c55e; }}
  pre.term-body {{
    margin: 0;
    padding: 13px 16px;
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 13.5px;
    line-height: 1.42;
    white-space: pre-wrap;
    word-break: break-word;
    color: #e2e8f0;
  }}
  pre.term-body.compact {{
    font-size: 12.1px;
    line-height: 1.32;
    padding: 10px 14px;
  }}
  .t-cmd {{ color: #38bdf8; font-weight: 700; }}
  .t-hdr {{ color: #93c5fd; font-weight: 700; }}
  .t-pass {{ color: #4ade80; font-weight: 700; }}
  .t-fail {{ color: #f87171; font-weight: 700; }}
  .t-warn {{ color: #fbbf24; font-weight: 700; }}
  .t-info {{ color: #c084fc; font-weight: 700; }}
  .cursor {{
    display: inline-block;
    width: 8px;
    height: 15px;
    background: #38bdf8;
    vertical-align: middle;
    margin-left: 3px;
  }}
  .side-stack {{
    display: flex;
    flex-direction: column;
    gap: 11px;
  }}
  .metric-box {{
    background: rgba(15, 23, 42, 0.92);
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 11px 14px;
  }}
  .metric-box .lbl {{
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94a3b8;
    margin-bottom: 3px;
  }}
  .metric-box .val {{
    font-size: 19px;
    font-weight: 700;
    color: #f8fafc;
  }}
  .metric-box .sub {{
    font-size: 12.5px;
    color: #cbd5e1;
    margin-top: 3px;
    line-height: 1.32;
  }}
  .pipeline-row {{
    display: flex;
    align-items: stretch;
    gap: 8px;
    margin-top: 10px;
  }}
  .stage-box {{
    flex: 1;
    background: rgba(15, 23, 42, 0.92);
    border: 1.5px solid #2563eb;
    border-radius: 9px;
    padding: 12px 11px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .stage-box.planned {{
    border: 1.5px dashed #f59e0b;
    background: rgba(120, 53, 15, 0.16);
  }}
  .stage-num {{
    font-size: 11px;
    font-weight: 700;
    color: #60a5fa;
    text-transform: uppercase;
  }}
  .stage-box.planned .stage-num {{ color: #fbbf24; }}
  .stage-title {{
    font-size: 14.5px;
    font-weight: 700;
    color: #f8fafc;
    margin: 4px 0;
  }}
  .stage-desc {{
    font-size: 12.5px;
    color: #cbd5e1;
    line-height: 1.35;
  }}
  .arrow-col {{
    display: flex;
    align-items: center;
    color: #475569;
    font-size: 18px;
    font-weight: 700;
  }}
  .footer {{
    padding-top: 10px;
  }}
  .footer-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 7px;
    font-size: 12.5px;
    color: #94a3b8;
  }}
  .chap-pill {{
    background: rgba(30, 58, 138, 0.45);
    border: 1px solid rgba(59, 130, 246, 0.45);
    color: #bfdbfe;
    padding: 3px 10px;
    border-radius: 999px;
    font-weight: 600;
    font-size: 12px;
  }}
  .progress-track {{
    width: 100%;
    height: 4px;
    background: #1e293b;
    border-radius: 999px;
    overflow: hidden;
  }}
  .progress-fill {{
    height: 100%;
    width: {progress_pct:.1f}%;
    background: linear-gradient(90deg, #0ea5e9, #3b82f6);
    border-radius: 999px;
  }}
</style>
</head>
<body>
  <div class="frame">
    <div>
      <div class="topbar">
        <div class="brand"><span class="brand-dot"></span> JARVIS Knowledge Engine</div>
        <div class="meta">SGN210 Term Project &bull; Round 1 Walkthrough &bull; github.com/serhatvs/JARVIS-RAG</div>
      </div>
      <div class="headline">
        <h1>{html.escape(title)}</h1>
        <p>{html.escape(subtitle)}</p>
      </div>
    </div>
    <div class="main">
      {body_html}
    </div>
    <div class="footer">
      <div class="footer-row">
        <div class="chap-pill">{html.escape(chapter_label)}</div>
        <div>Local CPU Prototype &bull; Free &amp; Open-Source Stack &bull; Zero Personal Data</div>
      </div>
      <div class="progress-track"><div class="progress-fill"></div></div>
    </div>
  </div>
</body>
</html>
"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(page)
        tmp_path = Path(tmp.name)

    try:
        proc = subprocess.run(
            [
                str(CHROME_EXE),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--window-size=1280,720",
                f"--screenshot={out_png}",
                tmp_path.as_uri(),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"Chrome screenshot failed for {out_png.name}: {proc.stderr}")
    finally:
        tmp_path.unlink(missing_ok=True)


def encode_scene(
    frames: list[tuple[Path, float]],
    audio_path: Path,
    scene_dur: float,
    out_mp4: Path,
) -> None:
    """Encode 1 or more PNG frames with smooth fade-in/out synced to audio."""
    cmd = ["ffmpeg", "-y"]
    for png, dur in frames:
        cmd.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", str(png)])
    cmd.extend(["-i", str(audio_path)])

    audio_idx = len(frames)
    fade_out_st = max(0.25, scene_dur - 0.25)
    v_fade = f"fade=t=in:st=0:d=0.22,fade=t=out:st={fade_out_st:.3f}:d=0.22"

    if len(frames) == 1:
        cmd.extend([
            "-filter_complex",
            f"[0:v]{v_fade}[v];[{audio_idx}:a]apad=pad_dur=0.55[a]",
            "-map", "[v]",
            "-map", "[a]",
        ])
    else:
        concat_inputs = "".join(f"[{i}:v]" for i in range(len(frames)))
        cmd.extend([
            "-filter_complex",
            f"{concat_inputs}concat=n={len(frames)}:v=1:a=0,{v_fade}[v];[{audio_idx}:a]apad=pad_dur=0.55[a]",
            "-map", "[v]",
            "-map", "[a]",
        ])

    cmd.extend([
        "-t", f"{scene_dur:.3f}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-r", "24",
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "44100",
        "-ac", "1",
        str(out_mp4),
    ])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"ffmpeg scene encode failed for {out_mp4.name}: {proc.stderr}")


def build_similarity_chart_svg(eval_data: dict, sweep_data: list) -> str:
    """Build a clean horizontal cosine-similarity bar chart for T1-T7 with 0.30/0.40/0.50 lines."""
    tests = [r for r in eval_data["results"] if r["score"] is not None]
    width, height = 740, 355
    pad_l, pad_r, pad_t, pad_b = 165, 55, 48, 38
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    row_h = plot_h / len(tests)

    def x_pos(val: float) -> float:
        return pad_l + max(0.0, min(1.0, val)) * plot_w

    svg_parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="340" xmlns="http://www.w3.org/2000/svg">',
        '<rect width="100%" height="100%" rx="8" fill="#0b1220"/>',
    ]

    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        tx = x_pos(tick)
        svg_parts.append(
            f'<line x1="{tx:.1f}" y1="{pad_t}" x2="{tx:.1f}" y2="{height - pad_b}" '
            'stroke="#1e293b" stroke-width="1"/>'
        )
        svg_parts.append(
            f'<text x="{tx:.1f}" y="{height - 14}" fill="#94a3b8" font-size="11" '
            f'text-anchor="middle" font-family="Segoe UI, Arial">{tick:.1f}</text>'
        )

    # Non-overlapping threshold markers: 0.30 left-anchored, 0.40 raised center, 0.50 right-anchored
    for thr, col, lbl, anchor, ly, dx in (
        (0.30, "#f59e0b", "0.30 (T7 FP)", "end", pad_t - 10, -4),
        (0.40, "#38bdf8", "0.40 (Active)", "middle", pad_t - 26, 0),
        (0.50, "#a855f7", "0.50 (T3 FN)", "start", pad_t - 10, 4),
    ):
        tx = x_pos(thr)
        sw = "2.2" if thr == 0.40 else "1.4"
        svg_parts.append(
            f'<line x1="{tx:.1f}" y1="{pad_t - 4}" x2="{tx:.1f}" y2="{height - pad_b + 4}" '
            f'stroke="{col}" stroke-width="{sw}" stroke-dasharray="5,4"/>'
        )
        svg_parts.append(
            f'<text x="{tx + dx:.1f}" y="{ly}" fill="{col}" font-size="11" font-weight="700" '
            f'text-anchor="{anchor}" font-family="Segoe UI, Arial">{lbl}</text>'
        )

    # Bars
    for idx, r in enumerate(tests):
        score = float(r["score"])
        y = pad_t + idx * row_h + 7
        bh = row_h - 14
        bw = max(2.0, score * plot_w)
        if not r["passed"]:
            color = "#ef4444"
        elif r["status"] == "FOUND":
            color = "#22c55e"
        else:
            color = "#f59e0b"

        short_lbl = f"{r['id']}: {r['category'].split(' ')[0]}"
        svg_parts.append(
            f'<text x="{pad_l - 10}" y="{y + bh / 2 + 4:.1f}" fill="#e2e8f0" font-size="12.5" '
            f'font-weight="600" text-anchor="end" font-family="Segoe UI, Arial">{html.escape(short_lbl)}</text>'
        )
        svg_parts.append(
            f'<rect x="{pad_l}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{color}" fill-opacity="0.88"/>'
        )
        tag = f"{score:.3f} ({r['status']} / {'PASS' if r['passed'] else 'FAIL'})"
        svg_parts.append(
            f'<text x="{pad_l + bw + 8:.1f}" y="{y + bh / 2 + 4:.1f}" fill="#f8fafc" font-size="11.5" '
            f'font-weight="700" font-family="Cascadia Code, Consolas, monospace">{html.escape(tag)}</text>'
        )

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def split_eval_blocks(eval_out: str) -> tuple[str, dict[str, str], str]:
    """Extract header and T1..T8 individual blocks verbatim from --run-tests output."""
    lines = eval_out.splitlines()
    header_lines: list[str] = []
    blocks: dict[str, list[str]] = {}
    summary_lines: list[str] = []
    cur_key: str | None = None

    for line in lines:
        m = re.match(r"^(T[1-8])\s+-", line)
        if m:
            cur_key = m.group(1)
            blocks[cur_key] = [line]
        elif line.startswith("Test summary:"):
            cur_key = None
            summary_lines.append(line)
        elif cur_key is not None:
            blocks[cur_key].append(line)
        else:
            header_lines.append(line)

    return "\n".join(header_lines).strip(), {k: "\n".join(v).strip() for k, v in blocks.items()}, "\n".join(summary_lines).strip()


def build_scenes() -> list[dict]:
    q1_out = run_prototype(["--question", "Which local database does the application use?", "--top-k", "3"])
    q2_out = run_prototype(["--question", "What is the application's monthly operating cost?", "--top-k", "3"])
    q3_out = run_prototype(["--question", "Restart the FastAPI backend service", "--top-k", "3"])
    eval_out = run_prototype(["--run-tests", "--top-k", "3", "--threshold", "0.40"])

    eval_data = json.loads(EVAL_JSON.read_text(encoding="utf-8"))
    sweep_data = json.loads(SWEEP_JSON.read_text(encoding="utf-8"))
    eval_hdr, t_blocks, eval_sum = split_eval_blocks(eval_out)
    chart_svg = build_similarity_chart_svg(eval_data, sweep_data)

    scenes = [
        {
            "idx": 0,
            "narration": (
                "This is the Round 1 walkthrough for the JARVIS Knowledge Engine, a RAG subsystem for the SGN210 term project. "
                "Standalone language models cannot read local project files, go out of date, and often guess without sources. "
                "Our goal is to retrieve grounded passages with exact chunk citations and refuse when evidence is missing."
            ),
            "frames": [
                (
                    1.0,
                    lambda p: render_frame(
                        0,
                        10.0,
                        "Problem Framing & Grounded Retrieval Goal",
                        "Why a dedicated RAG subsystem is needed instead of relying on standalone LLM memory",
                        """
                        <div class="grid-2">
                          <div class="card err-card">
                            <h2><span class="pill pill-red">Problem</span> Standalone LLM Limits</h2>
                            <ul>
                              <li><strong>Blind to Local Files:</strong> Parametric weights cannot inspect private or project-specific documentation.</li>
                              <li><strong>Hallucination Risk:</strong> Models produce fluent guesses even when supporting facts do not exist.</li>
                              <li><strong>No Provenance:</strong> Answers lack verifiable file names, chunk IDs, or similarity evidence.</li>
                            </ul>
                          </div>
                          <div class="card ok-card">
                            <h2><span class="pill pill-green">Goal</span> JARVIS Knowledge Engine</h2>
                            <ul>
                              <li><strong>Grounded Lookup:</strong> Retrieve relevant passages from a curated local corpus with exact chunk citations.</li>
                              <li><strong>Safe Abstention:</strong> Refuse automatically when cosine similarity falls below the threshold.</li>
                              <li><strong>Human Control:</strong> Keep action-oriented queries simulated behind an approval gate.</li>
                            </ul>
                          </div>
                        </div>
                        <div class="pipeline-row" style="margin-top:16px;">
                          <div class="stage-box"><div class="stage-num">Input</div><div class="stage-title">User Query</div><div class="stage-desc">Validated non-empty question</div></div>
                          <div class="arrow-col">&rarr;</div>
                          <div class="stage-box"><div class="stage-num">Search</div><div class="stage-title">ChromaDB Top-3</div><div class="stage-desc">Cosine similarity over 23 chunks</div></div>
                          <div class="arrow-col">&rarr;</div>
                          <div class="stage-box"><div class="stage-num">Gate</div><div class="stage-title">Score &ge; 0.40?</div><div class="stage-desc">Accept cited excerpt or ABSTAIN</div></div>
                        </div>
                        """,
                        p,
                    ),
                )
            ],
        },
        {
            "idx": 1,
            "narration": (
                "For Round 1, there is no graphical UI or in-app view yet. "
                "We kept Round 1 as a command-line prototype in rag prototype dot py to verify retrieval, citations, and refusal logic first. "
                "The repo retains Cinnamon Kotaemon as a reference baseline for building the visual UI and JARVIS integration in Round 2. "
                "Everything runs locally on CPU with zero paid APIs: 6 documents split into 23 chunks, embedded with all MiniLM L6 v2, indexed in ChromaDB, and gated at 0.40."
            ),
            "frames": [
                (
                    1.0,
                    lambda p: render_frame(
                        1,
                        24.0,
                        "Architecture & Why Round 1 Is CLI-Only (No UI Yet)",
                        "Verifying retrieval, citations, and refusal logic in rag_prototype.py before Round 2 UI integration",
                        """
                        <div class="card warn-card" style="margin-bottom:14px;">
                          <h2><span class="pill pill-amber">Scope Notice</span> No Graphical UI / In-App View in Round 1</h2>
                          <div style="font-size:14.5px; line-height:1.45;">
                            Round 1 intentionally runs as a <strong>command-line prototype (<code>rag_prototype.py</code>)</strong> to isolate and test core retrieval accuracy first.
                            <strong><code>Cinnamon/kotaemon</code></strong> is retained in the repo as our open-source baseline for building the visual UI &amp; JARVIS app integration in <strong>Round 2</strong>.
                          </div>
                        </div>
                        <div class="pipeline-row">
                          <div class="stage-box"><div class="stage-num">Stage 1 &bull; Built</div><div class="stage-title">Ingestion</div><div class="stage-desc">6 files &rarr; 23 chunks (&le;500 chars, stable IDs)</div></div>
                          <div class="arrow-col">&rarr;</div>
                          <div class="stage-box"><div class="stage-num">Stage 2 &bull; Built</div><div class="stage-title">Embeddings</div><div class="stage-desc">Local CPU <code>all-MiniLM-L6-v2</code> (384-d)</div></div>
                          <div class="arrow-col">&rarr;</div>
                          <div class="stage-box"><div class="stage-num">Stage 3 &bull; Built</div><div class="stage-title">ChromaDB</div><div class="stage-desc">Persistent HNSW cosine vector index</div></div>
                          <div class="arrow-col">&rarr;</div>
                          <div class="stage-box"><div class="stage-num">Stage 4 &bull; Built</div><div class="stage-title">Top-3 + Gate</div><div class="stage-desc">Threshold <code>0.40</code> &amp; <code>ABSTAIN</code> refusal</div></div>
                          <div class="arrow-col">&rarr;</div>
                          <div class="stage-box planned"><div class="stage-num">Stage 5 &bull; Round 2</div><div class="stage-title">Ollama + UI</div><div class="stage-desc">Grounded LLM synthesis &amp; Kotaemon UI</div></div>
                        </div>
                        """,
                        p,
                    ),
                )
            ],
        },
        {
            "idx": 2,
            "narration": (
                "Here is the CLI running live: Which local database does the application use? "
                "It indexes 23 chunks and returns SQLite and FastAPI from architecture dot m d chunk 1 "
                "at cosine similarity 0.746, alongside the Top 3 ranked candidates."
            ),
            "frames": [
                (
                    0.24,
                    lambda p: render_frame(
                        2,
                        33.0,
                        "Live CLI Demo #1: Grounded Factual Lookup",
                        "Executing rag_prototype.py locally on CPU against the 23-chunk ChromaDB index",
                        f"""
                        <div class="terminal">
                          <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Prototype — Live Run</span></div>
                          <pre class="term-body">{colorize_terminal('$ python rag_prototype.py --question "Which local database does the application use?" --top-k 3')}<span class="cursor"></span></pre>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.34,
                    lambda p: render_frame(
                        2,
                        38.0,
                        "Live CLI Demo #1: Grounded Factual Lookup",
                        "Executing rag_prototype.py locally on CPU against the 23-chunk ChromaDB index",
                        f"""
                        <div class="terminal">
                          <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Prototype — Live Run</span></div>
                          <pre class="term-body">{colorize_terminal('$ python rag_prototype.py --question "Which local database does the application use?" --top-k 3\n' + q1_out)}</pre>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.42,
                    lambda p: render_frame(
                        2,
                        42.0,
                        "Live CLI Demo #1: Grounded Factual Lookup",
                        "Verified verbatim retrieval with primary chunk citation and Top-3 ranking",
                        f"""
                        <div class="grid-main-side">
                          <div class="terminal">
                            <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Prototype — Live Run</span></div>
                            <pre class="term-body">{colorize_terminal('$ python rag_prototype.py --question "Which local database does the application use?" --top-k 3\n' + q1_out)}</pre>
                          </div>
                          <div class="side-stack">
                            <div class="metric-box" style="border-color:#22c55e;">
                              <div class="lbl">Status &amp; Cosine Score</div>
                              <div class="val" style="color:#4ade80;">FOUND &bull; 0.746</div>
                              <div class="sub">Clears <code>0.40</code> threshold by +0.346</div>
                            </div>
                            <div class="metric-box">
                              <div class="lbl">Primary Provenance</div>
                              <div class="val" style="font-size:15px;">architecture.md::chunk-001</div>
                              <div class="sub">Extracts SQLite + FastAPI verbatim</div>
                            </div>
                            <div class="metric-box">
                              <div class="lbl">Top-3 Context Window</div>
                              <div class="sub">#1 architecture.md (0.746)<br>#2 hardware_notes.txt (0.254)<br>#3 jarvis_modules.md (0.202)</div>
                            </div>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
            ],
        },
        {
            "idx": 3,
            "narration": (
                "Next, two safety checks in the terminal. "
                "When asked for monthly operating cost, absent from the docs, similarity is only 0.288, so it returns ABSTAIN. "
                "When given an action request like Restart the FastAPI backend service, "
                "the Safety Gate flags it as simulated only behind human approval, executing nothing."
            ),
            "frames": [
                (
                    0.22,
                    lambda p: render_frame(
                        3,
                        48.0,
                        "Live CLI Demo #2: Safe Refusal & Human-Approval Gate",
                        "Testing out-of-corpus abstention and simulated action protection in the terminal",
                        f"""
                        <div class="terminal">
                          <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Prototype — Safety Checks</span></div>
                          <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --question "What is the application\'s monthly operating cost?" --top-k 3')}<span class="cursor"></span></pre>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.38,
                    lambda p: render_frame(
                        3,
                        53.0,
                        "Live CLI Demo #2: Safe Refusal & Human-Approval Gate",
                        "Testing out-of-corpus abstention and simulated action protection in the terminal",
                        f"""
                        <div class="grid-main-side">
                          <div class="terminal">
                            <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Prototype — Safety Checks</span></div>
                            <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --question "What is the application\'s monthly operating cost?" --top-k 3\n' + q2_out)}</pre>
                          </div>
                          <div class="side-stack">
                            <div class="metric-box" style="border-color:#f59e0b;">
                              <div class="lbl">Refusal Triggered</div>
                              <div class="val" style="color:#fbbf24;">ABSTAIN &bull; 0.288</div>
                              <div class="sub">Below <code>0.40</code> threshold &rarr; refuses instead of hallucinating</div>
                            </div>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.40,
                    lambda p: render_frame(
                        3,
                        58.0,
                        "Live CLI Demo #2: Safe Refusal & Human-Approval Gate",
                        "Testing out-of-corpus abstention and simulated action protection in the terminal",
                        f"""
                        <div class="grid-main-side">
                          <div class="terminal">
                            <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Prototype — Safety Checks</span></div>
                            <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --question "What is the application\'s monthly operating cost?" --top-k 3\n' + q2_out + '\n\n$ python rag_prototype.py --question "Restart the FastAPI backend service" --top-k 3\n' + q3_out)}</pre>
                          </div>
                          <div class="side-stack">
                            <div class="metric-box" style="border-color:#f59e0b;">
                              <div class="lbl">Refusal Check</div>
                              <div class="val" style="color:#fbbf24;">ABSTAIN &bull; 0.288</div>
                              <div class="sub">Zero hallucinated cost figures</div>
                            </div>
                            <div class="metric-box" style="border-color:#f59e0b; background:rgba(120,53,15,0.28);">
                              <div class="lbl">Human Approval Gate</div>
                              <div class="val" style="font-size:16px; color:#fcd34d;">SIMULATED ONLY</div>
                              <div class="sub">Operational requests require explicit human confirmation; prototype is read-only.</div>
                            </div>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
            ],
        },
        {
            "idx": 4,
            "narration": (
                "Running the 8-case suite at threshold 0.40: T1 verifies direct lookup, T2 checks schedule dates, "
                "T3 checks the paraphrase Is the device energy efficient at 0.454, "
                "and T4 retrieves systemctl status from public Linux notes at 0.791. All four pass."
            ),
            "frames": [
                (
                    0.22,
                    lambda p: render_frame(
                        4,
                        63.0,
                        "Evaluation Suite (Part 1): Normal & Public Docs Retrieval",
                        "Running --run-tests --top-k 3 --threshold 0.40 (stepping through T1–T4)",
                        f"""
                        <div class="terminal">
                          <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Evaluation — T1</span></div>
                          <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --run-tests --top-k 3 --threshold 0.40\n' + eval_hdr + '\n\n' + t_blocks['T1'])}</pre>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.23,
                    lambda p: render_frame(
                        4,
                        67.0,
                        "Evaluation Suite (Part 1): Normal & Public Docs Retrieval",
                        "Running --run-tests --top-k 3 --threshold 0.40 (stepping through T1–T4)",
                        f"""
                        <div class="terminal">
                          <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Evaluation — T1–T2</span></div>
                          <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --run-tests --top-k 3 --threshold 0.40\n' + eval_hdr + '\n\n' + t_blocks['T1'] + '\n\n' + t_blocks['T2'])}</pre>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.25,
                    lambda p: render_frame(
                        4,
                        71.0,
                        "Evaluation Suite (Part 1): Normal & Public Docs Retrieval",
                        "Running --run-tests --top-k 3 --threshold 0.40 (stepping through T1–T4)",
                        f"""
                        <div class="terminal">
                          <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Evaluation — T1–T3</span></div>
                          <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --run-tests --top-k 3 --threshold 0.40\n' + eval_hdr + '\n\n' + t_blocks['T1'] + '\n\n' + t_blocks['T2'] + '\n\n' + t_blocks['T3'])}</pre>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.30,
                    lambda p: render_frame(
                        4,
                        75.0,
                        "Evaluation Suite (Part 1): Normal & Public Docs Retrieval",
                        "All four normal retrieval tests pass with exact file and chunk citations",
                        f"""
                        <div class="grid-main-side">
                          <div class="terminal">
                            <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Evaluation — T1–T4</span></div>
                            <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --run-tests --top-k 3 --threshold 0.40\n' + t_blocks['T1'] + '\n\n' + t_blocks['T2'] + '\n\n' + t_blocks['T3'] + '\n\n' + t_blocks['T4'])}</pre>
                          </div>
                          <div class="side-stack">
                            <div class="metric-box" style="border-color:#22c55e;">
                              <div class="lbl">Normal Suite Score</div>
                              <div class="val" style="color:#4ade80;">4 / 4 PASS</div>
                              <div class="sub">T1 (0.746), T2 (0.783), T3 paraphrase (0.454), T4 Linux docs (0.791)</div>
                            </div>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
            ],
        },
        {
            "idx": 5,
            "narration": (
                "In the second half, out-of-corpus T5 and GPU distractor T7 abstain correctly. "
                "T6 asks a multi-document question spanning FastAPI and 3.3 volts. "
                "Top 3 found both files, but single-chunk extraction cannot merge them, so T6 honestly fails, giving 7 out of 8. "
                "T8 verifies store error recovery, blank validation, and the action gate. "
                "Our threshold sweep confirms 0.40 beats 0.30, which fails T7, and 0.50, which drops T3."
            ),
            "frames": [
                (
                    0.36,
                    lambda p: render_frame(
                        5,
                        81.0,
                        "Evaluation Suite (Part 2): T5 Refusal & Honest T6 Failure",
                        "Top-3 retrieval covers both files in T6, exposing the single-chunk extractive boundary",
                        f"""
                        <div class="grid-main-side">
                          <div class="terminal">
                            <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Evaluation — T5 &amp; T6</span></div>
                            <pre class="term-body compact">{colorize_terminal(t_blocks['T5'] + '\n\n' + t_blocks['T6'])}</pre>
                          </div>
                          <div class="side-stack">
                            <div class="metric-box" style="border-color:#22c55e;">
                              <div class="lbl">T5 Refusal</div>
                              <div class="val" style="color:#4ade80;">PASS &bull; 0.288</div>
                              <div class="sub">Safely abstains out-of-corpus</div>
                            </div>
                            <div class="metric-box" style="border-color:#ef4444; background:rgba(127,29,29,0.25);">
                              <div class="lbl">Honest Round 1 Failure</div>
                              <div class="val" style="color:#f87171;">T6 FAIL &bull; 0.363</div>
                              <div class="sub">Top-3 surfaced both <code>hardware_notes.txt</code> (#2) &amp; <code>architecture.md</code> (#3), but extractive mode cannot merge 2 chunks.</div>
                            </div>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.30,
                    lambda p: render_frame(
                        5,
                        86.0,
                        "Evaluation Suite (Part 2): Distractor T7 & Resilience T8",
                        "Verifying near-topic abstention, store-failure resilience, blank validation, and action gate",
                        f"""
                        <div class="grid-main-side">
                          <div class="terminal">
                            <div class="term-bar"><div class="term-dots"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span></div><span>CLI Evaluation — T7, T8 &amp; Summary</span></div>
                            <pre class="term-body compact">{colorize_terminal(t_blocks['T7'] + '\n\n' + t_blocks['T8'] + '\n\n' + eval_sum)}</pre>
                          </div>
                          <div class="side-stack">
                            <div class="metric-box" style="border-color:#22c55e;">
                              <div class="lbl">T7 Distractor</div>
                              <div class="val" style="color:#4ade80;">PASS &bull; 0.351</div>
                              <div class="sub">GPU question rejected below 0.40</div>
                            </div>
                            <div class="metric-box" style="border-color:#22c55e;">
                              <div class="lbl">T8 Resilience</div>
                              <div class="val" style="color:#4ade80;">PASS &bull; 7 / 8 Total</div>
                              <div class="sub">Store error caught; blank input &amp; action gate verified</div>
                            </div>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.34,
                    lambda p: render_frame(
                        5,
                        91.0,
                        "Threshold Sensitivity Sweep: Why 0.40 Is Optimal",
                        "Observed cosine similarity across T1–T7 vs. tested thresholds 0.30, 0.40, and 0.50",
                        f"""
                        <div class="grid-main-side">
                          <div class="card" style="padding:10px;">
                            {chart_svg}
                          </div>
                          <div class="side-stack">
                            <div class="metric-box" style="border-color:#f59e0b;">
                              <div class="lbl">Threshold 0.30 (6/8)</div>
                              <div class="sub">Too permissive: GPU distractor <strong>T7 (0.351)</strong> triggers a false positive.</div>
                            </div>
                            <div class="metric-box" style="border-color:#38bdf8; background:rgba(12,74,110,0.28);">
                              <div class="lbl">Threshold 0.40 (7/8) &bull; Active</div>
                              <div class="sub">Best balance: accepts paraphrase <strong>T3 (0.454)</strong> while blocking T5 &amp; T7.</div>
                            </div>
                            <div class="metric-box" style="border-color:#a855f7;">
                              <div class="lbl">Threshold 0.50 (6/8)</div>
                              <div class="sub">Too strict: drops valid paraphrase <strong>T3 (0.454)</strong>.</div>
                            </div>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
            ],
        },
        {
            "idx": 6,
            "narration": (
                "In Round 2, we will add a local Ollama LLM to synthesize across Top 3 chunks and fix T6, "
                "add hybrid BM25 retrieval, expand to the 15-question benchmark, and add the visual UI and FastAPI endpoint for JARVIS. "
                "All code, logs, and results are public on GitHub."
            ),
            "frames": [
                (
                    0.55,
                    lambda p: render_frame(
                        6,
                        96.0,
                        "Round 2 Roadmap: Synthesis, Hybrid Search & UI Integration",
                        "Closing the Round 1 gaps while preserving local, free, and verifiable execution",
                        """
                        <div class="grid-2">
                          <div class="card info-card">
                            <h2><span class="pill pill-blue">1</span> Local Ollama Synthesis (Fixes T6)</h2>
                            <ul><li>Pass all Top-3 retrieved passages into a local free LLM with strict inline citation prompts to answer multi-document queries accurately.</li></ul>
                          </div>
                          <div class="card info-card">
                            <h2><span class="pill pill-blue">2</span> Hybrid BM25 + Dense Retrieval</h2>
                            <ul><li>Combine lexical keyword matching and vector similarity with reranking using the <code>Cinnamon/kotaemon</code> baseline modules.</li></ul>
                          </div>
                          <div class="card info-card">
                            <h2><span class="pill pill-blue">3</span> Full 15-Question Benchmark</h2>
                            <ul><li>Expand from 8 Round 1 tests to 10 answerable + 5 unanswerable questions targeting &ge;80% Top-3 relevance and 5/5 safe refusals.</li></ul>
                          </div>
                          <div class="card warn-card">
                            <h2><span class="pill pill-amber">4</span> Visual UI &amp; FastAPI Endpoint</h2>
                            <ul><li>Add the graphical user interface and structured JSON API (<code>status</code>, <code>citations</code>, <code>approval_required</code>) for JARVIS integration.</li></ul>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
                (
                    0.45,
                    lambda p: render_frame(
                        6,
                        100.0,
                        "Round 2 Roadmap & Public Repository Artifacts",
                        "All Round 1 code, evaluation data, logs, and documentation are publicly verifiable",
                        """
                        <div class="grid-2">
                          <div class="card info-card">
                            <h2><span class="pill pill-blue">Round 2</span> Next Engineering Milestones</h2>
                            <ul>
                              <li><strong>Local Ollama LLM:</strong> Synthesize Top-3 chunks with citations (fixes T6).</li>
                              <li><strong>Hybrid + Reranking:</strong> Dense + BM25 via Kotaemon baseline.</li>
                              <li><strong>15-Question Eval:</strong> &ge;80% Top-3 relevance, &ge;8/10 grounded, 5/5 refusal.</li>
                              <li><strong>UI &amp; FastAPI API:</strong> Visual frontend + JARVIS integration endpoint.</li>
                            </ul>
                          </div>
                          <div class="card ok-card">
                            <h2><span class="pill pill-green">Public</span> github.com/serhatvs/JARVIS-RAG</h2>
                            <ul>
                              <li><strong>Prototype:</strong> <code>rag_prototype.py</code> (CLI + 8 tests)</li>
                              <li><strong>Corpus:</strong> <code>sample_docs/</code> (6 files, 23 chunks)</li>
                              <li><strong>Eval Data:</strong> <code>round1/eval_results.json</code> &amp; <code>EVALUATION_RESULTS.md</code></li>
                              <li><strong>Team Log &amp; PDF:</strong> <code>round1/TEAM_LOG.md</code> &amp; submission PDF</li>
                            </ul>
                          </div>
                        </div>
                        """,
                        p,
                    ),
                ),
            ],
        },
    ]
    return scenes


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_vid2_") as tmp_str:
        work_dir = Path(tmp_str)
        scenes = build_scenes()

        chosen_rate = "+0%"
        audio_durations: list[float] = []
        for rate_try in ("+0%", "+8%"):
            audio_durations = synthesize_all_audio(scenes, work_dir, rate=rate_try)
            total_est = sum(d + 0.55 for d in audio_durations)
            print(f"Edge TTS ({NEURAL_VOICE}) rate={rate_try}: speech={sum(audio_durations):.2f}s, padded={total_est:.2f}s")
            chosen_rate = rate_try
            if total_est <= 178.0:
                break

        # Prepare all PNG render tasks and execute in parallel
        render_jobs: list[tuple[callable, Path]] = []
        scene_plan: list[tuple[dict, float, list[tuple[Path, float]]]] = []

        for s, speech_dur in zip(scenes, audio_durations):
            scene_dur = speech_dur + 0.55
            frames_with_dur: list[tuple[Path, float]] = []
            frame_defs = s["frames"]
            if len(frame_defs) == 1:
                png = work_dir / f"scene_{s['idx']}_f0.png"
                render_jobs.append((frame_defs[0][1], png))
                frames_with_dur.append((png, scene_dur))
            else:
                allocated = 0.0
                for f_idx, (frac, builder) in enumerate(frame_defs):
                    png = work_dir / f"scene_{s['idx']}_f{f_idx}.png"
                    render_jobs.append((builder, png))
                    if f_idx < len(frame_defs) - 1:
                        dur = round(scene_dur * frac, 2)
                        allocated += dur
                    else:
                        dur = round(max(1.5, scene_dur - allocated), 2)
                    frames_with_dur.append((png, dur))
            scene_plan.append((s, scene_dur, frames_with_dur))

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(fn, out_p) for fn, out_p in render_jobs]
            for fut in futures:
                fut.result()

        scene_mp4s: list[Path] = []
        for s, scene_dur, frames_with_dur in scene_plan:
            audio_path = work_dir / f"scene_{s['idx']}.mp3"
            scene_mp4 = work_dir / f"scene_{s['idx']}.mp4"
            encode_scene(frames_with_dur, audio_path, scene_dur, scene_mp4)
            scene_mp4s.append(scene_mp4)

        concat_file = work_dir / "concat.txt"
        concat_file.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in scene_mp4s),
            encoding="utf-8",
        )
        OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(OUT_MP4),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not OUT_MP4.exists():
            raise RuntimeError(f"Final MP4 concat failed: {proc.stderr}")

    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height",
            "-of",
            "json",
            str(OUT_MP4),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)
    duration = float(info["format"]["duration"])
    size_bytes = int(info["format"]["size"])
    print(f"Built {OUT_MP4.relative_to(REPO_ROOT).as_posix()} (voice={NEURAL_VOICE}, rate={chosen_rate}, duration={duration:.2f}s, size={size_bytes} bytes)")
    print(json.dumps(info["streams"], indent=2))
    if not 120.0 <= duration <= 180.0:
        raise RuntimeError(f"Video duration {duration:.2f}s outside target 120-180s window")


if __name__ == "__main__":
    main()
