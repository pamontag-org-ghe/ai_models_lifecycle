"""Detailed diagram (slide-sized). Microsoft + GitHub + model providers.
7-phase gated flow triggered by an Agentic Workflow Orchestrator (engine: GitHub
Copilot). Phase 2 can skip to phase 4 when no code change is needed. Multi-provider
model catalog. Every red gate routes straight down to a STOP block that opens a
GitHub issue (issue icon beside each block)."""
import os
from urllib.parse import quote
from diagram_lib import Diagram, load_icons, GH_DARK, copilot_uri, agentic_uri, asset_svg, asset_png

I = load_icons()
AGENTIC = agentic_uri()
COPILOT = copilot_uri()
PROV = {k: asset_svg(v) for k, v in
        {"openai": "OpenAI", "claude": "Claude", "mistral": "Mistral", "gemini": "gemini"}.items()}
DEEPEVAL = asset_png("deepeval")
LANGSMITH = asset_svg("langsmith")
ISSUE = "data:image/svg+xml," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="#C62828">'
    '<path d="M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z"/>'
    '<path d="M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z"/></svg>',
    safe="")
GH_BRANCH = "data:image/svg+xml," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" fill="#ffffff">'
    '<path d="M9.5 3.25a2.25 2.25 0 1 1 3 2.122V6A2.5 2.5 0 0 1 10 8.5H6a1 1 0 0 0-1 1v1.128a2.251 '
    '2.251 0 1 1-1.5 0V5.372a2.25 2.25 0 1 1 1.5 0v1.836A2.493 2.493 0 0 1 6 7h4a1 1 0 0 0 1-1v-.628A2.25 '
    '2.25 0 0 1 9.5 3.25Zm-6 0a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Zm8.25-.75a.75.75 0 1 0 0 1.5.75.75 '
    '0 0 0 0-1.5ZM4.25 12a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Z"/></svg>',
    safe="")

d = Diagram("AI-Model-Lifecycle-Detailed", 2160, 700)

def img(uri, x, y, w, h, label="", fs=12):
    style = (f"html=1;image;image={uri};imageAspect=1;" if not label else
             f"html=1;image;image={uri};imageAspect=1;labelPosition=center;verticalLabelPosition=bottom;"
             f"verticalAlign=top;align=center;fontSize={fs};fontColor=#1a1a1a;")
    return d.raw(d.nid(), label, style, x, y, w, h)

# ---------- top: orchestrator + engine ----------
orch = d.box(40, 24, 300, 88, "",
    "rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#f3ecfb;strokeColor=#8250df;strokeWidth=2;")
d.raw(d.nid(), "", f"html=1;image;image={AGENTIC};imageAspect=1;", 54, 44, 34, 34)
d.box(96, 30, 238, 76,
    "<b>Agentic Workflow<br>Orchestrator</b><br><span style='font-size:11px'>scheduled trigger \u00b7 runs 1\u21927</span>",
    "text;html=1;align=left;verticalAlign=middle;fontSize=14;fontColor=#3b1e6e;")
cop = d.raw(d.nid(), "GitHub Copilot \u2014 agentic engine",
    f"html=1;image;image={COPILOT};imageAspect=1;labelPosition=right;verticalLabelPosition=middle;"
    "align=left;verticalAlign=middle;fontSize=12;fontColor=#1a1a1a;spacingLeft=6;",
    470, 30, 56, 56)
d.edge(orch, cop, "engine", "#8250df", sx=1, sy=0.4, tx=0, ty=0.5, width=2)

# ---------- 7 phases ----------
PW, PH, PY, STEP = 220, 140, 200, 300
PX = [40 + i * STEP for i in range(7)]
CTR = [x + PW / 2 for x in PX]
phases = [
    ("1 \u00b7 Audit", "detect models in docs/code;\nupdate Model Memory", "#0078D4"),
    ("2 \u00b7 Target", "resolve replacement +\ncontract (params, SDK)", "#00897B"),
    ("3 \u00b7 Compatibility", "refactor on a branch;\ncompat report + PR", "#F57C00"),
    ("4 \u00b7 Golden set", "require Golden Set\n+ KPI config", "#5C6BC0"),
    ("5 \u00b7 Evaluate", "parallel old vs new;\n.md report committed", "#7B1FA2"),
    ("6 \u00b7 Rollout", "shadow / pilot /\ngradual", "#795548"),
    ("7 \u00b7 Cutover", "switch 100%,\nretire old model", "#43A047"),
]

