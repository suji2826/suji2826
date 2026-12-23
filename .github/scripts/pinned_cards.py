"""Auto-generate 'Missions' project cards from the user's PINNED GitHub repos.

Usage: python pinned_cards.py <user> <out_dir> <readme_path>
Writes <out_dir>/pinned-<n>.svg (sky-blue + white rounded cards) and rewrites the
README block between <!--PINNED:START--> and <!--PINNED:END--> so links follow the current pins.
Needs GITHUB_TOKEN. Change pins on GitHub -> next workflow run updates the profile.
"""
import base64, html, io, json, os, re, sys, textwrap, urllib.request

S = {"50": "#f0f9ff", "100": "#e0f2fe", "200": "#bae6fd", "300": "#7dd3fc", "400": "#38bdf8",
     "500": "#0ea5e9", "600": "#0284c7", "700": "#0369a1", "800": "#075985"}
S["900"] = "#0c4a6e"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"


def fetch_pins(user, token):
    q = """query($login:String!){ user(login:$login){ pinnedItems(first:6, types:REPOSITORY){ nodes{ ... on Repository{
      name owner{login} description url homepageUrl stargazerCount forkCount primaryLanguage{name}
      repositoryTopics(first:6){ nodes{ topic{ name } } } } } } } }"""
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": q, "variables": {"login": user}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "pinned-cards"})
    data = json.load(urllib.request.urlopen(req))
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return [n for n in data["data"]["user"]["pinnedItems"]["nodes"] if n]


# ------------------------------------------------------------------ drawing
def esc(t):
    return html.escape(t or "", quote=True)


def pretty(name):
    if re.search(r"[a-z][A-Z]", name) or name.isupper():
        return name.replace("-", " ").replace("_", " ")
    return " ".join(w if w.isupper() else w.capitalize() for w in re.split(r"[-_ ]+", name) if w)


B = S["500"]
ICONS = {
    "voice": ("".join(f'<rect x="{i*9-27}" y="-18" width="5" height="36" rx="2.5" fill="{B}" class="eq" style="animation-delay:{(i*0.13)%0.9:.2f}s"/>' for i in range(7)),
              ".eq { transform-box: fill-box; transform-origin: center; animation: eq .9s ease-in-out infinite; } @keyframes eq { 0%,100% { transform: scaleY(.25) } 50% { transform: scaleY(1) } }"),
    "agents": (f'<circle r="9" fill="{B}"/><circle r="26" fill="none" stroke="{S["200"]}" stroke-width="2" stroke-dasharray="3 5"/><g class="orb">'
               + "".join(f'<circle cx="{c}" cy="{d}" r="6" fill="{S["300"]}" stroke="#fff" stroke-width="2"/>' for c, d in ((26, 0), (0, 26), (-26, 0), (0, -26))) + '</g>',
               ".orb { animation: sp 6s linear infinite; } @keyframes sp { to { transform: rotate(360deg) } }"),
    "ticket": (f'<g class="bob"><path d="M-26 -14 H26 V-5 a5 5 0 0 0 0 10 V14 H-26 V5 a5 5 0 0 0 0 -10 Z" fill="{B}"/>'
               '<path d="M-10 0 L-3 7 L11 -7" fill="none" stroke="#fff" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></g>',
               ".bob { animation: bob 2.4s ease-in-out infinite; } @keyframes bob { 0%,100% { transform: rotate(-6deg) } 50% { transform: rotate(6deg) } }"),
    "terminal": (f'<rect x="-27" y="-20" width="54" height="40" rx="7" fill="{B}"/><path d="M-17 -6 L-9 0 L-17 6" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
                 '<rect x="-5" y="4" width="14" height="3.5" rx="1.5" fill="#fff" class="cur"/>',
                 ".cur { animation: bl 1s steps(1) infinite; } @keyframes bl { 50% { opacity: 0 } }"),
    "web": (f'<circle r="24" fill="{B}"/><g fill="none" stroke="#fff" stroke-width="2"><g class="glb"><ellipse rx="10" ry="23"/></g><path d="M-23 0 H23 M-20 -11 H20 M-20 11 H20"/></g>',
            ".glb { animation: gb 3s ease-in-out infinite; } @keyframes gb { 0%,100% { transform: scaleX(1) } 50% { transform: scaleX(.3) } }"),
    "ai": (f'<g class="orb"><circle r="8" fill="{B}"/>' + "".join(f'<line x2="{x}" y2="{y}" stroke="{S["300"]}" stroke-width="2"/><circle cx="{x}" cy="{y}" r="5" fill="{B}"/>' for x, y in ((22, 0), (11, 19), (-11, 19), (-22, 0), (-11, -19), (11, -19))) + '</g>',
           ".orb { animation: sp 9s linear infinite; } @keyframes sp { to { transform: rotate(360deg) } }"),
    "app": (f'<rect x="-16" y="-26" width="32" height="52" rx="7" fill="{B}"/><rect x="-11" y="-19" width="22" height="34" rx="2" fill="#fff"/><rect x="-7" y="-14" width="14" height="5" rx="2" fill="{S["300"]}" class="cur"/><circle cy="21" r="2.4" fill="#fff"/>',
            ".cur { animation: bl 1.4s ease-in-out infinite; } @keyframes bl { 50% { opacity: .2 } }"),
    "data": ("".join(f'<rect x="{-24+i*12}" y="{-h}" width="8" height="{h}" rx="2" fill="{B if i%2==0 else S["300"]}" class="bar" style="animation-delay:{i*0.15:.2f}s" transform="translate(0 22)"/>' for i, h in enumerate((16, 30, 22, 40, 28))),
             ".bar { transform-box: fill-box; transform-origin: bottom; animation: bh 1.6s ease-in-out infinite; } @keyframes bh { 50% { transform: translate(0px,22px) scaleY(.55) } }"),
    "code": (f'<circle r="24" fill="{B}"/><path d="M-8 -9 L-16 0 L-8 9 M8 -9 L16 0 L8 9 M3 -13 L-3 13" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
             ""),
}
AUTO = [(r"voice|speech|audio|kural|call", "voice"), (r"agent|multi-agent|krishi|farm", "agents"),
        (r"helpdesk|ticket|support|frappe", "ticket"), (r"portfolio|github\.io|website|landing|resume", "web"),
        (r"data|analysis|analytics|dashboard|numpy|pandas|weather", "data"), (r"devops|linux|bash|shell|git|docker|lab|ci-?cd|kube|terraform|journey", "terminal"),
        (r"android|mobile|app|kotlin|flutter", "app"), (r"portfolio|website|site|landing|resume", "web"),
        (r"ai|gpt|llm|ml|gemini|vision|nlp|predict", "ai")]


