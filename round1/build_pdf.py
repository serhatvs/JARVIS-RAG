"""Compile the Round 1 submission PDF from real evaluation data and screenshots."""

from __future__ import annotations

import argparse
import base64
import html
import json
import subprocess
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
ROUND1_DIR = REPO_ROOT / "round1"
EVAL_JSON = ROUND1_DIR / "eval_results.json"
SWEEP_JSON = ROUND1_DIR / "threshold_sensitivity.json"
SCREENSHOTS_DIR = ROUND1_DIR / "screenshots"
DEFAULT_PDF = ROUND1_DIR / "SGN210_Round1_JARVIS_Knowledge_Engine.pdf"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

REPO_URL = "https://github.com/serhatvs/JARVIS-RAG"
PROTOTYPE_URL = f"{REPO_URL}/blob/main/rag_prototype.py"
TEAM_LOG_URL = f"{REPO_URL}/blob/main/round1/TEAM_LOG.md"
COMMITS_URL = f"{REPO_URL}/commits/main"

CONTRIBUTION_STATEMENT = (
    "I, Serhat Yavuz (Student ID: 2411011053), completed all Round 1 deliverables for "
    "JARVIS Knowledge Engine under instructor-approved solo execution. I selected "
    "Cinnamon/kotaemon as the open-source reference baseline, defined the five-stage RAG "
    "architecture, and authored the Round 1 documentation, team charter, dated project log, "
    "and AI-use record. With AI coding assistance, I generated and then independently "
    "reviewed, ran, and refined rag_prototype.py, requirements.txt, and the six synthetic "
    "and public-reference documents in sample_docs/. I expanded the prototype to Top-3 "
    "retrieval, relative-path sanitization, and a simulated human-approval safety gate, "
    "and executed the 8-case evaluation suite and threshold sweeps (0.30, 0.40, 0.50), "
    "including reporting the multi-document T6 failure honestly. Traceable evidence "
    "appears in git commits b5e41e6b and 78856b31, round1/TEAM_LOG.md, and "
    "round1/eval_results.json."
)


