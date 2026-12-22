"""Render the profile README's figures: one design system, a day (light) and a night (dark) file each.

Usage:
  GITHUB_TOKEN=... python scripts/generate.py AhmedDR200
  python scripts/generate.py AhmedDR200 --demo     # fake contribution data, for previewing

Writes assets/<name>-dark.svg and assets/<name>-light.svg for:
  header, wanted, stack, system, protocol, activity, insights, footer, and one btn-* per link.

The look is a 90s west-coast crime game, drawn from scratch: a sunset loading screen with a HUD,
a pause menu, a wanted level, a weapon loadout, a city map, story missions, gang territory and a
stats screen. Light files are the city by day, dark files the city at night. Anton for display,
Archivo for text, JetBrains Mono for labels, Grenze Gotisch for place names, Rakkas for the Arabic
mark. Fonts live in fonts/ and are subset into each SVG (fontTools), so every figure renders in its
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
FOCUS = [
    ("BACKEND ENGINEERING", "REST APIs, business logic, modular architecture"),
    ("SYSTEM DESIGN", "Scalability, distributed systems, reliability"),
    ("DATABASES", "Data modeling, indexing, query optimization"),
    ("ARCHITECTURE", "Clean Architecture, SOLID, design patterns"),
    ("SECURITY", "Authentication, authorization, secure APIs"),
    ("INFRASTRUCTURE", "Docker, CI/CD, cloud deployment"),
]
CORE = [("Ts", "TypeScript"), ("Nd", "Node.js"), ("Ns", "NestJS")]
INVENTORY = [("Js", "JavaScript"), ("Py", "Python"), ("Ex", "Express"), ("Pg", "PostgreSQL"), ("Mo", "MongoDB"),
             ("Sq", "SQLite"), ("Pr", "Prisma"), ("Sz", "Sequelize"), ("Dk", "Docker"), ("Lx", "Linux"),
             ("Gt", "Git"), ("Gh", "GitHub"), ("Pm", "Postman"), ("Vc", "Vercel")]
PERKS = ["SOLID", "CLEAN ARCHITECTURE", "MICROSERVICES", "REST APIS", "DESIGN PATTERNS", "SYSTEM DESIGN"]
PROTOCOL = ["Understand the problem", "Define the requirements", "Design the architecture",
            "Build the simplest reliable solution", "Test and optimize", "Deploy", "Monitor and iterate"]
LINKS = [  # file name, label, primary
    ("portfolio", "Portfolio", True),
    ("linkedin", "LinkedIn", False),
    ("leetcode", "LeetCode", False),
    ("email", "Email", False),
    ("resume", "Resume", False),
]

# ---- THEMES ----------------------------------------------------------------
_shared = dict(cream="#FFF4DC", gold="#F3C14B", passed="#F3B33D", green="#1F6B35", money="#4E9A3A",
               ok="#6FCB55", hp="#C8262A", hp_bg="#5A1212", armour="#E9E4D8", armour_bg="#5C5A55",
               menu="#A9C3DC", accent="#E5762A", night_ink="#0E0B09",
               heat=["#3A3328", "#2F5A2C", "#3E7D35", "#58A443", "#8BD45E"])
THEMES = {
    "light": dict(_shared, night=False,  # the city by day
        sky=["#3A2244", "#6E2B4B", "#A33A2E", "#D45B26", "#EE8A30", "#F6B94A"], orb="#FCE29A",
        page="#EFE1C1", page2="#F8F0DD", text="#15110D", smoke="#5C5142", kicker="#8A3418", shade="#E5762A",
        edge="#15110D", ink="#15110D",
        dark="#15110D", dark2="#201A14", dline="#3A322A", dtext="#F3E6C8", dsmoke="#B9AD94", ddim="#8C8476",
        map_bg="#CDBE97", map="#DED2AF", mapline="#CFC29C", water="#8FB4C9", water_ink="#2C4A5A",
        road="#F4ECD6", road_edge="#8C7F62", card_edge="#15110D", scene="#E5762A", scene_orb="#F6B94A"),
    "dark": dict(_shared, night=True,  # the city at night
        sky=["#0D0C1C", "#15142B", "#1E1A3A", "#2A1F47", "#382452", "#48295A"], orb="#E9E4D8",
        page="#17131E", page2="#221C2B", text="#EFE3C8", smoke="#A99D8A", kicker="#F28AB0", shade="#B8336A",
        edge="#4A4058", ink="#0B090E",
        dark="#0E0B12", dark2="#19141F", dline="#2E2738", dtext="#EFE3C8", dsmoke="#A99D8A", ddim="#8A8094",
        map_bg="#141019", map="#1F1A29", mapline="#2B2438", water="#203A52", water_ink="#8FB4C9",
        road="#3A3346", road_edge="#0B090E", card_edge="#6A5E78", scene="#2A1F47", scene_orb="#E9E4D8"),
}

FONT_FILES = {
    "display": "Anton-Regular.ttf",
    "text": "Archivo-Regular.ttf",
    "text-semi": "Archivo-SemiBold.ttf",
    "mono": "JetBrainsMono-Regular.ttf",
    "mono-bold": "JetBrainsMono-Bold.ttf",
    "gothic": "GrenzeGotisch-ExtraBold.ttf",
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


def fit(text, font, size, width, ls=0):
    """Largest size up to `size` at which text fits in width."""
    w = advance(font, text, size, ls)
    return size if w <= width else round(size * width / w, 1)


class Doc:
    """One SVG: collects markup and the characters each font needs."""

    def __init__(self, w, h, T, label):
        self.w, self.h, self.T, self.label = w, h, T, label
        self.body, self.css, self.defs = [], [], []
        self.used = {k: set() for k in FONT_FILES}

    def add(self, *parts):
        self.body.extend(parts)

    def text(self, x, y, s, font="mono", size=12, fill=None, anchor="start", ls=0, attrs="", cls="",
             stroke=None, sw=0):
        self.used[font].update(s)
        fill = fill or self.T["text"]
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls}"' if ls else ""
        c = f' class="{cls}"' if cls else ""
        o = (f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" paint-order="stroke"'
             if stroke and sw else "")
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FAMILY[font]}" font-size="{size}" '
                 f'fill="{fill}"{a}{l}{c}{o}{attrs}>{escape(s)}</text>')

    def outlined(self, x, y, s, font="display", size=40, fill=None, anchor="start", sw=6, shadow=None, ls=0,
                 cls=""):
        """Game-title type: a black outline, and optionally a hard drop shadow (dx, dy)."""
        ink = self.T["ink"]
        if cls:
            self.add(f'<g class="{cls}">')
        if shadow:
            self.text(x + shadow[0], y + shadow[1], s, font, size, ink, anchor, ls, stroke=ink, sw=sw)
        self.text(x, y, s, font, size, fill or self.T["cream"], anchor, ls, stroke=ink, sw=sw)
        if cls:
            self.add("</g>")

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

def sheet(d, fill, r=12):
    """The figure's ground, with rounded corners every later layer is clipped to."""
    w, h = d.w, d.h
    d.defs.append(f'<clipPath id="sheet"><rect width="{w}" height="{h}" rx="{r}"/></clipPath>')
    d.add(f'<rect width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')