def phase(x, title, sub, color):
    cid = d.box(x, PY, PW, PH, "",
        f"rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor={color};strokeWidth=2;")
    d.box(x, PY, PW, 38, title,
        f"rounded=1;arcSize=18;whiteSpace=wrap;html=1;fillColor={color};strokeColor=none;fontColor=#ffffff;"
        "fontSize=15;fontStyle=1;verticalAlign=middle;align=center;")
    d.raw(d.nid(), "", f"html=1;image;image={AGENTIC};imageAspect=1;", x + PW - 28, PY + 6, 22, 22)
    d.box(x + 8, PY + 48, PW - 16, 84, sub,
        "text;html=1;align=center;verticalAlign=middle;fontSize=12;fontColor=#333333;whiteSpace=wrap;")
    return cid

pids = [phase(x, t, s, c) for (t, s, c), x in zip(phases, PX)]

# git-branch icon top-left inside phase 3 (Compatibility) header
d.raw(d.nid(), "", f"html=1;image;image={GH_BRANCH};imageAspect=1;", PX[2] + 8, PY + 8, 20, 20)

# ---------- gates ----------
GC = [PX[i] + PW + (STEP - PW) / 2 for i in range(6)]   # gate centre x (in the gap)
GY = PY + PH / 2
RED, GRN = "#C62828", "#2e7d32"

def gate(cx, red):
    return d.box(cx - 17, GY - 17, 34, 34, "",
        f"rhombus;whiteSpace=wrap;html=1;fillColor={RED if red else '#9e9e9e'};strokeColor=none;")

g = [gate(GC[i], i in (1, 3, 4, 5)) for i in range(6)]
for i in range(6):
    d.edge(pids[i], g[i], "", "#9e9e9e", sx=1, sy=0.5, tx=0, ty=0.5)

# green pass label centered just below its diamond
def glabel(cx, text):
    d.box(cx - 90, GY + 22, 180, 22, text,
        "text;html=1;align=center;verticalAlign=middle;fontSize=12;fontStyle=1;fontColor=#2e7d32;")

# STOP block (well below the service row) + GitHub issue icon beside it
STOPY = 520
def stopblock(cx, text):
    bid = d.box(cx - 120, STOPY, 240, 62, text,
        "rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#fdecea;strokeColor=#C62828;strokeWidth=2;"
        "fontColor=#8a1f1f;fontSize=11;fontStyle=1;verticalAlign=middle;align=center;spacingLeft=14;")
    d.raw(d.nid(), "", f"html=1;image;image={ISSUE};imageAspect=1;", cx - 112, STOPY + 22, 18, 18)
    return bid

# green (pass) gates
d.edge(g[0], pids[1], "", GRN, sx=1, sy=0.5, tx=0, ty=0.5); glabel(GC[0], "models found")
d.edge(g[2], pids[3], "", GRN, sx=1, sy=0.5, tx=0, ty=0.5); glabel(GC[2], "compatible")

# gate 1 (after Target): needs code change -> P3 ; no code change -> skip to P4 ; no model -> STOP
s_target = stopblock(GC[1], "STOP \u2014 target model not released\nopens a GitHub issue")
d.edge(g[1], pids[2], "", GRN, sx=1, sy=0.5, tx=0, ty=0.5); glabel(GC[1], "needs code change")
d.edge(g[1], pids[3], "", "#00897B", dashed=True,
       sx=0.5, sy=0, tx=0.5, ty=0, width=2, points=[(GC[1], 170), (CTR[3], 170)])
d.box(880, 150, 250, 22, "no code change \u2192 skip Compatibility",
      "text;html=1;align=center;verticalAlign=middle;fontSize=12;fontColor=#00897B;fontStyle=1;"
      "fillColor=#ffffff;strokeColor=none;")
d.edge(g[1], s_target, "no model", RED, sx=0.5, sy=1, tx=0.5, ty=0, width=2, ldx=40)

