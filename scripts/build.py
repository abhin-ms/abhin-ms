"""Builds the whole profile: every SVG in assets/ and README.md.

    pip install fonttools brotli
    python3 scripts/build.py

Everything is plain SVG with CSS/SMIL animation and embedded font subsets.
The 3D shapes are real geometry: Python rotates and projects the meshes,
then each frame is baked into an <animate> list. No JavaScript, no GIFs.

Edit copy in the CONTENT section. Bump V after a rebuild so GitHub's image
cache picks up the new files.
"""
import base64
import html
import io
import math
import random
import re
from pathlib import Path
from xml.sax.saxutils import escape as esc

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
FONTS = ROOT / "scripts" / "fonts"
V = 5
W = 900

# ================================================================== CONTENT
NAME = "ABHIN M S"
ROLE = "freelance developer & founder"
PLACE = "Electronic City, Bengaluru"
EMAIL = "abhiabhinms@gmail.com"
LINKEDIN = "https://www.linkedin.com/in/abhin-ms-617751195"
INSTAGRAM = "https://www.instagram.com/abhin_.ms"

TAGLINES = [
    "builds CRMs, dashboards & WhatsApp bots",
    "ships FastAPI + React to tiny VPSes",
    "runs a streetwear brand on the side",
    "turns 'quick change' into 4 hours",
]

TITLES = {
    "whoami": ("01", "about me", "the short version"),
    "venture": ("02", "my brand", "Loopstitch streetwear"),
    "stack": ("03", "tech I use", "tools I build with"),
    "shipped": ("04", "work for clients", "built, deployed, still running"),
    "devlife": ("05", "developer life", "the funny side"),
    "skyline": ("06", "my GitHub activity", "updated daily"),
    "hi": ("07", "contact me", "I reply fast"),
}

TERMINAL = [
    ("whoami", [("abhin: freelance dev, Loopstitch founder, professional tab hoarder", "text")]),
    ("git log --oneline -4", [
        ("a1f3c9e  final fix", "amber"),
        ("b72d0aa  final fix 2", "amber"),
        ("c9e11f4  ok THIS one is final", "amber"),
        ("d00dead  Revert \"ok THIS one is final\"", "red"),
    ]),
    ("estimate --task \"small change\"", [
        ("client said:  5 minutes", "muted"),
        ("@BAR", "bar"),
    ]),
    ("sudo make chai --strong", [
        ("[sudo] password for abhin: ********", "muted"),
        ("brewing... productivity restored to 41%", "green"),
    ]),
    ("uptime", [("up since chai o'clock, load average: 2 deadlines, 1 chai, 0 sleep", "text")]),
]

VENTURE = dict(name="Loopstitch", url="https://loopstitch.online", link="loopstitch.online",
               lines=["Streetwear and custom prints on premium tees,",
                      "starting from a single piece.",
                      "Oversized fits, heavyweight cotton, your artwork."],
               insta="@loopstitch_co")

WORK = [
    ("dash", "Retail analytics for a 24-store chain",
     "Live KPIs, role-based access, Google Sheets sync."),
    ("crm", "Telecalling CRM",
     "Meta ad leads and website bookings land straight in the call queue."),
    ("token", "QR token system",
     "QR tokens, a staff dashboard and a live TV display board."),
    ("voice", "AI voice agent (in progress)",
     "Phones customers and talks from a prompt you write."),
]

STACK = [
    ("Backend", "cyan", ["FastAPI", "Python", "Laravel", "PHP"]),
    ("Frontend", "magenta", ["React", "Vite", "Tailwind", "TypeScript"]),
    ("Data", "amber", ["MySQL", "MariaDB", "Sheets API"]),
    ("Hosting", "green", ["aaPanel", "Nginx", "Docker", "Cloudflare", "GH Actions"]),
    ("Integrations", "violet", ["WhatsApp Cloud API", "Meta Graph API", "Shopify", "WooCommerce"]),
]

QUESTS = [
    ("build", "get software built for my business"),
    ("tees", "get custom t-shirts printed"),
    ("dev", "see my tech setup"),
]

ANSWERS = {
    "build": f"""I build business software end to end: database, API, admin panels, deployment and hosting.

- **Analytics dashboards** with live KPIs, role-based access and Google Sheets sync
- **Telecalling CRMs** that pull leads from Meta lead ads and website forms
- **Queue and token systems** with QR tokens, staff screens and TV displays
- **WhatsApp automation** on the official Cloud API: campaigns, alerts, booking flows
- **Online stores** with per-size stock, invoices and payment gateways

Usually FastAPI or Laravel with React and MySQL, deployed on a VPS with automatic deploys from GitHub.

**[Email me about your project](mailto:{EMAIL}?subject=Project%20enquiry%20from%20GitHub)**""",
    "tees": """**[Loopstitch](https://loopstitch.online)** prints your design on premium tees, starting from a single piece.

- Your own artwork or one of our streetwear designs
- Oversized fits in heavyweight cotton

**[Visit loopstitch.online](https://loopstitch.online)** · Instagram **[@loopstitch_co](https://www.instagram.com/loopstitch_co)**""",
    "dev": """- **Apps:** FastAPI or Laravel APIs, React + Vite + Tailwind frontends, MySQL or MariaDB
- **Servers:** VPS managed with aaPanel and Nginx, Docker for side services, Cloudflare in front
- **Deploys:** GitHub Actions on every push to main
- **This profile:** generated by [`scripts/build.py`](scripts/build.py). The 3D shapes are real meshes rotated and projected in Python, then baked into animated SVG. No JavaScript, no GIFs.""",
}

# ================================================================== TOKENS
C = dict(bg="#0a0b1a", panel="#11142a", panel2="#1a1e3d", line="#2b3160", text="#eef0ff",
         muted="#8d93bd", cyan="#3ef2ff", magenta="#ff4fd8", amber="#ffb547", green="#3cf08c",
         red="#ff5a6a", violet="#9b7bff", ink="#05060f")

SANS = "Brico,'Segoe UI',system-ui,-apple-system,sans-serif"
MONO = "JBM,ui-monospace,'SFMono-Regular',Menlo,Consolas,monospace"
FONT_FILES = {
    "Brico": {400: "bricolage-grotesque-latin-400-normal.woff2",
              600: "bricolage-grotesque-latin-600-normal.woff2",
              800: "bricolage-grotesque-latin-800-normal.woff2"},
    "JBM": {400: "jetbrains-mono-latin-400-normal.woff2",
            700: "jetbrains-mono-latin-700-normal.woff2"},
}
_FT = {(fam, w): TTFont(FONTS / f) for fam, ws in FONT_FILES.items() for w, f in ws.items()}
_CM = {k: f.getBestCmap() for k, f in _FT.items()}


def _fk(weight, mono):
    if mono:
        return ("JBM", 700 if weight >= 600 else 400)
    return ("Brico", min((400, 600, 800), key=lambda w: (abs(w - weight), -w)))


def tw(s, size, weight=400, mono=False):
    k = _fk(weight, mono)
    f, cmap = _FT[k], _CM[k]
    upm, hmtx = f["head"].unitsPerEm, f["hmtx"]
    return sum(hmtx[cmap[ord(ch)]][0] if ord(ch) in cmap else upm * 0.55 for ch in s) * size / upm


def wrap(s, size, maxw, weight=400, mono=False):
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if cur and tw(trial, size, weight, mono) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


_fcache = {}


def font_css(chars, fams):
    key = ("".join(sorted(set(chars))), tuple(fams))
    if key in _fcache:
        return _fcache[key]
    css = []
    for fam in fams:
        for w, fn in FONT_FILES[fam].items():
            missing = {ch for ch in key[0] if ch.strip() and ord(ch) not in _CM[(fam, w)]}
            if missing:
                print(f"  warn: {fam} {w} lacks {''.join(sorted(missing))!r}")
            ft = TTFont(FONTS / fn)
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga"] if fam == "Brico" else ["kern"]
            sub = subset.Subsetter(opts)
            sub.populate(text=key[0])
            sub.subset(ft)
            buf = io.BytesIO()
            ft.flavor = "woff2"
            ft.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            css.append(f"@font-face{{font-family:{fam};font-weight:{w};"
                       f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    _fcache[key] = "\n".join(css)
    return _fcache[key]


def svg(w, h, body, style="", defs=""):
    chars = "".join(html.unescape(m) for m in re.findall(r">([^<>]+)<", body)) + " "
    fams = ["Brico"] + (["JBM"] if 'class="m' in body else [])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" xml:space="preserve" '
        f'width="{w}" height="{h:.0f}" viewBox="0 0 {w} {h:.0f}" fill="none">\n'
        f"<style>\n{font_css(chars, fams)}\n"
        f"text{{font-family:{SANS}}}\n.m{{font-family:{MONO}}}\n"
        ".f{transform-box:fill-box;transform-origin:center}\n"
        f"{style}\n"
        "@media (prefers-reduced-motion: reduce){*{animation:none!important}}\n</style>\n"
        f"<defs>{defs}</defs>\n{body}\n</svg>\n"
    )


def T(x, y, s, size, fill, weight=400, anchor=None, mono=False, extra=""):
    a = f' text-anchor="{anchor}"' if anchor else ""
    cl = ' class="m"' if mono else ""
    return (f'<text{cl} x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}"{a}{extra}>{esc(s)}</text>')


def disc(attr, pts, dur):
    """Discrete SMIL animation. pts = [(time_s, value), ...] starting at 0."""
    pts = sorted(pts)
    if pts[0][0] > 0:
        raise ValueError("first point must be at t=0")
    kt = ";".join(f"{t / dur:.4f}" for t, _ in pts)
    vs = ";".join(str(v) for _, v in pts)
    return (f'<animate attributeName="{attr}" values="{vs}" keyTimes="{kt}" dur="{dur}s" '
            f'calcMode="discrete" repeatCount="indefinite"/>')


def show(t0, dur, t1=None):
    """Opacity 0 until t0, visible until t1 (or loop end)."""
    pts = [(0, 0), (t0, 1)] if t0 > 0 else [(0, 1)]
    if t1 is not None:
        pts.append((t1, 0))
    return disc("opacity", pts, dur)


