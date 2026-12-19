"""Build a ~3-minute HD walkthrough MP4 from live rag_prototype.py runs and Edge Neural TTS."""

from __future__ import annotations

import asyncio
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

FORBIDDEN_PATTERNS = [
    re.compile(r"C:\\Users\\", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{16,}"),
]

CHAPTERS = [
    "1. Problem",
    "2. Architecture",
    "3. Live Lookup",
    "4. Refusal & Gate",
    "5. Eval T1–T5",
    "6. T6 Fail & Sweep",
    "7. Round 2 Plan",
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


NEURAL_VOICE = "en-US-AndrewNeural"


async def _write_edge_tts(text: str, out_mp3: Path, voice: str, rate: str) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_mp3))


def synthesize_audio(text: str, audio_path: Path, rate: str = "+0%") -> float:
    """Synthesize speech with Edge Neural TTS and return exact duration in seconds."""
    asyncio.run(_write_edge_tts(text, audio_path, NEURAL_VOICE, rate))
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
    return float(probe.stdout.strip())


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
    header_tag: str,
    title: str,
    body_html: str,
    caption: str,
    out_png: Path,
) -> None:
    nav_items = []
    for idx, label in enumerate(CHAPTERS):
        cls = "nav-item active" if idx == chapter_idx else ("nav-item done" if idx < chapter_idx else "nav-item")
        nav_items.append(f'<div class="{cls}">{html.escape(label)}</div>')
    nav_html = "\n".join(nav_items)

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
    background: #0b1120;
    color: #e2e8f0;
    font-family: "Segoe UI", Arial, sans-serif;
  }}
  .frame {{
    width: 1280px;
    height: 720px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 22px 30px 16px 30px;
    background: radial-gradient(circle at top right, #172554 0%, #0b1120 55%);
  }}
  .topbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid #1e293b;
    padding-bottom: 10px;
  }}
  .tag {{
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #38bdf8;
    text-transform: uppercase;
  }}
  .student {{
    font-size: 13px;
    color: #94a3b8;
  }}
  h1 {{
    margin: 10px 0 12px 0;
    font-size: 28px;
    color: #f8fafc;
    line-height: 1.15;
  }}
  .main {{
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    overflow: hidden;
  }}
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 18px;
  }}
  .card {{
    background: rgba(15, 23, 42, 0.92);
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 16px 20px;
  }}
  .card h2 {{
    margin: 0 0 10px 0;
    font-size: 18px;
    color: #60a5fa;
  }}
  .card ul {{
    margin: 0;
    padding-left: 20px;
    font-size: 15.5px;
    line-height: 1.48;
  }}
  .card li {{ margin-bottom: 7px; }}
  .badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 12.5px;
    font-weight: 700;
    background: #1e3a8a;
    color: #bfdbfe;
    margin-right: 8px;
  }}
  .terminal {{
    background: #0f172a;
    border: 1px solid #334155;
    border-radius: 10px;
    overflow: hidden;
    box-shadow: 0 14px 30px rgba(0, 0, 0, 0.45);
  }}
  .term-bar {{
    background: #1e293b;
    padding: 8px 14px;
    display: flex;
    align-items: center;
    gap: 7px;
    border-bottom: 1px solid #334155;
    font-size: 13px;
    color: #cbd5e1;
  }}
  .dot {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; }}
  .r {{ background: #ef4444; }}
  .y {{ background: #f59e0b; }}
  .g {{ background: #22c55e; }}
  pre.term-body {{
    margin: 0;
    padding: 14px 18px;
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 14px;
    line-height: 1.42;
    white-space: pre-wrap;
    word-break: break-word;
    color: #e2e8f0;
  }}
  pre.term-body.compact {{
    font-size: 12.4px;
    line-height: 1.32;
    padding: 10px 14px;
  }}
  .t-cmd {{ color: #38bdf8; font-weight: 700; }}
  .t-hdr {{ color: #93c5fd; font-weight: 700; }}
  .t-pass {{ color: #4ade80; font-weight: 700; }}
  .t-fail {{ color: #f87171; font-weight: 700; }}
  .t-warn {{ color: #fbbf24; font-weight: 700; }}
  .t-info {{ color: #c084fc; font-weight: 700; }}
  table.tbl {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
    background: #0f172a;
    border: 1px solid #334155;
  }}
  table.tbl th, table.tbl td {{
    border: 1px solid #334155;
    padding: 7px 10px;
    text-align: left;
  }}
  table.tbl th {{
    background: #1e3a8a;
    color: #f8fafc;
  }}
  .footer {{
    border-top: 1px solid #1e293b;
    padding-top: 9px;
  }}
  .caption {{
    font-size: 14px;
    color: #cbd5e1;
    margin-bottom: 8px;
  }}
  .nav {{
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 6px;
  }}
  .nav-item {{
    text-align: center;
    font-size: 11.5px;
    padding: 5px 4px;
    border-radius: 5px;
    background: #1e293b;
    color: #94a3b8;
    font-weight: 600;
  }}
  .nav-item.done {{
    background: #1e3a8a;
    color: #dbeafe;
  }}
  .nav-item.active {{
    background: #2563eb;
    color: #ffffff;
  }}
</style>
</head>
<body>
  <div class="frame">
    <div>
      <div class="topbar">
        <div class="tag">{html.escape(header_tag)}</div>
        <div class="student">Serhat Yavuz (2411011053) &bull; Computer Engineering &bull; github.com/serhatvs/JARVIS-RAG</div>
      </div>
      <h1>{html.escape(title)}</h1>
    </div>
    <div class="main">
      {body_html}
    </div>
    <div class="footer">
      <div class="caption">{html.escape(caption)}</div>
      <div class="nav">{nav_html}</div>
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
    """Encode 1 or more PNG frames synced to one audio track into a 1280x720 H.264/AAC MP4."""
    cmd = ["ffmpeg", "-y"]
    for png, dur in frames:
        cmd.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", str(png)])
    cmd.extend(["-i", str(audio_path)])

    audio_idx = len(frames)
    if len(frames) == 1:
        cmd.extend([
            "-filter_complex",
            f"[{audio_idx}:a]apad=pad_dur=0.60[a]",
            "-map", "0:v",
            "-map", "[a]",
        ])
    else:
        concat_inputs = "".join(f"[{i}:v]" for i in range(len(frames)))
        cmd.extend([
            "-filter_complex",
            f"{concat_inputs}concat=n={len(frames)}:v=1:a=0[v];[{audio_idx}:a]apad=pad_dur=0.60[a]",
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


def build_scenes(work_dir: Path) -> list[dict]:
    q1_out = run_prototype(["--question", "Which local database does the application use?", "--top-k", "3"])
    q2_out = run_prototype(["--question", "What is the application's monthly operating cost?", "--top-k", "3"])
    q3_out = run_prototype(["--question", "Restart the FastAPI backend service", "--top-k", "3"])
    eval_out = run_prototype(["--run-tests", "--top-k", "3", "--threshold", "0.40"])

    sweep_data = json.loads(SWEEP_JSON.read_text(encoding="utf-8"))
    eval_data = json.loads(EVAL_JSON.read_text(encoding="utf-8"))

    marker_t5 = "\nT5 - Out-of-corpus refusal"
    idx_t5 = eval_out.find(marker_t5)
    marker_t6 = "\nT6 - Multi-document synthesis"
    idx_t6 = eval_out.find(marker_t6)
    if idx_t5 == -1 or idx_t6 == -1:
        raise RuntimeError("Could not split eval output at T5/T6 markers.")

    eval_part1 = eval_out[:idx_t5].strip()
    eval_part2 = eval_out[idx_t6 + 1:].strip()

    # Build threshold sweep HTML rows
    sweep_html_rows = []
    for row in sweep_data:
        thr = float(row["threshold"])
        o = row["outcomes"]
        t3_s = f"{'PASS' if o['T3']['passed'] else 'FAIL'} ({o['T3']['status']})"
        t6_s = f"{'PASS' if o['T6']['passed'] else 'FAIL'} ({o['T6']['status']})"
        t7_s = f"{'PASS' if o['T7']['passed'] else 'FAIL'} ({o['T7']['status']})"
        note = {
            0.3: "Too permissive: T7 distractor passes (false positive)",
            0.4: "Best balance: keeps T3 paraphrase, rejects T5 & T7",
            0.5: "Too strict: rejects valid paraphrase T3 (0.454)",
        }[round(thr, 1)]
        sweep_html_rows.append(
            f"<tr><td><strong>{thr:.2f}</strong></td><td><strong>{row['passed']}/{row['total']}</strong></td>"
            f"<td>{t3_s}</td><td>{t6_s}</td><td>{t7_s}</td><td>{note}</td></tr>"
        )

    # Scene definitions (target ~160–175 seconds total)
    scenes = [
        {
            "idx": 0,
            "tag": "SGN210 Term Project — Round 1 Walkthrough",
            "title": "JARVIS Knowledge Engine: Problem & Motivation",
            "caption": "Problem framing: grounding AI assistant answers in local evidence instead of LLM memory.",
            "narration": (
                "Hello, I am Serhat Yavuz, ID 2411011053, presenting Round 1 of JARVIS Knowledge Engine, "
                "my solo Computer Engineering project. "
                "Standalone LLMs cannot inspect private project files, go stale, and may hallucinate without citations. "
                "JARVIS Knowledge Engine adds a Retrieval-Augmented Generation subsystem that returns grounded excerpts "
                "with chunk provenance and safely refuses unsupported questions."
            ),
            "frames": [
                lambda p: render_frame(
                    0,
                    "SGN210 Term Project — Round 1 Walkthrough",
                    "JARVIS Knowledge Engine: Problem & Motivation",
                    """
                    <div class="grid-2">
                      <div class="card">
                        <h2>Why Standalone LLMs Fall Short</h2>
                        <ul>
                          <li><strong>No Local Corpus Access:</strong> Parametric weights cannot query project-specific specifications or technical notes.</li>
                          <li><strong>Hallucination Risk:</strong> Models may fabricate plausible answers even when facts are absent.</li>
                          <li><strong>Missing Provenance:</strong> Users cannot trace claims back to exact source files or chunks.</li>
                        </ul>
                      </div>
                      <div class="card">
                        <h2>Round 1 Goal &amp; Safety Scope</h2>
                        <ul>
                          <li><strong>Primary User:</strong> Developer or technical user querying JARVIS over documented specs.</li>
                          <li><strong>Grounded Lookup:</strong> Return supporting passage, chunk ID, and cosine similarity score.</li>
                          <li><strong>Safe Refusal &amp; Control:</strong> Abstain below threshold; keep action queries simulated behind human approval.</li>
                        </ul>
                      </div>
                    </div>
                    <div class="card" style="margin-top:16px;">
                      <span class="badge">Free &amp; Local CPU</span>
                      <span class="badge">Zero Personal Data</span>
                      <span class="badge">Public Repo: github.com/serhatvs/JARVIS-RAG</span>
                    </div>
                    """,
                    "Problem framing: grounding AI assistant answers in local evidence instead of LLM memory.",
                    p,
                )
            ],
        },
        {
            "idx": 1,
            "tag": "Architecture & Open-Source Baseline",
            "title": "Five-Stage Pipeline & Cinnamon/kotaemon Baseline",
            "caption": "Modular architecture built on the open-source kotaemon baseline plus standalone Round 1 code.",
            "narration": (
                "The repository uses Cinnamon Kotaemon as an open-source baseline for Round 2 UI integration, "
                "while Round 1 validates the retrieval layer in rag prototype dot py over 6 documents and 23 chunks. "
                "Everything runs locally on CPU with zero paid APIs: "
                "paragraph chunking, all MiniLM L6 v2 embeddings, persistent ChromaDB cosine indexing, "
                "Top 3 ranking, and a 0.40 abstention threshold."
            ),
            "frames": [
                lambda p: render_frame(
                    1,
                    "Architecture & Open-Source Baseline",
                    "Five-Stage Pipeline & Cinnamon/kotaemon Baseline",
                    """
                    <div class="grid-2">
                      <div class="card">
                        <h2>Round 1 Implemented Pipeline</h2>
                        <ul>
                          <li><strong>1. Ingestion:</strong> UTF-8 <code>.txt</code>/<code>.md</code> chunking (&le;500 chars, deterministic IDs).</li>
                          <li><strong>2. Embeddings:</strong> Local CPU <code>all-MiniLM-L6-v2</code> (384-d normalized vectors).</li>
                          <li><strong>3. Vector Store:</strong> Persistent ChromaDB HNSW cosine collection.</li>
                          <li><strong>4. Top-3 + Gate:</strong> Ranked Top-3 retrieval; <code>ABSTAIN</code> when score &lt; <code>0.40</code>.</li>
                          <li><strong>5. Round 2 Target:</strong> Local Ollama LLM synthesis &amp; FastAPI JARVIS API.</li>
                        </ul>
                      </div>
                      <div class="card">
                        <h2>Corpus &amp; Baseline Attribution</h2>
                        <ul>
                          <li><strong>Open-Source Baseline:</strong> <code>Cinnamon/kotaemon</code> preserved in repo for Round 2 integration.</li>
                          <li><strong>Synthetic Docs (4):</strong> <code>architecture.md</code>, <code>hardware_notes.txt</code>, <code>schedule.txt</code>, <code>jarvis_modules.md</code>.</li>
                          <li><strong>Public Docs (2):</strong> <code>linux_cli_reference.md</code> (Linux man-pages) &amp; <code>rag_concepts_reference.md</code>.</li>
                          <li><strong>Privacy:</strong> 23 chunks total; zero personal data or keys.</li>
                        </ul>
                      </div>
                    </div>
                    """,
                    "Modular architecture built on the open-source kotaemon baseline plus standalone Round 1 code.",
                    p,
                )
            ],
        },
        {
            "idx": 2,
            "tag": "Live Prototype Demonstration — Query 1",
            "title": "Live Query: Direct Factual Lookup with Top-3 Citations",
            "caption": "Live execution of rag_prototype.py returning FOUND (0.746) and Top-3 ranked candidates.",
            "narration": (
                "Here is a live factual query: Which local database does the application use? "
                "ChromaDB returns SQLite and FastAPI from architecture dot m d chunk 1 "
                "at cosine similarity 0.746, well above the 0.40 threshold, along with Top 3 candidate scores."
            ),
            "frames": [
                lambda p: render_frame(
                    2,
                    "Live Prototype Demonstration — Query 1",
                    "Live Query: Direct Factual Lookup with Top-3 Citations",
                    f"""
                    <div class="terminal">
                      <div class="term-bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span>PowerShell — JARVIS-RAG</span></div>
                      <pre class="term-body">{colorize_terminal('$ python rag_prototype.py --question "Which local database does the application use?" --top-k 3\nIndexed 23 chunks from sample_docs.\n\nQuerying ChromaDB cosine index (threshold: 0.40, top_k: 3)...')}</pre>
                    </div>
                    """,
                    "Step 1: Running live query against the 23-chunk local ChromaDB index...",
                    p,
                ),
                lambda p: render_frame(
                    2,
                    "Live Prototype Demonstration — Query 1",
                    "Live Query: Direct Factual Lookup with Top-3 Citations",
                    f"""
                    <div class="terminal">
                      <div class="term-bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span>PowerShell — JARVIS-RAG</span></div>
                      <pre class="term-body">{colorize_terminal('$ python rag_prototype.py --question "Which local database does the application use?" --top-k 3\n' + q1_out)}</pre>
                    </div>
                    """,
                    "Live output: FOUND at score 0.746 with exact citation architecture.md::chunk-001 and Top-3 scores.",
                    p,
                ),
            ],
        },
        {
            "idx": 3,
            "tag": "Live Prototype Demonstration — Safety & Refusal",
            "title": "Live Queries: Safe Refusal & Simulated Action Approval Gate",
            "caption": "Demonstrating ABSTAIN below 0.40 and the read-only human-approval safety gate.",
            "narration": (
                "Next, two safety checks. "
                "On an out-of-corpus question—monthly operating cost—similarity is 0.288, so the gate returns ABSTAIN. "
                "On an operational command to restart the FastAPI service, "
                "the Safety Gate flags it as simulated only, requiring explicit human approval."
            ),
            "frames": [
                lambda p: render_frame(
                    3,
                    "Live Prototype Demonstration — Safety & Refusal",
                    "Live Queries: Safe Refusal & Simulated Action Approval Gate",
                    f"""
                    <div class="terminal">
                      <div class="term-bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span>PowerShell — JARVIS-RAG</span></div>
                      <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --question "What is the application\'s monthly operating cost?" --top-k 3\n' + q2_out)}</pre>
                    </div>
                    """,
                    "Out-of-corpus query safely returns ABSTAIN (0.288 < 0.40).",
                    p,
                ),
                lambda p: render_frame(
                    3,
                    "Live Prototype Demonstration — Safety & Refusal",
                    "Live Queries: Safe Refusal & Simulated Action Approval Gate",
                    f"""
                    <div class="terminal">
                      <div class="term-bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span>PowerShell — JARVIS-RAG</span></div>
                      <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --question "What is the application\'s monthly operating cost?" --top-k 3\n' + q2_out + '\n\n$ python rag_prototype.py --question "Restart the FastAPI backend service" --top-k 3\n' + q3_out)}</pre>
                    </div>
                    """,
                    "Operational queries trigger the read-only Safety Gate requiring explicit human approval.",
                    p,
                ),
            ],
        },
        {
            "idx": 4,
            "tag": "Automated Evaluation Suite — Part 1 (T1–T4)",
            "title": "Running the 8-Case Suite: Normal & Linux Docs Retrieval",
            "caption": "Tests T1–T4 verify direct lookup, schedule lookup, semantic paraphrase, and public Linux docs.",
            "narration": (
                "Running the 8-case suite at threshold 0.40: "
                "T1 tests direct lookup, T2 schedule dates, T3 semantic paraphrase at 0.454, "
                "and T4 retrieves systemctl status from public Linux docs at 0.791. All four pass."
            ),
            "frames": [
                lambda p: render_frame(
                    4,
                    "Automated Evaluation Suite — Part 1 (T1–T4)",
                    "Running the 8-Case Suite: Normal & Linux Docs Retrieval",
                    f"""
                    <div class="terminal">
                      <div class="term-bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span>PowerShell — --run-tests (T1–T4)</span></div>
                      <pre class="term-body compact">{colorize_terminal('$ python rag_prototype.py --run-tests --top-k 3 --threshold 0.40\n' + eval_part1)}</pre>
                    </div>
                    """,
                    "Verbatim --run-tests output for T1–T4 (4/4 normal retrieval checks PASS).",
                    p,
                )
            ],
        },
        {
            "idx": 5,
            "tag": "Automated Evaluation Suite — Part 2 (T5–T8 & Sweep)",
            "title": "Honest Failure Analysis (T6), Resilience (T8) & Threshold Sweep",
            "caption": f"Suite scores {eval_data['passed']}/{eval_data['total']}: T6 exposes single-chunk limit even though Top-3 surfaced both sources.",
            "narration": (
                "In T5 through T8: out-of-corpus T5 and GPU distractor T7 abstain correctly. "
                "T6 asks a multi-document question spanning FastAPI and 3.3 volts. "
                "Top-3 surfaced both files, but single-chunk extraction cannot synthesize both, so T6 honestly fails—giving 7 of 8. "
                "T8 verifies store error recovery, blank validation, and the action gate. "
                "Our threshold sweep confirms 0.40 beats 0.30, which fails T7, and 0.50, which drops T3."
            ),
            "frames": [
                lambda p: render_frame(
                    5,
                    "Automated Evaluation Suite — Part 2 (T5–T8 & Sweep)",
                    "Honest Failure Analysis (T6), Resilience (T8) & Threshold Sweep",
                    f"""
                    <div class="terminal">
                      <div class="term-bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span>PowerShell — --run-tests (T6–T8)</span></div>
                      <pre class="term-body compact">{colorize_terminal(eval_part2)}</pre>
                    </div>
                    """,
                    "Verbatim T6 honest FAIL, T7 distractor PASS, and T8 store-failure & safety-gate PASS (7/8).",
                    p,
                ),
                lambda p: render_frame(
                    5,
                    "Automated Evaluation Suite — Part 2 (T5–T8 & Sweep)",
                    "Threshold Sensitivity Sweep (Observed Runs: 0.30 vs 0.40 vs 0.50)",
                    f"""
                    <table class="tbl">
                      <thead>
                        <tr><th>Threshold</th><th>Score</th><th>T3 Paraphrase (0.454)</th><th>T6 Multi-Doc (0.363)</th><th>T7 Distractor (0.351)</th><th>Empirical Trade-Off</th></tr>
                      </thead>
                      <tbody>
                        {''.join(sweep_html_rows)}
                      </tbody>
                    </table>
                    <div class="card" style="margin-top:16px;">
                      <h2>Key Empirical Takeaway for Round 2</h2>
                      <ul>
                        <li><strong>Why 0.40 Wins in Round 1:</strong> Maximizes pass rate (<code>7/8</code>) by keeping semantic paraphrase T3 while blocking near-topic distractor T7.</li>
                        <li><strong>Why T6 Failed &amp; Next Fix:</strong> Top-3 already retrieved both <code>hardware_notes.txt</code> (#2) and <code>architecture.md</code> (#3); adding local LLM synthesis in Round 2 resolves T6 directly.</li>
                      </ul>
                    </div>
                    """,
                    "Threshold sensitivity sweep justifies 0.40 and pinpoints the exact Round 2 synthesis fix.",
                    p,
                ),
            ],
        },
        {
            "idx": 6,
            "tag": "Round 2 Roadmap & Public Artifacts",
            "title": "Next Steps for Round 2 & Verifiable Repository Links",
            "caption": "All code, sample corpus, evaluation JSON, team log, and submission PDF are public on GitHub.",
            "narration": (
                "For Round 2, I will connect a local Ollama LLM to synthesize across Top 3 chunks and solve T6, "
                "add hybrid BM25 retrieval via Kotaemon, expand to 15 benchmark questions, and expose a FastAPI interface. "
                "All code, logs, and the PDF are public on GitHub at serhatvs slash JARVIS RAG. Thank you."
            ),
            "frames": [
                lambda p: render_frame(
                    6,
                    "Round 2 Roadmap & Public Artifacts",
                    "Next Steps for Round 2 & Verifiable Repository Links",
                    """
                    <div class="grid-2">
                      <div class="card">
                        <h2>Round 2 Build Targets</h2>
                        <ul>
                          <li><strong>Local LLM Synthesis (Ollama):</strong> Grounded answers across Top-3 passages with inline citations (fixes T6).</li>
                          <li><strong>Hybrid Retrieval &amp; Reranking:</strong> Dense + BM25 via <code>Cinnamon/kotaemon</code> modules.</li>
                          <li><strong>15-Question Benchmark:</strong> &ge;80% Top-3 relevance, &ge;8/10 grounded quality, 5/5 safe refusals.</li>
                          <li><strong>JARVIS Interface:</strong> Structured JSON FastAPI endpoint with read-only human approval metadata.</li>
                        </ul>
                      </div>
                      <div class="card">
                        <h2>Public Round 1 Evidence</h2>
                        <ul>
                          <li><strong>Repository:</strong> <code>github.com/serhatvs/JARVIS-RAG</code></li>
                          <li><strong>Prototype:</strong> <code>rag_prototype.py</code> (Top-3 + 8 tests)</li>
                          <li><strong>Team Log:</strong> <code>round1/TEAM_LOG.md</code></li>
                          <li><strong>Eval Data:</strong> <code>round1/eval_results.json</code> &amp; <code>round1/EVALUATION_RESULTS.md</code></li>
                          <li><strong>Submission PDF:</strong> <code>round1/SGN210_Round1_JARVIS_Knowledge_Engine.pdf</code></li>
                        </ul>
                      </div>
                    </div>
                    """,
                    "Round 2 roadmap and public GitHub deliverables — Serhat Yavuz (2411011053).",
                    p,
                )
            ],
        },
    ]
    return scenes


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_vid_") as tmp_str:
        work_dir = Path(tmp_str)
        scenes = build_scenes(work_dir)

        # Try +0% natural pace first; if total duration > 178s, use +8%
        chosen_rate = "+0%"
        audio_durations: list[float] = []
        for rate_try in ("+0%", "+8%"):
            audio_durations = []
            for s in scenes:
                audio_path = work_dir / f"scene_{s['idx']}.mp3"
                dur = synthesize_audio(s["narration"], audio_path, rate=rate_try)
                audio_durations.append(dur)
            total_est = sum(d + 0.55 for d in audio_durations)
            print(f"Edge TTS ({NEURAL_VOICE}) rate={rate_try}: speech={sum(audio_durations):.2f}s, padded={total_est:.2f}s")
            chosen_rate = rate_try
            if total_est <= 178.0:
                break

        scene_mp4s: list[Path] = []
        for s, speech_dur in zip(scenes, audio_durations):
            scene_dur = speech_dur + 0.55
            frame_builders = s["frames"]
            frames_with_dur: list[tuple[Path, float]] = []
            if len(frame_builders) == 1:
                png = work_dir / f"scene_{s['idx']}_f0.png"
                frame_builders[0](png)
                frames_with_dur.append((png, scene_dur))
            else:
                first_dur = max(3.5, round(scene_dur * 0.38, 2))
                second_dur = max(3.0, round(scene_dur - first_dur, 2))
                png0 = work_dir / f"scene_{s['idx']}_f0.png"
                png1 = work_dir / f"scene_{s['idx']}_f1.png"
                frame_builders[0](png0)
                frame_builders[1](png1)
                frames_with_dur.append((png0, first_dur))
                frames_with_dur.append((png1, second_dur))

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
