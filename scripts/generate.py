"""Render the profile README's figures: one design system, a dark and a light file each.

Usage:
  GITHUB_TOKEN=... python scripts/generate.py AhmedDR200
  python scripts/generate.py AhmedDR200 --demo     # fake contribution data, for previewing

Writes assets/<name>-dark.svg and assets/<name>-light.svg for:
  header, stack, system, protocol, activity, insights, footer, and one btn-* per link.

The look follows magdy.digital's lab theme: green-black ink, one mint accent,
Anton for display, Archivo for text, JetBrains Mono for labels. Fonts live in
fonts/ and are subset into each SVG (fontTools), so every figure renders in its
real typeface on GitHub without loading anything from outside.
"""
import base64, io, json, math, os, random, sys, urllib.error, urllib.parse, urllib.request
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape

USER = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_USER", "")
DEMO = "--demo" in sys.argv
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "assets")
FONTS = os.path.join(ROOT, "fonts")

# ---- CONTENT ---------------------------------------------------------------
STACK = [
    ("Group 1", "Languages", [("Ts", "TypeScript", 1), ("Js", "JavaScript", 0), ("Py", "Python", 0)]),
    ("Group 2", "Backend", [("Nd", "Node.js", 1), ("Ns", "NestJS", 1), ("Ex", "Express", 0)]),
    ("Group 3", "Data", [("Pg", "PostgreSQL", 0), ("Mo", "MongoDB", 0), ("Sq", "SQLite", 0),
                         ("Pr", "Prisma", 0), ("Sz", "Sequelize", 0)]),
    ("Group 4", "Tooling", [("Dk", "Docker", 0), ("Lx", "Linux", 0), ("Gt", "Git", 0),
                            ("Gh", "GitHub", 0), ("Pm", "Postman", 0), ("Vc", "Vercel", 0)]),
    ("Group 5", "Principles", [("So", "SOLID", 0), ("Ca", "Clean Arch.", 0), ("Ms", "Microservices", 0),
                               ("Ra", "REST APIs", 0), ("Dp", "Design Patterns", 0), ("Sd", "System Design", 0)]),
]
PROTOCOL = [
    ("Understand", "the problem"),
    ("Define", "the requirements"),
    ("Design", "the architecture"),
    ("Build", "simple and reliable"),
    ("Measure", "test and optimize"),
    ("Ship", "deploy, monitor, iterate"),
]
LINKS = [  # file name, label, primary
    ("portfolio", "Portfolio", True),
    ("linkedin", "LinkedIn", False),
    ("leetcode", "LeetCode", False),
    ("email", "Email", False),
    ("resume", "Resume", False),
]

# ---- THEMES ----------------------------------------------------------------
THEMES = {
    "dark": dict(
        bg="#0A0F0B", panel="#0F1712", grid="#132017", line="#22322A", line2="#355041",
        ink="#E9EEE5", smoke="#8C9B8E", dim="#5B6C5F", mint="#4FD17F", mint_ink="#07120B",
        tint="#10301D", caution="#E6DC3A",
        heat=["#131C16", "#16422A", "#1F6A3D", "#34A15D", "#4FD17F"]),
    "light": dict(
        bg="#F4F6F0", panel="#FFFFFF", grid="#E4E9DF", line="#CBD4C6", line2="#A7B5A2",
        ink="#0E1510", smoke="#56655A", dim="#8B988D", mint="#1C8A4A", mint_ink="#F4F6F0",
        tint="#DDF0E3", caution="#CBBE16",
        heat=["#E2E7DC", "#BCE3C9", "#82CB9C", "#3FA968", "#1C8A4A"]),
}

FONT_FILES = {
    "display": "Anton-Regular.ttf",
    "text": "Archivo-Regular.ttf",
    "text-semi": "Archivo-SemiBold.ttf",
    "mono": "JetBrainsMono-Regular.ttf",
    "mono-bold": "JetBrainsMono-Bold.ttf",
    "arabic": "Rakkas-Regular.ttf",
}
FAMILY = {k: "pf-" + k for k in FONT_FILES}  # private names: never collide with installed fonts

try:
    from fontTools.ttLib import TTFont
    from fontTools import subset as ftsubset
except ImportError:  # still renders, in fallback fonts
    TTFont = None

_metrics = {}


def advance(font, text, size, ls=0.0):
    """Width of a run in px, from the font's advances (no kerning: close enough for layout)."""
    if TTFont is None:
        return len(text) * size * (0.6 if "mono" in font else 0.5) + ls * len(text)
    if font not in _metrics:
        f = TTFont(os.path.join(FONTS, FONT_FILES[font]))
        _metrics[font] = (f.getBestCmap(), f["hmtx"].metrics, f["head"].unitsPerEm)
    cmap, hmtx, upm = _metrics[font]
    w = sum(hmtx[cmap[ord(c)]][0] if ord(c) in cmap else upm * .5 for c in text)
    return w * size / upm + ls * len(text)


class Doc:
    """One SVG: collects markup and the characters each font needs."""

    def __init__(self, w, h, T, label):
        self.w, self.h, self.T, self.label = w, h, T, label
        self.body, self.css, self.defs = [], [], []
        self.used = {k: set() for k in FONT_FILES}

    def add(self, *parts):
        self.body.extend(parts)

    def text(self, x, y, s, font="mono", size=12, fill=None, anchor="start", ls=0, attrs="", cls=""):
        self.used[font].update(s)
        fill = fill or self.T["ink"]
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls}"' if ls else ""
        c = f' class="{cls}"' if cls else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FAMILY[font]}" font-size="{size}" '
                 f'fill="{fill}"{a}{l}{c}{attrs}>{escape(s)}</text>')

    def spans(self, x, y, parts, font="mono", size=12, anchor="start", ls=0, attrs=""):
        """parts: [(text, fill, font-or-None)]"""
        out = []
        for s, fill, f in parts:
            f = f or font
            self.used[f].update(s)
            out.append(f'<tspan font-family="{FAMILY[f]}" fill="{fill}">{escape(s)}</tspan>')
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls}"' if ls else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FAMILY[font]}" font-size="{size}"{a}{l}{attrs} '
                 f'xml:space="preserve">{"".join(out)}</text>')

    def _faces(self):
        faces = []
        for key, chars in self.used.items():
            if not chars or TTFont is None:
                continue
            opts = ftsubset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["*"]
            opts.name_IDs = []
            opts.notdef_outline = True
            font = ftsubset.load_font(os.path.join(FONTS, FONT_FILES[key]), opts)
            sub = ftsubset.Subsetter(opts)
            sub.populate(text="".join(sorted(chars)) + " ")
            sub.subset(font)
            buf = io.BytesIO()
            ftsubset.save_font(font, buf, opts)
            b64 = base64.b64encode(buf.getvalue()).decode()
            faces.append(f"@font-face{{font-family:{FAMILY[key]};src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
        return "".join(faces)

    def render(self):
        w, h = self.w, self.h
        base = ("text{font-kerning:normal}"
                "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(self.label)}">',
            f"<title>{escape(self.label)}</title>",
            f"<style>{self._faces()}{base}{''.join(self.css)}</style>",
            f"<defs>{''.join(self.defs)}</defs>",
            *self.body,
            "</svg>"])


# ---- SHARED PIECES ---------------------------------------------------------