def pick_icon(repo, name=None):
    if name in ICONS:
        return ICONS[name]
    hay = " ".join([repo["name"], repo.get("description") or ""] + [t["topic"]["name"] for t in repo["repositoryTopics"]["nodes"]]).lower()
    for pat, k in AUTO:
        if re.search(pat, hay):
            return ICONS[k]
    return ICONS["code"]


def card(repo, ov=None):
    ov = ov or {}
    W, H = 480, 250
    lang = (repo.get("primaryLanguage") or {}).get("name") or "Code"
    topics = [t["topic"]["name"] for t in repo["repositoryTopics"]["nodes"]]
    tag = ov.get("tag") or (f"{lang.upper()} · " + ("PROJECT" if not topics else topics[0].replace("-", " ").upper()))
    title = ov.get("title") or pretty(repo["name"])
    tsize = 25 if len(title) <= 20 else max(16, int(25 * 20 / len(title)))
    desc = ov.get("description") or repo.get("description") or "No description yet — open the repo to explore."
    wrapped = textwrap.wrap(desc, 42)
    lines = wrapped[:2]
    if len(wrapped) > 2:
        lines[1] = lines[1][:39].rstrip() + "..."
    chips = ov.get("chips") or (topics[1:4] if len(topics) > 1 else topics[:3]) or [lang]
    x, cs = 28, []
    for c in chips:
        w = 18 + len(c) * 8
        if x + w > 340:
            break
        cs.append(f'<g transform="translate({x} 200)"><rect width="{w}" height="28" rx="14" fill="{S["50"]}" stroke="{S["200"]}"/><text x="{w/2}" y="19" class="chip">{esc(c)}</text></g>')
        x += w + 8
    ic, css = pick_icon(repo, ov.get("icon"))
    ds = "".join(f'<text x="28" y="{122 + i*24}" class="d">{esc(l)}</text>' for i, l in enumerate(lines))
    stats = f'★ {repo["stargazerCount"]}'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}">
  <defs>
    <linearGradient id="brd" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{W}" y2="{H}">
      <stop offset="0" stop-color="{S['500']}"/><stop offset=".5" stop-color="{S['100']}"/><stop offset="1" stop-color="{S['400']}"/>
      <animateTransform attributeName="gradientTransform" type="rotate" values="0 {W/2} {H/2};360 {W/2} {H/2}" dur="6s" repeatCount="indefinite"/></linearGradient>
    <linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="{S['100']}" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <linearGradient id="tg" x1="0" x2="1"><stop offset="0" stop-color="{S['600']}"/><stop offset="1" stop-color="{S['400']}"/></linearGradient>
    <clipPath id="cl"><rect x="4" y="4" width="{W-8}" height="{H-8}" rx="20"/></clipPath>
  </defs>
  <style>
    .t {{ font: 800 {tsize}px {FONT}; fill: url(#tg); }} .tag {{ font: 800 11px {FONT}; letter-spacing: 2px; fill: {S['500']}; }}
    .d {{ font: 500 15px {FONT}; fill: {S['800']}; }} .chip {{ font: 700 12px {FONT}; fill: {S['700']}; text-anchor: middle; }}
    .st {{ font: 700 13px {FONT}; fill: {S['500']}; }}
    .shine {{ animation: shine 5s ease-in-out infinite; }} @keyframes shine {{ 0% {{ transform: translateX(-300px) skewX(-20deg) }} 60%,100% {{ transform: translateX({W+200}px) skewX(-20deg) }} }}
    .in {{ opacity: 0; animation: in .7s .2s ease-out forwards; }} @keyframes in {{ from {{ opacity:0; transform: translateY(12px) }} to {{ opacity:1; transform: none }} }}
    {css}
  </style>
  <rect x="4" y="4" width="{W-8}" height="{H-8}" rx="20" fill="#ffffff"/>
  <g clip-path="url(#cl)"><circle cx="{W-40}" cy="40" r="90" fill="{S['50']}"/><rect width="120" height="{H}" fill="url(#sh)" class="shine"/></g>
  <rect x="4" y="4" width="{W-8}" height="{H-8}" rx="20" fill="none" stroke="url(#brd)" stroke-width="3"/>
  <g class="in"><text x="28" y="46" class="tag">{esc(tag)}</text><text x="28" y="82" class="t">{esc(title)}</text>{ds}{"".join(cs)}
    <text x="{W-28}" y="219" text-anchor="end" class="st">{stats}</text></g>
  <g transform="translate({W-62} 58)">{ic}</g>
</svg>'''


def load_overrides(path):
    if not os.path.exists(path):
        return {}
    try:
        import yaml
        data = yaml.safe_load(open(path, encoding="utf-8")) or {}
    except Exception as e:
        print("projects.yml not read:", e)
        return {}
    return {str(k).lower(): (v or {}) for k, v in (data.get("projects") or {}).items()}


def main():
    user, out, readme = sys.argv[1], sys.argv[2], sys.argv[3]
    pins = fetch_pins(user, os.environ["GITHUB_TOKEN"])
    ovs = load_overrides(os.path.join(os.path.dirname(__file__), "..", "projects.yml"))
    import hashlib
    ver = hashlib.sha1(json.dumps([pins, ovs], sort_keys=True, default=str).encode()).hexdigest()[:8]
    os.makedirs(out, exist_ok=True)
    owner = user
    links = []
    for i, r in enumerate(pins, 1):
        ov = ovs.get(r["name"].lower(), {})
        open(os.path.join(out, f"pinned-{i}.svg"), "w", encoding="utf-8").write(card(r, ov))
        owner = r["owner"]["login"]
        link = ov.get("link") or r["url"]
        links.append(f'<a href="{esc(link)}"><img src="https://raw.githubusercontent.com/{user}/{user}/output/pinned-{i}.svg?v={ver}" width="49%" alt="{esc(ov.get("title") or pretty(r["name"]))}"/></a>')
    block = "<!--PINNED:START-->\n<div align=\"center\">\n" + "\n".join(links) + "\n</div>\n<!--PINNED:END-->"
    txt = open(readme, encoding="utf-8").read()
    new = re.sub(r"<!--PINNED:START-->.*?<!--PINNED:END-->", lambda m: block, txt, flags=re.S)
    if new != txt:
        open(readme, "w", encoding="utf-8").write(new)
        print("README pinned block updated")
    print("pinned:", ", ".join(r["name"] for r in pins))


if __name__ == "__main__":
    main()
