"""Generic, reusable draw.io (.drawio / mxGraphModel) builder.

Why a builder instead of hand-writing XML: diagrams with more than ~20 shapes are
impossible to keep aligned by hand, and every manual re-edit re-breaks the layout.
Generating the XML from a script makes the layout *arithmetic* (columns, rows,
gutters) and makes regeneration idempotent.

Usage
-----
    from drawio_builder import Diagram, svg_data_uri, png_data_uri, find_icon

    d = Diagram("My architecture", 2000, 1200)
    api = d.icon(100, 100, "API Management", svg_data_uri(find_icon(ICONS, "API-Management")))
    db  = d.icon(400, 100, "SQL Database",   svg_data_uri(find_icon(ICONS, "SQL-Database")))
    d.edge(api, db, "TDS 1433")
    d.save("out/architecture.drawio")

Then export + trim (see SKILL.md "Programmatic generation & headless export"):
    drawio -x -f png -s 2 --border 10 -o out/architecture.png out/architecture.drawio
    python trim_png.py out/architecture.png

No third-party dependency is required by this module (Pillow is only needed by
trim_png.py).
"""

from __future__ import annotations

import base64
import html
import os
from urllib.parse import quote

# --------------------------------------------------------------------------
# Icon / image embedding
# --------------------------------------------------------------------------
# Icons are embedded as data URIs so the .drawio file is self-contained and the
# PNG export never depends on network access or on a draw.io shape library.


def find_icon(root_dir: str, fragment: str, ext: str = ".svg") -> str:
    """Return the first file under root_dir whose name contains `fragment`.

    Raises FileNotFoundError so a typo fails the build instead of silently
    producing a diagram with a missing icon.
    """
    matches = []
    for root, _dirs, files in os.walk(root_dir):
        for f in files:
            if f.lower().endswith(ext) and fragment.lower() in f.lower():
                matches.append(os.path.join(root, f))
    if not matches:
        raise FileNotFoundError(f"no {ext} under {root_dir} matching {fragment!r}")
    return sorted(matches)[0]


def svg_data_uri(path: str) -> str:
    """URL-encoded SVG data URI (the form draw.io parses most reliably)."""
    with open(path, "r", encoding="utf-8") as fh:
        return "data:image/svg+xml," + quote(fh.read(), safe="")


def png_data_uri(path: str) -> str:
    """PNG data URI in *comma form* — `data:image/png,<base64>`.

    Do NOT use the canonical `data:image/png;base64,...`: the semicolon is a
    style-attribute separator in draw.io and truncates the image, so the shape
    renders empty.
    """
    with open(path, "rb") as fh:
        return "data:image/png," + base64.b64encode(fh.read()).decode("ascii")


def inline_svg_data_uri(svg: str) -> str:
    """Data URI from an inline SVG string (handy for small custom marks)."""
    return "data:image/svg+xml," + quote(svg, safe="")


# --------------------------------------------------------------------------
# Diagram
# --------------------------------------------------------------------------