def card(d, grid=True, r=12):
    """Rounded sheet with a faint lab grid that fades towards the edges."""
    T, w, h = d.T, d.w, d.h
    d.defs.append(f'<clipPath id="sheet"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>')
    d.add(f'<rect width="{w}" height="{h}" rx="{r}" fill="{T["bg"]}"/>')
    if grid:
        d.defs.append(
            f'<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">'
            f'<path d="M24 0H0V24" fill="none" stroke="{T["grid"]}" stroke-width="1"/></pattern>'
            f'<radialGradient id="fade" cx="50%" cy="45%" r="75%"><stop offset="0" stop-color="#fff"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
            f'<mask id="gridmask"><rect width="{w}" height="{h}" fill="url(#fade)"/></mask>')
        d.add(f'<rect width="{w}" height="{h}" fill="url(#grid)" mask="url(#gridmask)" clip-path="url(#sheet)"/>')


def card_border(d, r=12):
    d.add(f'<rect x=".5" y=".5" width="{d.w-1}" height="{d.h-1}" rx="{r-.5}" fill="none" stroke="{d.T["line"]}"/>')


def crop_marks(d, x, y, w, h, n=10, color=None):
    c = color or d.T["mint"]
    p = (f"M{x} {y+n}V{y}H{x+n} M{x+w-n} {y}H{x+w}V{y+n} "
         f"M{x+w} {y+h-n}V{y+h}H{x+w-n} M{x+n} {y+h}H{x}V{y+h-n}")
    d.add(f'<path d="{p}" fill="none" stroke="{c}" stroke-width="1.5"/>')


def fig_head(d, fig, title, right):
    T = d.T
    d.spans(40, 42, [(f"FIG. {fig}", T["mint"], "mono-bold"), ("   " + title.upper(), T["ink"], None)],
            size=11.5, ls=2)
    d.text(d.w - 40, 42, right.upper(), size=10.5, fill=T["smoke"], anchor="end", ls=1.6)
    d.add(f'<line x1="40" y1="60.5" x2="{d.w-40}" y2="60.5" stroke="{T["line"]}"/>')


def fig_foot(d, left, right):
    T = d.T
    y = d.h - 24
    d.add(f'<line x1="40" y1="{y-20.5}" x2="{d.w-40}" y2="{y-20.5}" stroke="{T["line"]}"/>')
    d.text(40, y, left.upper(), size=9.5, fill=T["dim"], ls=1.6)
    d.text(d.w - 40, y, right.upper(), size=9.5, fill=T["dim"], anchor="end", ls=1.6)


def element_tile(d, x, y, s, number, symbol, name=None, filled=False, sym_size=None, stroke=None):
    T = d.T
    fill = T["mint"] if filled else T["panel"]
    ink = T["mint_ink"] if filled else T["ink"]
    sub = T["mint_ink"] if filled else T["smoke"]
    d.add(f'<rect x="{x+.5}" y="{y+.5}" width="{s-1}" height="{s-1}" rx="3" fill="{fill}" '
          f'stroke="{stroke or (T["mint"] if filled else T["line2"])}"/>')
    d.text(x + 7, y + 14, str(number), size=round(max(8, s * .11), 1), fill=sub,
           attrs=' opacity=".8"' if filled else "")
    ss = sym_size or round(s * .36, 1)
    d.text(x + s / 2, y + s * (.56 if name else .68), symbol, font="text-semi", size=ss, fill=ink, anchor="middle")
    if name:
        size = min(s * .12, (s - 12) / max(1, advance("text", name, 1)))
        d.text(x + s / 2, y + s - 11, name, font="text", size=round(size, 1), fill=sub, anchor="middle")


# ---- HEADER ----------------------------------------------------------------

def header(T):
    W, H = 1000, 600
    d = Doc(W, H, T, "Ahmed Magdy. Backend Engineer and API architect. TypeScript, Node.js, NestJS.")
    card(d)
    d.css.append(
        "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1.1s steps(1) infinite}"
        "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}.pulse{animation:pulse 2.4s ease-in-out infinite}"
        "@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}"
        ".rise{animation:rise .9s cubic-bezier(.2,.7,.2,1) both}")

    # top bar: the › مجدي▁ mark and the file number
    d.text(40, 50, "›", font="text-semi", size=30, fill=T["mint"])
    d.text(62, 50, "مجدي", font="arabic", size=30, fill=T["ink"])
    d.add(f'<rect class="blink" x="124" y="45" width="15" height="4.5" fill="{T["mint"]}"/>')
    d.spans(W - 40, 44, [("PERSONNEL FILE   ", T["smoke"], None), ("012", T["ink"], "mono-bold")],
            size=10.5, anchor="end", ls=2)
    d.add(f'<line x1="40" y1="74.5" x2="{W-40}" y2="74.5" stroke="{T["line"]}"/>')
    d.add(f'<circle class="pulse" cx="44" cy="96" r="3.5" fill="{T["mint"]}"/>')
    d.text(56, 100, "BACKEND ENGINEER / CAIRO, EG", size=10, fill=T["smoke"], ls=2)
    d.text(W - 40, 100, "30.0444° N / 31.2357° E", size=10, fill=T["dim"], anchor="end", ls=1.6)
    d.add(f'<line x1="40" y1="118.5" x2="{W-40}" y2="118.5" stroke="{T["line"]}"/>')

    # left: element tile, name, role, line
    d.add('<g class="rise">')
    element_tile(d, 40, 156, 50, 95, "Am", sym_size=20, stroke=T["mint"])
    d.text(104, 176, "THE LABORATORY OF", size=10, fill=T["smoke"], ls=2.2)
    d.text(104, 194, "BACKEND ENGINEERING", size=10, fill=T["smoke"], ls=2.2)
    d.add("</g>")

    size = 124
    cap = size * 1760 / 2048
    y1 = 228 + cap
    y2 = y1 + cap + 16
    d.add('<g class="rise" style="animation-delay:.12s">')
    d.text(36, y1, "AHMED", font="display", size=size, fill=T["ink"])
    d.add("</g>")
    d.add('<g class="rise" style="animation-delay:.24s">')
    d.text(36, y2, "MAGDY", font="display", size=size, fill=T["mint"])
    wm = advance("display", "MAGDY", size)
    d.add(f'<rect x="{36 + wm + 8:.1f}" y="{y2 - 24:.1f}" width="24" height="24" fill="{T["ink"]}"/>')
    d.add("</g>")

    d.add('<g class="rise" style="animation-delay:.36s">')
    d.spans(40, y2 + 46, [("BACKEND ENGINEER", T["ink"], None), ("  /  ", T["mint"], None),
                          ("API ARCHITECT", T["smoke"], None)], size=12.5, ls=2.4)
    d.text(40, y2 + 76, "Turning complex problems into scalable systems.", font="text", size=16, fill=T["smoke"])
    d.add("</g>")

    # right: the engineer as an atom. Three shells, one per core technology.
    cx, cy, rx, ry = 735, 316, 168, 56
    shells = [(0, "TypeScript", 7.5), (60, "Node.js", 10.5), (120, "NestJS", 13.5)]
    d.add(f'<circle cx="{cx}" cy="{cy}" r="{rx + 22}" fill="none" stroke="{T["line"]}" stroke-dasharray="2 6"/>')
    for i, (rot, name, dur) in enumerate(shells):
        path = f"M{cx - rx} {cy}a{rx} {ry} 0 1 0 {2 * rx} 0a{rx} {ry} 0 1 0 {-2 * rx} 0"
        d.defs.append(f'<path id="orbit{i}" d="{path}" transform="rotate({rot} {cx} {cy})"/>')
        d.add(f'<use href="#orbit{i}" fill="none" stroke="{T["line2"]}" stroke-width="1"/>')
    d.defs.append(f'<radialGradient id="glow"><stop offset="0" stop-color="{T["mint"]}" stop-opacity=".55"/>'
                  f'<stop offset="1" stop-color="{T["mint"]}" stop-opacity="0"/></radialGradient>')
    for i, (rot, name, dur) in enumerate(shells):
        for k, phase in enumerate((0, .5) if i == 1 else (0,)):
            begin = -dur * (phase + i * .23)
            d.add(f'<g><circle r="11" fill="url(#glow)"/><circle r="4" fill="{T["mint"]}"/>'
                  f'<animateMotion dur="{dur}s" begin="{begin:.2f}s" repeatCount="indefinite" rotate="0">'
                  f'<mpath href="#orbit{i}"/></animateMotion></g>')
    # legend: which shell is which
    items = [f"SHELL {i + 1}  {name.upper()}" for i, (rot, name, dur) in enumerate(shells)]
    widths = [advance("mono", t, 9.5, 1.4) + 18 for t in items]
    lx = cx - (sum(widths) + 16 * (len(items) - 1)) / 2
    for t, w in zip(items, widths):
        d.add(f'<circle cx="{lx + 4:.1f}" cy="{cy + rx + 33}" r="3" fill="{T["mint"]}"/>')
        d.text(lx + 14, cy + rx + 36.5, t, size=9.5, fill=T["smoke"], ls=1.4)
        lx += w + 16

    # nucleus: the element card
    s = 124
    x, y = cx - s / 2, cy - s / 2
    d.add(f'<rect x="{x - 10}" y="{y - 10}" width="{s + 20}" height="{s + 20}" rx="6" fill="{T["bg"]}"/>')
    d.add(f'<rect x="{x + .5}" y="{y + .5}" width="{s - 1}" height="{s - 1}" rx="4" fill="{T["panel"]}" '
          f'stroke="{T["mint"]}" stroke-width="1.5"/>')
    d.text(x + 11, y + 20, "95", font="mono-bold", size=12, fill=T["mint"])
    d.text(x + s - 11, y + 20, "A·M", size=10, fill=T["smoke"], anchor="end", ls=1)
    d.text(cx, y + 80, "Am", font="text-semi", size=52, fill=T["ink"], anchor="middle")
    d.text(cx, y + 100, "Ahmed Magdy", font="text", size=12, fill=T["smoke"], anchor="middle")
    crop_marks(d, x - 6, y - 6, s + 12, s + 12, n=9)
    # the Mg badge, as on magdy.digital
    element_tile(d, x + s - 20, y + s - 12, 42, 12, "Mg", filled=True, sym_size=17)
    d.text(cx, cy + rx + 60, "FIG. 01 — THE ENGINEER, AS AN ELEMENT", size=9.5, fill=T["dim"], anchor="middle", ls=1.6)

    # bottom strip
    yb = H - 44
    d.add(f'<rect x="0" y="{yb}" width="{W}" height="2" fill="{T["caution"]}" clip-path="url(#sheet)"/>')
    for x, s, a in ((40, "PRECISE BY DESIGN", "start"), (W / 2, "BUILT FOR PRODUCTION", "middle"),
                    (W - 40, "HANDLE WITH CARE", "end")):
        d.text(x, H - 17, s, size=9.5, fill=T["smoke"], anchor=a, ls=3)
    card_border(d)
    return d.render()


