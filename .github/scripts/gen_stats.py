"""Generate a dark PCB circuit-board telemetry SVG card from GitHub API data."""
import json
import os
import urllib.request
from datetime import datetime, timezone
from xml.sax.saxutils import escape

USER = os.environ.get("GITHUB_ACTOR_NAME") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "raagul-vc"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("STATS_OUT", "dist/circuit-stats.svg")

LANG_COLORS = {
    "Python": "#38bdf8",
    "TypeScript": "#34d399",
    "JavaScript": "#fbbf24",
    "HTML": "#fb7185",
    "CSS": "#a78bfa",
    "Shell": "#94a3b8",
    "Batchfile": "#6ee7b7",
    "Jupyter Notebook": "#f97316",
}


def api_get(url: str):
    headers = {"User-Agent": "circuit-stats-generator", "Accept": "application/vnd.github+json"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def graphql_contributions(user: str) -> int | None:
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar { totalContributions }
        }
      }
    }"""
    body = json.dumps({"query": query, "variables": {"login": user}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "circuit-stats-generator",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    except Exception:
        return None


def main():
    u = api_get(f"https://api.github.com/users/{USER}")
    repos = api_get(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner")
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    public_repos = u.get("public_repos", len(repos))
    followers = u.get("followers", 0)
    contribs = graphql_contributions(USER)

    lang_counts: dict[str, int] = {}
    for r in repos:
        if r.get("fork"):
            continue
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + max(1, r.get("size", 1))
    total_lang = sum(lang_counts.values()) or 1
    top_langs = sorted(lang_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]

    metric4_label = "CONTRIBUTIONS (1Y)" if contribs is not None else "FOLLOWERS"
    metric4_val = str(contribs if contribs is not None else followers)

    # Language bar segments (width 720)
    bar_x, bar_y, bar_w, bar_h = 44, 184, 712, 10
    cur_x = bar_x
    bar_rects = []
    legend_items = []
    for idx, (lang, val) in enumerate(top_langs):
        pct = val / total_lang
        w = max(6, round(bar_w * pct)) if idx < len(top_langs) - 1 else max(6, bar_x + bar_w - cur_x)
        color = LANG_COLORS.get(lang, "#60a5fa")
        bar_rects.append(f'<rect x="{cur_x}" y="{bar_y}" width="{w}" height="{bar_h}" fill="{color}" rx="2"/>')
        cur_x += w
        lx = 44 + (idx % 3) * 240
        ly = 216 + (idx // 3) * 22
        legend_items.append(
            f'<circle cx="{lx}" cy="{ly - 4}" r="4.5" fill="{color}"/>'
            f'<text x="{lx + 12}" y="{ly}" fill="#cbd5e1" font-size="12.5" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">'
            f'{escape(lang)} <tspan fill="#64748b">{pct * 100:.1f}%</tspan></text>'
        )

    if not bar_rects:
        bar_rects.append(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#1e3a4c" rx="2"/>')

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 260" width="800" height="260" role="img" aria-label="GitHub Circuit Telemetry for {escape(USER)}">
  <defs>
    <linearGradient id="sbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#060c14"/>
      <stop offset="100%" stop-color="#0a1625"/>
    </linearGradient>
    <pattern id="sgrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#1e293b" stroke-width="0.6" stroke-opacity="0.4"/>
    </pattern>
  </defs>
  <rect width="800" height="260" rx="14" fill="url(#sbg)"/>
  <rect width="800" height="260" rx="14" fill="url(#sgrid)"/>
  <rect x="1.5" y="1.5" width="797" height="257" rx="13" fill="none" stroke="#1e3a4c" stroke-width="1.5"/>

  <!-- Top PCB Header Bar -->
  <path d="M 20 46 H 780" stroke="#163044" stroke-width="1.2"/>
  <circle cx="30" cy="26" r="5" fill="#34d399"/>
  <text x="46" y="30" fill="#f8fafc" font-size="14" font-weight="700" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
    TELEMETRY // {escape(USER.upper())}
  </text>
  <text x="772" y="30" text-anchor="end" fill="#64748b" font-size="11" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
    SYNC {escape(updated)}
  </text>

  <!-- 4 Metric Modules -->
  <g font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">
    <rect x="44" y="64" width="166" height="74" rx="10" fill="#09131f" stroke="#1e3a4c"/>
    <text x="60" y="86" fill="#64748b" font-size="10.5" font-family="ui-monospace, monospace">REPOSITORIES</text>
    <text x="60" y="120" fill="#38bdf8" font-size="28" font-weight="800">{public_repos}</text>

    <rect x="226" y="64" width="166" height="74" rx="10" fill="#09131f" stroke="#1e3a4c"/>
    <text x="242" y="86" fill="#64748b" font-size="10.5" font-family="ui-monospace, monospace">TOTAL STARS</text>
    <text x="242" y="120" fill="#34d399" font-size="28" font-weight="800">{stars}</text>

    <rect x="408" y="64" width="166" height="74" rx="10" fill="#09131f" stroke="#1e3a4c"/>
    <text x="424" y="86" fill="#64748b" font-size="10.5" font-family="ui-monospace, monospace">FORKS</text>
    <text x="424" y="120" fill="#a78bfa" font-size="28" font-weight="800">{forks}</text>

    <rect x="590" y="64" width="166" height="74" rx="10" fill="#09131f" stroke="#1e3a4c"/>
    <text x="606" y="86" fill="#64748b" font-size="10.5" font-family="ui-monospace, monospace">{metric4_label}</text>
    <text x="606" y="120" fill="#fbbf24" font-size="28" font-weight="800">{escape(metric4_val)}</text>
  </g>

  <!-- Language Signal Distribution -->
  <text x="44" y="172" fill="#94a3b8" font-size="11.5" font-weight="600" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
    SIGNAL SPECTRUM // TOP LANGUAGES
  </text>
  {"".join(bar_rects)}
  {"".join(legend_items)}
</svg>
"""
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote {OUT} for {USER}")


if __name__ == "__main__":
    main()