def lin(attr, values, dur, extra=""):
    return (f'<animate attributeName="{attr}" values="{";".join(values)}" dur="{dur}s" '
            f'repeatCount="indefinite"{extra}/>')


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    ra, rb = hexrgb(a), hexrgb(b)
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ra, rb))


def rr(x, y, w, h, r):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}"'


# ================================================================== 3D MESHES
PHI = (1 + 5 ** 0.5) / 2


def _tri_faces(verts, edge):
    n = len(verts)
    d = lambda a, b: math.dist(verts[a], verts[b])
    faces = []
    for i in range(n):
        for j in range(i + 1, n):
            if abs(d(i, j) - edge) > 1e-6:
                continue
            for k in range(j + 1, n):
                if abs(d(i, k) - edge) < 1e-6 and abs(d(j, k) - edge) < 1e-6:
                    a, b, c = verts[i], verts[j], verts[k]
                    u = [b[x] - a[x] for x in range(3)]
                    v = [c[x] - a[x] for x in range(3)]
                    nrm = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
                    cen = [(a[x] + b[x] + c[x]) / 3 for x in range(3)]
                    faces.append((i, j, k) if sum(nrm[x] * cen[x] for x in range(3)) > 0 else (i, k, j))
    return faces


def _norm(vs):
    r = max(math.sqrt(sum(c * c for c in v)) for v in vs)
    return [tuple(c / r for c in v) for v in vs]


ICO_V = _norm([(0, s1, s2 * PHI) for s1 in (1, -1) for s2 in (1, -1)]
              + [(s1, s2 * PHI, 0) for s1 in (1, -1) for s2 in (1, -1)]
              + [(s2 * PHI, 0, s1) for s1 in (1, -1) for s2 in (1, -1)])
ICO_F = _tri_faces(ICO_V, 2 / math.sqrt(1 + PHI ** 2))
OCT_V = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
OCT_F = _tri_faces(OCT_V, math.sqrt(2))
assert len(ICO_F) == 20 and len(OCT_F) == 8


def _rot(v, ax, ay, az):
    x, y, z = v
    cz, sz = math.cos(az), math.sin(az)
    x, y = x * cz - y * sz, x * sz + y * cz
    cy_, sy = math.cos(ay), math.sin(ay)
    x, z = x * cy_ + z * sy, -x * sy + z * cy_
    cx_, sx = math.cos(ax), math.sin(ax)
    y, z = y * cx_ - z * sx, y * sx + z * cx_
    return x, y, z


def mesh(verts, faces, cx, cy, r, dur, dark, light, frames=60, tilt=0.5, spin=(1, 1),
         edge=None, cam=4.0):
    """A flat-shaded convex mesh spinning forever. Back faces are hidden per frame."""
    L = (-0.45, -0.75, -0.6)
    ln = math.sqrt(sum(c * c for c in L))
    L = tuple(c / ln for c in L)
    paths = {i: [] for i in range(len(faces))}
    fills = {i: [] for i in range(len(faces))}
    vis = {i: [] for i in range(len(faces))}
    for f in range(frames):
        a = 2 * math.pi * f / frames
        rv = [_rot(v, tilt, a * spin[0], a * spin[1]) for v in verts]
        pv = [(cx + x * r * cam / (cam + z), cy + y * r * cam / (cam + z)) for x, y, z in rv]
        for i, (p, q, s) in enumerate(faces):
            A, B, Cc = rv[p], rv[q], rv[s]
            u = [B[k] - A[k] for k in range(3)]
            v = [Cc[k] - A[k] for k in range(3)]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            nl = math.sqrt(sum(c * c for c in n)) or 1
            n = [c / nl for c in n]
            cen = [(A[k] + B[k] + Cc[k]) / 3 for k in range(3)]
            view = [cen[0], cen[1], cen[2] + cam]
            visible = sum(n[k] * view[k] for k in range(3)) < 0
            lum = max(0.0, sum(n[k] * L[k] for k in range(3)))
            fills[i].append(mix(dark, light, 0.18 + 0.82 * lum))
            vis[i].append("1" if visible else "0")
            paths[i].append("M{:.1f},{:.1f}L{:.1f},{:.1f}L{:.1f},{:.1f}Z".format(*pv[p], *pv[q], *pv[s]))
    out = []
    for i in range(len(faces)):
        d = paths[i] + paths[i][:1]
        fl = fills[i] + fills[i][:1]
        st = f' stroke="{edge}" stroke-width="1" stroke-linejoin="round" stroke-opacity=".55"' if edge else ""
        out.append(
            f'<path d="{d[0]}" fill="{fl[0]}" opacity="{vis[i][0]}"{st}>'
            f'<animate attributeName="d" values="{";".join(d)}" dur="{dur}s" repeatCount="indefinite"/>'
            f'<animate attributeName="fill" values="{";".join(fl)}" dur="{dur}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="{";".join(vis[i])}" dur="{dur}s" calcMode="discrete" repeatCount="indefinite"/>'
            "</path>")
    return "".join(out)


def bob(inner, amp=6, dur=4, delay=0):
    return (f'<g><animateTransform attributeName="transform" type="translate" '
            f'values="0 0;0 {-amp};0 0" keySplines=".45 0 .55 1;.45 0 .55 1" calcMode="spline" '
            f'dur="{dur}s" begin="{-delay}s" repeatCount="indefinite"/>{inner}</g>')


def extruded(text, cx, y, size, depth, front_fill, side_a, side_b, uid, shine=True):
    """Chunky 3D extruded text: stacked offset copies + gradient face + moving shine."""
    tw_ = tw(text, size, 800)
    x = cx - tw_ / 2
    out = []
    for i in range(depth, 0, -1):
        col = mix(side_a, side_b, i / depth)
        out.append(T(x + i * 0.9, y + i * 0.9, text, size, col, 800))
    out.append(T(x - 1.2, y - 1.2, text, size, "#ffffff", 800, extra=' fill-opacity=".55"'))
    out.append(T(x, y, text, size, front_fill, 800))
    defs = ""
    if shine:
        defs = (f'<clipPath id="{uid}c"><text x="{x:.1f}" y="{y:.1f}" font-size="{size}" '
                f'font-weight="800">{esc(text)}</text></clipPath>')
        out.append(f'<g clip-path="url(#{uid}c)"><rect x="{x - 160:.0f}" y="{y - size:.0f}" width="60" '
                   f'height="{size * 1.3:.0f}" fill="#fff" opacity=".45" transform="skewX(-20)">'
                   f'<animate attributeName="x" values="{x - 200:.0f};{x + tw_ + 260:.0f}" '
                   f'keyTimes="0;1" dur="5s" repeatCount="indefinite"/></rect></g>')
    return "".join(out), defs