class Diagram:
    """Accumulates mxCells and writes a complete .drawio file.

    All coordinates are absolute page coordinates; every helper returns the cell
    id so it can be passed to `edge()`.
    """

    def __init__(self, name: str, width: int, height: int):
        self.name = name
        self.W = width
        self.H = height
        self.cells: list[str] = []
        self._i = 10

    # -- internals ---------------------------------------------------------
    def nid(self) -> str:
        self._i += 1
        return f"n{self._i}"

    @staticmethod
    def esc(text: str) -> str:
        """XML-escape a label; `\n` becomes a draw.io line break."""
        return html.escape(text, quote=True).replace("\n", "&#10;")

    def raw(self, cid, value, style, x, y, w, h) -> str:
        self.cells.append(
            f'<mxCell id="{cid}" value="{self.esc(value)}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        )
        return cid

    # -- shapes ------------------------------------------------------------
    def box(self, x, y, w, h, label, style) -> str:
        """Escape hatch: any shape, any raw draw.io style string."""
        return self.raw(self.nid(), label, style, x, y, w, h)

    def banner(self, x, y, w, h, label, fill="#1F3864", fs=20) -> str:
        """Full-width title bar."""
        return self.box(
            x, y, w, h, label,
            f"rounded=0;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;fontColor=#ffffff;"
            f"fontSize={fs};fontStyle=1;align=center;verticalAlign=middle;",
        )

    def container(self, x, y, w, h, title, fill, stroke, font="#1a1a1a", fs=17) -> str:
        """Solid grouping frame (platform / account / region boundary)."""
        return self.box(
            x, y, w, h, title,
            f"rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};"
            f"strokeWidth=2;fontColor={font};fontSize={fs};fontStyle=1;verticalAlign=top;align=left;"
            "spacingLeft=14;spacingTop=8;dashed=0;",
        )

    def sub(self, x, y, w, h, title, fill, stroke, font="#1a1a1a", fs=14) -> str:
        """Dashed sub-grouping frame (subnet / logical zone)."""
        return self.box(
            x, y, w, h, title,
            f"rounded=1;arcSize=6;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};"
            f"strokeWidth=1;dashed=1;dashPattern=6 6;fontColor={font};fontSize={fs};fontStyle=1;"
            "verticalAlign=top;align=center;spacingTop=6;",
        )

    def note(self, x, y, w, h, text, fill="#FFFDE7", stroke="#F9A825", fs=11, font="#333333") -> str:
        """Callout / annotation."""
        return self.box(
            x, y, w, h, text,
            f"text;html=1;align=center;verticalAlign=middle;fontSize={fs};fontColor={font};"
            f"fillColor={fill};strokeColor={stroke};rounded=1;whiteSpace=wrap;",
        )

    def icon(self, x, y, label, uri, w=64, h=64, fs=13, font="#1a1a1a") -> str:
        """Vendor icon with the label placed *below* the glyph."""
        style = (
            "sketch=0;html=1;pointerEvents=1;shadow=0;dashed=0;fillColor=none;strokeColor=none;"
            "labelPosition=center;verticalLabelPosition=bottom;verticalAlign=top;align=center;"
            f"fontSize={fs};fontColor={font};aspect=fixed;image;image={uri};"
        )
        return self.raw(self.nid(), label, style, x, y, w, h)

    def card(self, x, y, w, h, title, subtitle="", fill="#1f2328", stroke="#57606a",
             font="#ffffff", fs=13, badge_uri=None) -> str:
        """Titled rounded card, optionally with a small mark in the top-left corner."""
        value = f"{title}\n{subtitle}" if subtitle else title
        cid = self.raw(
            self.nid(), value,
            f"rounded=1;arcSize=10;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};"
            f"fontColor={font};fontSize={fs};fontStyle=1;verticalAlign=top;spacingTop=8;"
            "spacingLeft=6;spacingRight=6;align=center;",
            x, y, w, h,
        )
        if badge_uri:
            self.raw(self.nid(), "", f"html=1;image;image={badge_uri};imageAspect=1;",
                     x + 8, y + 8, 22, 22)
        return cid

    def stage(self, x, y, w, h, title, subtitle="", fill="#0078D4", fs=15, number=None) -> str:
        """Pipeline stage tile; pass `number` to add a circled step number."""
        value = f"{title}\n{subtitle}" if subtitle else title
        spacing = 26 if number is not None else 10
        cid = self.raw(
            self.nid(), value,
            f"rounded=1;arcSize=12;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;"
            f"fontColor=#ffffff;fontSize={fs};fontStyle=1;verticalAlign=top;spacingTop={spacing};"
            "align=center;",
            x, y, w, h,
        )
        if number is not None:
            self.raw(
                self.nid(), str(number),
                f"ellipse;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=none;fontColor={fill};"
                "fontSize=15;fontStyle=1;",
                x + w / 2 - 15, y + 6, 30, 30,
            )
        return cid

    def decision(self, x, y, label="GATE", size=58, fill="#795548") -> str:
        """Diamond decision / quality gate."""
        return self.box(
            x, y, size, size, label,
            f"rhombus;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;fontColor=#ffffff;"
            "fontSize=11;fontStyle=1;",
        )

    def terminator(self, x, y, w, h, label, fill="#C62828") -> str:
        """Hexagonal stop / terminal state."""
        return self.box(
            x, y, w, h, label,
            "shape=hexagon;perimeter=hexagonPerimeter2;whiteSpace=wrap;html=1;"
            f"fillColor={fill};strokeColor=none;fontColor=#ffffff;fontSize=11;fontStyle=1;",
        )

    # -- edges -------------------------------------------------------------
    def edge(self, source, target, label="", color="#0078D4", dashed=False,
             sx=None, sy=None, tx=None, ty=None, width=2, points=None,
             ldx=0, ldy=0, animated=False) -> str:
        """Orthogonal edge.

        sx/sy and tx/ty are draw.io exit/entry anchors in 0..1 (e.g. sx=1, sy=0.5
        leaves the right-hand mid-point). Pin them whenever an auto-routed edge
        crosses an icon. `points` is a list of (x, y) waypoints for manual routing.
        `ldx`/`ldy` nudge the label off the line.
        """
        style = (
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;strokeColor={color};"
            f"strokeWidth={width};fontSize=13;fontColor={color};endArrow=block;endFill=1;"
        )
        if dashed:
            style += "dashed=1;dashPattern=6 6;"
        if animated:
            style += "flowAnimation=1;"
        if sx is not None:
            style += f"exitX={sx};exitY={sy};exitDx=0;exitDy=0;"
        if tx is not None:
            style += f"entryX={tx};entryY={ty};entryDx=0;entryDy=0;"

        cid = self.nid()
        geo = '<mxGeometry relative="1" as="geometry">'
        if points:
            geo += '<Array as="points">' + "".join(
                f'<mxPoint x="{px}" y="{py}"/>' for px, py in points
            ) + "</Array>"
        if ldx or ldy:
            geo += f'<mxPoint x="{ldx}" y="{ldy}" as="offset"/>'
        geo += "</mxGeometry>"

        self.cells.append(
            f'<mxCell id="{cid}" value="{self.esc(label)}" style="{style}" edge="1" parent="1" '
            f'source="{source}" target="{target}">{geo}</mxCell>'
        )
        return cid

    # -- output ------------------------------------------------------------
    def save(self, path: str) -> str:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        inner = "\n".join(self.cells)
        xml = (
            '<mxfile host="app.diagrams.net">\n'
            f'  <diagram name="{self.esc(self.name)}" id="{self.esc(self.name)}">\n'
            '    <mxGraphModel dx="1400" dy="900" grid="0" gridSize="10" guides="1" tooltips="1" '
            'connect="1" arrows="1" fold="1" page="1" pageScale="1" '
            f'pageWidth="{self.W}" pageHeight="{self.H}" math="0" shadow="0">\n'
            "      <root>\n"
            '        <mxCell id="0"/>\n'
            '        <mxCell id="1" parent="0"/>\n'
            f"{inner}\n"
            "      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n"
        )
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(xml)
        print(f"wrote {path} ({len(self.cells)} cells)")
        return path