def head(d, kicker, title, sub=None, right=None, on_dark=False):
    """Section head: a mono kicker, an Anton title, an optional line under it."""
    T = d.T
    d.text(40, 50, kicker, font="mono-bold", size=13, fill=T["accent"] if on_dark else T["kicker"], ls=2)
    if right:
        d.text(d.w - 40, 50, right.upper(), size=11, fill=T["ddim"] if on_dark else T["smoke"], anchor="end", ls=1.6)
    if on_dark:
        d.outlined(40, 124, title, size=66, fill=T["gold"], sw=8)
    else:
        d.text(46, 130, title, font="display", size=66, fill=T["shade"])
        d.text(40, 124, title, font="display", size=66, fill=T["text"])
    if sub:
        d.text(40, 158, sub, font="text", size=17, fill=T["dsmoke"] if on_dark else T["smoke"])


def frame(d, color):
    d.add(f'<rect x="1" y="1" width="{d.w - 2}" height="{d.h - 2}" rx="11" fill="none" stroke="{color}" stroke-width="2"/>')


STAR = "M12 2l2.9 6.6 7.1.6-5.4 4.7 1.6 7-6.2-3.8-6.2 3.8 1.6-7L2 9.2l7.1-.6z"


def star(d, x, y, s, fill, cls="", style=""):
    k = s / 24
    c = f' class="{cls}"' if cls else ""
    st = f' style="{style}"' if style else ""
    d.add(f'<path{c}{st} d="{STAR}" transform="translate({x:.1f} {y:.1f}) scale({k:.3f})" fill="{fill}" '
          f'stroke="{d.T["ink"]}" stroke-width="{1.6 / k:.2f}" stroke-linejoin="round"/>')


def skyline(d, y0, x0=0, x1=None, seed=12, lo=96, hi=176, windows=False, tower=70):
    """A city silhouette standing on y0: blocks of random width and height, lit windows at night."""
    T = d.T
    x1 = d.w if x1 is None else x1
    rnd = random.Random(seed)
    x, pts, blocks = x0, [f"M{x0} {y0}"], []
    while x < x1:
        w = rnd.choice((18, 22, 26, 30, 34, 40, 46))
        h = rnd.randint(lo, hi) if rnd.random() > .12 else rnd.randint(hi, hi + tower)
        top = y0 - h
        pts.append(f"V{top}H{min(x + w, x1)}")
        blocks.append((x, min(w, x1 - x), top))
        x += w
    pts.append(f"V{y0}Z")
    d.add(f'<path d="{"".join(pts)}" fill="{T["ink"]}"/>')
    if windows:
        lit = []
        for bx, bw, top in blocks:
            if bw < 22:
                continue
            for wy in range(top + 12, y0 - 10, 14):
                for wx in range(bx + 6, bx + bw - 8, 10):
                    if rnd.random() < .16:
                        lit.append(f"M{wx} {wy}h5v7h-5z")
        d.add(f'<path d="{"".join(lit)}" fill="{T["gold"]}" opacity=".9"/>')
    return blocks


def palm(d, x, y, h, k=1.0, lean=12):
    """A palm tree, base at (x, y), h tall."""
    ink = d.T["ink"]
    tx, ty = x + lean, y - h
    fr = [(-40, -16, -80, 16), (-34, -40, -70, -34), (10, -46, 44, -52), (42, -20, 80, 8), (34, 8, 50, 46),
          (-30, 14, -40, 54)]
    d.add(f'<path d="M{x} {y}Q{x - 10 * k} {y - h * .5} {tx} {ty}" fill="none" stroke="{ink}" '
          f'stroke-width="{9 * k:.1f}" stroke-linecap="round"/>')
    p = "".join(f"M{tx} {ty}q{a * k:.1f} {b * k:.1f} {c * k:.1f} {e * k:.1f}" for a, b, c, e in fr)
    d.add(f'<path d="{p}" fill="none" stroke="{ink}" stroke-width="{7 * k:.1f}" stroke-linecap="round"/>')


def terminal_icon(d, cx, cy, s, color):
    k = s / 24
    d.add(f'<g transform="translate({cx - s / 2:.1f} {cy - s / 2:.1f}) scale({k:.3f})" fill="none" stroke="{color}" '
          f'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
          f'<rect x="2.5" y="4" width="19" height="16" rx="2"/><path d="M7 9.5l3 2.5-3 2.5M12.5 15h4.5"/></g>')


# ---- DATA ------------------------------------------------------------------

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


# ---- HEADER: the loading screen --------------------------------------------