# ================================================================== HERO
def hero():
    H, HZ = 440, 300
    rnd = random.Random(7)
    d = [
        '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#07081a"/><stop offset=".62" stop-color="#1c0d3f"/>'
        '<stop offset=".69" stop-color="#3a0f55"/><stop offset="1" stop-color="#0b0420"/></linearGradient>',
        '<linearGradient id="sun" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{C["amber"]}"/><stop offset=".55" stop-color="#ff7a59"/>'
        f'<stop offset="1" stop-color="{C["magenta"]}"/></linearGradient>',
        '<linearGradient id="face" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{C["cyan"]}"/><stop offset=".55" stop-color="#b6a4ff"/>'
        f'<stop offset="1" stop-color="{C["magenta"]}"/></linearGradient>',
        '<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#2a0c48"/><stop offset=".45" stop-color="#2a0c48" stop-opacity="0"/></linearGradient>',
        '<radialGradient id="glowc"><stop offset="0" stop-color="#3ef2ff" stop-opacity=".35"/>'
        '<stop offset="1" stop-color="#3ef2ff" stop-opacity="0"/></radialGradient>',
        '<radialGradient id="glowm"><stop offset="0" stop-color="#ff4fd8" stop-opacity=".35"/>'
        '<stop offset="1" stop-color="#ff4fd8" stop-opacity="0"/></radialGradient>',
        f'<clipPath id="card"><rect width="{W}" height="{H}" rx="24"/></clipPath>',
        f'<clipPath id="floor"><rect y="{HZ}" width="{W}" height="{H - HZ}"/></clipPath>',
        f'<clipPath id="above"><rect width="{W}" height="{HZ}"/></clipPath>',
        '<mask id="stripes"><rect width="900" height="440" fill="#fff"/>'
        + "".join(f'<rect y="{HZ - 70 + i * 13 + i * i * 0.6:.1f}" width="900" height="{1.5 + i * 0.9:.1f}" fill="#000"/>'
                  for i in range(6)) + "</mask>",
    ]
    b = [f'<g clip-path="url(#card)"><rect width="{W}" height="{H}" fill="url(#sky)"/>']
    # stars
    for _ in range(70):
        x, y = rnd.uniform(10, W - 10), rnd.uniform(8, HZ - 40)
        r = rnd.choice([0.6, 0.8, 1, 1.3])
        du = rnd.uniform(1.8, 4.5)
        b.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="#fff">'
                 f'<animate attributeName="opacity" values=".15;1;.15" dur="{du:.1f}s" begin="-{rnd.uniform(0, 4):.1f}s" repeatCount="indefinite"/></circle>')
    # shooting star
    b.append('<line x1="0" y1="0" x2="70" y2="22" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity="0">'
             '<animateTransform attributeName="transform" type="translate" values="120 30;520 156" dur="7s" '
             'keyTimes="0;.12" repeatCount="indefinite"/>'
             '<animate attributeName="opacity" values="0;1;0;0" keyTimes="0;.04;.12;1" dur="7s" repeatCount="indefinite"/></line>')
    # sun
    b.append(f'<g clip-path="url(#above)"><circle cx="450" cy="{HZ - 8}" r="190" fill="url(#glowm)"/>'
             f'<circle cx="450" cy="{HZ}" r="118" fill="url(#sun)" mask="url(#stripes)"/></g>')
    # mountains silhouette
    pts, x = [], 0
    while x <= W:
        pts.append(f"{x},{HZ - rnd.uniform(4, 26) * (1.6 if (x < 250 or x > 650) else .5):.0f}")
        x += 30
    b.append(f'<path d="M0,{HZ} L{" L".join(pts)} L{W},{HZ} Z" fill="#14072b"/>')
    # floor + grid
    b.append(f'<rect y="{HZ}" width="{W}" height="{H - HZ}" fill="#0b0320"/>')
    g = [f'<g clip-path="url(#floor)" stroke="{C["magenta"]}" stroke-width="1.2" opacity=".75">']
    for k in range(-14, 15):
        g.append(f'<line x1="450" y1="{HZ}" x2="{450 + k * 95}" y2="{H + 40}"/>')
    z0, nl, fr = 0.35, 9, 24
    for i in range(nl):
        vals = []
        for f in range(fr + 1):
            z = z0 + i + 1 - f / fr
            vals.append(f"0 {HZ + 34 / z:.1f}")
        g.append(f'<line x1="0" y1="0" x2="{W}" y2="0"><animateTransform attributeName="transform" '
                 f'type="translate" values="{";".join(vals)}" dur="1.4s" repeatCount="indefinite"/></line>')
    g.append("</g>")
    b += g
    b.append(f'<rect y="{HZ}" width="{W}" height="{H - HZ}" fill="url(#fade)"/>')
    b.append(f'<line x1="0" y1="{HZ}" x2="{W}" y2="{HZ}" stroke="{C["magenta"]}" stroke-width="2"/>')

    # 3D shapes
    b.append(f'<circle cx="118" cy="168" r="110" fill="url(#glowc)"/>')
    b.append(bob(mesh(ICO_V, ICO_F, 118, 168, 62, 16, "#0b2d4a", C["cyan"], frames=72, edge="#bdfbff"), 10, 5))
    b.append(f'<circle cx="790" cy="150" r="90" fill="url(#glowm)"/>')
    b.append(bob(mesh(OCT_V, OCT_F, 790, 150, 52, 9, "#3b0b3a", C["magenta"], frames=60, tilt=0.35,
                      spin=(1, -1), edge="#ffd1f4"), 8, 4.2, 1.5))
    b.append(bob(mesh(OCT_V, OCT_F, 845, 245, 16, 6, "#3a2a06", C["amber"], frames=40, tilt=0.8), 5, 3, .7))
    b.append(bob(mesh(ICO_V, ICO_F, 52, 262, 14, 7, "#062a1a", C["green"], frames=40, spin=(-1, 1)), 5, 3.4, 2))

    # badge with avatar
    av = base64.b64encode((OUT / "avatar.jpg").read_bytes()).decode()
    btxt = f"{ROLE}  ·  {PLACE}"
    bw = tw(btxt, 14, 600) + 92
    bx = 450 - bw / 2
    d.append(f'<clipPath id="av"><circle cx="{bx + 22:.1f}" cy="44" r="17"/></clipPath>')
    b.append(f'<g>{rr(bx, 24, bw, 40, 20)} fill="#0a0b1a" fill-opacity=".7" stroke="{C["line"]}"/>'
             f'<image clip-path="url(#av)" x="{bx + 5:.1f}" y="27" width="34" height="34" '
             f'href="data:image/jpeg;base64,{av}" xlink:href="data:image/jpeg;base64,{av}"/>'
             + T(bx + 48, 49, btxt, 14, C["text"], 600)
             + f'<circle cx="{bx + bw - 22:.1f}" cy="44" r="5" fill="{C["green"]}"/>'
               f'<circle cx="{bx + bw - 22:.1f}" cy="44" r="5" fill="{C["green"]}">'
               '<animate attributeName="r" values="5;12" dur="1.8s" repeatCount="indefinite"/>'
               '<animate attributeName="opacity" values=".7;0" dur="1.8s" repeatCount="indefinite"/></circle></g>')

    # 3D name
    name, nd = extruded(NAME, 450, 178, 100, 16, "url(#face)", "#1a0633", "#6a1b8f", "nm")
    d.append(nd)
    b.append(bob(name, 5, 4.6))

    # typed tagline in a prompt box
    size, cw = 18, tw("M", 18, 400, True)
    maxc = max(len(s) for s in TAGLINES) + 2
    boxw = maxc * cw + 56
    px = 450 - boxw / 2
    b.append(f'{rr(px, 214, boxw, 44, 12)} fill="#05060f" fill-opacity=".82" stroke="{C["cyan"]}" stroke-opacity=".45"/>')
    tx = px + 22
    b.append(T(tx, 242, ">", size, C["magenta"], 700, mono=True))
    per, dur = 3.6, 3.6 * len(TAGLINES)
    for i, s in enumerate(TAGLINES):
        t0 = i * per
        n = len(s)
        type_t = min(1.4, n * 0.045)
        pts = [(0, 0)] if t0 > 0 else []
        for c in range(n + 1):
            pts.append((t0 + type_t * c / n, f"{c * cw:.1f}"))
        hold_end = t0 + per - 0.5
        for c in range(n, -1, -4):
            pts.append((hold_end + 0.45 * (n - c) / n, f"{c * cw:.1f}"))
        pts.append((t0 + per, 0))
        pts = [(min(t, dur - 0.001), v) for t, v in pts]
        if pts[0][0] != 0:
            pts.insert(0, (0, 0))
        dedup = {}
        for t, v in pts:
            dedup[round(t, 4)] = v
        pts = sorted(dedup.items())
        d.append(f'<clipPath id="tg{i}"><rect x="{tx + 2 * cw:.1f}" y="220" width="0" height="34">'
                 f'{disc("width", pts, dur)}</rect></clipPath>')
        col = [C["cyan"], C["green"], C["amber"], C["magenta"]][i % 4]
        b.append(f'<g clip-path="url(#tg{i})">{T(tx + 2 * cw, 242, s, size, col, 400, mono=True)}</g>')
        # cursor follows
        cpts = [(t, f"{tx + 2 * cw + float(v):.1f}") for t, v in pts]
        vis = [(0, 0), (t0, 1)] if t0 > 0 else [(0, 1)]
        if t0 + per < dur:
            vis.append((t0 + per, 0))
        b.append(f'<rect x="0" y="227" width="{cw * .9:.1f}" height="21" fill="{col}" opacity="0">'
                 f'{disc("x", cpts, dur)}{disc("opacity", vis, dur)}</rect>')
    b.append("</g>")
    b.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="24" stroke="{C["line"]}"/>')
    return svg(W, H, "\n".join(b), "", "".join(d))


# ================================================================== SECTION TITLE
def title(key):
    num, ttl, aside = TITLES[key]
    H = 72
    size = 30
    nx = 22
    numtxt = f"// {num}"
    tx = nx + tw(numtxt, 16, 700, True) + 14
    style = """
.gl1{animation:gl 4.5s steps(1) infinite}.gl2{animation:gl 4.5s steps(1) infinite reverse}
@keyframes gl{0%,88%,100%{transform:none;opacity:0}89%{transform:translate(-3px,1px);opacity:.9}
91%{transform:translate(3px,-1px);opacity:.9}93%{transform:translate(-1px,2px);opacity:.9}95%{opacity:0}}
"""
    d = (f'<linearGradient id="ul" x1="0" x2="1"><stop offset="0" stop-color="{C["magenta"]}"/>'
         f'<stop offset=".5" stop-color="{C["cyan"]}"/><stop offset="1" stop-color="{C["magenta"]}" stop-opacity="0"/></linearGradient>'
         '<linearGradient id="scan" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
         '<stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    b = [f'{rr(0, 0, W, H, 16)} fill="{C["panel"]}" stroke="{C["line"]}"/>',
         T(nx, 40, numtxt, 16, C["magenta"], 700, mono=True),
         f'<g class="gl1">{T(tx, 42, ttl, size, C["cyan"], 800)}</g>',
         f'<g class="gl2">{T(tx, 42, ttl, size, C["magenta"], 800)}</g>',
         T(tx, 42, ttl, size, C["text"], 800),
         T(W - 22, 40, aside, 14, C["muted"], 400, "end", mono=True),
         f'<rect x="22" y="56" width="{W - 44}" height="2" rx="1" fill="url(#ul)" opacity=".7"/>',
         f'<clipPath id="tc"><rect x="22" y="50" width="{W - 44}" height="14"/></clipPath>'
         '<g clip-path="url(#tc)"><rect x="-120" y="55" width="120" height="4" rx="2" fill="url(#scan)">'
         f'<animate attributeName="x" values="-120;{W}" dur="3.2s" repeatCount="indefinite"/></rect></g>']
    return svg(W, H, "\n".join(b), style, d)


