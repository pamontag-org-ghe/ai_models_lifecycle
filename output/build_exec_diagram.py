"""Executive-summary diagram (slide-sized, legible). Microsoft + GitHub only.
Container wraps the 4 phases; Agentic Workflows icon + label at its top-left."""
import os
from diagram_lib import Diagram, load_icons, GH_DARK, copilot_uri, agentic_uri

I = load_icons()
AGENTIC = agentic_uri()
COPILOT = copilot_uri()
d = Diagram("AI-Model-Lifecycle-Executive", 1500, 580)

# --- container that wraps the 4 phases ---
CX0, CY0, CW0, CH0 = 30, 20, 1448, 344
d.box(CX0, CY0, CW0, CH0, "",
      "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=#f7f8fa;strokeColor=#8250df;strokeWidth=2;")
# header (top-left): agentic icon + text
d.raw(d.nid(), "", f"html=1;image;image={AGENTIC};imageAspect=1;", 44, 30, 34, 34)
d.box(86, 26, 900, 40,
      "Orchestrated by <b>GitHub Agentic Workflows</b> on <b>GitHub Actions</b>",
      "text;html=1;align=left;verticalAlign=middle;fontSize=17;fontColor=#3b1e6e;")

# --- phase cards ---
CY, CW, CH = 120, 320, 224
CX = [54, 414, 774, 1134]
COL = ["#0078D4", "#00897B", "#7B1FA2", "#43A047"]

def card(cx, title, color):
    cid = d.box(cx, CY, CW, CH, "",
          f"rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor={color};strokeWidth=2;")
    d.box(cx, CY, CW, 48, title,
          f"rounded=1;arcSize=16;whiteSpace=wrap;html=1;fillColor={color};strokeColor=none;"
          "fontColor=#ffffff;fontSize=18;fontStyle=1;verticalAlign=middle;align=center;")
    return cid

def two_icons(cx, u1, l1, u2, l2):
    d.icon(cx + 52, CY + 62, l1, u1, 56, 56, fs=13)
    d.icon(cx + 212, CY + 62, l2, u2, 56, 56, fs=13)

def one_icon(cx, u1, l1):
    d.icon(cx + CW / 2 - 28, CY + 62, l1, u1, 56, 56, fs=13)

def sub(cx, text):
    d.box(cx + 12, CY + 152, CW - 24, 60, text,
          "text;html=1;align=center;verticalAlign=middle;fontSize=14;fontColor=#333333;whiteSpace=wrap;")

c1 = card(CX[0], "1 \u00b7 Detect & Assess", COL[0])
two_icons(CX[0], GH_DARK, "GitHub", COPILOT, "Copilot")
sub(CX[0], "Inventory models in code & docs;\nupdate Model Memory")

c2 = card(CX[1], "2 \u00b7 Prepare & Adapt", COL[1])
two_icons(CX[1], GH_DARK, "GitHub", COPILOT, "Copilot")
sub(CX[1], "Resolve target model; refactor\nAPI calls; open migration PR")

c3 = card(CX[2], "3 \u00b7 Evaluate", COL[2])
two_icons(CX[2], I["foundry"], "Azure AI Foundry", I["ml"], "Evaluation SDK")
sub(CX[2], "Parallel old vs new on the\nGolden Set; regression report")

c4 = card(CX[3], "4 \u00b7 Roll out & Cut over", COL[3])
one_icon(CX[3], I["apim"], "Azure API Management")
sub(CX[3], "Shadow \u2192 pilot \u2192 gradual;\nthen retire the old model")

# --- observability block (below container, aligned under phase 3) ---
OX, OY, OW, OH = 754, 420, 360, 132
obs = d.box(OX, OY, OW, OH, "",
      "rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#5C6BC0;strokeWidth=2;")
d.box(OX, OY, OW, 40, "Observability",
      "rounded=1;arcSize=16;whiteSpace=wrap;html=1;fillColor=#5C6BC0;strokeColor=none;fontColor=#ffffff;"
      "fontSize=15;fontStyle=1;verticalAlign=middle;align=center;")
d.icon(OX + 68, OY + 52, "Azure Monitor", I["monitor"], 50, 50, fs=13)
d.icon(OX + 234, OY + 52, "Application Insights", I["appinsights"], 50, 50, fs=13)

# --- flows ---
d.edge(c1, c2, "changes needed", "#00897B", sx=1, sy=0.5, tx=0, ty=0.5, width=3)
d.edge(c1, c3, "no changes \u2192 Evaluate", "#8a8a8a", dashed=True,
       sx=0.5, sy=0, tx=0.5, ty=0, width=2, points=[(214, 96), (934, 96)])
d.edge(c2, c3, "", "#7B1FA2", sx=1, sy=0.5, tx=0, ty=0.5, width=3)
d.edge(c3, c4, "approved", "#43A047", sx=1, sy=0.5, tx=0, ty=0.5, width=3)
d.edge(c3, obs, "latency \u00b7 tokens", "#5C6BC0", sx=0.5, sy=1, tx=0.5, ty=0, width=2)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai-model-lifecycle-executive.drawio")
d.save(out)