def header(T):
    W, H = 1000, 600
    d = Doc(W, H, T, "Ahmed Magdy. Backend Engineer and API architect. TypeScript, Node.js, NestJS.")
    sheet(d, T["sky"][-1])
    d.css.append(
        "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1.1s steps(1) infinite}"
        "@keyframes flash{0%,78%,100%{opacity:1}82%,90%{opacity:.25}86%,94%{opacity:1}}"
        ".flash{animation:flash 4s linear infinite}"
        "@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}"
        ".rise{animation:rise .9s cubic-bezier(.2,.7,.2,1) both}"
        "@keyframes area{from{opacity:0}to{opacity:1}}.area{animation:area 1.6s ease-out 1s both}"
        "@keyframes load{from{transform:scaleX(.06)}to{transform:scaleX(1)}}"
        ".load{transform-box:fill-box;transform-origin:0 50%;animation:load 7s cubic-bezier(.3,.6,.4,1) infinite}"
        "@keyframes sway{0%,100%{transform:rotate(-14deg)}50%{transform:rotate(16deg)}}"
        ".sway{transform-box:view-box;transform-origin:104px 532px;animation:sway 14s ease-in-out infinite}"
        "@keyframes twinkle{0%,100%{opacity:.9}50%{opacity:.2}}.tw{animation:twinkle 3s ease-in-out infinite}")
    g = '<g clip-path="url(#sheet)">'
    d.add(g)
    # sky in flat bands, as a posterized sunset (or night)
    y = 0
    for c, hgt in zip(T["sky"], (75, 64, 64, 75, 86)):
        d.add(f'<rect x="0" y="{y}" width="{W}" height="{hgt}" fill="{c}"/>')
        y += hgt
    if T["night"]:
        rnd = random.Random(5)
        for i in range(46):
            sx, sy = rnd.randint(10, W - 10), rnd.randint(8, 300)
            d.add(f'<circle class="tw" style="animation-delay:{rnd.random() * 3:.2f}s" cx="{sx}" cy="{sy}" '
                  f'r="{rnd.choice((1, 1, 1.4, 2))}" fill="{T["cream"]}"/>')
        d.add(f'<circle cx="736" cy="210" r="96" fill="{T["orb"]}"/>'
              f'<circle cx="704" cy="186" r="16" fill="#D6D0C2"/><circle cx="764" cy="236" r="22" fill="#D6D0C2"/>'
              f'<circle cx="760" cy="168" r="9" fill="#D6D0C2"/>')
    else:
        d.defs.append('<clipPath id="sun"><circle cx="708" cy="300" r="166"/></clipPath>')
        d.add(f'<circle cx="708" cy="300" r="166" fill="{T["orb"]}"/>')
        d.add('<g clip-path="url(#sun)">' + "".join(
            f'<rect x="540" y="{yy}" width="340" height="{hh}" fill="{T["sky"][-1]}"/>'
            for yy, hh in ((326, 8), (358, 11), (390, 14), (422, 17), (454, 40))) + "</g>")
    # the city, and palms in front of it
    skyline(d, 600, lo=64, hi=128, windows=T["night"])
    palm(d, 118, 600, 168, 1.0, 10)
    palm(d, 842, 600, 196, 1.05, -8)
    palm(d, 934, 600, 120, .8, -6)
    d.add("</g>")

    # the Arabic mark, top left
    d.text(40, 54, "›", font="text-semi", size=30, fill=T["gold"])
    d.text(62, 54, "مجدي", font="arabic", size=30, fill=T["cream"])
    d.add(f'<rect class="blink" x="124" y="49" width="15" height="4.5" fill="{T["gold"]}"/>')

    # HUD, top right: clock, health, armour, money, wanted stars, the equipped weapon
    hx = 850
    d.outlined(hx, 64, "GMT+2", size=44, anchor="end", sw=7)
    for yy, fg, bg, frac in ((78, T["hp"], T["hp_bg"], 1), (100, T["armour"], T["armour_bg"], .86)):
        d.add(f'<rect x="{hx - 190}" y="{yy}" width="190" height="16" fill="{bg}" stroke="{T["ink"]}" stroke-width="3"/>'
              f'<rect x="{hx - 188.5}" y="{yy + 1.5}" width="{187 * frac:.1f}" height="13" fill="{fg}"/>')
    d.outlined(hx, 162, "$NESTJS", size=46, fill=T["money"], anchor="end", sw=7, ls=1)
    for i in range(6):
        star(d, hx - 6 * 30 + 4 + i * 30, 172, 28, T["gold"], cls="flash")
    d.add(f'<circle cx="914" cy="86" r="48" fill="#E9E1CC" stroke="{T["ink"]}" stroke-width="5"/>')
    terminal_icon(d, 914, 86, 50, T["ink"])

    # the title
    d.add('<g class="rise">')
    size = 140
    cap = size * 1760 / 2048
    y1 = 112 + cap
    y2 = y1 + cap + 16
    d.outlined(44, y1, "AHMED", size=size, sw=12, shadow=(8, 9), ls=1)
    d.outlined(44, y2, "MAGDY", size=size, sw=12, shadow=(8, 9), ls=1)
    d.add("</g>")
    d.add('<g class="rise" style="animation-delay:.2s">')
    x = 46  # blackletter's capital I reads as a J, so the acronym is set in Anton
    for part, font in (("Backend Engineer & ", "gothic"), ("API", "display"), (" Architect", "gothic")):
        size, ls = (40, 0) if font == "gothic" else (36, .5)
        lead = advance(font, part[:len(part) - len(part.lstrip())], size, ls)  # SVG drops leading spaces
        d.outlined(x + lead, y2 + 50, part.strip(), font=font, size=size, sw=7, ls=ls)
        x += advance(font, part, size, ls)
    chip = "TYPESCRIPT · NODE.JS · NESTJS"
    cw = advance("mono-bold", chip, 15, 1.2) + 26
    d.add(f'<rect x="46" y="{y2 + 66:.1f}" width="{cw:.1f}" height="32" fill="{T["night_ink"]}"/>')
    d.text(59, y2 + 87, chip, font="mono-bold", size=15, fill=T["gold"], ls=1.2)
    d.add("</g>")

    # radar, bottom left: the map turns under a still arrow
    d.defs.append('<clipPath id="radar"><circle cx="104" cy="532" r="54"/></clipPath>')
    d.add(f'<circle cx="104" cy="532" r="56" fill="#2B2B22"/>'
          f'<g clip-path="url(#radar)"><g class="sway">'
          f'<rect x="76" y="470" width="8" height="130" fill="#5E5A48"/>'
          f'<rect x="40" y="540" width="130" height="8" fill="#5E5A48"/>'
          f'<rect x="126" y="470" width="7" height="130" fill="#5E5A48"/>'
          f'<rect x="136" y="494" width="26" height="22" fill="#2E7A3E"/>'
          f'<rect x="60" y="556" width="12" height="12" fill="{T["gold"]}" stroke="{T["ink"]}" stroke-width="2"/>'
          f'</g></g>'
          f'<circle cx="104" cy="532" r="56" fill="none" stroke="{T["cream"]}" stroke-width="5"/>'
          f'<path d="M104 518l8 20-8-5-8 5z" fill="{T["cream"]}" stroke="{T["ink"]}" stroke-width="1.5" '
          f'stroke-linejoin="round"/>')
    d.outlined(104, 488, "N", size=15, anchor="middle", sw=4)

    # the area name, as when you drive into a district, and the loading bar
    d.outlined(958, 528, "Egypt", font="gothic", size=86, anchor="end", sw=8, cls="area")
    d.text(700, 573, "LOADING MAGDY.DIGITAL", font="mono-bold", size=11.5, fill=T["cream"], anchor="end", ls=1.4,
           stroke=T["ink"], sw=4)
    d.add(f'<rect x="712" y="560" width="246" height="16" fill="{T["night_ink"]}" stroke="{T["cream"]}" stroke-width="3"/>'
          f'<rect class="load" x="715" y="563" width="240" height="10" fill="{T["accent"]}"/>')
    d.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="11.5" fill="none" stroke="{T["ink"]}"/>')
    return d.render()


# ---- WANTED LEVEL: the focus areas -------------------------------------------