# ================================================================== TERMINAL
def terminal():
    size, lh = 15, 25
    cw = tw("M", size, 400, True)
    padx, top = 26, 62
    rows = []
    for cmd, outs in TERMINAL:
        rows.append(("cmd", cmd))
        for o in outs:
            rows.append(("out", o))
    rows.append(("cursor", ""))
    H = top + lh * len(rows) + 22
    b, d = [], []
    b.append(f'{rr(0, 0, W, H, 18)} fill="{C["panel"]}" stroke="{C["line"]}"/>')
    b.append(f'<path d="M18,0 H{W - 18} Q{W},0 {W},18 V40 H0 V18 Q0,0 18,0 Z" fill="{C["panel2"]}"/>')
    for i, col in enumerate([C["red"], C["amber"], C["green"]]):
        b.append(f'<circle cx="{24 + i * 20}" cy="20" r="6" fill="{col}"/>')
    b.append(T(W / 2, 25, "abhin@ecity: ~ (zsh)", 13, C["muted"], 400, "middle", mono=True))
    prompt = "~ $ "
    t, DUR = 0.6, None
    sched = []
    for kind, val in rows:
        if kind == "cmd":
            sched.append((kind, val, t))
            t += 0.25 + len(val) * 0.055 + 0.45
        elif kind == "out":
            sched.append((kind, val, t))
            t += 0.95 if val[1] == "bar" else 0.28
        else:
            sched.append((kind, val, t))
    DUR = round(t + 4.5, 1)
    for idx, (kind, val, t0) in enumerate(sched):
        y = top + idx * lh
        if kind == "cmd":
            n = len(val)
            px = padx + len(prompt) * cw
            pts = [(0, "0")] + [(t0 + 0.25 + c * 0.055, f"{c * cw:.1f}") for c in range(n + 1)] + [(DUR - .05, "0")]
            d.append(f'<clipPath id="c{idx}"><rect x="{px:.1f}" y="{y - 18}" width="0" height="24">{disc("width", pts, DUR)}</rect></clipPath>')
            b.append(f'<g opacity="0">{show(t0, DUR, DUR - .05)}'
                     + T(padx, y, "~", size, C["cyan"], 700, mono=True)
                     + T(padx + 2 * cw, y, "$", size, C["magenta"], 700, mono=True)
                     + f'<g clip-path="url(#c{idx})">{T(px, y, val, size, C["text"], 700, mono=True)}</g>'
                     + f'<rect y="{y - 15}" width="{cw * .85:.1f}" height="19" fill="{C["cyan"]}">'
                     + disc("x", [(0, 0)] + [(tt, f"{px + float(v):.1f}") for tt, v in pts[1:-1]], DUR)
                     + disc("opacity", [(0, 0), (t0, 1), (t0 + 0.3 + n * 0.055 + 0.4, 0)], DUR)
                     + "</rect></g>")
        elif kind == "out":
            text, tone = val
            if tone == "bar":
                lab = "reality:      "
                bx = padx + len(lab) * cw
                bw = 330
                b.append(f'<g opacity="0">{show(t0, DUR, DUR - .05)}'
                         + T(padx, y, lab, size, C["muted"], 400, mono=True)
                         + f'{rr(bx, y - 14, bw, 16, 4)} fill="{C["panel2"]}"/>'
                         + f'<rect x="{bx:.1f}" y="{y - 14}" width="0" height="16" rx="4" fill="{C["red"]}">'
                         + f'<animate attributeName="width" values="0;0;{bw};{bw};0" keyTimes="0;{t0 / DUR:.4f};{(t0 + .8) / DUR:.4f};{(DUR - .06) / DUR:.4f};1" dur="{DUR}s" repeatCount="indefinite"/></rect>'
                         + T(bx + bw + 14, y, "4h 37m  (it was DNS)", size, C["red"], 700, mono=True)
                         + "</g>")
            else:
                col = C[tone] if tone in C else C["text"]
                b.append(f'<g opacity="0">{show(t0, DUR, DUR - .05)}{T(padx, y, text, size, col, 400, mono=True)}</g>')
        else:
            b.append(f'<g opacity="0">{show(t0, DUR, DUR - .05)}'
                     + T(padx, y, "~", size, C["cyan"], 700, mono=True)
                     + T(padx + 2 * cw, y, "$", size, C["magenta"], 700, mono=True)
                     + f'<rect x="{padx + 4 * cw:.1f}" y="{y - 15}" width="{cw * .85:.1f}" height="19" fill="{C["cyan"]}">'
                       '<animate attributeName="opacity" values="1;0;1" dur="1s" calcMode="discrete" repeatCount="indefinite"/></rect></g>')
    # scanlines
    d.append('<pattern id="scanl" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#fff" opacity=".025"/></pattern>')
    b.append(f'<rect y="40" width="{W}" height="{H - 40}" fill="url(#scanl)"/>')
    return svg(W, H, "\n".join(b), "", "".join(d))


# ================================================================== ISOMETRIC
class Iso:
    def __init__(self, ox, oy, s=1.0):
        self.ox, self.oy, self.s = ox, oy, s

    def p(self, x, y, z):
        return (self.ox + (x - y) * 0.866 * self.s, self.oy + ((x + y) * 0.5 - z) * self.s)

    def poly(self, pts3, fill, extra=""):
        pts = " ".join(f"{X:.1f},{Y:.1f}" for X, Y in (self.p(*q) for q in pts3))
        return f'<polygon points="{pts}" fill="{fill}"{extra}/>'

    def box(self, x, y, z, w, d, h, top, left, right, stroke=None):
        st = f' stroke="{stroke}" stroke-width=".8" stroke-linejoin="round"' if stroke else ""
        return (self.poly([(x, y + d, z), (x + w, y + d, z), (x + w, y + d, z + h), (x, y + d, z + h)], left, st)
                + self.poly([(x + w, y, z), (x + w, y + d, z), (x + w, y + d, z + h), (x + w, y, z + h)], right, st)
                + self.poly([(x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h)], top, st))


def venture():
    """One wide card: isometric floating shop island on the left, copy on the right."""
    v = VENTURE
    H = 380
    rnd = random.Random(3)
    b, d = [], []
    style = """
.spin{animation:spin 3.2s linear infinite;transform-box:fill-box;transform-origin:center}
@keyframes spin{0%{transform:scaleX(1)}25%{transform:scaleX(.04)}50%{transform:scaleX(-1)}75%{transform:scaleX(.04)}100%{transform:scaleX(1)}}
.flick{animation:flick 3s steps(1) infinite}
@keyframes flick{0%,40%,44%,100%{opacity:1}41%,43%{opacity:.2}70%{opacity:1}71%{opacity:.35}72%{opacity:1}}
.rise{animation:rise 3.6s ease-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes rise{0%{transform:translateY(10px) scale(.6);opacity:0}15%{opacity:1}100%{transform:translateY(-70px) scale(1);opacity:0}}
"""
    d.append('<radialGradient id="vg" cx=".3" cy=".45" r=".6"><stop offset="0" stop-color="#ff4fd8" stop-opacity=".22"/>'
             '<stop offset="1" stop-color="#ff4fd8" stop-opacity="0"/></radialGradient>')
    b.append(f'{rr(0, 0, W, H, 22)} fill="{C["panel"]}" stroke="{C["line"]}"/>')
    b.append(f'<rect width="{W}" height="{H}" rx="22" fill="url(#vg)"/>')
    # dot grid
    d.append(f'<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="{C["line"]}"/></pattern>')
    b.append(f'<rect x="10" y="10" width="420" height="{H - 20}" rx="16" fill="url(#dots)" opacity=".8"/>')

    iso = Iso(220, 228, 1.0)
    isl = []
    # floating island slab
    isl.append(iso.box(-100, -100, -26, 200, 200, 26, "#2a2f5c", "#1a1d3d", "#14172f"))
    # ground grid
    for k in range(-100, 101, 25):
        a1, a2 = iso.p(k, -100, 0), iso.p(k, 100, 0)
        c1, c2 = iso.p(-100, k, 0), iso.p(100, k, 0)
        isl.append(f'<path d="M{a1[0]:.1f},{a1[1]:.1f}L{a2[0]:.1f},{a2[1]:.1f}M{c1[0]:.1f},{c1[1]:.1f}L{c2[0]:.1f},{c2[1]:.1f}" stroke="#3a4180" stroke-width=".8"/>')
    # little trees
    def tree(tx_, ty_):
        out = iso.box(tx_ - 3, ty_ - 3, 0, 6, 6, 10, "#6b4428", "#4d301c", "#3b2415")
        X, Y = iso.p(tx_, ty_, 22)
        return out + (f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="11" fill="{C["green"]}"/>'
                      f'<circle cx="{X - 3:.1f}" cy="{Y - 3:.1f}" r="5" fill="#a8ffd0" fill-opacity=".5"/>')
    for tx_, ty_ in [(70, -80), (-85, -40)]:
        isl.append(tree(tx_, ty_))
    # the shop
    m1, m2, m3 = "#ff8fe6", "#c2269f", "#8d1a74"
    isl.append(iso.box(-55, -45, 0, 110, 90, 62, m1, m2, m3))
    isl.append(iso.box(-58, -48, 62, 116, 96, 6, "#ffd0f4", "#e04cbf", "#a52088"))
    # door + window on left-front face (y = 45 plane)
    isl.append(iso.poly([(-35, 45.5, 0), (-10, 45.5, 0), (-10, 45.5, 34), (-35, 45.5, 34)], "#1a0820"))
    isl.append(iso.poly([(2, 45.5, 14), (44, 45.5, 14), (44, 45.5, 40), (2, 45.5, 40)], "#2b1240"))
    isl.append(f'<g class="flick">{iso.poly([(2, 45.5, 14), (44, 45.5, 14), (44, 45.5, 40), (2, 45.5, 40)], C["cyan"], " fill-opacity=\".35\"")}</g>')
    # awning stripes
    for i in range(8):
        x0 = -55 + i * 13.75
        col = "#ffffff" if i % 2 == 0 else C["magenta"]
        isl.append(iso.poly([(x0, 45, 50), (x0 + 13.75, 45, 50), (x0 + 13.75, 62, 40), (x0, 62, 40)], col))
    # side face: neon sign
    a, bb, c_, dd = iso.p(55.5, -30, 22), iso.p(55.5, 30, 22), iso.p(55.5, 30, 46), iso.p(55.5, -30, 46)
    isl.append(f'<polygon points="{a[0]:.1f},{a[1]:.1f} {bb[0]:.1f},{bb[1]:.1f} {c_[0]:.1f},{c_[1]:.1f} {dd[0]:.1f},{dd[1]:.1f}" '
               f'fill="#12051c" stroke="{C["cyan"]}" stroke-width="1.5"/>')
    mx, my = (a[0] + c_[0]) / 2, (a[1] + c_[1]) / 2
    isl.append(f'<g class="flick"><text class="m" x="0" y="0" font-size="12" font-weight="700" fill="{C["cyan"]}" '
               f'text-anchor="middle" transform="translate({mx:.1f},{my + 4:.1f}) skewY(-30)">OPEN</text></g>')
    for tx_, ty_ in [(-78, 72), (80, 20)]:
        isl.append(tree(tx_, ty_))
    # spinning giant tee on the roof
    rx, ry = iso.p(0, 0, 68)
    tee = ("M30 10 L8 22 L17 42 L28 37 L28 92 L72 92 L72 37 L83 42 L92 22 L70 10 "
           "C66 18 58 22 50 22 C42 22 34 18 30 10 Z")
    isl.append(f'<ellipse cx="{rx:.1f}" cy="{ry:.1f}" rx="34" ry="12" fill="#000" opacity=".25"/>')
    isl.append(f'<line x1="{rx:.1f}" y1="{ry:.1f}" x2="{rx:.1f}" y2="{ry - 22:.1f}" stroke="#c9c9d6" stroke-width="3"/>')
    isl.append(f'<g transform="translate({rx - 40:.1f},{ry - 96:.1f}) scale(.8)"><g class="spin">'
               f'<path d="{tee}" fill="#f4f4f6" stroke="#1b1b22" stroke-width="2">'
               f'<animate attributeName="fill" values="#f4f4f6;#2b2b33;#f4f4f6" keyTimes="0;.5;1" dur="3.2s" calcMode="discrete" repeatCount="indefinite"/></path>'
               f'<text x="50" y="62" text-anchor="middle" font-size="17" font-weight="800" fill="{C["magenta"]}">LS</text></g></g>')
    # sparkles rising
    for i in range(5):
        X = rx + rnd.uniform(-60, 60)
        Y = ry - rnd.uniform(40, 80)
        col = rnd.choice([C["cyan"], C["amber"], C["magenta"], "#fff"])
        isl.append(f'<g class="rise" style="animation-delay:{i * 0.7:.1f}s"><path d="M{X:.1f},{Y - 6:.1f} L{X + 1.5:.1f},{Y - 1.5:.1f} '
                   f'L{X + 6:.1f},{Y:.1f} L{X + 1.5:.1f},{Y + 1.5:.1f} L{X:.1f},{Y + 6:.1f} L{X - 1.5:.1f},{Y + 1.5:.1f} '
                   f'L{X - 6:.1f},{Y:.1f} L{X - 1.5:.1f},{Y - 1.5:.1f} Z" fill="{col}"/></g>')
    # shadow below island
    b.append(f'<ellipse cx="220" cy="350" rx="140" ry="14" fill="#000" opacity=".45">'
             '<animate attributeName="rx" values="140;120;140" dur="5s" repeatCount="indefinite"/></ellipse>')
    b.append(bob("".join(isl), 9, 5))

    # copy
    cx0 = 470
    b.append(f'{rr(cx0, 40, tw("STREETWEAR", 12, 700, True) + 24, 26, 13)} fill="{C["magenta"]}" fill-opacity=".18"/>')
    b.append(T(cx0 + 12, 58, "STREETWEAR", 12, C["magenta"], 700, mono=True))
    nm, nd = extruded(v["name"], cx0 + tw(v["name"], 58, 800) / 2, 132, 58, 8, C["text"], "#2a0b3a", C["magenta"], "vn", shine=True)
    d.append(nd)
    b.append(nm)
    for i, ln in enumerate(v["lines"]):
        b.append(T(cx0, 178 + i * 26, ln, 17, C["muted"] if i < 2 else C["text"], 400))
    # chips
    x = cx0
    for chip in ["custom prints", "from 1 piece", "oversized fits"]:
        cwid = tw(chip, 13, 600) + 24
        b.append(f'{rr(x, 254, cwid, 28, 14)} fill="{C["panel2"]}" stroke="{C["line"]}"/>')
        b.append(T(x + 12, 273, chip, 13, C["text"], 600))
        x += cwid + 8
    b.append(f'<line x1="{cx0}" y1="306" x2="{W - 34}" y2="306" stroke="{C["line"]}"/>')
    b.append(T(cx0, 340, v["link"], 18, C["magenta"], 700))
    b.append(T(cx0 + tw(v["link"], 18, 700) + 16, 340, f"·  Instagram {v['insta']}", 15, C["muted"], 400))
    ax, ay = W - 50, 326
    b.append(f'<g><animateTransform attributeName="transform" type="translate" values="0 0;4 -4;0 0" dur="1.6s" repeatCount="indefinite"/>'
             f'<path d="M{ax},{ay + 14} L{ax + 14},{ay} M{ax + 3},{ay} H{ax + 14} V{ay + 11}" stroke="{C["magenta"]}" '
             'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></g>')
    return svg(W, H, "\n".join(b), style, "".join(d))


