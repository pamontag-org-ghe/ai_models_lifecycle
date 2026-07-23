"""Shared draw.io building helpers + Azure icon loader (Microsoft icon set).
Used by build_exec_diagram.py and build_detailed_diagram.py."""
import os, html
from urllib.parse import quote

ICON_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".github", "skills", "drawio-mcp-diagramming",
    "assets", "Azure_Public_Service_Icons", "Icons",
)

def _find(fragment):
    for root, _d, files in os.walk(ICON_DIR):
        for f in files:
            if fragment.lower() in f.lower() and f.endswith(".svg"):
                return os.path.join(root, f)
    raise FileNotFoundError(fragment)

def _uri(path):
    with open(path, "r", encoding="utf-8") as fh:
        return "data:image/svg+xml," + quote(fh.read(), safe="")

def load_icons():
    return {
        "foundry":     _uri(_find("10162-icon-service-Cognitive-Services")),
        "openai":      _uri(_find("03438-icon-service-Azure-OpenAI")),
        "ml":          _uri(_find("10166-icon-service-Machine-Learning")),
        "apim":        _uri(_find("10042-icon-service-API-Management-Services")),
        "appinsights": _uri(_find("00012-icon-service-Application-Insights")),
        "monitor":     _uri(_find("00001-icon-service-Monitor")),
        "entra":       _uri(_find("10227-icon-service-Entra-Managed-Identities")),
        "keyvault":    _uri(_find("10245-icon-service-Key-Vaults")),
        "loadtest":    _uri(_find("02944-icon-service-Azure-Load-Testing")),
        "cost":        _uri(_find("10019-icon-service-Cost-Management")),
    }

