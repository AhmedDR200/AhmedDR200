"""Render the profile README's figures: one design system, a dark and a light file each.

Usage:
  GITHUB_TOKEN=... python scripts/generate.py AhmedDR200
  python scripts/generate.py AhmedDR200 --demo     # fake contribution data, for previewing

Writes assets/<name>-dark.svg and assets/<name>-light.svg for:
  header, stack, system, protocol, activity, footer, and one btn-* per link.

The look follows magdy.digital's lab theme: green-black ink, one mint accent,
Anton for display, Archivo for text, JetBrains Mono for labels. Fonts live in
fonts/ and are subset into each SVG (fontTools), so every figure renders in its
real typeface on GitHub without loading anything from outside.
"""
import base64, io, json, math, os, random, sys, urllib.request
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
    os.makedirs(OUT, exist_ok=True)
    count = 0
    for theme, T in THEMES.items():
        files = {
            "header": header(T), "stack": stack(T), "system": system(T),
            "protocol": protocol(T), "activity": activity(T, days), "footer": footer(T),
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