# gate 3 (after Golden set): present -> P5 ; missing -> STOP
s_golden = stopblock(GC[3], "STOP \u2014 no Golden Set / KPI\nopens a GitHub issue")
d.edge(g[3], pids[4], "", GRN, sx=1, sy=0.5, tx=0, ty=0.5); glabel(GC[3], "golden set present")
d.edge(g[3], s_golden, "missing", RED, sx=0.5, sy=1, tx=0.5, ty=0, width=2, ldx=40)

# gate 4 (after Evaluate): no regression -> P6 ; regression -> STOP (no rollout)
s_regr = stopblock(GC[4], "STOP \u2014 regression detected\nno rollout \u00b7 opens a GitHub issue")
d.edge(g[4], pids[5], "", GRN, sx=1, sy=0.5, tx=0, ty=0.5); glabel(GC[4], "no regression")
d.edge(g[4], s_regr, "regression", RED, sx=0.5, sy=1, tx=0.5, ty=0, width=2, ldx=44)

# gate 5 (after Rollout): healthy -> P7 ; unhealthy -> STOP (no cutover)
s_roll = stopblock(GC[5], "STOP \u2014 rollout unhealthy\nno cutover \u00b7 opens a GitHub issue")
d.edge(g[5], pids[6], "", GRN, sx=1, sy=0.5, tx=0, ty=0.5); glabel(GC[5], "rollout healthy")
d.edge(g[5], s_roll, "unhealthy", RED, sx=0.5, sy=1, tx=0.5, ty=0, width=2, ldx=44)

# orchestrator trigger + compatibility refactor by Copilot coding agent
d.edge(orch, pids[0], "trigger", "#8250df", sx=0.4, sy=1, tx=0.4, ty=0, width=2)
d.edge(pids[2], cop, "code refactored by coding agent", "#F57C00", dashed=True,
       sx=0.5, sy=0, tx=0.5, ty=1, width=2, points=[(CTR[2], 130), (498, 130)])

# ---------- per-phase Microsoft + GitHub service ----------
SY = 384
svc_simple = {
    0: (GH_DARK,      "GitHub\nrepo + Model Memory"),
    2: (GH_DARK,      "GitHub\nbranch + PR"),
    3: (GH_DARK,      "GitHub\nGolden Set + KPI"),
    5: (I["apim"],    "Azure API Management"),
    6: (I["monitor"], "Azure Monitor"),
}
for i, (uri, label) in svc_simple.items():
    sid = img(uri, CTR[i] - 26, SY, 52, 52, label, fs=12)
    d.edge(pids[i], sid, "", "#666666", dashed=True, sx=0.5, sy=1, tx=0.5, ty=0)

# Phase 2 -> multi-provider model catalog
cat = d.box(PX[1], SY - 6, PW, 92,
    "", "rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#00897B;dashed=1;dashPattern=4 4;")
for k, key in enumerate(["openai", "claude", "mistral", "gemini"]):
    img(PROV[key], PX[1] + 18 + k * 47, SY, 40, 40)
d.box(PX[1] + 4, SY + 44, PW - 8, 36,
      "Multi-provider catalog\nAzure Foundry \u00b7 OpenAI \u00b7 Anthropic \u00b7 Mistral \u00b7 Gemini",
      "text;html=1;align=center;verticalAlign=middle;fontSize=10;fontColor=#333333;whiteSpace=wrap;")
d.edge(pids[1], cat, "", "#666666", dashed=True, sx=0.5, sy=1, tx=0.5, ty=0)

# Phase 5 -> evaluation harness (Foundry + other tools)
efoundry = img(I["foundry"], CTR[4] - 78, SY, 48, 48)
img(DEEPEVAL, CTR[4] - 24, SY + 2, 44, 44)
img(LANGSMITH, CTR[4] + 30, SY + 2, 44, 44)
d.box(CTR[4] - 150, SY + 46, 300, 34,
      "Eval harness: Azure AI Foundry Eval SDK \u00b7 Promptflow\nDeepEval \u00b7 Ragas \u00b7 OpenAI Evals \u00b7 LangSmith",
      "text;html=1;align=center;verticalAlign=middle;fontSize=10;fontColor=#333333;whiteSpace=wrap;")
d.edge(pids[4], efoundry, "", "#666666", dashed=True, sx=0.5, sy=1, tx=0.5, ty=0)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai-model-lifecycle-detailed.drawio")
d.save(out)