# ================================================================== SHIPPED
def shipped():
    SW, SH = 390, 214
    rowh = SH + 150
    H = 2 * rowh + 36
    b, d = [], []
    style = """
.bar{animation:bar 6s cubic-bezier(.2,.8,.2,1) infinite both;transform-box:fill-box;transform-origin:50% 100%}
@keyframes bar{0%{transform:scaleY(0)}18%,86%{transform:scaleY(1)}100%{transform:scaleY(0)}}
.lead{animation:lead 6s cubic-bezier(.3,.8,.3,1) infinite both}
@keyframes lead{0%{transform:translateX(-170px);opacity:0}10%{opacity:1}22%,88%{transform:none;opacity:1}100%{transform:none;opacity:0}}
.ring{animation:ring .5s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:center}
@keyframes ring{from{transform:rotate(-14deg)}to{transform:rotate(14deg)}}
.wave{animation:wave .9s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:center}
@keyframes wave{from{transform:scaleY(.25)}to{transform:scaleY(1)}}
.pulse{animation:pulse 1.6s ease-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes pulse{from{transform:scale(1);opacity:.6}to{transform:scale(1.8);opacity:0}}
"""
    b.append(f'{rr(0, 0, W, H, 22)} fill="{C["panel"]}" stroke="{C["line"]}"/>')
    for i, (kind, ttl, cap) in enumerate(WORK):
        col, row = i % 2, i // 2
        gx = [22, 488][col]
        gy = row * rowh + 52
        skew = -4 if col == 0 else 4
        acc = [C["cyan"], C["magenta"], C["amber"], C["green"]][i]
        scr = []
        scr.append(f'{rr(8, 10, SW, SH, 16)} fill="#000" opacity=".4"/>')
        scr.append(f'{rr(0, 0, SW, SH, 16)} fill="{C["panel2"]}" stroke="{acc}" stroke-opacity=".55" stroke-width="1.5"/>')
        scr.append(f'<path d="M16,0 H{SW - 16} Q{SW},0 {SW},16 V28 H0 V16 Q0,0 16,0 Z" fill="{C["panel"]}"/>')
        for k, cc in enumerate([C["red"], C["amber"], C["green"]]):
            scr.append(f'<circle cx="{16 + k * 13}" cy="14" r="4" fill="{cc}" opacity=".8"/>')
        scr.append(T(SW - 14, 18, ["dashboard", "crm", "token display", "voice agent"][i], 11, C["muted"], 400, "end", mono=True))
        if kind == "dash":
            scr.append(T(18, 54, "Sales by store, this month", 13, C["muted"], 600))
            chip = "24 stores live"
            cwid = tw(chip, 11, 600) + 18
            scr.append(f'{rr(SW - 16 - cwid, 40, cwid, 20, 10)} fill="{C["green"]}" fill-opacity=".18"/>' + T(SW - 16 - cwid + 9, 54, chip, 11, C["green"], 600))
            vals = [.42, .55, .48, .7, .62, .81, .58, .74, .9, .68, .78, .95]
            bw = 18
            for k, vv in enumerate(vals):
                bh = vv * 110
                bx = 22 + k * 30
                cc = acc if k == len(vals) - 1 else C["line"]
                scr.append(f'<rect class="bar" style="animation-delay:{k * .07:.2f}s" x="{bx}" y="{196 - bh:.1f}" width="{bw}" height="{bh:.1f}" rx="4" fill="{cc}"/>')
            scr.append(T(SW - 18, 82, "+18.4%", 18, acc, 800, "end"))
        elif kind == "crm":
            scr.append(T(18, 54, "Sources", 12, C["muted"], 600))
            for k, (src, cc) in enumerate([("Meta lead ad", C["violet"]), ("Website form", C["cyan"])]):
                scr.append(f'{rr(18, 64 + k * 34, 120, 26, 13)} fill="{cc}" fill-opacity=".18" stroke="{cc}" stroke-opacity=".5"/>' + T(30, 81 + k * 34, src, 12, cc, 600))
            scr.append(T(178, 54, "Call queue", 12, C["muted"], 600))
            for k in range(4):
                y0 = 64 + k * 34
                scr.append(f'<g class="lead" style="animation-delay:{k * .35:.2f}s">{rr(178, y0, 200, 26, 8)} fill="{C["panel"]}" stroke="{C["line"]}"/>'
                           f'<circle cx="192" cy="{y0 + 13}" r="5" fill="{[C["violet"], C["cyan"]][k % 2]}"/>'
                           + T(204, y0 + 17, f"lead #{1042 + k}", 12, C["text"], 600, mono=True)
                           + T(370, y0 + 17, ["new", "new", "booked", "new"][k], 11, C["muted"], 400, "end") + "</g>")
            scr.append(f'<g class="ring"><path d="M28,176 q0,-14 10,-14 l6,8 l-6,6 q4,10 14,14 l6,-6 l8,6 q0,10 -14,10 q-24,-4 -24,-24 Z" fill="{acc}" transform="translate(-6,-8)"/></g>')
            scr.append(T(70, 186, "calling lead #1042...", 13, C["text"], 600))
        elif kind == "token":
            rq = random.Random(11)
            qx, qy, qs = 22, 50, 6
            cells = []
            for yy in range(21):
                for xx in range(21):
                    fin = lambda a, b_: (a < 7 and b_ < 7) or (a > 13 and b_ < 7) or (a < 7 and b_ > 13)
                    if fin(xx, yy):
                        on = xx in (0, 6, 14, 20) or yy in (0, 6, 14, 20) or (2 <= xx % 14 <= 4 and 2 <= yy % 14 <= 4)
                        on = on and not (xx in (7, 13) or yy in (7, 13))
                    else:
                        on = rq.random() < .45
                    if on:
                        cells.append(f"M{qx + xx * qs},{qy + yy * qs}h{qs}v{qs}h-{qs}Z")
            scr.append(f'<rect x="{qx - 6}" y="{qy - 6}" width="{21 * qs + 12}" height="{21 * qs + 12}" rx="6" fill="#fff"/>')
            scr.append(f'<path d="{"".join(cells)}" fill="{C["ink"]}"/>')
            tvx = 180
            scr.append(f'{rr(tvx, 46, 200, 130, 10)} fill="{C["ink"]}" stroke="{C["line"]}"/>')
            scr.append(T(tvx + 100, 72, "NOW SERVING", 12, C["muted"], 700, "middle", mono=True))
            n = 6
            for k in range(n):
                tok = f"A-{41 + k:03d}"
                pts = [(0, 0), (k * 1.2, 1), ((k + 1) * 1.2, 0)] if k else [(0, 1), (1.2, 0)]
                scr.append(f'<g opacity="{1 if k == 0 else 0}">{disc("opacity", pts, n * 1.2)}'
                           + T(tvx + 100, 128, tok, 44, acc, 800, "middle", mono=True)
                           + T(tvx + 100, 160, f"next: A-{42 + k:03d}", 12, C["muted"], 400, "middle", mono=True) + "</g>")
            scr.append(T(22, 200, "scan, wait, get called", 11, C["muted"], 400))
        else:
            ccx, ccy = 70, 112
            scr.append(f'<circle class="pulse" cx="{ccx}" cy="{ccy}" r="34" fill="{acc}"/>')
            scr.append(f'<circle cx="{ccx}" cy="{ccy}" r="34" fill="{acc}" fill-opacity=".2" stroke="{acc}"/>')
            scr.append(f'<rect x="{ccx - 8}" y="{ccy - 18}" width="16" height="24" rx="8" fill="{acc}"/>'
                       f'<path d="M{ccx - 14},{ccy} q0,14 14,14 q14,0 14,-14 M{ccx},{ccy + 14} v8" stroke="{acc}" stroke-width="2.5" fill="none" stroke-linecap="round"/>')
            for k in range(22):
                hh = 10 + (k * 37 % 23) * 2.2
                scr.append(f'<rect class="wave" style="animation-delay:{(k * .13) % .9:.2f}s" x="{130 + k * 11}" y="{112 - hh / 2:.1f}" width="6" height="{hh:.1f}" rx="3" fill="{acc}"/>')
            scr.append(T(130, 54, "prompt:", 12, C["muted"], 600, mono=True))
            scr.append(T(130, 72, "\"be friendly, confirm the booking\"", 12, C["text"], 400, mono=True))
            tag = "in progress"
            tgw = tw(tag, 11, 600) + 18
            scr.append(f'<g>{rr(130, 166, tgw, 22, 11)} fill="{C["amber"]}" fill-opacity=".2"/>'
                       + T(139, 181, tag, 11, C["amber"], 600)
                       + '<animate attributeName="opacity" values="1;.4;1" dur="1.6s" repeatCount="indefinite"/></g>')
            scr.append(T(130 + tgw + 12, 181, "calling customer...", 12, C["muted"], 400, mono=True))
        inner = f'<g transform="translate({gx},{gy}) skewY({skew})">{"".join(scr)}</g>'
        b.append(f'<ellipse cx="{gx + SW / 2}" cy="{gy + SH + 34}" rx="{SW / 2.4:.0f}" ry="9" fill="#000" opacity=".35"/>')
        b.append(bob(inner, 6, 4.5, i * 1.1))
        cy0 = gy + SH + 78
        b.append(T(gx, cy0, ttl, 18, C["text"], 800))
        b.append(f'<rect x="{gx}" y="{cy0 + 10}" width="28" height="3" rx="1.5" fill="{acc}"/>')
        for k, ln in enumerate(wrap(cap, 14, SW)):
            b.append(T(gx, cy0 + 32 + k * 19, ln, 14, C["muted"], 400))
    return svg(W, H, "\n".join(b), style, "".join(d))