def img_data_uri(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def build_html(video_url: str | None) -> str:
    eval_data = json.loads(EVAL_JSON.read_text(encoding="utf-8"))
    sweep_data = json.loads(SWEEP_JSON.read_text(encoding="utf-8"))

    word_count = len(CONTRIBUTION_STATEMENT.split())
    if not 100 <= word_count <= 150:
        raise AssertionError(
            f"Contribution statement word count must be 100-150; got {word_count}"
        )

    s1_uri = img_data_uri(SCREENSHOTS_DIR / "01_live_queries.png")
    s2_uri = img_data_uri(SCREENSHOTS_DIR / "02_eval_tests_T1_T4.png")
    s3_uri = img_data_uri(SCREENSHOTS_DIR / "03_eval_tests_T5_T8.png")

    eval_rows = []
    for r in eval_data["results"]:
        score_str = f"{r['score']:.3f}" if r["score"] is not None else "N/A"
        src_str = html.escape(r["top_source"] or "none")
        badge_cls = "badge-pass" if r["passed"] else "badge-fail"
        badge_txt = "PASS" if r["passed"] else "FAIL"
        detail = r["outcome"]
        if detail == "PASS":
            detail = ""
        elif detail.startswith("FAIL "):
            detail = detail[5:]
        detail_html = f'<br><span class="muted">{html.escape(detail)}</span>' if detail else ""
        eval_rows.append(
            f"""
            <tr>
              <td><strong>{html.escape(r['id'])}</strong><br><span class="muted">{html.escape(r['category'])}</span></td>
              <td>{html.escape(r['input'])}</td>
              <td>{html.escape(r['expected'])}</td>
              <td><code>{html.escape(r['status'])}</code> ({score_str})<br><span class="muted">{src_str}</span></td>
              <td><span class="{badge_cls}">{badge_txt}</span>{detail_html}</td>
            </tr>
            """
        )
    eval_rows_html = "\n".join(eval_rows)

    sweep_rows = []
    notes = {
        0.3: "Too permissive: T7 near-topic distractor (0.351) passes threshold as a false positive.",
        0.4: "Default balance: preserves paraphrase T3 (0.454) while rejecting T5 (0.288) &amp; T7 (0.351).",
        0.5: "Too strict: rejects valid semantic paraphrase T3 (0.454 &lt; 0.50).",
    }
    for row in sweep_data:
        thr = float(row["threshold"])
        o = row["outcomes"]
        cells = []
        for tid in ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8"]:
            item = o[tid]
            cls = "ok-txt" if item["passed"] else "fail-txt"
            lbl = "PASS" if item["passed"] else "FAIL"
            cells.append(f'<td class="{cls}">{lbl}<br><span class="muted">{item["status"]}</span></td>')
        sweep_rows.append(
            f"""
            <tr>
              <td><strong>{thr:.2f}</strong></td>
              <td><strong>{row['passed']}/{row['total']}</strong></td>
              {''.join(cells)}
              <td>{notes.get(round(thr, 2), '')}</td>
            </tr>
            """
        )
    sweep_rows_html = "\n".join(sweep_rows)

    if video_url:
        release_url = f"{REPO_URL}/releases/tag/round1-walkthrough"
        video_block = f"""
        <div class="callout-info">
          <strong>3-Minute Walkthrough Video (Public, No Access Request Required — 2m45s, 1280&times;720 MP4):</strong><br>
          <strong>Direct MP4 Download / Stream:</strong> <a href="{html.escape(video_url)}">{html.escape(video_url)}</a><br>
          <strong>GitHub Release Page:</strong> <a href="{html.escape(release_url)}">{html.escape(release_url)}</a>
        </div>
        """
    else:
        video_block = """
        <div class="callout-warn">
          <strong>[INSERT UNLISTED 3-MINUTE VIDEO LINK BEFORE UPLOADING]</strong><br>
          Record following <code>round1/WALKTHROUGH_SCRIPT.md</code>, upload as an unlisted YouTube or Google Drive link (viewable without access request), and regenerate this PDF via:<br>
          <code>.\\.venv\\Scripts\\python.exe round1/build_pdf.py --video-url "https://YOUR_UNLISTED_LINK"</code>
        </div>
        """

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>SGN210 Term Project Round 1 — JARVIS Knowledge Engine</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 14mm 15mm 15mm 15mm;
    @bottom-left {{
      content: "SGN210 Term Project (Round 1) — JARVIS Knowledge Engine";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #64748b;
    }}
    @bottom-right {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 8pt;
      color: #64748b;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9.2pt;
    line-height: 1.38;
    color: #1e293b;
    margin: 0;
  }}
  .doc-banner {{
    border-bottom: 2.5px solid #1b365d;
    padding-bottom: 6px;
    margin-bottom: 10px;
  }}
  .doc-kicker {{
    font-size: 8.5pt;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: #2563eb;
    text-transform: uppercase;
  }}
  h1 {{
    font-size: 16pt;
    color: #1b365d;
    margin: 2px 0 4px 0;
    line-height: 1.15;
  }}
  .meta-line {{
    font-size: 8.6pt;
    color: #475569;
  }}
  h2 {{
    font-size: 11.8pt;
    color: #1b365d;
    border-bottom: 1.5px solid #cbd5e1;
    padding-bottom: 3px;
    margin: 12px 0 6px 0;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 9.8pt;
    color: #1e3a8a;
    margin: 8px 0 3px 0;
    page-break-after: avoid;
  }}
  p {{ margin: 0 0 5px 0; }}
  ul, ol {{ margin: 2px 0 6px 18px; padding: 0; }}
  li {{ margin-bottom: 2px; }}
  a {{ color: #1d4ed8; text-decoration: none; word-break: break-all; }}
  code {{
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 8.3pt;
    background: #f1f5f9;
    padding: 1px 3px;
    border-radius: 3px;
  }}
  pre.cmd-box {{
    background: #0f172a;
    color: #e2e8f0;
    padding: 7px 10px;
    border-radius: 4px;
    font-family: "Cascadia Code", Consolas, monospace;
    font-size: 8pt;
    line-height: 1.35;
    margin: 4px 0 8px 0;
    white-space: pre-wrap;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 5px 0 8px 0;
    font-size: 8.2pt;
    line-height: 1.3;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 4px 6px;
    vertical-align: top;
    text-align: left;
  }}
  th {{
    background: #1b365d;
    color: #ffffff;
    font-weight: 600;
  }}
  th code {{
    background: rgba(255, 255, 255, 0.16);
    color: #ffffff;
  }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  .brief-page {{ page-break-after: always; }}
  .last-page {{ page-break-before: always; }}
  .section-break {{ margin-top: 12px; }}
  .callout-info {{
    background: #eff6ff;
    border-left: 3.5px solid #1d4ed8;
    padding: 6px 9px;
    margin: 5px 0 7px 0;
    font-size: 8.6pt;
  }}
  .callout-warn {{
    background: #fffbeb;
    border: 1.5px solid #d97706;
    border-left: 5px solid #d97706;
    padding: 8px 10px;
    margin: 6px 0 8px 0;
    font-size: 8.8pt;
    color: #78350f;
  }}
  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }}
  .box {{
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    padding: 6px 8px;
    border-radius: 3px;
  }}
  .figure {{
    margin: 6px 0 10px 0;
    page-break-inside: avoid;
    border: 1px solid #cbd5e1;
    padding: 5px;
    background: #ffffff;
  }}
  .figure img {{
    width: 100%;
    height: auto;
    display: block;
  }}
  .caption {{
    font-size: 8.1pt;
    color: #475569;
    margin-top: 4px;
  }}
  .badge-pass {{
    display: inline-block;
    background: #dcfce7;
    color: #166534;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 7.8pt;
  }}
  .badge-fail {{
    display: inline-block;
    background: #fee2e2;
    color: #991b1b;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 7.8pt;
  }}
  .ok-txt {{ color: #166534; font-weight: 600; }}
  .fail-txt {{ color: #991b1b; font-weight: 700; }}
  .muted {{ color: #64748b; font-size: 7.6pt; }}
  .contrib-card {{
    border: 1.5px solid #1b365d;
    background: #f8fafc;
    padding: 14px 16px;
    border-radius: 4px;
    margin-top: 10px;
  }}
  .contrib-text {{
    font-size: 10pt;
    line-height: 1.55;
    margin-top: 8px;
  }}
</style>
</head>
<body>

<!-- ===================== SECTION 1: TWO-PAGE BRIEF ===================== -->
<div class="brief-page">
  <div class="doc-banner">
    <div class="doc-kicker">SGN210 Term Project — Round 1 Submission</div>
    <h1>JARVIS Knowledge Engine: A Retrieval-Augmented Knowledge System</h1>
    <div class="meta-line">
      <strong>Student:</strong> Serhat Yavuz (ID: 2411011053) &bull;
      <strong>Program:</strong> Computer Engineering &bull;
      <strong>Execution:</strong> Solo (proposal &ldquo;go&rdquo; &amp; solo work approved) &bull;
      <strong>Repo:</strong> <a href="{REPO_URL}">{REPO_URL}</a><br>
      <strong>PDF Structure (9 Pages):</strong> Pages 1&ndash;2 = Two-Page Brief; Pages 3&ndash;8 = Prototype (3 Figures), Evidence, Data/Model Plan, Evaluation, Charter/Log, AI Record &amp; Walkthrough; Page 9 = Last-Page Contribution Statement.
    </div>
  </div>

  <h2>1. Two-Page Brief</h2>

  <h3>1.1 Problem, Primary User, and Supported Decision</h3>
  <p>
    <strong>Who &amp; Current Workflow:</strong> The primary user is a developer or technical user interacting with the JARVIS personal AI assistant who needs accurate, verifiable answers from previously documented technical notes, system specifications, and reference guides. Today, querying a standalone Large Language Model (LLM) forces the user either to manually search across scattered markdown/text files and copy-paste snippets into prompts, or to rely on the LLM&rsquo;s parametric memory&mdash;which cannot inspect private/local project specs, goes stale, and may fabricate plausible-sounding answers without citations.
  </p>
  <p>
    <strong>Supported Decision/Task:</strong> JARVIS Knowledge Engine supports <em>evidence-grounded technical lookup and troubleshooting</em>. Before acting on an answer (such as checking a database engine, hardware voltage limit, or Linux service command), the user receives the supporting excerpt, exact file and chunk identifier, cosine similarity score, or an explicit refusal when the corpus lacks sufficient evidence.
  </p>

  <h3>1.2 Why It Matters in Computer Engineering</h3>
  <p>
    Modern AI-enabled software systems rely on reliable information retrieval alongside language generation. Designing a modular Retrieval-Augmented Generation (RAG) subsystem develops core Computer Engineering competencies: text normalization and chunking, dense vector representations via Sentence-BERT embeddings, persistent vector indexing (ChromaDB with HNSW cosine space), similarity thresholding to control precision-recall trade-offs, provenance tracking, and safe failure/abstention boundaries when external stores or evidence are missing.
  </p>

  <h3>1.3 How the System Works: AI Role vs. Human Role</h3>
  <p>
    The planned full architecture spans five modular stages: (1) Knowledge Ingestion &amp; Chunking, (2) Local Embedding Generation, (3) Persistent Vector Indexing &amp; Retrieval, (4) Ranked Context Assembly with Source Metadata, and (5) Grounded Generation with Citations. Responsibilities are strictly divided between automated AI components and human oversight:
  </p>
  <div class="two-col">
    <div class="box">
      <strong>What the AI / Automated System Does</strong>
      <ul>
        <li>Splits UTF-8 <code>.txt</code>/<code>.md</code> files into paragraph-aware chunks (&le;500 chars) with stable IDs.</li>
        <li>Computes normalized 384-d embeddings locally using <code>all-MiniLM-L6-v2</code> on CPU.</li>
        <li>Retrieves Top-3 ranked candidate passages from ChromaDB via cosine similarity.</li>
        <li>Enforces the abstention gate (refuses with <code>ABSTAIN</code> if Top-1 score &lt; 0.40) and catches store exceptions (<code>STORE_ERROR</code>).</li>
        <li><em>Round 2:</em> Synthesizes concise answers grounded strictly in verified Top-3 chunks via a local LLM.</li>
      </ul>
    </div>
    <div class="box">
      <strong>What the Human Does (Control &amp; Safety)</strong>
      <ul>
        <li>Curates and inspects all indexed documents before ingestion to guarantee zero personal or sensitive data.</li>
        <li>Sets and calibrates the similarity threshold (0.40) and evaluates retrieval vs. refusal accuracy.</li>
        <li>Verifies returned excerpts and chunk citations against source documents before trusting answers.</li>
        <li><strong>Human Approval Gate:</strong> All operational or consequential requests (e.g., &ldquo;Restart the FastAPI backend service&rdquo;) trigger a read-only simulated notice requiring explicit human approval; no real-world actions execute.</li>
      </ul>
    </div>
  </div>

  <div style="page-break-before: always;"></div>

  <h3>1.4 What We Have Built So Far (Round 1)</h3>
  <p>
    The repository builds upon <a href="https://github.com/Cinnamon/kotaemon"><code>Cinnamon/kotaemon</code></a> as an open-source reference baseline for planned Round 2 UI/pipeline integration, while Round 1 delivers a clean, standalone, working <strong>extractive RAG baseline</strong> (<code>rag_prototype.py</code>) verified over a 6-document, 23-chunk local corpus (<code>sample_docs/</code>). Rather than hiding incomplete features behind an LLM wrapper, Round 1 isolates and validates the retrieval, citation, abstention, and resilience layers:
  </p>
  <ul>
    <li><strong>Implemented &amp; Running:</strong> Paragraph-aware chunker, local CPU <code>all-MiniLM-L6-v2</code> embedder, persistent ChromaDB cosine index, Top-3 ranked candidate retrieval (<code>--top-k 3</code>), cosine abstention gate (<code>--threshold 0.40</code>), blank-input validation, simulated store-unavailability resilience (<code>FailingCollection</code>), read-only action safety gate, and an automated 8-case test runner with JSON export (<code>7/8</code> passing at threshold <code>0.40</code>, with multi-document synthesis failure <code>T6</code> reported transparently).</li>
    <li><strong>Key Round 1 Finding:</strong> Threshold sensitivity testing across <code>0.30</code>, <code>0.40</code>, and <code>0.50</code> demonstrated why <code>0.40</code> is the best extractive operating point, and proved that while Top-3 retrieval surfaces cross-document facts (<code>T6</code>), an extractive baseline cannot synthesize across chunks without an LLM step.</li>
  </ul>

  <h3>1.5 Five-Stage Architecture Status &amp; Round 2 Build Plan</h3>
  <table>
    <thead>
      <tr><th style="width:24%;">Pipeline Stage</th><th style="width:38%;">Built in Round 1 (Current)</th><th style="width:38%;">Planned for Round 2</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>1. Knowledge Ingestion</strong></td><td>UTF-8 <code>.txt</code>/<code>.md</code> loader; &le;500-char paragraph chunker; deterministic IDs across 23 chunks.</td><td>Larger public Linux/AI docs corpus &amp; automated pre-index PII/privacy check.</td></tr>
      <tr><td><strong>2. Embedding Generation</strong></td><td>Local CPU <code>all-MiniLM-L6-v2</code> (384-d normalized vectors; zero API keys).</td><td>Keep local free embeddings; benchmark chunk size/overlap settings.</td></tr>
      <tr><td><strong>3. Vector Indexing &amp; Retrieval</strong></td><td>Persistent ChromaDB cosine index; Top-3 ranked retrieval (<code>--top-k 3</code>).</td><td>Add hybrid lexical (BM25) + dense retrieval and reranking via Kotaemon baseline.</td></tr>
      <tr><td><strong>4. Context &amp; Safety Gate</strong></td><td>Top-3 metadata preservation; <code>ABSTAIN</code> &lt; 0.40; <code>STORE_ERROR</code> catch; read-only action gate.</td><td>Multi-chunk context packing and tuned abstention calibration.</td></tr>
      <tr><td><strong>5. Grounded Generation &amp; API</strong></td><td>Extractive Top-1 passage + exact chunk citation (explains T6 limitation).</td><td>Local Ollama LLM synthesis over Top-3 chunks, 15-question benchmark, &amp; FastAPI JARVIS interface.</td></tr>
    </tbody>
  </table>
  <ul>
    <li><strong>Round 2 Success Targets (from Proposal):</strong> &ge;80% Top-3 retrieval relevance, &ge;8/10 technically grounded answers on answerable queries, and 5/5 safe refusals on unanswerable queries.</li>
  </ul>
</div>

<!-- ===================== SECTION 2: EARLY PROTOTYPE ===================== -->
<h2>2. Early Prototype</h2>
<p>
  <strong>Public Repository:</strong> <a href="{REPO_URL}">{REPO_URL}</a><br>
  <strong>Runnable Prototype Script:</strong> <a href="{PROTOTYPE_URL}">{PROTOTYPE_URL}</a><br>
  <strong>Baseline Note:</strong> The repository retains <code>Cinnamon/kotaemon</code> as an open-source reference baseline (documented in <code>KOTAEMON_UPSTREAM_README.md</code>). All Round 1 runnable code, synthetic/public docs, and evaluation artifacts are original student deliverables in <code>rag_prototype.py</code>, <code>requirements.txt</code>, <code>sample_docs/</code>, and <code>round1/</code>.
</p>
<pre class="cmd-box">python -m venv .venv &amp;&amp; .\\.venv\\Scripts\\Activate.ps1 &amp;&amp; pip install -r requirements.txt
python rag_prototype.py --question "Which local database does the application use?" --top-k 3
python rag_prototype.py --run-tests --top-k 3 --threshold 0.40 --eval-json round1/eval_results.json</pre>

<div class="figure">
  <img src="{s1_uri}" alt="Live query execution screenshot">
  <div class="caption"><strong>Figure 1:</strong> Verbatim execution on three standalone queries: (a) direct factual lookup returning <code>FOUND</code> (score 0.746) with Top-3 candidates and citation, (b) out-of-corpus refusal returning <code>ABSTAIN</code> (score 0.288 &lt; 0.40), and (c) operational command query triggering the read-only <code>Safety Gate</code> human-approval notice.</div>
</div>

<div class="figure">
  <img src="{s2_uri}" alt="Evaluation suite part 1 screenshot">
  <div class="caption"><strong>Figure 2:</strong> Verbatim <code>--run-tests</code> output showing normal retrieval checks T1&ndash;T4 (all passing with exact file/chunk citations and Top-3 candidate scores).</div>
</div>

<div class="figure">
  <img src="{s3_uri}" alt="Evaluation suite part 2 screenshot">
  <div class="caption"><strong>Figure 3:</strong> Verbatim <code>--run-tests</code> output showing T5 (out-of-corpus refusal, PASS), T6 (multi-document synthesis, honest FAIL despite both sources appearing in Top-3), T7 (near-topic distractor refusal, PASS), and T8 (store error, blank validation, and action gate, PASS), summarizing <code>7/8 passed</code>.</div>
</div>

<!-- ===================== SECTION 3: EVIDENCE APPENDIX ===================== -->
<h2 class="section-break">3. Evidence Appendix</h2>
<p>The problem framing, architecture, embedding selection, hallucination safeguards, and evaluation metrics are grounded in five primary academic and official technical sources (all links verified publicly accessible):</p>
<table>
  <thead>
    <tr><th style="width:23%;">Source</th><th style="width:32%;">Verified Link</th><th style="width:45%;">How It Supports This Project</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Lewis et al. (2020)</strong><br><em>Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks</em></td>
      <td><a href="https://arxiv.org/abs/2005.11401">https://arxiv.org/abs/2005.11401</a></td>
      <td>Establishes coupling parametric language models with non-parametric dense vector indices to reduce hallucination, support dynamic updates, and preserve provenance.</td>
    </tr>
    <tr>
      <td><strong>Reimers &amp; Gurevych (2019)</strong><br><em>Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks</em></td>
      <td><a href="https://arxiv.org/abs/1908.10084">https://arxiv.org/abs/1908.10084</a></td>
      <td>Justifies siamese sentence embeddings and cosine similarity search (implemented via <code>sentence-transformers</code> and <code>all-MiniLM-L6-v2</code>) for fast local CPU semantic retrieval.</td>
    </tr>
    <tr>
      <td><strong>Gao et al. (2023)</strong><br><em>Retrieval-Augmented Generation for Large Language Models: A Survey</em></td>
      <td><a href="https://arxiv.org/abs/2312.10997">https://arxiv.org/abs/2312.10997</a></td>
      <td>Frames the Naive &rarr; Advanced &rarr; Modular RAG evolution and defines separate evaluation of retrieval quality vs. generation faithfulness, shaping our Round 1 &rarr; Round 2 roadmap.</td>
    </tr>
    <tr>
      <td><strong>Ji et al. (2023)</strong><br><em>Survey of Hallucination in Natural Language Generation</em> (ACM Computing Surveys)</td>
      <td><a href="https://arxiv.org/abs/2202.03629">https://arxiv.org/abs/2202.03629</a></td>
      <td>Defines intrinsic vs. extrinsic hallucinations, motivating our Round 1 extractive grounding, explicit chunk citations, and threshold-based abstention gate.</td>
    </tr>
    <tr>
      <td><strong>Model &amp; Vector Store Docs</strong><br>MiniLM Card, ChromaDB Docs, &amp; Kotaemon Baseline</td>
      <td>
        <a href="https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2">MiniLM-L6-v2 Model Card</a><br>
        <a href="https://docs.trychroma.com/docs/overview/introduction">ChromaDB Documentation</a><br>
        <a href="https://github.com/Cinnamon/kotaemon">Cinnamon/kotaemon</a>
      </td>
      <td>Documents 384-d cosine embedding characteristics, persistent local HNSW vector indexing in ChromaDB, and the open-source baseline architecture for Round 2 UI/hybrid integration.</td>
    </tr>
  </tbody>
</table>

<!-- ===================== SECTION 4: DATA / TOOL / MODEL PLAN ===================== -->
<h2>4. Data / Tool / Model Plan</h2>
<h3>4.1 Knowledge Corpus &amp; Synthetic Data Creation (23 Chunks across 6 Files)</h3>
<table>
  <thead>
    <tr><th style="width:24%;">Document (<code>sample_docs/</code>)</th><th style="width:16%;">Origin / Type</th><th style="width:60%;">How Created &amp; Evaluation Purpose</th></tr>
  </thead>
  <tbody>
    <tr><td><code>architecture.md</code></td><td>Synthetic</td><td>Author-created with AI drafting assistance; specifies fictional FastAPI + SQLite backend, 5-stage RAG pipeline, and read-only safety rule (tested in T1, T6).</td></tr>
    <tr><td><code>hardware_notes.txt</code></td><td>Synthetic</td><td>Author-created with AI drafting assistance; specifies fictional 3.3V low-power edge hardware and CPU-only RAG constraint (tested in T3 paraphrase, T6).</td></tr>
    <tr><td><code>schedule.txt</code></td><td>Synthetic</td><td>Author-created with AI drafting assistance; stores synthetic 20 Dec milestone and Round 1/Round 2 schedule notes (tested in T2).</td></tr>
    <tr><td><code>jarvis_modules.md</code></td><td>Synthetic</td><td>Author-created specifications of Ingestion, Vector Index, Abstention Gate, Planned Generator, and Simulated Action Approval Gate.</td></tr>
    <tr><td><code>linux_cli_reference.md</code></td><td>Public Reference</td><td>Concise technical notes summarized from public Linux manual pages (<code>man7.org/linux/man-pages</code>) covering <code>systemctl</code>, <code>journalctl</code>, <code>grep</code>, and <code>chmod</code> (tested in T4).</td></tr>
    <tr><td><code>rag_concepts_reference.md</code></td><td>Public Reference</td><td>Concise summary notes from Lewis et al. (2020), Reimers &amp; Gurevych (2019), and Ji et al. (2023) for semantic domain coverage.</td></tr>
  </tbody>
</table>
<p><strong>Privacy &amp; Compliance Confirmation:</strong> Strictly zero personal, confidential, or identifiable user data, private messages, API keys, or tokens are stored in <code>sample_docs/</code>, prompts, screenshots, or the Git repository.</p>

<h3>4.2 Tools, Models, and Rationale (100% Free &amp; Local)</h3>
<table>
  <thead>
    <tr><th style="width:24%;">Component</th><th style="width:22%;">Selection &amp; Version</th><th style="width:54%;">Rationale &amp; Cost Status</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Runtime</strong></td><td>Python <code>3.12.10</code></td><td>Standard ecosystem for RAG, ChromaDB, and Sentence-Transformers; reproducible via <code>requirements.txt</code> (Free).</td></tr>
    <tr><td><strong>Embedding Model</strong></td><td><code>all-MiniLM-L6-v2</code> (<code>sentence-transformers 5.7.0</code>)</td><td>Lightweight 384-d Sentence-BERT model running fast on local CPU with zero API fees or external data leakage (Free).</td></tr>
    <tr><td><strong>Vector Database</strong></td><td><code>ChromaDB 1.5.9</code> (Persistent HNSW Cosine)</td><td>Local file-backed vector store supporting metadata provenance and cosine similarity without external cloud hosting (Free).</td></tr>
    <tr><td><strong>Baseline &amp; Round 2 LLM</strong></td><td><code>Cinnamon/kotaemon</code> + Local <code>Ollama</code></td><td>Open-source RAG UI/pipeline baseline plus planned local Ollama LLM inference for Round 2 grounded synthesis (Free).</td></tr>
  </tbody>
</table>

<!-- ===================== SECTION 5: EVALUATION PLAN ===================== -->
<h2>5. Evaluation Plan</h2>
<p>
  <strong>Alignment with Proposal:</strong> The final proposal targets a 15-question benchmark (10 answerable, 5 unanswerable). For Round 1, an automated <strong>8-case representative suite</strong> (T1&ndash;T8) tests normal retrieval, semantic paraphrasing, public technical lookup, out-of-corpus refusal, near-topic distractor refusal, multi-document synthesis limits, and system resilience/safety gates. All 8 tests were executed on <code>rag_prototype.py</code> (<code>top_k=3</code>, <code>threshold=0.40</code>), yielding <strong>7/8 passed</strong> and one genuine architectural failure (<code>T6</code>).
</p>
<table>
  <thead>
    <tr><th style="width:12%;">ID &amp; Type</th><th style="width:23%;">Input Query</th><th style="width:22%;">Expected Result &amp; Pass Rule</th><th style="width:21%;">Observed Output</th><th style="width:22%;">Pass/Fail &amp; Notes</th></tr>
  </thead>
  <tbody>
    {eval_rows_html}
  </tbody>
</table>

<div class="callout-info">
  <strong>Honest Failure Analysis (T6):</strong> <code>T6</code> scored <code>0.363</code> on <code>jarvis_modules.md::chunk-001</code> (&lt; 0.40, <code>ABSTAIN</code>) and failed to return both <code>FastAPI</code> and <code>3.3V</code>. Crucially, Top-3 retrieval <em>did</em> surface both required files (<code>#2 hardware_notes.txt::chunk-001</code> at <code>0.274</code> and <code>#3 architecture.md::chunk-001</code> at <code>0.215</code>), confirming retrieval coverage while exposing the exact Round 1 single-chunk extractive limit that Round 2 Ollama synthesis will solve.
</div>

<h3>5.1 Threshold Sensitivity Sweep (Observed Runs at 0.30, 0.40, 0.50)</h3>
<table>
  <thead>
    <tr><th>Threshold</th><th>Score</th><th>T1</th><th>T2</th><th>T3</th><th>T4</th><th>T5</th><th>T6</th><th>T7</th><th>T8</th><th>Empirical Trade-Off</th></tr>
  </thead>
  <tbody>
    {sweep_rows_html}
  </tbody>
</table>

<h3>5.2 Main Risks and Safeguards</h3>
<table>
  <thead>
    <tr><th style="width:22%;">Risk</th><th style="width:36%;">Failure Mode</th><th style="width:42%;">Round 1 Safeguard &amp; Verification</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Irrelevant / False-Positive Retrieval</strong></td><td>Near-topic queries match unrelated chunks above low thresholds (observed in T7 at <code>0.30</code>).</td><td>Calibrated cosine threshold (<code>0.40</code>) + Top-3 candidate inspection; rejects T5 (<code>0.288</code>) and T7 (<code>0.351</code>).</td></tr>
    <tr><td><strong>Hallucinated Answers</strong></td><td>Generative model invents facts absent from retrieved context.</td><td>Round 1 strictly returns verbatim extracted chunks + <code>ABSTAIN</code> refusal; Round 2 will enforce citation-grounded prompts.</td></tr>
    <tr><td><strong>Multi-Doc Information Loss</strong></td><td>Top-1 chunk cannot satisfy cross-file questions (observed in T6).</td><td>Top-3 candidate collection already enabled; Round 2 passes all Top-3 chunks to local LLM + hybrid search.</td></tr>
    <tr><td><strong>Data Privacy &amp; Key Exposure</strong></td><td>Personal records, paths, or API keys leak into corpus or screenshots.</td><td>Only synthetic/public docs indexed; relative-path sanitization in CLI output; zero keys/tokens in repo or <code>.env</code>.</td></tr>
    <tr><td><strong>Store Failure / Unsafe Actions</strong></td><td>Vector store errors crash app or action queries trigger side effects.</td><td>Explicit <code>STORE_ERROR</code> catch, blank-input <code>ValueError</code>, and simulated human-approval notice verified in T8.</td></tr>
  </tbody>
</table>

<!-- ===================== SECTION 6: TEAM CHARTER AND TEAM LOG ===================== -->
<h2>6. Team Charter and Team Log</h2>
<p>
  <strong>Updated Team Charter (Solo Execution):</strong> Serhat Yavuz (Student ID: <code>2411011053</code>, Computer Engineering) acts as sole project owner responsible for architecture, ingestion, retrieval, evaluation, documentation, and AI-use verification. The course instructor approved both the project proposal (&ldquo;go&rdquo;) and individual solo execution prior to Round 1.
</p>
<p>
  <strong>Public Team Log Link:</strong> <a href="{TEAM_LOG_URL}">{TEAM_LOG_URL}</a>
</p>
<table>
  <thead>
    <tr><th style="width:15%;">Date</th><th style="width:55%;">Milestone &amp; Activity</th><th style="width:30%;">Evidence Pointer</th></tr>
  </thead>
  <tbody>
    <tr><td>Pre-2026-12-05</td><td>Submitted SGN210 proposal; received instructor &ldquo;go&rdquo; and solo execution approval.</td><td>Proposal PDF (approved)</td></tr>
    <tr><td>2026-12-05</td><td>Cloned <code>Cinnamon/kotaemon</code> baseline; built initial <code>rag_prototype.py</code>, <code>requirements.txt</code>, and 3 sample docs with AI assistance; verified 5/5 baseline run.</td><td>Commit <a href="{REPO_URL}/commit/b5e41e6b"><code>b5e41e6b</code></a></td></tr>
    <tr><td>2026-12-19</td><td>Audited repo; committed baseline; expanded corpus to 6 files (23 chunks); added Top-3 retrieval, path sanitization, safety gate, and 8-case eval suite + sweeps.</td><td>Commit <a href="{REPO_URL}/commit/78856b31"><code>78856b31</code></a>, <code>eval_results.json</code></td></tr>
    <tr><td>2026-12-19</td><td>Captured 3 verbatim screenshots; built redesigned 2m45s CLI walkthrough MP4 (<code>build_walkthrough_video.py</code>, Edge Neural TTS) &amp; published GitHub Release; finalized README, log, and PDF.</td><td><code>round1/TEAM_LOG.md</code>, Release <code>round1-walkthrough</code></td></tr>
  </tbody>
</table>

<!-- ===================== SECTION 7: AI-USE RECORD ===================== -->
<h2>7. AI-Use Record</h2>
<table>
  <thead>
    <tr><th style="width:15%;">Tool / Model</th><th style="width:16%;">Purpose</th><th style="width:23%;">Key Prompts / Workflow Trace</th><th style="width:16%;">What Human Checked</th><th style="width:15%;">What Human Changed</th><th style="width:15%;">Final Human Decision</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>ChatGPT</strong></td>
      <td>Proposal brainstorming, RAG scope &amp; risk framing</td>
      <td>Iterated on 5-stage RAG subsystem scope, out-of-scope exclusions, and 15-question success criteria for JARVIS.</td>
      <td>Checked feasibility against free local tools and SGN210 rubric rules.</td>
      <td>Narrowed scope to exclude voice/agents; added solo-approval request.</td>
      <td>Approved final proposal text submitted to instructor.</td>
    </tr>
    <tr>
      <td><strong>AI Coding Assistant</strong><br>(2026-12-05)</td>
      <td>Initial prototype &amp; 3 sample docs generation</td>
      <td>Generated initial ChromaDB + SentenceTransformer CLI (<code>rag_prototype.py</code>) and 3 synthetic files (<code>architecture.md</code>, <code>hardware_notes.txt</code>, <code>schedule.txt</code>).</td>
      <td>Reviewed all 368 lines of code, inspected chunking/threshold logic, and ran <code>--run-tests</code> locally (5/5 pass).</td>
      <td>Adjusted local environment setup and verified offline HuggingFace cache execution.</td>
      <td>Accepted as Round 1 initial baseline (committed as <code>b5e41e6b</code>).</td>
    </tr>
    <tr>
      <td><strong>Antigravity Coding Assistant + Edge Neural TTS</strong><br>(2026-12-19)</td>
      <td>Rubric gap audit, test expansion, docs, PDF &amp; walkthrough video assembly</td>
      <td>Audited repo vs. rubric; expanded corpus &amp; tests; automated verbatim screenshots, HTML-to-PDF rendering, and 2m45s MP4 assembly (<code>build_walkthrough_video.py</code>, <code>en-US-AndrewNeural</code>, <code>ffmpeg</code>).</td>
      <td>Verified all URLs (HTTP 200), inspected real JSON outputs (7/8 pass, T6 fail), checked PNGs, video frames/audio, and every PDF page.</td>
      <td>Rewrote narration to drop student ID/wrong major, explicitly disclose CLI-only/no-UI-yet scope, and redesigned charts/animations (165.8s).</td>
      <td>Approved commit <code>78856b31</code>, public GitHub Release video, and final PDF.</td>
    </tr>
  </tbody>
</table>

<!-- ===================== SECTION 8: 3-MINUTE RECORDED WALKTHROUGH ===================== -->
<h2>8. 3-Minute Recorded Walkthrough</h2>
{video_block}
<p><strong>Walkthrough Segments (recorded from live <code>rag_prototype.py</code> execution, matching <code>round1/WALKTHROUGH_SCRIPT.md</code>):</strong></p>
<ol>
  <li><strong>0:00&ndash;0:45 — Problem &amp; Baseline:</strong> Overview of pure-LLM hallucination/provenance gaps, <code>Cinnamon/kotaemon</code> baseline attribution, and Round 1 <code>rag_prototype.py</code> + <code>sample_docs/</code>.</li>
  <li><strong>0:45&ndash;1:45 — Live Prototype Queries:</strong> Running database lookup (<code>FOUND</code>, 0.746, Top-3 citations) and out-of-corpus refusal (<code>ABSTAIN</code>, 0.288 &lt; 0.40).</li>
  <li><strong>1:45&ndash;2:40 — 8-Case Evaluation Suite:</strong> Running <code>--run-tests</code> live, highlighting normal passes (T1&ndash;T4), refusals (T5, T7), honest multi-doc failure (T6), and resilience/safety gate (T8).</li>
  <li><strong>2:40&ndash;3:00 — Round 2 Roadmap:</strong> Local Ollama synthesis over Top-3 chunks, hybrid retrieval, and 15-question benchmark.</li>
</ol>

<!-- ===================== SECTION 9: CONTRIBUTION STATEMENT (LAST PAGE) ===================== -->
<div class="last-page">
  <h2>9. Contribution Statements</h2>
  <div class="contrib-card">
    <div><strong>Team Member:</strong> Serhat Yavuz &nbsp;|&nbsp; <strong>Student ID:</strong> 2411011053 &nbsp;|&nbsp; <strong>Program:</strong> Computer Engineering</div>
    <p class="contrib-text">{html.escape(CONTRIBUTION_STATEMENT)}</p>
    <p class="muted" style="margin-top:10px;">
      Word count: {word_count} words (required: 100&ndash;150) &bull;
      Commit History: <a href="{COMMITS_URL}">{COMMITS_URL}</a> &bull;
      Team Log: <a href="{TEAM_LOG_URL}">{TEAM_LOG_URL}</a>
    </p>
  </div>
</div>

</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Round 1 submission PDF.")
    parser.add_argument(
        "--video-url",
        default=None,
        help="Optional unlisted 3-minute walkthrough video URL to embed in Section 8.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_PDF,
        help="Output PDF path.",
    )
    args = parser.parse_args()

    html_content = build_html(args.video_url)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html_content)
        tmp_path = Path(tmp.name)

    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [
                str(CHROME_EXE),
                "--headless=new",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={args.output}",
                tmp_path.as_uri(),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not args.output.exists():
            raise RuntimeError(f"Chrome PDF generation failed: {proc.stderr}")
    finally:
        tmp_path.unlink(missing_ok=True)

    print(
        f"Built {args.output.relative_to(REPO_ROOT).as_posix()} "
        f"({args.output.stat().st_size} bytes); contribution words={len(CONTRIBUTION_STATEMENT.split())}."
    )


if __name__ == "__main__":
    main()