# ---- STACK -----------------------------------------------------------------

def stack(T):
    W = 1000
    tile, gap, row = 88, 10, 100
    top = 88
    H = top + row * len(STACK) + 58
    n = sum(len(g[2]) for g in STACK)
    d = Doc(W, H, T, "The stack as a periodic table: TypeScript, JavaScript, Python; Node.js, NestJS, Express; "
                     "PostgreSQL, MongoDB, SQLite, Prisma, Sequelize; Docker, Linux, Git, GitHub, Postman, Vercel; "
                     "SOLID, Clean Architecture, Microservices, REST APIs, Design Patterns, System Design.")
    card(d)
    d.css.append("@keyframes tin{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}"
                 ".t{animation:tin .6s cubic-bezier(.2,.7,.2,1) both}")
    fig_head(d, "02", "The periodic table of my stack", f"{n} elements · {len(STACK)} groups")
    k = 0
    x0 = 214
    for r, (grp, name, items) in enumerate(STACK):
        y = top + r * row
        d.text(40, y + 38, grp.upper(), size=9.5, fill=T["dim"], ls=1.8)
        d.text(40, y + 60, name, font="text-semi", size=18, fill=T["ink"])
        for c, (sym, label, core) in enumerate(items):
            k += 1
            d.add(f'<g class="t" style="animation-delay:{.05 * k:.2f}s">')
            element_tile(d, x0 + c * (tile + gap), y, tile, f"{k:02d}", sym, label, filled=bool(core))
            d.add("</g>")
    # key
    kx = x0 + 6 * (tile + gap) + 28
    d.add(f'<line x1="{kx - 14.5}" y1="{top}" x2="{kx - 14.5}" y2="{top + row * len(STACK) - 12}" stroke="{T["line"]}"/>')
    d.text(kx, top + 14, "KEY", font="mono-bold", size=10, fill=T["mint"], ls=2)
    for i, (filled, a, b) in enumerate(((True, "CORE", "daily drivers"), (False, "SUPPORTING", "used in production"))):
        y = top + 40 + i * 44
        d.add(f'<rect x="{kx + .5}" y="{y - 11.5}" width="15" height="15" rx="2" '
              f'fill="{T["mint"] if filled else T["panel"]}" stroke="{T["mint"] if filled else T["line2"]}"/>')
        d.text(kx + 26, y, a, size=10, fill=T["ink"], ls=1.6)
        d.text(kx + 26, y + 16, b, font="text", size=12, fill=T["smoke"])
    d.text(kx, top + 152, "READING A TILE", size=9.5, fill=T["dim"], ls=1.6)
    for i, s in enumerate(("No. — order on this sheet", "Symbol — the shorthand", "Name — the technology")):
        d.text(kx, top + 176 + i * 20, s, font="text", size=12, fill=T["smoke"])
    fig_foot(d, "Groups ordered from language to principle", "Am / 95 · sheet 02")
    card_border(d)
    return d.render()


# ---- SYSTEM ----------------------------------------------------------------