# ================================================================== DEV LIFE
def bug(x, y, s=1.0, col="#ff5a6a"):
    legs = "".join(f'<path d="M{-6 + k * 6},0 l{-4 if k < 1 else (4 if k > 1 else 0)},{8} M{-6 + k * 6},0 l{-4 if k < 1 else (4 if k > 1 else 0)},-8" stroke="{col}" stroke-width="1.6" stroke-linecap="round"/>' for k in range(3))
    return (f'<g transform="translate({x},{y}) scale({s})">{legs}'
            f'<ellipse cx="0" cy="0" rx="11" ry="7" fill="{col}"/><circle cx="12" cy="0" r="4.5" fill="{col}"/>'
            f'<path d="M14,-3 l5,-5 M14,3 l5,5" stroke="{col}" stroke-width="1.4" stroke-linecap="round"/>'
            f'<line x1="-10" y1="0" x2="9" y2="0" stroke="{C["ink"]}" stroke-width="1"/></g>')


def devlife():
    PW, PH, gap = 288, 300, 18
    strip_y, strip_h = PH + 18, 128
    H = strip_y + strip_h
    b, d = [], []
    style = """
.flame{animation:flame .35s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:50% 100%}
@keyframes flame{from{transform:scaleY(.82) skewX(-4deg)}to{transform:scaleY(1.12) skewX(5deg)}}
.blink{animation:blink .6s steps(1) infinite}@keyframes blink{50%{opacity:.15}}
.crawl{animation:crawl 1.2s ease-in-out infinite alternate;transform-box:fill-box}
@keyframes crawl{from{transform:translate(-4px,1px)}to{transform:translate(5px,-1px)}}
.steam{animation:steam 2.4s ease-out infinite;transform-box:fill-box;transform-origin:50% 100%}
@keyframes steam{0%{transform:translateY(6px);opacity:0}30%{opacity:.7}100%{transform:translateY(-18px);opacity:0}}
.dash{stroke-dasharray:4 7;animation:dash .8s linear infinite}@keyframes dash{to{stroke-dashoffset:-11}}
"""
    def panel(i, head, cap1, cap2, inner, acc):
        x0 = i * (PW + gap)
        d.append(f'<clipPath id="pc{i}"><rect x="{x0}" y="0" width="{PW}" height="{PH}" rx="18"/></clipPath>')
        out = [f'{rr(x0, 0, PW, PH, 18)} fill="{C["panel"]}" stroke="{C["line"]}"/>',
               f'<g clip-path="url(#pc{i})"><g transform="translate({x0},0)">{inner}</g></g>',
               T(x0 + 18, 30, head, 12, acc, 700, mono=True),
               T(x0 + PW / 2, PH - 44, cap1, 17, C["text"], 800, "middle"),
               T(x0 + PW / 2, PH - 22, cap2, 13, C["muted"], 400, "middle")]
        return "".join(out)

    # --- panel 1: works on my machine
    p = []
    p.append(f'{rr(28, 96, 92, 60, 6)} fill="{C["panel2"]}" stroke="{C["muted"]}" stroke-width="2"/>')
    p.append(f'<path d="M18,160 H130 L122,168 H26 Z" fill="{C["muted"]}"/>')
    p.append(f'<path d="M58,126 l10,10 l20,-22" stroke="{C["green"]}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    p.append(T(74, 192, "localhost: OK", 12, C["green"], 700, "middle", mono=True))
    p.append(f'<path d="M128,124 H174" stroke="{C["cyan"]}" stroke-width="2.5" class="dash"/>'
             f'<path d="M170,118 l7,6 l-7,6" stroke="{C["cyan"]}" stroke-width="2.5" fill="none" stroke-linecap="round"/>')
    for k in range(4):
        y0 = 104 + k * 24
        p.append(f'{rr(186, y0, 76, 20, 4)} fill="{C["panel2"]}" stroke="{C["line"]}"/>')
        p.append(f'<circle class="blink" style="animation-delay:{k * .15:.2f}s" cx="198" cy="{y0 + 10}" r="3" fill="{C["red"]}"/>')
        p.append(f'<rect x="210" y="{y0 + 8}" width="40" height="4" rx="2" fill="{C["line"]}"/>')
    for k, (fx, sc, cc, dl) in enumerate([(192, 1.0, C["red"], 0), (214, 1.35, "#ff7a3d", .12), (238, 1.05, C["amber"], .22), (220, .7, "#ffe28a", .05)]):
        p.append(f'<g transform="translate({fx},104) scale({sc})"><path class="flame" style="animation-delay:{dl}s" '
                 f'd="M0,0 C-12,-8 -10,-26 0,-42 C4,-30 14,-24 12,-10 C11,-3 6,0 0,0 Z" fill="{cc}"/></g>')
    p.append(T(224, 216, "prod: on fire", 12, C["red"], 700, "middle", mono=True))
    b.append(panel(0, "$ deploy --prod", "works on my machine™", "ship it, they said", "".join(p), C["cyan"]))

    # --- panel 2: bugs
    DUR = 7.0
    p = []
    p.append(f'{rr(24, 48, 110, 56, 12)} fill="{C["green"]}" fill-opacity=".12"/>' + T(79, 70, "fixed", 12, C["green"], 700, "middle", mono=True)
             + T(79, 96, "1", 24, C["green"], 800, "middle"))
    p.append(f'{rr(154, 48, 110, 56, 12)} fill="{C["red"]}" fill-opacity=".12"/>' + T(209, 70, "new bugs", 12, C["red"], 700, "middle", mono=True))
    spawns = [1.4, 2.3, 3.2, 4.1]
    for n in range(5):
        t0 = 0 if n == 0 else spawns[n - 1]
        t1 = spawns[n] if n < 4 else None
        pts = [(0, 0), (t0, 1)] if t0 else [(0, 1)]
        if t1:
            pts.append((t1, 0))
        p.append(f'<g opacity="{1 if n == 0 else 0}">{disc("opacity", pts, DUR)}{T(209, 96, str(n), 24, C["red"], 800, "middle")}</g>')
    # squashed bug
    p.append(f'<g>{bug(70, 160, 1.3, C["muted"])}<animateTransform attributeName="transform" type="translate" '
             f'values="0 0;0 0;0 6" keyTimes="0;.08;.12" dur="{DUR}s" repeatCount="indefinite"/></g>')
    p.append(f'<path d="M48,140 l44,40 M92,140 l-44,40" stroke="{C["green"]}" stroke-width="3" stroke-linecap="round" opacity="0">'
             f'{disc("opacity", [(0, 0), (0.7, 1)], DUR)}</path>')
    for k, (bx, by) in enumerate([(170, 140), (230, 160), (150, 192), (226, 206)]):
        p.append(f'<g opacity="0">{disc("opacity", [(0, 0), (spawns[k], 1), (DUR - .1, 0)], DUR)}'
                 f'<g class="crawl" style="animation-delay:{k * .3:.1f}s">{bug(bx, by, 1.05)}</g></g>')
    b.append(panel(1, "$ fix bug #404", "fixed 1 bug", "unlocked 4 new ones", "".join(p), C["red"]))

    # --- panel 3: make the logo bigger
    DUR = 8.0
    p = []
    bubble_txt = ["can you make the", "logo bigger?"]
    p.append(f'{rr(20, 44, 248, 50, 14)} fill="{C["panel2"]}"/><path d="M60,94 l-8,12 l20,-12 Z" fill="{C["panel2"]}"/>')
    for k, ln in enumerate(bubble_txt):
        p.append(T(144, 64 + k * 20, ln, 14, C["text"], 600, "middle"))
    d.append('<clipPath id="mock"><rect x="40" y="114" width="208" height="122" rx="8"/></clipPath>')
    shake = (f'<animateTransform attributeName="transform" type="translate" '
             f'values="0 0;0 0;-4 0;4 0;-3 0;3 0;0 0;0 0" keyTimes="0;.66;.69;.72;.75;.78;.81;1" dur="{DUR}s" repeatCount="indefinite"/>')
    mk = [f'{rr(40, 114, 208, 122, 8)} fill="#f4f4f8"/>',
          f'<rect x="40" y="114" width="208" height="22" fill="#e3e4ee"/>',
          '<rect x="150" y="122" width="26" height="6" rx="3" fill="#b9bbcc"/><rect x="182" y="122" width="26" height="6" rx="3" fill="#b9bbcc"/><rect x="214" y="122" width="24" height="6" rx="3" fill="#b9bbcc"/>',
          '<rect x="56" y="200" width="120" height="7" rx="3.5" fill="#cfd1de"/><rect x="56" y="214" width="90" height="7" rx="3.5" fill="#cfd1de"/>']
    logo = (f'<g transform="translate(68,125)"><g>'
            f'<animateTransform attributeName="transform" type="scale" values="1;1;1.7;1.7;2.8;2.8;5;5;1" '
            f'keyTimes="0;.12;.2;.32;.4;.52;.62;.94;1" dur="{DUR}s" repeatCount="indefinite"/>'
            f'<circle r="11" fill="{C["magenta"]}"/><text x="0" y="3.5" text-anchor="middle" font-size="9" font-weight="800" fill="#fff">LOGO</text></g></g>')
    p.append(f'<g>{shake}<g clip-path="url(#mock)">{"".join(mk)}{logo}</g></g>')
    for k, lab in enumerate(["v1", "v2", "v3", "v_final_FINAL"]):
        t0 = [0, 1.6, 3.2, 5.0][k]
        t1 = [1.6, 3.2, 5.0, None][k]
        pts = [(0, 0), (t0, 1)] if t0 else [(0, 1)]
        if t1:
            pts.append((t1, 0))
        p.append(f'<g opacity="{1 if k == 0 else 0}">{disc("opacity", pts, DUR)}{T(PW - 18, 30, lab, 12, C["amber"], 700, "end", mono=True)}</g>')
    b.append(panel(2, "client.say()", "\"just a bit bigger\"", "every client, ever", "".join(p), C["amber"]))

    # --- chai strip
    y0 = strip_y
    s = [f'{rr(0, y0, W, strip_h, 18)} fill="{C["panel"]}" stroke="{C["line"]}"/>']
    DUR = 10.0
    gx, gy, gw, gh = 44, y0 + 30, 52, 74
    d.append(f'<clipPath id="glass"><path d="M{gx},{gy} H{gx + gw} L{gx + gw - 7},{gy + gh} H{gx + 7} Z"/></clipPath>')
    s.append(f'<path d="M{gx},{gy} H{gx + gw} L{gx + gw - 7},{gy + gh} H{gx + 7} Z" fill="#ffffff" fill-opacity=".08"/>')
    lv = f'{gy + 10};{gy + 10};{gy + gh};{gy + gh};{gy + 10}'
    s.append(f'<g clip-path="url(#glass)"><rect x="{gx}" y="{gy + 10}" width="{gw}" height="{gh}" fill="#c8843f">'
             f'<animate attributeName="y" values="{lv}" keyTimes="0;.1;.8;.92;1" dur="{DUR}s" repeatCount="indefinite"/></rect>'
             f'<rect x="{gx}" y="{gy + 10}" width="{gw}" height="5" fill="#e8b27a">'
             f'<animate attributeName="y" values="{lv}" keyTimes="0;.1;.8;.92;1" dur="{DUR}s" repeatCount="indefinite"/></rect></g>')
    for k in range(5):
        s.append(f'<line x1="{gx + 7 + k * 9.5}" y1="{gy + 4}" x2="{gx + 10 + k * 8}" y2="{gy + gh - 4}" stroke="#fff" stroke-opacity=".12" stroke-width="2"/>')
    s.append(f'<path d="M{gx},{gy} H{gx + gw} L{gx + gw - 7},{gy + gh} H{gx + 7} Z" stroke="#fff" stroke-opacity=".5" stroke-width="2" fill="none"/>')
    for k in range(3):
        s.append(f'<path class="steam" style="animation-delay:{k * .7:.1f}s" d="M{gx + 14 + k * 12},{gy - 4} q-6,-8 0,-14 q6,-6 0,-14" stroke="#fff" stroke-opacity=".6" stroke-width="2" fill="none" stroke-linecap="round"/>')
    s.append(T(130, y0 + 54, "chai-driven development", 26, C["text"], 800))
    s.append(T(130, y0 + 82, "1 cup = 1 feature = 3 bugs (see above)", 14, C["muted"], 400, mono=True))
    bx, bw = 600, 250
    s.append(T(bx, y0 + 44, "productivity", 12, C["muted"], 700, mono=True))
    s.append(f'{rr(bx, y0 + 54, bw, 14, 7)} fill="{C["panel2"]}"/>')
    s.append(f'<rect x="{bx}" y="{y0 + 54}" width="0" height="14" rx="7" fill="{C["green"]}">'
             f'<animate attributeName="width" values="20;20;{bw};{bw};8;20" keyTimes="0;.1;.78;.8;.92;1" dur="{DUR}s" repeatCount="indefinite"/>'
             f'<animate attributeName="fill" values="{C["green"]};{C["green"]};{C["red"]};{C["green"]}" keyTimes="0;.8;.92;1" dur="{DUR}s" calcMode="discrete" repeatCount="indefinite"/></rect>')
    s.append(f'<g>{disc("opacity", [(0, 1), (8.0, 0), (9.2, 1)], DUR)}{T(bx, y0 + 96, "status: shipping", 13, C["green"], 700, mono=True)}</g>')
    s.append(f'<g opacity="0">{disc("opacity", [(0, 0), (8.0, 1), (9.2, 0)], DUR)}{T(bx, y0 + 96, "status: refilling chai...", 13, C["red"], 700, mono=True)}</g>')
    b += s
    return svg(W, H, "\n".join(b), style, "".join(d))


# ================================================================== STACK ORBIT
def stack():
    H = 440
    cx, cy = 450, 196
    b, d = [], []
    rings = [dict(rx=210, ry=58, dur=22, dirn=1, items=[]), dict(rx=360, ry=104, dur=34, dirn=-1, items=[])]
    flat = [(it, cat, col) for cat, col, its in STACK for it in its]
    for k, item in enumerate(flat):
        rings[0 if k % 5 in (0, 2) else 1]["items"].append(item)
    d.append(f'<radialGradient id="cg"><stop offset="0" stop-color="{C["violet"]}" stop-opacity=".45"/>'
             f'<stop offset="1" stop-color="{C["violet"]}" stop-opacity="0"/></radialGradient>')
    b.append(f'{rr(0, 0, W, H, 22)} fill="{C["panel"]}" stroke="{C["line"]}"/>')
    d.append(f'<pattern id="sdots" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="{C["line"]}"/></pattern>')
    b.append(f'<rect width="{W}" height="{H}" rx="22" fill="url(#sdots)" opacity=".6"/>')
    for r_ in rings:
        b.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{r_["rx"]}" ry="{r_["ry"]}" stroke="{C["line"]}" stroke-width="1.5" stroke-dasharray="3 6"/>')

    FR = 90
    back, front = [], []
    for r_ in rings:
        n = len(r_["items"])
        for k, (it, cat, col) in enumerate(r_["items"]):
            ph = 2 * math.pi * k / n
            tr, sc, op, vb, vf = [], [], [], [], []
            for f in range(FR + 1):
                a = ph + r_["dirn"] * 2 * math.pi * f / FR
                x, y = cx + r_["rx"] * math.cos(a), cy + r_["ry"] * math.sin(a)
                depth = (math.sin(a) + 1) / 2
                tr.append(f"{x:.1f} {y:.1f}")
                sc.append(f"{.66 + .4 * depth:.3f}")
                op.append(f"{.35 + .65 * depth:.2f}")
                if f < FR:
                    vb.append("visible" if math.sin(a) < 0 else "hidden")
                    vf.append("hidden" if math.sin(a) < 0 else "visible")
            cwid = tw(it, 14, 600) + 30
            chip = (f'{rr(-cwid / 2, -16, cwid, 32, 16)} fill="{C["panel2"]}" stroke="{C[col]}" stroke-width="1.5"/>'
                    f'<circle cx="{-cwid / 2 + 14:.1f}" cy="0" r="4" fill="{C[col]}"/>'
                    + T(-cwid / 2 + 23, 5, it, 14, C["text"], 600))
            for target, vis in ((back, vb), (front, vf)):
                target.append(
                    f'<g visibility="{vis[0]}"><animate attributeName="visibility" values="{";".join(vis)}" dur="{r_["dur"]}s" calcMode="discrete" repeatCount="indefinite"/>'
                    f'<g><animateTransform attributeName="transform" type="translate" values="{";".join(tr)}" dur="{r_["dur"]}s" repeatCount="indefinite"/>'
                    f'<g opacity="{op[0]}"><animate attributeName="opacity" values="{";".join(op)}" dur="{r_["dur"]}s" repeatCount="indefinite"/>'
                    f'<g><animateTransform attributeName="transform" type="scale" values="{";".join(sc)}" dur="{r_["dur"]}s" repeatCount="indefinite"/>'
                    f'{chip}</g></g></g></g>')
    b += back
    b.append(f'<circle cx="{cx}" cy="{cy}" r="130" fill="url(#cg)"/>')
    b.append(bob(mesh(ICO_V, ICO_F, cx, cy, 64, 18, "#1d1250", C["violet"], frames=72, edge="#e1d6ff"), 6, 4))
    b += front
    # legend
    x = 0
    items = []
    for cat, col, _ in STACK:
        w_ = tw(cat, 13, 600) + 30
        items.append((x, cat, col))
        x += w_ + 10
    lx = (W - x + 10) / 2
    for ox, cat, col in items:
        b.append(f'<circle cx="{lx + ox + 8:.1f}" cy="{H - 32}" r="5" fill="{C[col]}"/>' + T(lx + ox + 20, H - 27, cat, 13, C["muted"], 600))
    return svg(W, H, "\n".join(b), "", "".join(d))


# ================================================================== CONTACT
def contact():
    H = 300
    b, d = [], []
    d.append('<linearGradient id="cface" x1="0" y1="0" x2="1" y2="0">'
             f'<stop offset="0" stop-color="{C["amber"]}"/><stop offset=".5" stop-color="{C["magenta"]}"/>'
             f'<stop offset="1" stop-color="{C["cyan"]}"/></linearGradient>')
    d.append(f'<radialGradient id="cglow" cy=".9"><stop offset="0" stop-color="{C["magenta"]}" stop-opacity=".35"/>'
             f'<stop offset="1" stop-color="{C["magenta"]}" stop-opacity="0"/></radialGradient>')
    b.append(f'{rr(0, 0, W, H, 22)} fill="{C["panel"]}" stroke="{C["line"]}"/>')
    b.append(f'<rect width="{W}" height="{H}" rx="22" fill="url(#cglow)"/>')
    t, td = extruded("LET'S BUILD SOMETHING", 450, 92, 52, 10, "url(#cface)", "#1a0633", "#5a1a7a", "cb")
    d.append(td)
    b.append(bob(t, 4, 4))
    lab = f"hire me  ->  {EMAIL}"
    bw = tw(lab, 18, 700, True) + 60
    bx = 450 - bw / 2
    b.append(f'<rect x="{bx:.1f}" y="128" width="{bw:.1f}" height="56" rx="28" fill="none" stroke="{C["cyan"]}" stroke-width="2">'
             '<animate attributeName="stroke-opacity" values="1;.2;1" dur="1.8s" repeatCount="indefinite"/>'
             '<animate attributeName="stroke-width" values="2;8;2" dur="1.8s" repeatCount="indefinite"/></rect>')
    b.append(f'{rr(bx, 128, bw, 56, 28)} fill="{C["cyan"]}"/>')
    b.append(T(450, 162, lab, 18, C["ink"], 700, "middle", mono=True))
    # stuck loading bar
    lx, lw = 210, 360
    b.append(T(lx, 228, "loading free time", 13, C["muted"], 700, mono=True))
    b.append(f'{rr(lx, 238, lw, 16, 8)} fill="{C["panel2"]}"/>')
    b.append(f'<rect x="{lx}" y="238" width="{lw * .99:.0f}" height="16" rx="8" fill="{C["amber"]}">'
             f'<animate attributeName="width" values="{lw * .96:.0f};{lw * .99:.0f};{lw * .985:.0f};{lw * .99:.0f}" dur="2.2s" repeatCount="indefinite"/></rect>')
    msgs = ["99%", "99%...", "still 99%", "any minute now"]
    DUR = 8.0
    for k, m in enumerate(msgs):
        pts = [(0, 0), (k * 2, 1), ((k + 1) * 2, 0)] if k else [(0, 1), (2, 0)]
        b.append(f'<g opacity="{1 if k == 0 else 0}">{disc("opacity", pts, DUR)}{T(lx + lw + 14, 251, m, 13, C["amber"], 700, mono=True)}</g>')
    return svg(W, H, "\n".join(b), "", "".join(d))


def quest(n, label):
    BW, BH = 520, 50
    b = [f'{rr(1, 1, BW - 2, BH - 2, 10)} fill="{C["panel"]}" stroke="{C["magenta"]}" stroke-width="1.6"/>',
         f'<path d="M20,17 l10,8 l-10,8 Z" fill="{C["cyan"]}"><animate attributeName="opacity" values="1;0;1" dur="1s" calcMode="discrete" repeatCount="indefinite"/></path>',
         T(42, 31, f"QUEST {n}:", 15, C["magenta"], 700, mono=True),
         T(42 + tw(f"QUEST {n}: ", 15, 700, True), 31, label, 15, C["text"], 400, mono=True)]
    return svg(BW, BH, "\n".join(b))


# ================================================================== README
def attr(s):
    return esc(s, {'"': "&quot;"})


def pic(name, alt, width="100%", extra=""):
    return f'<img src="./assets/{name}.svg?v={V}" width="{width}" alt="{attr(alt)}"{extra}>'


def readme():
    STREAK = ("https://streak-stats.demolab.com?user=abhin-ms&hide_border=true&border_radius=22"
              "&background=11142A&ring=FF4FD8&fire=FFB547&currStreakNum=EEF0FF&sideNums=EEF0FF"
              "&currStreakLabel=3EF2FF&sideLabels=8D93BD&dates=8D93BD&stroke=2B3160")
    OUTB = "https://raw.githubusercontent.com/abhin-ms/abhin-ms/output"
    t = lambda k: pic("title-" + k, f"{TITLES[k][1]}: {TITLES[k][2]}")
    term_alt = " ".join(f"$ {c}: " + "; ".join(o[0] for o in outs if o[1] != "bar") for c, outs in TERMINAL)
    parts = [
        "<!-- Generated by scripts/build.py. Edit the content there, then run it. -->",
        pic("hero", f"{NAME}, {ROLE}, {PLACE}. " + " / ".join(TAGLINES)),
        t("whoami"),
        pic("terminal", "Animated terminal: freelance dev and Loopstitch founder, plus a few developer jokes"),
        t("venture"),
        f'<a href="{VENTURE["url"]}">{pic("venture", VENTURE["name"] + ": " + " ".join(VENTURE["lines"]))}</a>',
        t("stack"),
        pic("stack", "; ".join(f"{c}: {', '.join(i)}" for c, _, i in STACK)),
        t("shipped"),
        pic("shipped", " ".join(f"{a}: {b_}" for _, a, b_ in WORK)),
        t("devlife"),
        pic("devlife", "Works on my machine (prod on fire). Fixed 1 bug, unlocked 4 new ones. "
                       "Client: can you make the logo bigger? Chai-driven development."),
        t("skyline"),
        f'<img src="{OUTB}/profile-3d-contrib/profile-night-rainbow.svg" width="100%" alt="3D contribution graph">',
        f'<img src="{OUTB}/snake-dark.svg" width="100%" alt="Snake eating my contribution graph">',
        f'<img src="{STREAK}" width="100%" alt="GitHub streak">',
        t("hi"),
    ]
    for i, (key, label) in enumerate(QUESTS, 1):
        parts.append(f'<details>\n<summary>{pic("quest-" + key, f"Quest {i}: {label}", "520", " align=\"absmiddle\"")}</summary>\n\n'
                     f'{ANSWERS[key]}\n\n</details>')
    parts += [
        f'<a href="mailto:{EMAIL}">{pic("contact", "Let us build something. Hire me: " + EMAIL)}</a>',
        f'<p align="center"><a href="mailto:{EMAIL}">Email</a> &nbsp;·&nbsp; '
        f'<a href="{LINKEDIN}">LinkedIn</a> &nbsp;·&nbsp; '
        f'<a href="{INSTAGRAM}">Instagram</a> &nbsp;·&nbsp; '
        f'<a href="https://www.instagram.com/loopstitch_co">Loopstitch</a> &nbsp;·&nbsp; '
        f'<img src="https://komarev.com/ghpvc/?username=abhin-ms&color=ff4fd8&style=flat-square&label=profile%20views" '
        f'alt="Profile views" align="absmiddle"></p>',
    ]
    return "\n\n".join(parts) + "\n"


def main():
    OUT.mkdir(exist_ok=True)
    for f in OUT.glob("*.svg"):
        f.unlink()
    files = {"hero": hero(), "terminal": terminal(), "venture": venture(), "shipped": shipped(),
             "devlife": devlife(), "stack": stack(), "contact": contact()}
    for k in TITLES:
        files["title-" + k] = title(k)
    for i, (key, label) in enumerate(QUESTS, 1):
        files["quest-" + key] = quest(i, label)
    for k, content in files.items():
        (OUT / f"{k}.svg").write_text(content, encoding="utf-8")
        print(f"  {k}.svg  {len(content) / 1024:.0f} KB")
    (ROOT / "README.md").write_text(readme(), encoding="utf-8")
    total = sum(f.stat().st_size for f in OUT.glob("*.svg"))
    print(f"{len(files)} SVGs, {total / 1024:.0f} KB total; README.md written")


if __name__ == "__main__":
    main()