def wanted(T):
    W = 1000
    top, row = 196, 60
    H = top + row * len(FOCUS) + 40
    d = Doc(W, H, T, "Wanted level, six stars for six focus areas. " +
            ". ".join(f"{a.capitalize()}: {b}" for a, b in FOCUS) + ".")
    sheet(d, T["dark"])
    d.css.append("@keyframes lit{from{fill:#3A322A}to{fill:#F3C14B}}.lit{animation:lit .25s steps(1) both}")
    head(d, "02 / FOCUS", "WANTED LEVEL", "Six stars, six things I get called in for.", on_dark=True)
    for i in range(6):
        star(d, W - 40 - (6 - i) * 44 + 4, 76, 40, T["gold"], cls="lit", style=f"animation-delay:{.3 + i * .22:.2f}s")
    d.add(f'<line x1="40" y1="{top - .5}" x2="{W - 40}" y2="{top - .5}" stroke="{T["dline"]}" stroke-width="2"/>')
    for i, (label, txt) in enumerate(FOCUS):
        y = top + i * row
        star(d, 38, y + 16, 26, T["gold"])
        d.text(74, y + 39, label, font="display", size=26, fill=T["gold"], ls=1)
        d.text(380, y + 37, txt, font="text", size=19, fill=T["dtext"])
        d.add(f'<line x1="40" y1="{y + row - 1}" x2="{W - 40}" y2="{y + row - 1}" stroke="{T["dline"]}" stroke-width="2"/>')
    frame(d, T["dline"])
    return d.render()


# ---- STACK: the loadout ------------------------------------------------------

def stack(T):
    W = 1000
    n = len(CORE) + len(INVENTORY) + len(PERKS)
    H = 790
    d = Doc(W, H, T, "The stack as a weapon loadout. Equipped: " + ", ".join(b for _, b in CORE) +
            ". Inventory: " + ", ".join(b for _, b in INVENTORY) + ". Perks: " +
            ", ".join(p.title() for p in PERKS) + ".")
    sheet(d, T["page"])
    d.css.append("@keyframes tin{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}"
                 ".t{animation:tin .55s cubic-bezier(.2,.7,.2,1) both}")
    head(d, "03 / STACK", "LOADOUT", right=f"{n} items · {len(CORE)} equipped")
    d.text(40, 182, "EQUIPPED · CORE", font="mono-bold", size=13, fill=T["text"], ls=2)
    tw, th, y = (920 - 2 * 24) / 3, 170, 198
    for i, (sym, name) in enumerate(CORE):
        x = 40 + i * (tw + 24)
        d.add(f'<g class="t" style="animation-delay:{.08 * i:.2f}s">')
        d.add(f'<rect x="{x + 8:.1f}" y="{y + 8}" width="{tw:.1f}" height="{th}" fill="{T["night_ink"]}"/>'
              f'<rect x="{x + 2:.1f}" y="{y + 2}" width="{tw - 4:.1f}" height="{th - 4}" fill="{T["accent"]}" '
              f'stroke="{T["edge"]}" stroke-width="4"/>')
        d.text(x + 20, y + 32, f"SLOT {i + 1}", font="mono-bold", size=12, fill="#15110D", ls=1.4)
        d.text(x + tw - 20, y + 100, sym, font="display", size=92, fill="#15110D", anchor="end")
        d.text(x + 20, y + th - 26, name, font="text-semi", size=26, fill="#15110D")
        d.text(x + tw - 20, y + th - 28, "DAILY DRIVER", font="mono-bold", size=10.5, fill="#15110D",
               anchor="end", ls=1.2)
        d.add("</g>")
    d.text(40, 420, "INVENTORY", font="mono-bold", size=13, fill=T["text"], ls=2)
    cols, gap, ih = 7, 12, 104
    iw = (920 - (cols - 1) * gap) / cols
    for k, (sym, name) in enumerate(INVENTORY):
        r, c = divmod(k, cols)
        x, y = 40 + c * (iw + gap), 436 + r * (ih + gap)
        d.add(f'<g class="t" style="animation-delay:{.3 + .04 * k:.2f}s">')
        d.add(f'<rect x="{x + 1.5:.1f}" y="{y + 1.5}" width="{iw - 3:.1f}" height="{ih - 3}" fill="{T["page2"]}" '
              f'stroke="{T["edge"]}" stroke-width="3"/>')
        d.text(x + iw - 12, y + 22, f"{k + 4:02d}", size=10, fill=T["smoke"], anchor="end")
        d.text(x + 14, y + 54, sym, font="display", size=40, fill=T["text"])
        d.text(x + 14, y + ih - 15, name, font="text-semi", size=fit(name, "text-semi", 13.5, iw - 26), fill=T["text"])
        d.add("</g>")
    d.text(40, 700, "PERKS · PRINCIPLES", font="mono-bold", size=13, fill=T["text"], ls=2)
    x = 40
    for p in PERKS:
        w = advance("mono-bold", p, 14, .6) + 32
        d.add(f'<rect x="{x:.1f}" y="716" width="{w:.1f}" height="40" fill="{T["night_ink"]}"/>')
        d.text(x + 16, 741, p, font="mono-bold", size=14, fill=T["gold"], ls=.6)
        x += w + 12
    d.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="11.5" fill="none" stroke="{T["edge"]}" '
          f'stroke-opacity=".4"/>')
    return d.render()


# ---- SYSTEM: the city map ----------------------------------------------------