def system(T):
    W, H = 1000, 470
    d = Doc(W, H, T, "Request path: client, API gateway, authentication, backend services; services read and write "
                     "a cache and a database, and hand slow work to a message queue processed by background workers.")
    card(d)
    fig_head(d, "03", "How I think about systems", "Schematic · not to scale")
    nw, nh = 150, 70
    N = {
        "client": (40, 160, "01", "Client", "HTTPS · JSON", False),
        "gateway": (232, 160, "02", "API Gateway", "ROUTING · RATE LIMIT", False),
        "auth": (424, 160, "03", "Auth", "JWT · RBAC", False),
        "svc": (616, 160, "04", "Services", "NESTJS MODULES", False),
        "cache": (810, 92, "05", "Cache", "IN-MEMORY · TTL", True),
        "db": (810, 228, "06", "Database", "POSTGRESQL", True),
        "queue": (616, 330, "07", "Message Queue", "ASYNC EVENTS", False),
        "workers": (810, 330, "08", "Workers", "RETRIES · IDEMPOTENT", False),
    }
    cyc = 7.0
    E = [  # from, to, path, start, end (fractions of the cycle)
        ("client", "gateway", "M190 195H232", .04, .12),
        ("gateway", "auth", "M382 195H424", .14, .22),
        ("auth", "svc", "M574 195H616", .24, .32),
        ("svc", "cache", "M766 185H788V127H810", .36, .46),
        ("svc", "db", "M766 205H788V263H810", .36, .46),
        ("svc", "queue", "M691 230V330", .50, .60),
        ("queue", "workers", "M766 365H810", .64, .72),
        ("workers", "db", "M885 330V298", .76, .84),
    ]
    arrive = {"gateway": .12, "auth": .22, "svc": .32, "cache": .46, "db": .46, "queue": .60, "workers": .72}
    d.defs.append(f'<marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" '
                  f'orient="auto-start-reverse"><path d="M0 0L8 4L0 8z" fill="{T["line2"]}"/></marker>')
    for a, b, p, t0, t1 in E:
        d.add(f'<path d="{p}" fill="none" stroke="{T["line2"]}" stroke-width="1.5" marker-end="url(#arr)"/>')
    for key, (x, y, idx, name, sub, store) in N.items():
        w = nw
        d.add(f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{nh - 1}" rx="4" '
              f'fill="{T["tint"] if store else T["panel"]}" stroke="{T["mint"] if store else T["line2"]}" '
              f'stroke-opacity="{.7 if store else 1}"/>')
        if key in arrive:
            t = arrive[key]
            d.add(f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{nh - 1}" rx="4" fill="none" '
                  f'stroke="{T["mint"]}" stroke-width="2" opacity="0">'
                  f'<animate attributeName="opacity" dur="{cyc}s" repeatCount="indefinite" '
                  f'values="0;0;1;0;0" keyTimes="0;{t:.3f};{t + .01:.3f};{min(t + .12, .98):.3f};1"/></rect>')
        d.text(x + 12, y + 20, idx, font="mono-bold", size=9.5, fill=T["mint"])
        if store:
            d.text(x + w - 12, y + 20, "STORE", size=8.5, fill=T["mint"], anchor="end", ls=1.4)
        d.text(x + 12, y + 44, name, font="text-semi", size=16, fill=T["ink"])
        d.text(x + 12, y + 60, sub, size=8.5, fill=T["smoke"], ls=1)
    d.add(f'<circle cx="46" cy="140" r="3" fill="{T["mint"]}"><animate attributeName="opacity" dur="{cyc}s" '
          f'repeatCount="indefinite" values="1;.2;1" keyTimes="0;.5;1"/></circle>')
    d.text(56, 143, "REQUEST IN", size=8.5, fill=T["smoke"], ls=1.4)
    for i, (a, b, p, t0, t1) in enumerate(E):
        d.add(f'<rect x="-4" y="-4" width="8" height="8" fill="{T["mint"]}" opacity="0">'
              f'<animateMotion dur="{cyc}s" repeatCount="indefinite" path="{p}" calcMode="linear" '
              f'keyPoints="0;0;1;1" keyTimes="0;{t0:.3f};{t1:.3f};1"/>'
              f'<animate attributeName="opacity" dur="{cyc}s" repeatCount="indefinite" '
              f'values="0;0;1;1;0;0" keyTimes="0;{t0 - .001:.3f};{t0:.3f};{t1:.3f};{t1 + .001:.3f};1"/></rect>')
    d.text(40, 350, "SYNC PATH", size=9.5, fill=T["dim"], ls=1.6)
    d.text(40, 370, "01 → 04: one request, checked", font="text", size=12.5, fill=T["smoke"])
    d.text(40, 388, "once at the edge, then trusted.", font="text", size=12.5, fill=T["smoke"])
    d.text(330, 350, "ASYNC PATH", size=9.5, fill=T["dim"], ls=1.6)
    d.text(330, 370, "07 → 08: slow work leaves the", font="text", size=12.5, fill=T["smoke"])
    d.text(330, 388, "request and retries safely.", font="text", size=12.5, fill=T["smoke"])
    fig_foot(d, "Secure by design  ·  Modular by default  ·  Scalable by intention", "sheet 03")
    card_border(d)
    return d.render()


# ---- PROTOCOL --------------------------------------------------------------

def protocol(T):
    W, H = 1000, 250
    d = Doc(W, H, T, "Protocol: understand the problem, define the requirements, design the architecture, "
                     "build the simplest reliable solution, test and optimize, deploy, monitor and iterate.")
    card(d)
    fig_head(d, "04", "Protocol", "Same six steps, every time")
    n = len(PROTOCOL)
    x0, x1, ry = 40, W - 40, 112
    step = (x1 - x0) / n
    cyc = 9.0
    d.add(f'<line x1="{x0}" y1="{ry}" x2="{x1}" y2="{ry}" stroke="{T["line2"]}" stroke-width="1.5"/>')
    d.css.append(f"@keyframes run{{0%{{transform:scaleX(0)}}85%,100%{{transform:scaleX(1)}}}}"
                 f".run{{transform-origin:{x0}px {ry}px;transform-box:view-box;animation:run {cyc}s linear infinite}}")
    d.add(f'<line class="run" x1="{x0}" y1="{ry}" x2="{x1}" y2="{ry}" stroke="{T["mint"]}" stroke-width="2"/>')
    for i, (title, sub) in enumerate(PROTOCOL):
        x = x0 + i * step
        t = .85 * (i * step) / (x1 - x0)
        d.text(x, ry - 20, f"{i + 1:02d}", font="mono-bold", size=11, fill=T["mint"], ls=1)
        d.add(f'<rect x="{x - .5}" y="{ry - 6}" width="12" height="12" fill="{T["bg"]}" stroke="{T["line2"]}" stroke-width="1.5"/>')
        d.add(f'<rect x="{x + 2}" y="{ry - 3.5}" width="7" height="7" fill="{T["mint"]}" opacity="0">'
              f'<animate attributeName="opacity" dur="{cyc}s" repeatCount="indefinite" '
              f'values="0;0;1;1;0" keyTimes="0;{t:.3f};{t + .005:.3f};.97;1"/></rect>')
        d.text(x, ry + 38, title, font="text-semi", size=18, fill=T["ink"])
        d.text(x, ry + 58, sub, font="text", size=12.5, fill=T["smoke"])
    fig_foot(d, "Complexity is easy. Simplicity is engineering.", "sheet 04")
    card_border(d)
    return d.render()


# ---- ACTIVITY --------------------------------------------------------------

QUERY = """
query($login:String!,$from:DateTime!,$to:DateTime!){
  user(login:$login){
    contributionsCollection(from:$from,to:$to){
      contributionCalendar{ weeks{contributionDays{date contributionCount}} }
    }
  }
}"""


