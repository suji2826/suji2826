"""Builds an animated sky-blue contribution graph (last 31 days) from the GitHub GraphQL API.

Usage: python activity_graph.py <github_username> <output.svg>
Needs GITHUB_TOKEN in the environment (the workflow's built-in token works).
"""
import datetime as dt
import json
import os
import sys
import urllib.request

FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
DAYS = 31


def fetch(user, token):
    to = dt.datetime.now(dt.timezone.utc).replace(microsecond=0, tzinfo=None)
    frm = to - dt.timedelta(days=DAYS + 1)
    query = """query($login:String!,$from:DateTime!,$to:DateTime!){
      user(login:$login){ contributionsCollection(from:$from,to:$to){
        contributionCalendar{ weeks{ contributionDays{ date contributionCount } } } } } }"""
    body = json.dumps({"query": query, "variables": {
        "login": user, "from": frm.isoformat() + "Z", "to": to.isoformat() + "Z"}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "activity-graph"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    days = [d for w in data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
            for d in w["contributionDays"]]
    return [(d["date"], d["contributionCount"]) for d in days][-DAYS:]


def smooth_path(pts):
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        cx = (x0 + x1) / 2
        d += f" C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
    return d


def render(days, user):
    W, H = 1000, 360
    L, R, T, B = 70, 40, 92, 62
    pw, ph = W - L - R, H - T - B
    counts = [c for _, c in days]
    total, best = sum(counts), max(counts)
    active = sum(1 for c in counts if c)
    top = max(4, best + (4 - best % 4) % 4)  # nice axis max, multiple of 4
    n = len(days)
    xs = [L + i * pw / (n - 1) for i in range(n)]
    pts = [(x, T + ph - c / top * ph) for x, c in zip(xs, counts)]
    line = smooth_path(pts)
    area = f"{line} L{xs[-1]:.1f},{T+ph} L{xs[0]:.1f},{T+ph} Z"

    grid = []
    for k in range(5):
        y = T + ph - k * ph / 4
        grid.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-R}" y2="{y:.1f}" class="grid"/>'
                    f'<text x="{L-14}" y="{y+4:.1f}" class="ax" text-anchor="end">{int(top*k/4)}</text>')
    xl = []
    for i, (date, _) in enumerate(days):
        if i % 5 == 0 or i == n - 1:
            d = dt.date.fromisoformat(date)
            xl.append(f'<text x="{xs[i]:.1f}" y="{T+ph+26}" class="ax" text-anchor="middle">{d.strftime("%d %b")}</text>')
    dots = []
    for i, ((x, y), c) in enumerate(zip(pts, counts)):
        delay = 0.4 + 1.8 * i / n
        r = 6 if c == best and c else 4.5
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="pt{" hot" if c == best and c else ""}" '
                    f'style="animation-delay:{delay:.2f}s"><title>{days[i][0]}: {c} contributions</title></circle>')
    stats = [("CONTRIBUTIONS", total), ("ACTIVE DAYS", f"{active}/{n}"), ("BEST DAY", best)]
    stat_svg = "".join(
        f'<g transform="translate({W-R-i*150-130} 30)"><rect width="130" height="44" rx="12" class="sbox"/>'
        f'<text x="65" y="22" class="sv" text-anchor="middle">{v}</text>'
        f'<text x="65" y="36" class="sl" text-anchor="middle">{k}</text></g>'
        for i, (k, v) in enumerate(reversed(stats)))

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{user} contributions in the last {n} days: {total}">
  <defs>
    <linearGradient id="ar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#38bdf8" stop-opacity=".45"/><stop offset="1" stop-color="#38bdf8" stop-opacity="0"/></linearGradient>
    <linearGradient id="ln" x1="0" x2="1"><stop offset="0" stop-color="#0284c7"/><stop offset=".5" stop-color="#38bdf8"/><stop offset="1" stop-color="#0ea5e9"/></linearGradient>
    <linearGradient id="brd" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="{H}">
      <stop offset="0" stop-color="#38bdf8"/><stop offset=".5" stop-color="#e0f2fe"/><stop offset="1" stop-color="#0ea5e9"/>
      <animateTransform attributeName="gradientTransform" type="rotate" values="0 {W/2} {H/2};360 {W/2} {H/2}" dur="8s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="sweep" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#e0f2fe" stop-opacity=".8"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <filter id="glow" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <clipPath id="plot"><rect x="{L}" y="{T-10}" width="{pw}" height="{ph+10}"/></clipPath>
    <clipPath id="reveal"><rect x="{L-10}" y="0" width="0" height="{H}"><animate attributeName="width" from="0" to="{pw+20}" dur="2.2s" begin="0.3s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/></rect></clipPath>
    <path id="curve" d="{line}"/>
  </defs>
  <style>
    .grid {{ stroke: #e0f2fe; stroke-width: 1.5; stroke-dasharray: 4 6; }}
    .ax {{ font: 600 12px {FONT}; fill: #7dd3fc; }}
    .h {{ font: 800 13px {FONT}; letter-spacing: 4px; fill: #0ea5e9; }}
    .sub {{ font: 600 13px {FONT}; fill: #38bdf8; }}
    .sbox {{ fill: #f0f9ff; stroke: #bae6fd; }}
    .sv {{ font: 800 17px {FONT}; fill: #0369a1; }}
    .sl {{ font: 800 8px {FONT}; letter-spacing: 1.5px; fill: #38bdf8; }}
    .line {{ fill: none; stroke: url(#ln); stroke-width: 4; stroke-linecap: round; stroke-dasharray: 3000; stroke-dashoffset: 3000; animation: draw 2.4s .3s cubic-bezier(.2,.8,.2,1) forwards; }}
    @keyframes draw {{ to {{ stroke-dashoffset: 0 }} }}
    .pt {{ fill: #fff; stroke: #0284c7; stroke-width: 2.5; opacity: 0; transform-box: fill-box; transform-origin: center; animation: pop .45s cubic-bezier(.3,1.6,.5,1) forwards; }}
    @keyframes pop {{ from {{ opacity: 0; transform: scale(0) }} to {{ opacity: 1; transform: scale(1) }} }}
    .hot {{ fill: #0ea5e9; stroke: #fff; animation: pop .45s cubic-bezier(.3,1.6,.5,1) forwards, beat 1.4s 2.5s ease-in-out infinite; }}
    @keyframes beat {{ 0%,100% {{ transform: scale(1) }} 50% {{ transform: scale(1.4) }} }}
    .sw {{ animation: sw 4.5s 2.6s ease-in-out infinite; transform: translateX(-200px); }}
    @keyframes sw {{ 0% {{ transform: translateX(-200px) }} 70%,100% {{ transform: translateX({W+100}px) }} }}
  </style>
  <rect x="3" y="3" width="{W-6}" height="{H-6}" rx="20" fill="#ffffff"/>
  <rect x="3" y="3" width="{W-6}" height="{H-6}" rx="20" fill="none" stroke="url(#brd)" stroke-width="3"/>
  <text x="34" y="48" class="h">CONTRIBUTION GRAPH</text>
  <text x="34" y="70" class="sub">Last {n} days · @{user}</text>
  {stat_svg}
  {"".join(grid)}
  {"".join(xl)}
  <g clip-path="url(#plot)">
    <path d="{area}" fill="url(#ar)" clip-path="url(#reveal)"/>
    <rect x="0" y="{T}" width="140" height="{ph}" fill="url(#sweep)" class="sw" opacity=".7"/>
  </g>
  <use href="#curve" class="line" filter="url(#glow)"/>
  {"".join(dots)}
  <circle r="7" fill="#fff" stroke="#38bdf8" stroke-width="3" filter="url(#glow)" opacity="0">
    <animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.08;.92;1" dur="5s" begin="2.8s" repeatCount="indefinite"/>
    <animateMotion dur="5s" begin="2.8s" repeatCount="indefinite"><mpath href="#curve"/></animateMotion>
  </circle>
</svg>'''


if __name__ == "__main__":
    user, out = sys.argv[1], sys.argv[2]
    if os.environ.get("DEMO"):
        import random
        random.seed(1)
        today = dt.date.today()
        days = [((today - dt.timedelta(days=DAYS - 1 - i)).isoformat(), random.choice([0, 0, 1, 2, 3, 5, 8, 4]))
                for i in range(DAYS)]
    else:
        days = fetch(user, os.environ["GITHUB_TOKEN"])
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(days, user))
    print(f"wrote {out}: {sum(c for _, c in days)} contributions")