def system(T):
    W, H = 1000, 664
    d = Doc(W, H, T, "How I think about systems, as a city map: client, API gateway, authentication, services; "
                     "services use a cache and a database, and hand slow work to a message queue processed by "
                     "background workers.")
    sheet(d, T["map_bg"])
    head(d, "04 / SYSTEM", "THE MAP", "How I think about systems: every request drives the same roads.",
         right="Schematic · not to scale")
    mx, my, mw, mh = 40, 184, 920, 440
    d.defs.append(f'<pattern id="blocks" width="44" height="44" patternUnits="userSpaceOnUse">'
                  f'<path d="M44 0H0V44" fill="none" stroke="{T["mapline"]}" stroke-width="2"/></pattern>'
                  f'<clipPath id="mapclip"><rect x="{mx}" y="{my}" width="{mw}" height="{mh}"/></clipPath>')
    d.add(f'<rect x="{mx}" y="{my}" width="{mw}" height="{mh}" fill="{T["map"]}"/>'
          f'<rect x="{mx}" y="{my}" width="{mw}" height="{mh}" fill="url(#blocks)"/>')
    d.add(f'<g clip-path="url(#mapclip)"><path d="M{mx} 520Q150 506 262 540T300 {my + mh}H{mx}Z" '
          f'fill="{T["water"]}"/></g>')
    d.text(66, 596, "the bay", font="gothic", size=26, fill=T["water_ink"])
    nw, nh = 176, 72
    N = {
        "client": (72, 244, "CLIENT", "HTTPS · JSON", "light"),
        "gateway": (304, 244, "API GATEWAY", "ROUTING · RATE LIMIT", "dark"),
        "auth": (536, 244, "AUTHENTICATION", "JWT · RBAC", "dark"),
        "svc": (768, 244, "SERVICES", "NESTJS MODULES", "green"),
        "cache": (304, 400, "CACHE", "IN-MEMORY · TTL", "dark"),
        "db": (536, 400, "DATABASE", "POSTGRESQL", "dark"),
        "queue": (768, 400, "MESSAGE QUEUE", "ASYNC EVENTS", "dark"),
        "workers": (768, 520, "BACKGROUND WORKERS", "RETRIES · IDEMPOTENT", "orange"),
    }
    roads = ["M248 280H304", "M480 280H536", "M712 280H768", "M856 316V358", "M392 358H856",
             "M392 358V400", "M624 358V400", "M856 358V400", "M856 472V520"]
    p = "".join(roads)
    d.add(f'<path d="{p}" fill="none" stroke="{T["road_edge"]}" stroke-width="20" stroke-linecap="square"/>'
          f'<path d="{p}" fill="none" stroke="{T["road"]}" stroke-width="14" stroke-linecap="square"/>'
          f'<path d="{p}" fill="none" stroke="{T["gold"]}" stroke-width="2" stroke-dasharray="7 7"/>')
    cyc = 8.0
    E = [("M248 280H304", .04, .12), ("M480 280H536", .14, .22), ("M712 280H768", .24, .32),
         ("M856 316V358H392V400", .36, .52), ("M856 316V358H624V400", .36, .47), ("M856 316V400", .36, .43),
         ("M856 472V520", .56, .64)]
    arrive = {"gateway": .12, "auth": .22, "svc": .32, "cache": .52, "db": .47, "queue": .43, "workers": .64}
    styles = {"light": (T["cream"], "#15110D", "#5C5142"), "dark": (T["dark"], T["dtext"], T["dsmoke"]),
              "green": (T["green"], T["cream"], "#CFE6C9"), "orange": (T["accent"], "#15110D", "#3B2216")}
    for key, (x, y, name, sub, st) in N.items():
        fill, ink, sm = styles[st]
        d.add(f'<rect x="{x + 1.5}" y="{y + 1.5}" width="{nw - 3}" height="{nh - 3}" fill="{fill}" '
              f'stroke="{T["card_edge"]}" stroke-width="3"/>')
        if key in arrive:
            t = arrive[key]
            d.add(f'<rect x="{x - 2}" y="{y - 2}" width="{nw + 4}" height="{nh + 4}" fill="none" stroke="{T["gold"]}" '
                  f'stroke-width="4" opacity="0"><animate attributeName="opacity" dur="{cyc}s" repeatCount="indefinite" '
                  f'values="0;0;1;0;0" keyTimes="0;{t:.3f};{t + .01:.3f};{min(t + .12, .98):.3f};1"/></rect>')
        d.text(x + nw / 2, y + 36, name, font="display", size=fit(name, "display", 22, nw - 20, 1), fill=ink,
               anchor="middle", ls=1)
        d.text(x + nw / 2, y + 56, sub, size=10, fill=sm, anchor="middle", ls=.8)
    d.text(72, 228, "Request district", font="gothic", size=28, fill=T["text"])
    d.text(304, 508, "Data quarter", font="gothic", size=28, fill=T["text"])
    d.text(876, 384, "SLOW WORK", font="mono-bold", size=11, fill=T["text"], ls=1)
    # the blip: one request driving the route
    for path, t0, t1 in E:
        d.add(f'<rect x="-6" y="-6" width="12" height="12" fill="{T["gold"]}" stroke="{T["ink"]}" stroke-width="2" '
              f'opacity="0"><animateMotion dur="{cyc}s" repeatCount="indefinite" path="{path}" calcMode="linear" '
              f'keyPoints="0;0;1;1" keyTimes="0;{t0:.3f};{t1:.3f};1"/>'
              f'<animate attributeName="opacity" dur="{cyc}s" repeatCount="indefinite" '
              f'values="0;0;1;1;0;0" keyTimes="0;{t0 - .001:.3f};{t0:.3f};{t1:.3f};{t1 + .001:.3f};1"/></rect>')
    d.add(f'<circle cx="924" cy="220" r="17" fill="{T["dark"]}" stroke="{T["cream"]}" stroke-width="3"/>')
    d.text(924, 227, "N", font="display", size=18, fill=T["cream"], anchor="middle")
    d.add(f'<rect x="{mx + 2}" y="{my + 2}" width="{mw - 4}" height="{mh - 4}" fill="none" stroke="{T["card_edge"]}" '
          f'stroke-width="4"/>')
    frame(d, T["card_edge"])
    return d.render()


# ---- PROTOCOL: story missions ------------------------------------------------

