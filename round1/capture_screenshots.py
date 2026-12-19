"""Run rag_prototype.py locally and render verbatim terminal screenshots via headless Chrome."""

from __future__ import annotations

import html
import os
import re
import subprocess
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON_EXE = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
OUT_DIR = REPO_ROOT / "round1" / "screenshots"

FORBIDDEN_PATTERNS = [
    re.compile(r"C:\\Users\\", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{16,}"),
]


def run_cmd(args: list[str]) -> str:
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
            raise RuntimeError(f"Sensitive pattern {pat.pattern!r} detected in command output!")
    return output


def colorize_line(line: str) -> str:
    escaped = html.escape(line)
    if line.startswith("$ "):
        return f'<span class="cmd">{escaped}</span>'
    if "[PASS]" in line or "Validation: PASS" in line or "gate: PASS" in line or "validation: PASS" in line:
        escaped = escaped.replace("[PASS]", '<span class="pass">[PASS]</span>')
        escaped = escaped.replace(": PASS", ': <span class="pass">PASS</span>')
        return escaped
    if "[FAIL" in line:
        idx = escaped.find("[FAIL")
        return escaped[:idx] + f'<span class="fail">{escaped[idx:]}</span>'
    if line.startswith("Status: FOUND"):
        return f'Status: <span class="pass">{html.escape(line[8:])}</span>'
    if line.startswith("Status: ABSTAIN"):
        return f'Status: <span class="warn">{html.escape(line[8:])}</span>'
    if line.startswith("Status: STORE_ERROR"):
        return f'Status: <span class="info">{html.escape(line[8:])}</span>'
    if line.startswith("Safety Gate:"):
        return f'<span class="warn">{escaped}</span>'
    if re.match(r"^T[1-8]\s+-", line):
        return f'<span class="hdr">{escaped}</span>'
    if line.startswith("Test summary:"):
        return f'<span class="hdr">{escaped}</span>'
    return escaped


def render_terminal_png(title: str, body_text: str, out_path: Path, width: int = 1120) -> None:
    lines = body_text.splitlines()
    rendered_lines = "\n".join(colorize_line(line) for line in lines)
    # Estimate height cleanly based on line count (13px font * 1.48 line-height + padding)
    height = max(460, int(len(lines) * 19.5 + 110))

    doc = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    background: #0d1117;
    font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
  }}
  .window {{
    width: {width}px;
    background: #0f172a;
    color: #e2e8f0;
    border: 1px solid #334155;
  }}
  .titlebar {{
    background: #1e293b;
    padding: 10px 16px;
    display: flex;
    align-items: center;
    gap: 8px;
    border-bottom: 1px solid #334155;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
    color: #cbd5e1;
  }}
  .dot {{ width: 11px; height: 11px; border-radius: 50%; display: inline-block; }}
  .r {{ background: #ef4444; }}
  .y {{ background: #f59e0b; }}
  .g {{ background: #22c55e; }}
  .title {{ margin-left: 8px; font-weight: 600; }}
  pre {{
    margin: 0;
    padding: 16px 20px 22px 20px;
    font-size: 13px;
    line-height: 1.46;
    white-space: pre-wrap;
    word-break: break-word;
  }}
  .cmd {{ color: #38bdf8; font-weight: 700; }}
  .hdr {{ color: #93c5fd; font-weight: 700; }}
  .pass {{ color: #4ade80; font-weight: 700; }}
  .fail {{ color: #f87171; font-weight: 700; }}
  .warn {{ color: #fbbf24; font-weight: 700; }}
  .info {{ color: #c084fc; font-weight: 700; }}
</style>
</head>
<body>
  <div class="window">
    <div class="titlebar">
      <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
      <span class="title">{html.escape(title)}</span>
    </div>
    <pre>{rendered_lines}</pre>
  </div>
</body>
</html>
"""
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(doc)
        tmp_path = Path(tmp.name)

    try:
        proc = subprocess.run(
            [
                str(CHROME_EXE),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--window-size={width},{height}",
                f"--screenshot={out_path}",
                tmp_path.as_uri(),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not out_path.exists():
            raise RuntimeError(f"Chrome screenshot failed for {out_path.name}: {proc.stderr}")
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Screenshot 1: Live queries (FOUND + ABSTAIN + Simulated Action Safety Gate)
    q1 = run_cmd(["--question", "Which local database does the application use?", "--top-k", "3"])
    q2 = run_cmd(["--question", "What is the application's monthly operating cost?", "--top-k", "3"])
    q3 = run_cmd(["--question", "Restart the FastAPI backend service", "--top-k", "3"])

    s1_body = "\n".join([
        "$ python rag_prototype.py --question \"Which local database does the application use?\" --top-k 3",
        q1,
        "",
        "$ python rag_prototype.py --question \"What is the application's monthly operating cost?\" --top-k 3",
        q2,
        "",
        "$ python rag_prototype.py --question \"Restart the FastAPI backend service\" --top-k 3",
        q3,
    ])
    render_terminal_png(
        "JARVIS-RAG — Live Queries (Top-3 Retrieval, Safe Refusal & Simulated Action Gate)",
        s1_body,
        OUT_DIR / "01_live_queries.png",
    )

    # Screenshots 2 & 3: Full 8-case evaluation suite split cleanly at T5
    eval_out = run_cmd(["--run-tests", "--top-k", "3", "--threshold", "0.40"])
    marker = "\nT5 - Out-of-corpus refusal"
    idx = eval_out.find(marker)
    if idx == -1:
        raise RuntimeError("Could not locate T5 marker in --run-tests output.")

    part_a = "$ python rag_prototype.py --run-tests --top-k 3 --threshold 0.40\n" + eval_out[:idx].strip()
    part_b = "$ python rag_prototype.py --run-tests --top-k 3 --threshold 0.40  # (continued: T5-T8 & summary)\n" + eval_out[idx + 1:].strip()

    render_terminal_png(
        "JARVIS-RAG — Evaluation Suite Output (Part 1: Normal Retrieval T1–T4)",
        part_a,
        OUT_DIR / "02_eval_tests_T1_T4.png",
    )
    render_terminal_png(
        "JARVIS-RAG — Evaluation Suite Output (Part 2: Edge, Honest Failure T6, & Resilience T5–T8)",
        part_b,
        OUT_DIR / "03_eval_tests_T5_T8.png",
    )
    print("Generated 3 screenshots in round1/screenshots/")


if __name__ == "__main__":
    main()