def fetch_days():
    if DEMO:
        random.seed(7)
        d0 = date.today() - timedelta(days=364)
        out = OrderedDict()
        for i in range(365):
            dd = d0 + timedelta(days=i)
            out[dd.isoformat()] = 0 if random.random() < 0.22 else int(random.expovariate(1 / 9))
        return out
    token = os.environ["GITHUB_TOKEN"]
    now = datetime.now(timezone.utc)
    body = json.dumps({"query": QUERY, "variables": {
        "login": USER,
        "from": (now - timedelta(days=364)).strftime("%Y-%m-%dT00:00:00Z"),
        "to": now.strftime("%Y-%m-%dT%H:%M:%SZ")}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data:
        raise SystemExit(data["errors"])
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return OrderedDict((x["date"], x["contributionCount"]) for w in weeks for x in w["contributionDays"])


def streaks(days):
    items = [(date.fromisoformat(k), v) for k, v in days.items()]
    best, cur, start = (0, None, None), 0, None
    for dd, v in items:
        if v > 0:
            if cur == 0:
                start = dd
            cur += 1
            if cur > best[0]:
                best = (cur, start, dd)
        else:
            cur = 0
    rev = items[::-1]
    i = 1 if rev and rev[0][1] == 0 else 0  # today may still be empty
    cs, cstart, cend = 0, None, None
    while i < len(rev) and rev[i][1] > 0:
        cs += 1; cstart = rev[i][0]; cend = cend or rev[i][0]; i += 1
    return (cs, cstart, cend), best


def fmt(dd):
    return dd.strftime("%b %-d").upper() if dd else "—"


def activity(T, days):
    W, H = 1000, 396
    total = sum(days.values())
    active = sum(1 for v in days.values() if v > 0)
    (cs, c0, c1), (bs, b0, b1) = streaks(days)
    peak_day, peak = max(days.items(), key=lambda kv: kv[1]) if days else (None, 0)
    d = Doc(W, H, T, f"GitHub activity, last 365 days: {total} contributions, {active} active days, "
                     f"current streak {cs} days, longest streak {bs} days.")
    card(d)
    today = date.today()
    fig_head(d, "05", "Lab log", f"Last 365 days · updated {today.strftime('%d %b %Y')}")
    stats = [
        ("CONTRIBUTIONS", f"{total:,}", "in the last year"),
        ("ACTIVE DAYS", f"{active}", f"{active / max(1, len(days)):.0%} of the year"),
        ("CURRENT STREAK", f"{cs}", f"{fmt(c0)} — {fmt(c1)}" if cs else "starts with the next commit"),
        ("LONGEST STREAK", f"{bs}", f"{fmt(b0)} — {fmt(b1)}" if bs else "—"),
        ("BEST DAY", f"{peak}", fmt(date.fromisoformat(peak_day)) if peak_day and peak else "—"),
    ]
    cw = (W - 80) / len(stats)
    for i, (label, val, sub) in enumerate(stats):
        x = 40 + i * cw + (0 if i == 0 else 20)
        if i:
            d.add(f'<line x1="{40 + i * cw:.1f}" y1="84" x2="{40 + i * cw:.1f}" y2="160" stroke="{T["line"]}"/>')
        d.text(x, 94, label, size=9.5, fill=T["smoke"], ls=1.6)
        d.text(x, 140, val, font="display", size=40, fill=T["mint"] if i == 0 else T["ink"])
        d.text(x, 158, sub, size=9, fill=T["dim"], ls=.6)

    # heatmap: weeks are columns, Sunday on top, as on GitHub
    items = list(days.items())
    first = date.fromisoformat(items[0][0])
    pad = (first.weekday() + 1) % 7
    mx = max(days.values()) or 1
    weeks = math.ceil((pad + len(items)) / 7)
    gx, gy = 72, 212
    stepc = (W - 40 - gx + 3.6) / weeks
    cell = round(stepc - 3.6, 2)
    d.css.append("@keyframes cin{from{opacity:0}to{opacity:1}}.c{animation:cin .5s ease both}")
    for lbl, row in (("MON", 1), ("WED", 3), ("FRI", 5)):
        d.text(gx - 12, gy + row * stepc + cell - 2, lbl, size=8.5, fill=T["dim"], anchor="end", ls=1)
    last_month = None
    for i, (k, v) in enumerate(items):
        dd = date.fromisoformat(k)
        col, row = divmod(pad + i, 7)
        x, y = gx + col * stepc, gy + row * stepc
        if row == 0 and dd.day <= 7:
            m = dd.strftime("%b").upper()
            if m != last_month and col < weeks - 2:
                d.text(x, gy - 10, m, size=8.5, fill=T["dim"], ls=1)
                last_month = m
        if v <= 0:
            lv = 0
        else:
            q = v / mx
            lv = 1 if q < .25 else 2 if q < .5 else 3 if q < .75 else 4
        d.add(f'<rect class="c" style="animation-delay:{col * .012:.3f}s" x="{x:.1f}" y="{y:.1f}" '
              f'width="{cell}" height="{cell}" rx="2" fill="{T["heat"][lv]}"/>')
    col, row = divmod(pad + len(items) - 1, 7)
    x, y = gx + col * stepc, gy + row * stepc
    d.add(f'<rect x="{x - 2:.1f}" y="{y - 2:.1f}" width="{cell + 4}" height="{cell + 4}" rx="3" fill="none" '
          f'stroke="{T["mint"]}" stroke-width="1.2"><animate attributeName="opacity" values="1;.2;1" dur="2.4s" '
          f'repeatCount="indefinite"/></rect>')
    ly = H - 24
    d.add(f'<line x1="40" y1="{ly - 20.5}" x2="{W - 40}" y2="{ly - 20.5}" stroke="{T["line"]}"/>')
    d.text(40, ly, "ONE SQUARE = ONE DAY OF COMMITS, PULL REQUESTS, REVIEWS AND ISSUES", size=9.5, fill=T["dim"], ls=1.4)
    lx = W - 40 - 5 * 16 - 44
    d.text(lx - 8, ly, "LESS", size=9, fill=T["dim"], anchor="end", ls=1.2)
    for i, c in enumerate(T["heat"]):
        d.add(f'<rect x="{lx + i * 16}" y="{ly - 10}" width="12" height="12" rx="2" fill="{c}"/>')
    d.text(lx + 5 * 16 + 4, ly, "MORE", size=9, fill=T["dim"], ls=1.2)
    card_border(d)
    return d.render()


# ---- INSIGHTS --------------------------------------------------------------
# Field notes: counts from the contribution collection, and a few readings of
# public commits (hour, weekday, message) and owned repositories (languages).
# Only public data and totals are drawn; no private repo name or message is.

IQUERY = """
query($login:String!){
  user(login:$login){
    createdAt
    followers{ totalCount }
    repositories(ownerAffiliations:OWNER, isFork:false, first:100){
      totalCount
      nodes{ stargazerCount languages(first:10){ edges{ size node{ name } } } }
    }
    contributionsCollection{
      totalCommitContributions totalPullRequestContributions
      totalPullRequestReviewContributions totalIssueContributions
      restrictedContributionsCount
      commitContributionsByRepository(maxRepositories:100){ repository{ isPrivate } contributions{ totalCount } }
      pullRequestContributionsByRepository(maxRepositories:100){ repository{ isPrivate } contributions{ totalCount } }
      issueContributionsByRepository(maxRepositories:100){ repository{ isPrivate } contributions{ totalCount } }
      pullRequestReviewContributionsByRepository(maxRepositories:100){ repository{ isPrivate } contributions{ totalCount } }
    }
  }
}"""

STOP = set("""a an and are as at be been but by for from has have in into is it its of on or so the this that to was
were with when what why how not no yes all any can will just now new more also than then there their our your you
we i me my via per use using used make made get got set out off up down over only very own each both same such
skip actions action merge merged pull request branch main master update updated updates fix fixes fixed feat feature
add added adds chore refactor docs doc wip test tests style readme initial commit version bump release ci build""".split())

SYMBOLS = {"TypeScript": "Ts", "JavaScript": "Js", "Python": "Py", "CSS": "Cs", "HTML": "Ht", "SCSS": "Sc",
           "Shell": "Sh", "Dockerfile": "Df", "Go": "Go", "Java": "Jv", "Dart": "Dt", "Pug": "Pu", "EJS": "Ej"}


def gh_get(url, token, tries=4):
    """GET with a polite wait when the search API's rate limit (30 a minute) says so."""
    import time
    req = urllib.request.Request(url, headers={"Authorization": f"bearer {token}", "User-Agent": "profile-figures",
                                               "Accept": "application/vnd.github+json"})
    for k in range(tries):
        try:
            return json.load(urllib.request.urlopen(req))
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429) or k == tries - 1:
                raise
            reset = e.headers.get("Retry-After") or max(0, int(e.headers.get("X-RateLimit-Reset", 0)) - int(time.time()))
            time.sleep(min(65, int(reset or 20) + 1))


def fetch_insights():
    if DEMO:
        random.seed(3)
        commits = [(datetime(2026, 1, 1) + timedelta(hours=random.gauss(23, 4) % 24, days=random.randint(0, 300)),
                    random.choice(["feat: add orders api", "fix: token refresh", "refactor: payments module",
                                   "docs: readme", "fix: calendar timezone", "Calendar: booking slots"]))
                   for _ in range(400)]
        return dict(created=date(2021, 11, 14), followers=44, repos=50, stars=30,
                    langs=[("TypeScript", .71), ("JavaScript", .10), ("CSS", .10), ("Python", .02)],
                    counts=dict(commits=47, prs=18, reviews=0, issues=1, private=806), commits=commits)
    token = os.environ["GITHUB_TOKEN"]
    body = json.dumps({"query": IQUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body,
                                 {"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    u = json.load(urllib.request.urlopen(req))["data"]["user"]
    c = u["contributionsCollection"]
    # Private work = everything counted minus what was counted in public repos. This holds for any token:
    # one that cannot see private work reports it as restricted; one with read:user counts it in the totals
    # but does not list those repos. Only the sum is drawn; no private repository is named.
    counted = c["restrictedContributionsCount"] + c["totalCommitContributions"] + \
        c["totalPullRequestContributions"] + c["totalIssueContributions"] + c["totalPullRequestReviewContributions"]
    public = sum(r["contributions"]["totalCount"]
                 for key in ("commitContributionsByRepository", "pullRequestContributionsByRepository",
                             "issueContributionsByRepository", "pullRequestReviewContributionsByRepository")
                 for r in c[key] if not r["repository"]["isPrivate"])
    private = max(0, counted - public)
    sizes, stars = {}, 0
    for r in u["repositories"]["nodes"]:
        stars += r["stargazerCount"]
        for e in r["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    tot = sum(sizes.values()) or 1
    langs = sorted(((k, v / tot) for k, v in sizes.items()), key=lambda kv: -kv[1])
    commits = []
    try:  # public commits only, newest first, up to 1000
        for page in range(1, 11):
            q = urllib.parse.quote(f"author:{USER} is:public")
            res = gh_get(f"https://api.github.com/search/commits?q={q}&sort=author-date&per_page=100&page={page}", token)
            for it in res.get("items", []):
                when = datetime.fromisoformat(it["commit"]["author"]["date"].replace("Z", "+00:00"))
                commits.append((when, it["commit"]["message"].split("\n")[0]))
            if len(res.get("items", [])) < 100:
                break
    except Exception as e:  # search is a bonus: the card says so if it is missing
        print("commit search skipped:", e)
    return dict(created=date.fromisoformat(u["createdAt"][:10]), followers=u["followers"]["totalCount"],
                repos=u["repositories"]["totalCount"], stars=stars, langs=langs,
                counts=dict(commits=c["totalCommitContributions"], prs=c["totalPullRequestContributions"],
                            reviews=c["totalPullRequestReviewContributions"], issues=c["totalIssueContributions"],
                            private=private), commits=commits)


KINDS = [  # checked in order; the first group with a word in the message wins
    ("fix", "fix fixes fixed fixing bug bugs hotfix broken repair correct patch resolve resolves crash"),
    ("refactor", "refactor refactoring refactored clean cleanup rename simplify extract restructure reorganize "
                 "declutter revamp split tidy"),
    ("upkeep", "readme docs doc documentation bump chore ci test tests lint typo initial merge format formatting "
               "deploy config configs edits stats"),
    ("feat", "add adds added new implement implements introduce support create enable build feat feature features "
             "embed prepare launch"),
]


def kind_of(msg):
    words = set("".join(ch if ch.isalnum() else " " for ch in msg.lower()).split())
    for kind, keys in KINDS:
        if words & set(keys.split()):
            return kind
    return "other"


def fit(text, font, size, width, ls=0):
    """Largest size up to `size` at which text fits in width."""
    w = advance(font, text, size, ls)
    return size if w <= width else round(size * width / w, 1)


def insights(T, days, I):
    W = 1000
    cw_, ch_, gap = 296, 232, 16
    top = 196
    H = top + 2 * ch_ + gap + 64
    d = Doc(W, H, T, "Field notes: contribution breakdown, when I commit, which weekday I ship, what my commits "
                     "are made of, the languages in my repositories, and how long I have been on GitHub.")
    card(d)
    d.css.append("@keyframes gin{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}"
                 ".g{animation:gin .7s cubic-bezier(.2,.7,.2,1) both}"
                 "@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}"
                 ".bar{transform-box:fill-box;transform-origin:50% 100%;animation:grow .9s cubic-bezier(.2,.7,.2,1) both}")
    fig_head(d, "06", "Field notes", "Real data · redrawn daily")

    # counters
    c = I["counts"]
    stats = [("COMMITS", c["commits"], "this year"), ("PULL REQUESTS", c["prs"], "opened"),
             ("REVIEWS", c["reviews"], "given"), ("ISSUES", c["issues"], "filed"),
             ("CLASSIFIED", c["private"], "in private repos")]
    colw = (W - 80) / len(stats)
    for i, (label, val, sub) in enumerate(stats):
        x = 40 + i * colw + (0 if i == 0 else 20)
        if i:
            d.add(f'<line x1="{40 + i * colw:.1f}" y1="84" x2="{40 + i * colw:.1f}" y2="160" stroke="{T["line"]}"/>')
        d.text(x, 94, label, size=9.5, fill=T["mint"] if label == "CLASSIFIED" else T["smoke"], ls=1.6)
        if label == "CLASSIFIED":  # a redaction bar behind the number, for the joke
            vw = advance("display", f"{val:,}", 40)
            d.add(f'<rect x="{x - 4}" y="{108}" width="{vw + 8:.1f}" height="40" fill="{T["mint"]}" opacity=".12"/>')
        d.text(x, 140, f"{val:,}", font="display", size=40, fill=T["ink"])
        d.text(x, 158, sub, size=9, fill=T["dim"], ls=.6)

    cards = []

    def panel(i, code, label):
        col, row = i % 3, i // 3
        x, y = 40 + col * (cw_ + gap), top + row * (ch_ + gap)
        if cards:
            d.add("</g>")
        d.add(f'<g class="g" style="animation-delay:{.08 * i:.2f}s">')
        d.add(f'<rect x="{x + .5}" y="{y + .5}" width="{cw_ - 1}" height="{ch_ - 1}" rx="6" fill="{T["panel"]}" '
              f'stroke="{T["line2"]}"/>')
        d.text(x + 18, y + 28, label, size=9.5, fill=T["smoke"], ls=1.8)
        d.text(x + cw_ - 18, y + 28, code, font="mono-bold", size=9.5, fill=T["mint"], anchor="end", ls=1)
        cards.append(1)
        return x, y

    def verdict(x, y, s, size=30, color=None):
        d.text(x + 18, y + 70, s, font="display", size=fit(s, "display", size, cw_ - 36), fill=color or T["ink"])

    def caption(x, y, lines, y0=None):
        y0 = y0 or (y + ch_ - 20 - 17 * (len(lines) - 1))
        for k, ln in enumerate(lines):
            d.text(x + 18, y0 + k * 17, ln, font="text", size=12.5, fill=T["smoke"])

    commits = I["commits"]
    n = len(commits)

    # 1. chronotype: a 24-hour clock of commit times, in the committer's own time zone
    x, y = panel(0, "06.1", "CHRONOTYPE")
    hours = [0] * 24
    for when, _ in commits:
        hours[when.hour] += 1
    if n:
        peak = max(range(24), key=lambda h: hours[h])
        night = sum(hours[h] for h in (22, 23, 0, 1, 2, 3, 4)) / n
        kind = ("NIGHT OWL" if peak in (22, 23, 0, 1, 2, 3, 4) else "EARLY BIRD" if peak in (5, 6, 7, 8)
                else "DAY SHIFT" if peak in range(9, 18) else "EVENING SHIFT")
        verdict(x, y, kind, color=T["mint"])
        caption(x, y, [f"Peak hour: {peak:02d}:00.", f"{night:.0%} of commits land", "after 10 pm or", "before 5 am."],
                y0=y + 100)
        ccx, ccy, r0 = x + cw_ - 74, y + 148, 13
        mxh = max(hours) or 1
        d.add(f'<circle cx="{ccx}" cy="{ccy}" r="{r0 + 40}" fill="none" stroke="{T["line"]}"/>')
        d.add(f'<circle cx="{ccx}" cy="{ccy}" r="{r0 - 4}" fill="none" stroke="{T["line"]}"/>')
        for h in range(24):
            a = math.radians(h * 15 - 90)
            ln = 3 + 34 * hours[h] / mxh
            x1, y1 = ccx + r0 * math.cos(a), ccy + r0 * math.sin(a)
            x2, y2 = ccx + (r0 + ln) * math.cos(a), ccy + (r0 + ln) * math.sin(a)
            col = T["mint"] if h == peak else T["line2"] if hours[h] == 0 else T["heat"][3]
            d.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" '
                  f'stroke-width="4" stroke-linecap="round"/>')
        for h, lbl in ((0, "00"), (6, "06"), (12, "12"), (18, "18")):
            a = math.radians(h * 15 - 90)
            d.text(ccx + (r0 + 49) * math.cos(a), ccy + (r0 + 49) * math.sin(a) + 3, lbl, size=8.5,
                   fill=T["dim"], anchor="middle")
    else:
        verdict(x, y, "UNKNOWN")
        caption(x, y, ["Commit search was unavailable", "on this run."])

    # 2. week rhythm, from the contribution calendar
    x, y = panel(1, "06.2", "WEEK RHYTHM")
    wd = [0] * 7  # Sunday first
    for k, v in days.items():
        wd[(date.fromisoformat(k).weekday() + 1) % 7] += v
    names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    best = max(range(7), key=lambda i: wd[i])
    tot = sum(wd) or 1
    weekend = (wd[5] + wd[6]) / tot
    verdict(x, y, f"{names[best].upper()} PERSON")
    caption(x, y, [f"{names[best]}s are for shipping.", f"Weekend (Fri–Sat) share: {weekend:.0%}."], y0=y + 96)
    bw, bg_ = 26, 11
    bx = x + (cw_ - (7 * bw + 6 * bg_)) / 2
    base = y + ch_ - 34
    mxw = max(wd) or 1
    for i in range(7):
        hgt = max(3, 66 * wd[i] / mxw)
        col = T["mint"] if i == best else T["heat"][2] if i not in (5, 6) else T["line2"]
        d.add(f'<rect class="bar" style="animation-delay:{.4 + .05 * i:.2f}s" x="{bx + i * (bw + bg_):.1f}" '
              f'y="{base - hgt:.1f}" width="{bw}" height="{hgt:.1f}" rx="2" fill="{col}"/>')
        d.text(bx + i * (bw + bg_) + bw / 2, base + 16, "SMTWTFS"[i], size=9, fill=T["dim"], anchor="middle")

    # 3. commit diet: what the messages say
    x, y = panel(2, "06.3", "COMMIT DIET")
    kinds = {"feat": 0, "fix": 0, "refactor": 0, "upkeep": 0, "other": 0}
    words = {}
    for _, msg in commits:
        kinds[kind_of(msg)] += 1
        for w in "".join(ch if ch.isalnum() else " " for ch in msg.lower()).split():
            if len(w) >= 4 and w not in STOP and not w.isdigit():
                words[w] = words.get(w, 0) + 1
    if n:
        fx, ft = kinds["fix"], kinds["feat"]
        ratio = fx / ft if ft else float("inf")
        verdict(x, y, "THE FIXER" if ratio > 1.2 else "THE BUILDER" if ratio < .8 else "BALANCED DIET")
        sx, sw, sy = x + 18, cw_ - 36, y + 96
        segs = [("feat", "BUILD", T["mint"]), ("fix", "FIX", T["heat"][3]), ("refactor", "REFACTOR", T["heat"][2]),
                ("upkeep", "UPKEEP", T["heat"][1]), ("other", "OTHER", T["line2"])]
        cx_ = sx
        for key, lbl, col in segs:
            w = sw * kinds[key] / n
            if w > 0:
                d.add(f'<rect x="{cx_:.1f}" y="{sy}" width="{max(0, w - 2):.1f}" height="14" rx="2" fill="{col}"/>')
            cx_ += w
        for k, (key, lbl, col) in enumerate(segs):
            lx, ly = sx + (k % 3) * 88, sy + 36 + (k // 3) * 18
            d.add(f'<rect x="{lx}" y="{ly - 8}" width="8" height="8" rx="1" fill="{col}"/>')
            d.text(lx + 13, ly, f"{lbl} {kinds[key] / n:.0%}", size=8.5, fill=T["smoke"], ls=.8)
        if not ft:
            r = "All fixes, no features. Respect."
        elif fx >= ft:
            r = f"{fx / ft:.1f} fixes for every feature."
        else:
            r = f"One fix for every {ft / max(fx, 1):.1f} features."
        q = fx / ft if ft else 9
        quip = ("Either very careful or very brave." if q < .25 else "Somebody has to clean up." if q > 1.2
                else "A balanced diet.")
        caption(x, y, [r, quip])
    else:
        verdict(x, y, "UNKNOWN")
        caption(x, y, ["Commit search was unavailable."])

    # 4. isotopes: languages by bytes in owned repositories
    x, y = panel(3, "06.4", "ISOTOPES")
    langs = [l for l in I["langs"] if l[1] >= .005][:4]
    if langs:
        top_, share = langs[0]
        verdict(x, y, f"{share:.0%} {top_.upper()}", color=T["mint"])
        tile = 56
        for k, (name, sh) in enumerate(langs):
            tx = x + 18 + k * (tile + 9)
            element_tile(d, tx, y + 92, tile, f"{sh:.0%}", SYMBOLS.get(name, name[:2]), filled=(k == 0), sym_size=20)
            d.text(tx + tile / 2, y + 92 + tile + 14, name, font="text", size=fit(name, "text", 10.5, tile), fill=T["dim"],
                   anchor="middle")
        caption(x, y, [f"of every byte in my {I['repos']} repos."])

    # 5. stamina: longest streak and longest break
    x, y = panel(4, "06.5", "STAMINA")
    (cs, c0, c1), (bs, b0, b1) = streaks(days)
    items = [(date.fromisoformat(k), v) for k, v in days.items()]
    gap_best, g0, cur, gs = 0, None, 0, None
    for dd, v in items:
        if v == 0:
            if cur == 0:
                gs = dd
            cur += 1
            if cur > gap_best:
                gap_best, g0 = cur, gs
        else:
            cur = 0
    verdict(x, y, f"{bs} DAYS STRAIGHT")
    # a strip of the year: each day a hairline, the longest streak in mint, the longest break bracketed
    sx, sw, sy = x + 18, cw_ - 36, y + 104
    step_ = sw / len(items)
    for i, (dd, v) in enumerate(items):
        if v > 0:
            hot = b0 and b0 <= dd <= b1
            d.add(f'<rect x="{sx + i * step_:.2f}" y="{sy}" width="{max(1, step_ * .8):.2f}" height="26" '
                  f'fill="{T["mint"] if hot else T["heat"][2]}"/>')
    d.add(f'<rect x="{sx}" y="{sy + 25.5}" width="{sw}" height="1" fill="{T["line2"]}"/>')
    if gap_best and g0:
        i0 = (g0 - items[0][0]).days
        gx0, gx1 = sx + i0 * step_, sx + (i0 + gap_best) * step_
        d.add(f'<path d="M{gx0:.1f} {sy + 34}v6H{gx1:.1f}v-6" fill="none" stroke="{T["smoke"]}"/>')
        d.text((gx0 + gx1) / 2, sy + 54, f"{gap_best}-DAY BREAK", size=8.5, fill=T["smoke"], anchor="middle", ls=1)
    caption(x, y, [f"Longest streak {fmt(b0)} — {fmt(b1)}.",
                   f"Longest quiet spell: {gap_best} days. The lab reopened."])

    # 6. specimen: how long on GitHub, and the word that keeps coming back
    x, y = panel(5, "06.6", "SPECIMEN AGE")
    age = (date.today() - I["created"]).days
    years = age / 365.25
    verdict(x, y, f"{years:.1f} YEARS IN THE LAB")
    rows = [("SINCE", I["created"].strftime("%b %Y").upper()), ("REPOS", str(I["repos"])),
            ("STARS", str(I["stars"])), ("FOLLOWERS", str(I["followers"]))]
    for k, (a, b) in enumerate(rows):
        lx, ly = x + 18 + (k % 2) * 132, y + 104 + (k // 2) * 22
        d.text(lx, ly, a, size=8.5, fill=T["dim"], ls=1.2)
        d.text(lx + 128 - 12, ly, b, font="mono-bold", size=10, fill=T["ink"], anchor="end")
    if words:
        fav, cnt = max(words.items(), key=lambda kv: kv[1])
        caption(x, y, ["Word I commit most:", f"“{fav}”, {cnt} times. Clearly a theme."])
    else:
        caption(x, y, [f"{age:,} days of pushing code."])

    d.add("</g>")
    fig_foot(d, f"Readings from {n} public commits and {I['repos']} repositories", "sheet 06")
    card_border(d)
    return d.render()


# ---- FOOTER ----------------------------------------------------------------

def footer(T):
    W, H = 1000, 200
    d = Doc(W, H, T, "systemctl status ahmed: active, running. Building the next thing. "
                     "Engineer by profession, builder by nature.")
    card(d)
    d.css.append("@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1.1s steps(1) infinite}"
                 "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}.pulse{animation:pulse 2.4s ease-in-out infinite}")
    x, y = 40, 52
    d.spans(x, y, [("$ ", T["mint"], "mono-bold"), ("systemctl status ahmed", T["ink"], None)], size=13)
    d.add(f'<circle class="pulse" cx="{x + 5}" cy="{y + 24}" r="4.5" fill="{T["mint"]}"/>')
    d.spans(x + 18, y + 28, [("ahmed.service", T["ink"], None), (" — Backend Engineer, Cairo", T["smoke"], None)], size=13)
    d.spans(x + 18, y + 52, [("  Active: ", T["smoke"], None), ("active (running)", T["mint"], "mono-bold")], size=13)
    d.spans(x + 18, y + 76, [(" Process: ", T["smoke"], None), ("building the next thing", T["ink"], None)], size=13)
    cx = x + 18 + advance("mono", " Process: building the next thing", 13) + 4
    d.add(f'<rect class="blink" x="{cx:.1f}" y="{y + 65}" width="8" height="14" fill="{T["mint"]}"/>')
    d.text(W - 40, 78, "ENGINEER BY PROFESSION.", font="display", size=34, fill=T["ink"], anchor="end")
    d.text(W - 40, 118, "BUILDER BY NATURE.", font="display", size=34, fill=T["mint"], anchor="end")
    yb = H - 44
    d.add(f'<rect x="0" y="{yb}" width="{W}" height="2" fill="{T["caution"]}" clip-path="url(#sheet)"/>')
    d.text(40, H - 17, "MAGDY.DIGITAL", size=9.5, fill=T["smoke"], ls=3)
    d.text(W / 2, H - 17, "AM / 95 · MG / 12", size=9.5, fill=T["smoke"], anchor="middle", ls=3)
    d.text(W - 40, H - 17, "END OF FILE", size=9.5, fill=T["smoke"], anchor="end", ls=3)
    card_border(d)
    return d.render()


# ---- BUTTONS ---------------------------------------------------------------

def button(T, label, primary):
    text = label.upper()
    size, ls = 12, 2
    tw = advance("mono", text, size, ls)
    W, H = int(tw + 20 + 36), 44
    d = Doc(W, H, T, label)
    fill = T["mint"] if primary else T["bg"]
    ink = T["mint_ink"] if primary else T["ink"]
    d.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="{fill}" '
          f'stroke="{T["mint"] if primary else T["line2"]}"/>')
    d.text(20, 27.5, text, size=size, fill=ink, ls=ls)
    ax = W - 28
    d.add(f'<path d="M{ax} 27L{ax + 9} 18M{ax + 2} 18H{ax + 9}V25" fill="none" '
          f'stroke="{ink if primary else T["mint"]}" stroke-width="1.6" stroke-linecap="square"/>')
    return d.render()


# ---- MAIN ------------------------------------------------------------------

def main():
    if not USER and not DEMO:
        raise SystemExit("usage: generate.py <github-user> [--demo]")
    days = fetch_days()
    info = fetch_insights()
    os.makedirs(OUT, exist_ok=True)
    count = 0
    for theme, T in THEMES.items():
        files = {
            "header": header(T), "stack": stack(T), "system": system(T),
            "protocol": protocol(T), "activity": activity(T, days), "insights": insights(T, days, info), "footer": footer(T),
        }
        for key, label, primary in LINKS:
            files[f"btn-{key}"] = button(T, label, primary)
        for name, svg in files.items():
            with open(os.path.join(OUT, f"{name}-{theme}.svg"), "w") as f:
                f.write(svg)
            count += 1
    print("wrote", count, "files to", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