def protocol(T):
    W = 1000
    top, row = 164, 58
    H = top + row * len(PROTOCOL) + 44
    d = Doc(W, H, T, "Protocol, as story missions: " + ", ".join(s.lower() for s in PROTOCOL) +
            ". Mission passed, then back to the first.")
    sheet(d, T["dark"])
    head(d, "05 / PROTOCOL", "STORY MISSIONS", right="Seven jobs, every time", on_dark=True)
    cyc, n = 10, len(PROTOCOL)
    css = []
    for i in range(n - 1):
        a = 6 + i * 9
        css.append(f"@keyframes p{i}{{0%,{a}%{{opacity:0}}{a + 1}%,96%{{opacity:1}}100%{{opacity:0}}}}"
                   f".p{i}{{animation:p{i} {cyc}s linear infinite}}"
                   f"@keyframes q{i}{{0%,{a}%{{opacity:1}}{a + 1}%,96%{{opacity:0}}100%{{opacity:1}}}}"
                   f".q{i}{{opacity:0;animation:q{i} {cyc}s linear infinite}}")
    css.append(f"@keyframes pop{{0%,60%{{opacity:0;transform:scale(.7)}}64%{{opacity:1;transform:scale(1.07)}}"
               f"67%,96%{{opacity:1;transform:scale(1)}}100%{{opacity:0;transform:scale(1)}}}}"
               f".pop{{transform-box:fill-box;transform-origin:50% 50%;animation:pop {cyc}s ease-out infinite}}"
               f"@keyframes go{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}.go{{animation:go 1.6s ease-in-out infinite}}")
    d.css.append("".join(css))
    lx1 = 568
    for i, title in enumerate(PROTOCOL):
        y = top + i * row
        d.add(f'<rect x="40" y="{y + 9}" width="40" height="40" fill="{T["gold"]}"/>')
        d.text(60, y + 39, str(i + 1), font="display", size=24, fill="#15110D", anchor="middle")
        d.text(98, y + 36, title, font="text-semi", size=fit(title, "text-semi", 19, lx1 - 98 - 110), fill=T["dtext"])
        if i < n - 1:
            d.text(lx1, y + 35, "PASSED", font="mono-bold", size=12, fill=T["ok"], anchor="end", ls=1.4, cls=f"p{i}")
            d.text(lx1, y + 35, "IN PROGRESS", font="mono-bold", size=12, fill=T["ddim"], anchor="end", ls=1.4,
                   cls=f"q{i}")
        else:
            d.text(lx1, y + 35, "ONGOING", font="mono-bold", size=12, fill=T["gold"], anchor="end", ls=1.4, cls="go")
        d.add(f'<line x1="40" y1="{y + row - 1}" x2="{lx1}" y2="{y + row - 1}" stroke="{T["dline"]}" stroke-width="2"/>')
    bx, by, bw, bh = 604, top, 356, row * n - 2
    d.add(f'<rect x="{bx + 1.5}" y="{by + 1.5}" width="{bw - 3}" height="{bh - 3}" fill="{T["dark2"]}" '
          f'stroke="{T["dline"]}" stroke-width="3"/>')
    cx = bx + bw / 2
    d.add('<g class="pop">')
    d.outlined(cx, by + 150, "MISSION", size=82, fill=T["passed"], anchor="middle", sw=10, shadow=(6, 7))
    d.outlined(cx, by + 236, "PASSED!", size=82, fill=T["passed"], anchor="middle", sw=10, shadow=(6, 7))
    d.outlined(cx, by + 300, "RESPECT +", size=40, anchor="middle", sw=7)
    d.add("</g>")
    d.text(cx, by + bh - 36, "THEN BACK TO MISSION 1", font="mono-bold", size=11.5, fill=T["dsmoke"], anchor="middle",
           ls=1.4)
    frame(d, T["dline"])
    return d.render()


# ---- ACTIVITY: gang territory ------------------------------------------------

def activity(T, days):
    W, H = 1000, 500
    total = sum(days.values())
    active = sum(1 for v in days.values() if v > 0)
    (cs, c0, c1), (bs, b0, b1) = streaks(days)
    peak_day, peak = max(days.items(), key=lambda kv: kv[1]) if days else (None, 0)
    d = Doc(W, H, T, f"GitHub activity over the last 365 days, as gang territory: {total} contributions, "
                     f"{active} active days, current streak {cs} days, longest streak {bs} days.")
    sheet(d, T["page"])
    today = date.today()
    head(d, "06 / ACTIVITY", "TERRITORY", right=f"Last 365 days · updated {today.strftime('%d %b %Y')}")
    stats = [
        ("CONTRIBUTIONS", f"{total:,}", "in the last year"),
        ("TURF HELD", f"{active}", f"{active / max(1, len(days)):.0%} of the year"),
        ("CURRENT STREAK", f"{cs}", f"{fmt(c0)} — {fmt(c1)}" if cs else "next commit starts one"),
        ("LONGEST STREAK", f"{bs}", f"{fmt(b0)} — {fmt(b1)}" if bs else "—"),
        ("BEST DAY", f"{peak}", fmt(date.fromisoformat(peak_day)) if peak_day and peak else "—"),
    ]
    cw = (W - 80) / len(stats)
    for i, (label, val, sub) in enumerate(stats):
        x = 40 + i * cw + (0 if i == 0 else 20)
        if i:
            d.add(f'<line x1="{40 + i * cw:.1f}" y1="166" x2="{40 + i * cw:.1f}" y2="248" stroke="{T["smoke"]}" '
                  f'stroke-opacity=".35" stroke-width="2"/>')
        d.text(x, 178, label, font="mono-bold", size=10.5, fill=T["smoke"], ls=1.4)
        if i == 0:
            d.outlined(x, 226, f"${total:,}", size=46, fill=T["money"], sw=4)
        else:
            d.text(x, 226, val, font="display", size=46, fill=T["text"])
        d.text(x, 246, sub, size=10, fill=T["smoke"], ls=.4)

    items = list(days.items())
    first = date.fromisoformat(items[0][0])
    pad = (first.weekday() + 1) % 7
    mx = max(days.values()) or 1
    weeks = math.ceil((pad + len(items)) / 7)
    px, py, pw = 40, 272, 920
    gx, gy = 92, 306
    stepc = (px + pw - 22 - gx + 3.6) / weeks
    cell = round(stepc - 3.6, 2)
    ph = gy - py + 7 * stepc + 16
    d.add(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph:.1f}" fill="{T["night_ink"]}"/>')
    d.css.append("@keyframes cin{from{opacity:0}to{opacity:1}}.c{animation:cin .5s ease both}")
    for lbl, r in (("MON", 1), ("WED", 3), ("FRI", 5)):
        d.text(gx - 12, gy + r * stepc + cell - 2, lbl, size=8.5, fill=T["ddim"], anchor="end", ls=1)
    last_month = None
    for i, (k, v) in enumerate(items):
        dd = date.fromisoformat(k)
        col, r = divmod(pad + i, 7)
        x, y = gx + col * stepc, gy + r * stepc
        if r == 0 and dd.day <= 7:
            m = dd.strftime("%b").upper()
            if m != last_month and col < weeks - 2:
                d.text(x, gy - 9, m, size=8.5, fill=T["ddim"], ls=1)
                last_month = m
        lv = 0 if v <= 0 else (lambda q: 1 if q < .25 else 2 if q < .5 else 3 if q < .75 else 4)(v / mx)
        d.add(f'<rect class="c" style="animation-delay:{col * .012:.3f}s" x="{x:.1f}" y="{y:.1f}" '
              f'width="{cell}" height="{cell}" fill="{T["heat"][lv]}"/>')
    col, r = divmod(pad + len(items) - 1, 7)
    x, y = gx + col * stepc, gy + r * stepc
    d.add(f'<rect x="{x - 2:.1f}" y="{y - 2:.1f}" width="{cell + 4}" height="{cell + 4}" fill="none" '
          f'stroke="{T["gold"]}" stroke-width="1.6"><animate attributeName="opacity" values="1;.2;1" dur="2.4s" '
          f'repeatCount="indefinite"/></rect>')
    ly = H - 28
    d.text(40, ly, "ONE BLOCK = ONE DAY OF COMMITS, PULL REQUESTS, REVIEWS AND ISSUES", size=9.5, fill=T["smoke"], ls=1.2)
    lx = W - 40 - 5 * 16 - 44
    d.text(lx - 8, ly, "NONE", size=9, fill=T["smoke"], anchor="end", ls=1.2)
    for i, c in enumerate(T["heat"]):
        d.add(f'<rect x="{lx + i * 16}" y="{ly - 10}" width="12" height="12" fill="{c}"/>')
    d.text(lx + 5 * 16 + 4, ly, "HELD", size=9, fill=T["smoke"], ls=1.2)
    frame(d, T["edge"] if T["night"] else T["smoke"])
    return d.render()


