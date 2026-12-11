#!/usr/bin/env python3
"""Build static index.html from data/content.json and data/metrics.json.

Uses only the Python standard library — no external packages required.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT_PATH = ROOT / "data" / "content.json"
METRICS_PATH = ROOT / "data" / "metrics.json"
OUTPUT_PATH = ROOT / "index.html"


def format_citations(metrics: dict) -> str:
    if metrics.get("citations_display"):
        return str(metrics["citations_display"])
    val = int(metrics.get("citations", 0))
    return f"{val:,}"


def get_image_dimensions(rel_path: str) -> tuple[int, int] | None:
    """Read (width, height) from PNG, JPEG, or WebP headers using stdlib only."""
    if rel_path.startswith(("http://", "https://")):
        return None
    path = ROOT / rel_path
    if not path.is_file():
        return None
    data = path.read_bytes()

    # PNG
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h)

    # WebP (RIFF....WEBP)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b"VP8 " and len(data) >= 30:
            w, h = struct.unpack("<HH", data[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if chunk == b"VP8L" and len(data) >= 25:
            bits = struct.unpack("<I", data[21:25])[0]
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            return int(w), int(h)
        if chunk == b"VP8X" and len(data) >= 30:
            w = int.from_bytes(data[24:27], "little") + 1
            h = int.from_bytes(data[27:30], "little") + 1
            return w, h

    # JPEG
    if data[:2] == b"\xff\xd8":
        i = 2
        n = len(data)
        sof_markers = {
            0xC0, 0xC1, 0xC2, 0xC3,
            0xC5, 0xC6, 0xC7,
            0xC9, 0xCA, 0xCB,
            0xCD, 0xCE, 0xCF,
        }
        while i < n - 1:
            if data[i] != 0xFF:
                i += 1
                continue
            while i < n and data[i] == 0xFF:
                i += 1
            if i >= n:
                break
            marker = data[i]
            i += 1
            if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > n:
                break
            seg_len = struct.unpack(">H", data[i : i + 2])[0]
            if marker in sof_markers and i + 7 <= n:
                h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                return int(w), int(h)
            i += seg_len

    return None


def img_size_attrs(rel_path: str) -> str:
    dims = get_image_dimensions(rel_path)
    if not dims:
        return ""
    return f' width="{dims[0]}" height="{dims[1]}"'


def render_inline_script(content: dict) -> str:
    remote_metrics_url = content["site"].get("metrics_remote_url", "")
    contact = content["contact"]
    return f"""  <script>
    (function () {{
      // 1. Live publication metrics from GitHub-hosted metrics.json (falls back to local data/metrics.json, then baked-in counts)
      function applyMetrics(data) {{
        if (!data) return;
        var refEl = document.getElementById("metric-refereed");
        var citEl = document.getElementById("metric-citations");
        if (refEl && typeof data.refereed_count === "number") {{
          refEl.textContent = data.refereed_count.toLocaleString("en-US");
        }}
        if (citEl) {{
          if (data.citations_display) {{
            citEl.textContent = data.citations_display;
          }} else if (typeof data.citations === "number") {{
            citEl.textContent = data.citations.toLocaleString("en-US");
          }}
        }}
      }}

      var metricsUrl = "{html.escape(remote_metrics_url)}";
      if (window.fetch) {{
        fetch(metricsUrl || "data/metrics.json", {{ cache: "no-cache" }})
          .then(function (r) {{
            if (r.ok) return r.json();
            return metricsUrl ? fetch("data/metrics.json", {{ cache: "no-cache" }}).then(function (r2) {{ return r2.ok ? r2.json() : null; }}) : null;
          }})
          .then(applyMetrics)
          .catch(function () {{ /* keep baked-in fallback counts silently */ }});
      }}

      // 2. Clickable email assembled client-side to reduce scraper harvesting
      var addr = "{html.escape(contact["email_user"])}" + "@" + "{html.escape(contact["email_domain"])}";
      var emailEl = document.getElementById("contact-email");
      if (emailEl) {{
        emailEl.innerHTML = '<a href="mailto:' + addr + '">' + addr + "</a>";
      }}
      Array.prototype.forEach.call(document.querySelectorAll(".js-email-link"), function (el) {{
        el.innerHTML = '<a href="mailto:' + addr + '">' + el.textContent + "</a>";
      }});

      // 3. Highlight active section in sidebar navigation
      var navLinks = Array.prototype.slice.call(document.querySelectorAll(".sidebar-nav a"));
      var sections = navLinks
        .map(function (a) {{ return document.querySelector(a.getAttribute("href")); }})
        .filter(Boolean);
      var clickLockUntil = 0;

      function setActive(id) {{
        navLinks.forEach(function (a) {{
          a.classList.toggle("active", a.getAttribute("href") === id);
        }});
      }}

      function isNearBottom() {{
        return (window.innerHeight + window.scrollY) >= (document.documentElement.scrollHeight - 40);
      }}

      navLinks.forEach(function (a) {{
        a.addEventListener("click", function () {{
          clickLockUntil = Date.now() + 700;
          setActive(a.getAttribute("href"));
        }});
      }});

      if ("IntersectionObserver" in window && sections.length) {{
        var lastId = "#" + sections[sections.length - 1].id;
        var observer = new IntersectionObserver(function (entries) {{
          if (Date.now() < clickLockUntil) return;
          if (isNearBottom()) {{
            setActive(lastId);
            return;
          }}
          entries.forEach(function (entry) {{
            if (entry.isIntersecting) {{
              setActive("#" + entry.target.id);
            }}
          }});
        }}, {{ rootMargin: "-20% 0px -65% 0px" }});
        sections.forEach(function (sec) {{ observer.observe(sec); }});

        window.addEventListener("scroll", function () {{
          if (Date.now() < clickLockUntil) return;
          if (isNearBottom()) {{
            setActive(lastId);
          }}
        }}, {{ passive: true }});
      }}
    }})();
  </script>"""


def render_page(content: dict, metrics: dict) -> str:
    site = content["site"]
    profile = content["profile"]
    research = content["research"]
    software = content["software"]
    ska = content["ska"]
    pubs = content["publications"]
    training = content["training"]
    collabs = content["collaborations"]
    contact = content["contact"]

    bio_html = "\n          ".join(f"<p>{p}</p>" for p in profile["bio_paragraphs"])

    career_items = profile.get("career_path", [])
    career_html = ""
    if career_items:
        rows = "\n            ".join(
            f'<div class="career-row"><span class="career-period">{html.escape(c["period"])}</span>'
            f'<span class="career-role">{c["role"]}</span></div>'
            for c in career_items
        )
        career_html = f"""
        <div class="career-list" aria-label="Career path">
            {rows}
        </div>"""

    sidebar_pills_html = "\n          ".join(
        f'<a href="{html.escape(link["url"])}" target="_blank" rel="noopener" '
        f'class="sidebar-pill{" sidebar-pill-primary" if link.get("primary") else ""}">'
        f'{html.escape(link["label"])} &#8599;</a>'
        for link in profile["links"]
    )

    feat = research["featured"]
    feat_caption = (
        f'<figcaption>{html.escape(feat["caption"])}</figcaption>'
        if feat.get("caption")
        else ""
    )

    research_items_html = "\n        ".join(
        f"""<article class="research-item">
          <div class="research-circle-frame">
            <img src="{html.escape(item["image"])}" alt="{html.escape(item["image_alt"])}"{img_size_attrs(item["image"])} class="research-circle" loading="lazy" />
          </div>
          <h3>{html.escape(item["title"])}</h3>
          <p>{item["text"]}</p>
        </article>"""
        for item in research["lines"]
    )

    skasim = software["skasim"]
    skasim_cards_html = "\n          ".join(
        f"""<a href="{html.escape(card["url"])}" target="_blank" rel="noopener" class="skasim-card">
            <div class="skasim-card-media">
              <img src="{html.escape(card["image"])}" alt="{html.escape(card["image_alt"])}"{img_size_attrs(card["image"])} class="fit-{html.escape(card.get("image_fit", "cover"))}" loading="lazy" />
            </div>
            <div class="skasim-card-body">
              <div class="skasim-card-title">{html.escape(card["title"])} &#8599;</div>
              <p>{html.escape(card["description"])}</p>
            </div>
          </a>"""
        for card in skasim["cards"]
    )

    other_sw_html = "\n        ".join(
        f"""<div>
          <h3>{item["title"]}</h3>
          <p>{item["description"]}</p>
          <div class="inline-links">
            {" ".join(f'<a href="{html.escape(l["url"])}" target="_blank" rel="noopener">{html.escape(l["label"])} &#8599;</a>' for l in item["links"])}
          </div>
        </div>"""
        for item in software["other"]
    )

    ska_paras_html = "\n          ".join(f"<p>{p}</p>" for p in ska["paragraphs"])

    pubs_html = []
    for pub in pubs["selected"]:
        sub = f" {pub['subtitle']}" if pub.get("subtitle") else ""
        links = pub.get("links") or [
            {"label": pub["link_label"], "url": pub["url"]}
        ]
        links_html = " ".join(
            f'<a href="{html.escape(l["url"])}" target="_blank" rel="noopener" class="pub-link">{html.escape(l["label"])} &#8599;</a>'
            for l in links
        )
        pubs_html.append(
            f"""<li>
            <div class="pub-meta">
              <div class="pub-heading"><span class="pub-title">{html.escape(pub["title"])}</span>{sub}</div>
              <div class="pub-citation">{pub["citation"]}</div>
            </div>
            <div class="pub-links">{links_html}</div>
          </li>"""
        )
    pubs_list_html = "\n          ".join(pubs_html)

    training_cards_html = "\n        ".join(
        f"""<a href="{html.escape(ev["url"])}" target="_blank" rel="noopener" class="training-card">
          <div class="training-card-head">
            <span class="training-card-title">{html.escape(ev["title"])} &#8599;</span>
            <span class="training-card-year">{html.escape(ev["year"])}</span>
          </div>
          <p>{html.escape(ev["description"])}</p>
        </a>"""
        for ev in training["events"]
    )

    training_other_html = "\n        ".join(
        f"""<div>
          <h3>{item["title"]}</h3>
          <p>{item["description"]}</p>
          <div class="inline-links">
            {" ".join(f'<a href="{html.escape(l["url"])}" target="_blank" rel="noopener">{html.escape(l["label"])} &#8599;</a>' for l in item["links"])}
          </div>
        </div>"""
        for item in training.get("other_initiatives", [])
    )

    collab_groups_html = "\n        ".join(
        f"""<div class="collab-card">
          <h3>{g["area"]}</h3>
          <p>{g["details"]}</p>
        </div>"""
        for g in collabs.get("groups", [])
    )

    students_paras_html = "\n          ".join(
        f"<p>{p}</p>" for p in collabs.get("students_paragraphs", [])
    )

    analytics_html = ""
    if site.get("goatcounter_code"):
        gc = html.escape(site["goatcounter_code"])
        analytics_html = (
            f'\n  <script data-goatcounter="https://{gc}.goatcounter.com/count" '
            'async src="https://gc.zgo.at/count.js"></script>'
        )

    refereed_count = str(int(metrics.get("refereed_count", 0)))
    citations_str = format_citations(metrics)
    library_url = metrics.get("library_url", "")
    copyright_year = site.get("copyright_year") or dt.date.today().year
    script = render_inline_script(content)

    canonical_url = site.get("canonical_url", "")
    og_image = site.get("og_image", "")
    portrait_url = (
        canonical_url.rstrip("/") + "/" + profile["portrait"].lstrip("/")
        if canonical_url
        else profile["portrait"]
    )
    same_as = [
        l["url"]
        for l in profile["links"]
        if any(
            host in l["url"]
            for host in ("orcid.org", "github.com", "scholar.google.com", "scopus.com", "webofscience.com")
        )
    ]
    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Person",
            "name": profile["name"],
            "alternateName": [
                "Francisco Javier Moldón",
                "F. Javier Moldón",
                "Francisco Javier Moldón Vara",
                "Javier Moldon",
            ],
            "jobTitle": "Research Scientist (Investigador Científico)",
            "affiliation": {
                "@type": "Organization",
                "name": "Instituto de Astrofísica de Andalucía (IAA-CSIC)",
                "url": "https://www.iaa.csic.es/",
            },
            "alumniOf": {
                "@type": "CollegeOrUniversity",
                "name": "Universitat de Barcelona",
            },
            "knowsAbout": [
                "Radio astronomy",
                "Radio interferometry",
                "Star-forming galaxies",
                "Square Kilometre Array",
                "Radio transients",
                "Open Science",
            ],
            "image": portrait_url,
            "url": canonical_url,
            "sameAs": same_as,
        },
        ensure_ascii=False,
    )

    meta_social = ""
    if canonical_url:
        meta_social += f'  <link rel="canonical" href="{html.escape(canonical_url)}" />\n'
        meta_social += '  <meta property="og:type" content="profile" />\n'
        meta_social += f'  <meta property="og:title" content="{html.escape(site["title"])}" />\n'
        meta_social += f'  <meta property="og:description" content="{html.escape(site["description"])}" />\n'
        meta_social += f'  <meta property="og:url" content="{html.escape(canonical_url)}" />\n'
    if og_image:
        meta_social += f'  <meta property="og:image" content="{html.escape(og_image)}" />\n'
        meta_social += '  <meta name="twitter:card" content="summary_large_image" />\n'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(site["title"])}</title>
  <meta name="description" content="{html.escape(site["description"])}" />
{meta_social}  <link rel="icon" type="image/x-icon" href="{html.escape(site["favicon"])}" />
  <link rel="stylesheet" href="assets/css/editorial.css" />
  <script type="application/ld+json">{json_ld}</script>
{analytics_html}
</head>
<body>
  <div class="editorial-shell">

    <!-- Dark-Olive Left Sidebar -->
    <aside class="sidebar">
      <div>
        <div class="sidebar-identity">
          <img src="{html.escape(profile["portrait"])}" alt="{html.escape(profile["portrait_alt"])}"{img_size_attrs(profile["portrait"])} class="sidebar-portrait" />
          <div>
            <h1 class="sidebar-name">{html.escape(profile["name"])}</h1>
            <p class="sidebar-role">
              Investigador Científico (CSIC)<br />
              Scientific Coordinator, espSRC<br />
              IAA-CSIC, Granada, Spain
            </p>
          </div>
        </div>

        <div class="sidebar-divider"></div>

        <nav class="sidebar-nav" aria-label="Primary">
          <ul>
            <li><a href="#welcome" class="active">Welcome</a></li>
            <li><a href="#research">Research</a></li>
            <li><a href="#software">Software</a></li>
            <li><a href="#ska">SKA &amp; espSRC</a></li>
            <li><a href="#publications">Publications</a></li>
            <li><a href="#training">Training &amp; AI/ML</a></li>
            <li><a href="#collaborations">Collaborations</a></li>
            <li><a href="#students">Students &amp; Postdocs</a></li>
          </ul>
        </nav>
      </div>

      <div class="sidebar-footer">
        <div class="sidebar-pills">
          {sidebar_pills_html}
        </div>
        <div class="sidebar-contact">
          <span id="contact-email">{html.escape(contact["email_user"])} [at] {html.escape(contact["email_domain"])}</span>
          <span class="sidebar-phone">{html.escape(contact["phone"])}</span>
        </div>
      </div>
    </aside>

    <!-- Main Parchment Reading Column -->
    <main class="editorial-main">

      <!-- Welcome -->
      <section id="welcome" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">Welcome</h2>
        </div>
        <div class="ed-body">
          {bio_html}
        </div>{career_html}
      </section>

      <!-- Research (1 + 2 + 2) -->
      <section id="research" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">Research</h2>
        </div>

        <article class="research-featured">
          <figure class="research-featured-media">
            <img src="{html.escape(feat["image"])}" alt="{html.escape(feat["image_alt"])}"{img_size_attrs(feat["image"])} class="research-featured-img" />
            {feat_caption}
          </figure>
          <div class="research-featured-body">
            <h3>{html.escape(feat["title"])}</h3>
            <p>{feat["text"]}</p>
          </div>
        </article>

        <div class="research-grid">
          {research_items_html}
        </div>
      </section>

      <!-- Software & Pipelines -->
      <section id="software" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">Software &amp; Pipelines</h2>
        </div>

        <div class="skasim-panel">
          <h3 class="skasim-heading">
            <span class="skasim-name">{html.escape(skasim["name"])}</span>: {html.escape(skasim["subtitle"])}
          </h3>
          <p class="skasim-desc">{skasim["description"]}</p>
          <div class="skasim-cards">
            {skasim_cards_html}
          </div>
        </div>

        <div class="software-other">
          {other_sw_html}
        </div>
      </section>

      <!-- SKA & espSRC -->
      <section id="ska" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">The SKA &amp; Spanish SKA Regional Centre</h2>
        </div>

        <div class="ska-grid">
          <figure class="ska-figure">
            <img src="{html.escape(ska["image"])}" alt="{html.escape(ska["image_alt"])}"{img_size_attrs(ska["image"])} loading="lazy" />
            <figcaption>{html.escape(ska["image_credit"])}</figcaption>
          </figure>
          <div class="ska-text">
            {ska_paras_html}
          </div>
        </div>
      </section>

      <!-- Publications -->
      <section id="publications" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">Publications</h2>
        </div>
        <div class="pubs-top">
          <div class="metrics-bar" aria-label="Refereed publication metrics from SciX/ADS library">
            <span><strong id="metric-refereed" class="metrics-num metrics-num-accent">{refereed_count}</strong> refereed articles</span>
            <span class="metrics-sep" aria-hidden="true">|</span>
            <span><strong id="metric-citations" class="metrics-num">{html.escape(citations_str)}</strong> citations</span>
            <span class="metrics-sep" aria-hidden="true">|</span>
            <a href="{html.escape(library_url)}" target="_blank" rel="noopener">Refereed Articles Only (SciX / ADS) &#8599;</a>
          </div>
        </div>

        <p class="pubs-intro">Selected representative publications:</p>

        <ul class="pub-list">
          {pubs_list_html}
        </ul>
      </section>

      <!-- Training, AI/ML & Open Science -->
      <section id="training" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">Training, AI/ML &amp; Open Science</h2>
        </div>
        <p class="training-intro">{training["intro"]}</p>

        <div class="training-grid">
          {training_cards_html}
        </div>

        <div class="training-other">
          {training_other_html}
        </div>
      </section>

      <!-- Collaborations -->
      <section id="collaborations" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">Collaborations</h2>
        </div>

        <div class="collab-grid">
          {collab_groups_html}
        </div>
      </section>

      <!-- Students & Postdocs -->
      <section id="students" class="ed-section">
        <div class="ed-header">
          <h2 class="ed-title">Students &amp; Postdocs</h2>
        </div>

        <div class="students-section-body">
          {students_paras_html}
        </div>
      </section>

      <footer class="ed-footer">
        <span>{html.escape(contact["address"])}</span>
        <span>&copy; {copyright_year} {html.escape(profile["name"])}</span>
      </footer>

    </main>

  </div>

{script}
</body>
</html>
"""


def main() -> None:
    content = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))

    rendered = render_page(content, metrics)
    OUTPUT_PATH.write_text(rendered, encoding="utf-8")
    print(f"Built {OUTPUT_PATH.relative_to(ROOT)} ({len(rendered):,} bytes)")


if __name__ == "__main__":
    main()