def local_uri(filename):
    """Embed an SVG file that sits next to the diagram scripts (output/)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
    return _uri(path)

def asset_png_uri(filename):
    """Embed a PNG from the repo assets/ folder using draw.io's comma-form
    data URI (data:image/png,<base64>) which avoids the ';base64' semicolon
    that breaks draw.io style parsing."""
    import base64
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", filename)
    with open(path, "rb") as fh:
        return "data:image/png," + base64.b64encode(fh.read()).decode("ascii")

def _assets_dir():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

def asset_svg(fragment):
    """URL-encoded data URI for the first assets/*.svg whose name contains fragment."""
    for f in os.listdir(_assets_dir()):
        if f.lower().endswith(".svg") and fragment.lower() in f.lower():
            return _uri(os.path.join(_assets_dir(), f))
    raise FileNotFoundError(fragment)

def asset_png(fragment):
    """Comma-form PNG data URI for the first assets/*.png whose name contains fragment."""
    import base64
    for f in os.listdir(_assets_dir()):
        if f.lower().endswith(".png") and fragment.lower() in f.lower():
            with open(os.path.join(_assets_dir(), f), "rb") as fh:
                return "data:image/png," + base64.b64encode(fh.read()).decode("ascii")
    raise FileNotFoundError(fragment)

def copilot_uri():
    return asset_png_uri("github-copilot.png")

# GitHub Copilot mark (stylized head + two eyes), monochrome dark.
COPILOT = ("data:image/svg+xml," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<rect x="8.5" y="3.2" width="7" height="5.2" rx="2.6" fill="#1f2328"/>'
    '<path fill="#1f2328" d="M3 13.5C3 10.3 7 9 12 9s9 1.3 9 4.5c0 1.4-.3 2.6-1 3.6'
    '-1.4 2-4.4 2.9-8 2.9s-6.6-.9-8-2.9c-.7-1-1-2.2-1-3.6z"/>'
    '<ellipse cx="9" cy="14.2" rx="1.9" ry="2.5" fill="#ffffff"/>'
    '<ellipse cx="15" cy="14.2" rx="1.9" ry="2.5" fill="#ffffff"/>'
    '<path d="M2 12.5l-1-2M22 12.5l1-2" stroke="#1f2328" stroke-width="1.4" stroke-linecap="round"/>'
    '</svg>', safe=""))

# GitHub GraphQL / Actions mark reused via GH_MARK; agentic-workflows icon from file.
def agentic_uri():
    return local_uri("agentic-workflow-icon.svg")

GH_MARK = ("data:image/svg+xml," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<path fill="#ffffff" d="M12 .5C5.37.5 0 5.78 0 12.29c0 5.2 3.44 9.6 8.21 '
    '11.16.6.11.82-.26.82-.58v-2.02c-3.34.72-4.04-1.61-4.04-1.61-.55-1.39-1.34-1.76-1.34-1.76-'
    '1.09-.74.08-.73.08-.73 1.2.08 1.84 1.23 1.84 1.23 1.07 1.83 2.81 1.3 3.5.99.11-.77.42-1.3.76-'
    '1.6-2.67-.3-5.47-1.33-5.47-5.93 0-1.31.47-2.38 1.24-3.22-.12-.3-.54-1.52.12-3.18 0 0 1.01-.32 '
    '3.3 1.23.96-.27 1.98-.4 3-.41 1.02 0 2.04.14 3 .41 2.28-1.55 3.29-1.23 3.29-1.23.66 1.66.24 '
    '2.88.12 3.18.77.84 1.23 1.91 1.23 3.22 0 4.61-2.8 5.63-5.48 5.92.43.37.81 1.1.81 '
    '2.22v3.29c0 .32.22.7.82.58C20.57 21.88 24 17.49 24 12.29 24 5.78 18.63.5 12 .5z"/></svg>',
    safe=""))

# Dark GitHub mark for use on light/white backgrounds.
GH_DARK = GH_MARK.replace(quote('#ffffff', safe=""), quote('#1f2328', safe=""))


class Diagram:
    def __init__(self, name, w, h):
        self.name, self.W, self.H = name, w, h
        self.cells = []
        self._i = 10

    def nid(self):
        self._i += 1
        return f"n{self._i}"

    @staticmethod
    def esc(t):
        return html.escape(t, quote=True).replace("\n", "&#10;")

    def raw(self, cid, value, style, x, y, w, h):
        self.cells.append(
            f'<mxCell id="{cid}" value="{self.esc(value)}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        return cid

    def box(self, x, y, w, h, label, style):
        return self.raw(self.nid(), label, style, x, y, w, h)

    def banner(self, x, y, w, h, label, fill="#1F3864", fs=20):
        return self.box(x, y, w, h, label,
            f"rounded=0;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;fontColor=#ffffff;"
            f"fontSize={fs};fontStyle=1;align=center;verticalAlign=middle;")

    def container(self, x, y, w, h, title, fill, stroke, font, fs=17):
        return self.box(x, y, w, h, title,
            f"rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};"
            f"strokeWidth=2;fontColor={font};fontSize={fs};fontStyle=1;verticalAlign=top;align=left;"
            "spacingLeft=14;spacingTop=8;dashed=0;")

    def sub(self, x, y, w, h, title, fill, stroke, font, fs=14):
        return self.box(x, y, w, h, title,
            f"rounded=1;arcSize=6;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};"
            f"strokeWidth=1;dashed=1;dashPattern=6 6;fontColor={font};fontSize={fs};fontStyle=1;"
            "verticalAlign=top;align=center;spacingTop=6;")

    def note(self, x, y, w, h, text, fill, stroke, fs=11, font="#333333"):
        return self.box(x, y, w, h, text,
            f"text;html=1;align=center;verticalAlign=middle;fontSize={fs};fontColor={font};"
            f"fillColor={fill};strokeColor={stroke};rounded=1;whiteSpace=wrap;")

    def icon(self, x, y, label, uri, w=64, h=64, fs=13):
        style = ("sketch=0;html=1;pointerEvents=1;shadow=0;dashed=0;fillColor=none;strokeColor=none;"
                 "labelPosition=center;verticalLabelPosition=bottom;verticalAlign=top;align=center;"
                 f"fontSize={fs};fontColor=#1a1a1a;aspect=fixed;image;image={uri};")
        return self.raw(self.nid(), label, style, x, y, w, h)

    def gh(self, x, y, w, h, title, sub, fill="#1f2328"):
        cid = self.raw(self.nid(), title + "\n" + sub,
            f"rounded=1;arcSize=10;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=#57606a;"
            "fontColor=#ffffff;fontSize=13;fontStyle=1;verticalAlign=top;spacingTop=8;spacingLeft=6;"
            "spacingRight=6;align=center;", x, y, w, h)
        self.raw(self.nid(), "", f"html=1;image;image={GH_MARK};imageAspect=1;", x + 8, y + 8, 22, 22)
        return cid

    def stage(self, x, y, w, h, num, title, sub, fill, fs=15):
        cid = self.raw(self.nid(), f"{title}\n{sub}",
            f"rounded=1;arcSize=12;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;"
            f"fontColor=#ffffff;fontSize={fs};fontStyle=1;verticalAlign=top;spacingTop=26;align=center;",
            x, y, w, h)
        self.raw(self.nid(), str(num),
            f"ellipse;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=none;fontColor={fill};"
            "fontSize=15;fontStyle=1;", x + w / 2 - 15, y + 6, 30, 30)
        return cid

    def gate(self, x, y, label="GATE", size=58, fill="#795548"):
        return self.box(x, y, size, size, label,
            f"rhombus;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;fontColor=#ffffff;"
            "fontSize=11;fontStyle=1;")

    def stop(self, x, y, w, h, label):
        return self.box(x, y, w, h, label,
            "shape=hexagon;perimeter=hexagonPerimeter2;whiteSpace=wrap;html=1;fillColor=#C62828;"
            "strokeColor=none;fontColor=#ffffff;fontSize=11;fontStyle=1;")

    def edge(self, s, t, label="", color="#0078D4", dashed=False,
             sx=None, sy=None, tx=None, ty=None, width=2, points=None, ldy=0, ldx=0):
        style = (f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;strokeColor={color};"
                 f"strokeWidth={width};fontSize=13;fontColor={color};endArrow=block;endFill=1;")
        if dashed:
            style += "dashed=1;dashPattern=6 6;"
        if sx is not None:
            style += f"exitX={sx};exitY={sy};exitDx=0;exitDy=0;"
        if tx is not None:
            style += f"entryX={tx};entryY={ty};entryDx=0;entryDy=0;"
        cid = self.nid()
        geo = '<mxGeometry relative="1" as="geometry">'
        if points:
            pts = "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points)
            geo += f'<Array as="points">{pts}</Array>'
        if ldy or ldx:
            geo += f'<mxPoint x="{ldx}" y="{ldy}" as="offset"/>'
        geo += '</mxGeometry>'
        self.cells.append(
            f'<mxCell id="{cid}" value="{self.esc(label)}" style="{style}" edge="1" parent="1" '
            f'source="{s}" target="{t}">{geo}</mxCell>')
        return cid

    def save(self, path):
        inner = "\n".join(self.cells)
        xml = (
            '<mxfile host="app.diagrams.net">\n'
            f'  <diagram name="{self.name}" id="{self.name}">\n'
            f'    <mxGraphModel dx="1400" dy="900" grid="0" gridSize="10" guides="1" tooltips="1" '
            f'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.W}" '
            f'pageHeight="{self.H}" math="0" shadow="0">\n'
            '      <root>\n        <mxCell id="0"/>\n        <mxCell id="1" parent="0"/>\n'
            f'{inner}\n      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n')
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(xml)
        print("wrote", path, len(self.cells), "cells")