# ---- INSIGHTS: the stats screen ----------------------------------------------

def insights(T, days, I):
    W = 1000
    rows_y, rh = 316, 34
    c = I["counts"]
    commits = I["commits"]
    n = len(commits)

    hours = [0] * 24
    for when, _ in commits:
        hours[when.hour] += 1
    wd = [0] * 7  # Sunday first
    for k, v in days.items():
        wd[(date.fromisoformat(k).weekday() + 1) % 7] += v
    names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    best = max(range(7), key=lambda i: wd[i])
    weekend = (wd[5] + wd[6]) / (sum(wd) or 1)
    kinds = {"feat": 0, "fix": 0, "refactor": 0, "upkeep": 0, "other": 0}
    words = {}
    for _, msg in commits:
        kinds[kind_of(msg)] += 1
        for w in "".join(ch if ch.isalnum() else " " for ch in msg.lower()).split():
            if len(w) >= 4 and w not in STOP and not w.isdigit():
                words[w] = words.get(w, 0) + 1
    (cs, c0, c1), (bs, b0, b1) = streaks(days)
    items = [(date.fromisoformat(k), v) for k, v in days.items()]
    gap_best, cur = 0, 0
    for dd, v in items:
        cur = cur + 1 if v == 0 else 0
        gap_best = max(gap_best, cur)
    years = (date.today() - I["created"]).days / 365.25

    rows = []
    if n:
        peak = max(range(24), key=lambda h: hours[h])
        night = sum(hours[h] for h in (22, 23, 0, 1, 2, 3, 4)) / n
        kind = ("NIGHT OWL" if peak in (22, 23, 0, 1, 2, 3, 4) else "EARLY BIRD" if peak in (5, 6, 7, 8)
                else "DAY SHIFT" if peak in range(9, 18) else "EVENING SHIFT")
        fx, ft = kinds["fix"], kinds["feat"]
        ratio = fx / ft if ft else float("inf")
        diet = "THE FIXER" if ratio > 1.2 else "THE BUILDER" if ratio < .8 else "BALANCED DIET"
        rows += [("Chronotype", kind), ("Peak commit hour", f"{peak:02d}:00"),
                 ("Commits after 10 pm or before 5 am", f"{night:.0%}")]
    rows += [("Favorite weekday", names[best].upper()), ("Weekend share (Fri–Sat)", f"{weekend:.0%}")]
    if n:
        rows += [("Commit diet", diet),
                 ("Build / fix / refactor / upkeep",
                  " / ".join(f"{kinds[k] / n:.0%}" for k in ("feat", "fix", "refactor", "upkeep"))),
                 ("Fixes per feature", f"{fx / ft:.1f}" if ft else "ALL FIXES")]
    rows += [("Longest streak", f"{bs} DAYS" + (f" · {fmt(b0)} — {fmt(b1)}" if bs else "")),
             ("Longest break", f"{gap_best} DAYS"),
             ("Years on GitHub", f"{years:.1f} · SINCE {I['created'].strftime('%b %Y').upper()}"),
             ("Repos · stars · followers", f"{I['repos']} · {I['stars']} · {I['followers']}")]
    if words:
        fav, cnt = max(words.items(), key=lambda kv: kv[1])
        rows.append(("Word I commit most", f"“{fav.upper()}” ×{cnt}"))
    H = max(rows_y + rh * len(rows), 690) + 62

    d = Doc(W, H, T, "Field notes, as a game stats screen: commits, pull requests, reviews, issues and private "
                     "contributions this year; chronotype from commit hours; favorite weekday; what commits are made "
                     "of; languages by share; longest streak and longest break; years on GitHub and the word I commit most.")
    sheet(d, T["dark"])
    d.css.append("@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
                 ".gx{transform-box:fill-box;transform-origin:0 50%;animation:grow 1s cubic-bezier(.2,.7,.2,1) both}"
                 "@keyframes up{from{transform:scaleY(0)}to{transform:scaleY(1)}}"
                 ".gy{transform-box:fill-box;transform-origin:50% 100%;animation:up .9s cubic-bezier(.2,.7,.2,1) both}")
    head(d, "07 / FIELD NOTES", "STATS", right="Real data · redrawn daily", on_dark=True)

    stats = [("COMMITS", c["commits"], "this year"), ("PULL REQUESTS", c["prs"], "opened"),
             ("REVIEWS", c["reviews"], "given"), ("ISSUES", c["issues"], "filed"),
             ("CLASSIFIED", c["private"], "in private repos")]
    colw = (W - 80) / len(stats)
    for i, (label, val, sub) in enumerate(stats):
        x = 40 + i * colw + (0 if i == 0 else 20)
        if i:
            d.add(f'<line x1="{40 + i * colw:.1f}" y1="166" x2="{40 + i * colw:.1f}" y2="248" stroke="{T["dline"]}" '
                  f'stroke-width="2"/>')
        d.text(x, 178, label, font="mono-bold", size=10.5, fill=T["accent"] if label == "CLASSIFIED" else T["dsmoke"],
               ls=1.4)
        if label == "CLASSIFIED":  # a redaction bar behind the number, for the joke
            vw = advance("display", f"{val:,}", 46)
            d.add(f'<rect x="{x - 4}" y="188" width="{vw + 8:.1f}" height="46" fill="{T["accent"]}" opacity=".2"/>')
        d.text(x, 226, f"{val:,}", font="display", size=46, fill=T["gold"])
        d.text(x, 246, sub, size=10, fill=T["ddim"], ls=.4)
    d.add(f'<line x1="40" y1="272" x2="{W - 40}" y2="272" stroke="{T["dline"]}" stroke-width="2"/>')

    # left: the stats list
    lx0, lx1 = 40, 540
    d.text(lx0, 302, "PROFILE", font="mono-bold", size=12, fill=T["accent"], ls=2)
    for k, (a, b) in enumerate(rows):
        y = rows_y + k * rh
        d.text(lx0, y + 22, a, font="text", size=15.5, fill=T["dtext"])
        d.text(lx1, y + 22, b, font="mono-bold", size=fit(b, "mono-bold", 14, 230), fill=T["gold"], anchor="end")
        d.add(f'<line x1="{lx0}" y1="{y + rh - .5}" x2="{lx1}" y2="{y + rh - .5}" stroke="{T["dline"]}"/>')

    # right: skill bars for languages, and the week
    rx0, rx1 = 588, 960
    d.text(rx0, 302, "LANGUAGES BY SHARE", font="mono-bold", size=12, fill=T["accent"], ls=2)
    langs = [l for l in I["langs"] if l[1] >= .005][:4]
    for k, (name, sh) in enumerate(langs):
        y = 330 + k * 58
        d.text(rx0, y, name.upper(), font="display", size=19, fill=T["dtext"], ls=1)
        d.text(rx1, y, f"{sh:.0%}", font="mono-bold", size=13, fill=T["gold"], anchor="end")
        bw = rx1 - rx0
        d.add(f'<rect x="{rx0}" y="{y + 10}" width="{bw}" height="18" fill="{T["night_ink"]}" stroke="{T["ink"]}" '
              f'stroke-width="3"/>'
              f'<rect class="gx" style="animation-delay:{.2 + .1 * k:.2f}s" x="{rx0 + 2}" y="{y + 12}" '
              f'width="{max(2, (bw - 4) * sh):.1f}" height="14" fill="{T["gold"] if k == 0 else T["accent"]}"/>')
    yw = 330 + 4 * 58 + 24
    d.text(rx0, yw, "WEEK RHYTHM", font="mono-bold", size=12, fill=T["accent"], ls=2)
    bw_, bg_ = 38, (rx1 - rx0 - 7 * 38) / 6
    base = yw + 108
    mxw = max(wd) or 1
    for i in range(7):
        hgt = max(3, 82 * wd[i] / mxw)
        col = T["gold"] if i == best else T["accent"] if i not in (5, 6) else T["dline"]
        x = rx0 + i * (bw_ + bg_)
        d.add(f'<rect class="gy" style="animation-delay:{.4 + .05 * i:.2f}s" x="{x:.1f}" y="{base - hgt:.1f}" '
              f'width="{bw_}" height="{hgt:.1f}" fill="{col}"/>')
        d.text(x + bw_ / 2, base + 18, "SMTWTFS"[i], font="mono-bold", size=10, fill=T["ddim"], anchor="middle")
    d.text(40, H - 26, f"READINGS FROM {n} PUBLIC COMMITS AND {I['repos']} REPOSITORIES. NO PRIVATE REPOSITORY IS NAMED.",
           size=9.5, fill=T["ddim"], ls=1.2)
    frame(d, T["dline"])
    return d.render()


# ---- FOOTER: the closing cutscene ----------------------------------------------

def footer(T):
    W, H = 1000, 300
    d = Doc(W, H, T, "systemctl status ahmed: active, running. Engineer by profession, builder by nature.")
    sheet(d, T["scene"])
    d.css.append("@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1.1s steps(1) infinite}"
                 "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}.pulse{animation:pulse 2.4s ease-in-out infinite}")
    d.add('<g clip-path="url(#sheet)">')
    d.add(f'<circle cx="790" cy="190" r="150" fill="{T["scene_orb"]}"/>')
    if not T["night"]:
        d.add("".join(f'<rect x="620" y="{yy}" width="340" height="{hh}" fill="{T["scene"]}"/>'
                      for yy, hh in ((196, 6), (216, 9), (238, 12))))
    skyline(d, 266, seed=31, lo=12, hi=40, windows=T["night"], tower=24)
    palm(d, 916, 266, 96, .62, -6)
    d.add(f'<rect x="0" y="0" width="{W}" height="34" fill="{T["night_ink"]}"/>'
          f'<rect x="0" y="{H - 34}" width="{W}" height="34" fill="{T["night_ink"]}"/>')
    d.add("</g>")
    ink = T["cream"] if T["night"] else "#15110D"
    x, y = 40, 76
    d.spans(x, y, [("$ ", T["gold"] if T["night"] else "#15110D", "mono-bold"), ("systemctl status ahmed", ink, None)],
            size=14)
    d.add(f'<circle class="pulse" cx="{x + 5}" cy="{y + 23}" r="5" fill="{T["ok"]}" stroke="{T["ink"]}" stroke-width="1.5"/>')
    d.spans(x + 18, y + 28, [("ahmed.service", ink, "mono-bold"), (" — Backend Engineer, Egypt", ink, None)], size=14)
    d.spans(x + 18, y + 52, [("  Active: ", ink, None), ("active (running)", ink, "mono-bold")], size=14)
    cx = x + 18 + advance("mono", "  Active: active (running)", 14) + 6
    d.add(f'<rect class="blink" x="{cx:.1f}" y="{y + 40}" width="9" height="15" fill="{ink}"/>')
    # the subtitle line, as a cutscene would show it
    s1, s2 = "Ahmed: ", "Engineer by profession, builder by nature."
    w1 = advance("text-semi", s1, 27)
    w = w1 + advance("text-semi", s2, 27)
    sx = (W - w) / 2
    d.text(sx, 214, s1, font="text-semi", size=27, fill=T["gold"], stroke=T["ink"], sw=6)
    d.text(sx + w1, 214, s2, font="text-semi", size=27, fill=T["cream"], stroke=T["ink"], sw=6)
    d.text(40, H - 12, "MAGDY.DIGITAL", size=10, fill=T["ddim"], ls=3)
    d.text(W - 40, H - 12, "TO BE CONTINUED", font="mono-bold", size=10, fill=T["gold"], anchor="end", ls=3)
    frame(d, T["dline"])
    return d.render()


# ---- BUTTONS: the pause menu ---------------------------------------------------

def button(T, label, primary):
    text = label.upper()
    size, ls = 22, 1.2
    tw = advance("display", text, size, ls)
    lead = 26 if primary else 0
    W, H = int(tw + 36 + lead), 44
    d = Doc(W, H, T, label)
    d.add(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="4" fill="{T["night_ink"]}" '
          f'stroke="{T["gold"] if primary else "#3A322A"}" stroke-width="2"/>')
    if primary:
        d.add(f'<path d="M18 14l11 8-11 8z" fill="{T["gold"]}"/>')
    d.text(18 + lead, 31, text, font="display", size=size, fill=T["gold"] if primary else T["menu"], ls=ls)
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
            "header": header(T), "wanted": wanted(T), "stack": stack(T), "system": system(T),
            "protocol": protocol(T), "activity": activity(T, days), "insights": insights(T, days, info),
            "footer": footer(T),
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
