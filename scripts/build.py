#!/usr/bin/env python3
"""Build a browser tool using Python's standard library; no network required."""
from html import escape
import json
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import urlsplit

from navigation import finish_navigation
from search_metadata import add_search_metadata

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def metadata(root=ROOT):
    tool = json.loads((root / "tool.json").read_text(encoding="utf-8"))
    required = {"id", "title", "description", "category", "tags", "icon", "url", "source", "hosting", "access", "data_info"}
    if not isinstance(tool, dict) or set(tool) != required:
        raise ValueError("tool.json has missing or unknown fields")
    for key in required - {"tags", "data_info"}:
        if not isinstance(tool[key], str) or not tool[key].strip():
            raise ValueError(f"tool.json: {key} must be a nonempty string")
    if not SLUG.fullmatch(tool["id"]) or tool["url"] != f'/{tool["id"]}/' or tool["hosting"] != "project":
        raise ValueError("Use a lowercase tool ID, matching /id/ URL and project hosting")
    if not isinstance(tool["tags"], list) or not all(isinstance(t, str) and t.strip() for t in tool["tags"]):
        raise ValueError("tags must be an array of nonempty strings")
    if tool["access"] != "browser":
        raise ValueError("This starter produces an immediately usable browser tool; use access: browser")
    info = tool["data_info"]
    if (not isinstance(info, dict) or info.get("mode") not in ("snapshot", "live", "local", "reference", "mixed")
            or not isinstance(info.get("detail"), str) or not info["detail"].strip()):
        raise ValueError("Describe the tool's inputs for its homepage card in data_info")
    guide = (root / "README.md").read_text(encoding="utf-8")
    begin, end = "<!-- coolcode:guide -->", "<!-- /coolcode:guide -->"
    if guide.count(begin) != 1 or guide.count(end) != 1 or not guide.partition(begin)[2].partition(end)[0].strip() or guide.index(begin) > guide.index(end):
        raise ValueError("Include a practical README note between the coolcode:guide markers")
    source = urlsplit(tool["source"])
    if source.scheme != "https" or not source.hostname or source.username is not None or any(c.isspace() for c in tool["source"]) or "\\" in tool["source"]:
        raise ValueError("source must be an HTTPS URL without credentials or whitespace")
    return tool


def read_common_pages(root):
    directory = root / "common-pages"
    path = directory / "manifest.json"
    if not path.exists():
        return []
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("Common-use definitions must not be symlinks")
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("Expected a list of common-use pages")
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"slug", "title", "description"}:
            raise ValueError("Each common-use page needs a slug, title and description")
        if not all(isinstance(v, str) and v.strip() for v in entry.values()):
            raise ValueError("Empty or invalid common-use page field")
        slug = entry["slug"]
        if not SLUG.fullmatch(slug) or slug in seen:
            raise ValueError("Common-use slugs must be safe, unique directory names")
        seen.add(slug)
    return entries


def is_coolcode(tool):
    slug = tool["id"]
    return (slug != "coolcode-tool-template"
            and tool["source"].rstrip("/") == f"https://github.com/jsdyer/{slug}")


def render_page(page, tool, asset_prefix, datasets=()):
    page = page.replace("{{ASSET_PREFIX}}", asset_prefix)
    for token, key in {"TITLE": "title", "DESCRIPTION": "description", "TOOL_ID": "id", "SOURCE_URL": "source"}.items():
        placeholder = "{{" + token + "}}"
        if placeholder not in page:
            raise ValueError(f"Missing template placeholder: {placeholder}")
        page = page.replace(placeholder, escape(tool[key], quote=True))
    slug = tool["id"]
    on_coolcode = is_coolcode(tool)
    site_markup = {
        "{{COMMITMENTS}}": ('<p data-coolcode-commitments><small>No CoolCode account · No ads · '
                            '<a href="/about/#our-commitments">How CoolCode works</a></small></p>'),
        "{{VISIT_COUNTER}}": '<script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script>',
        "{{ISSUE_LINK}}": f'<a href="https://coolcode.ca/report/?tool={slug}" referrerpolicy="no-referrer">Report an issue</a>',
    }
    for placeholder, markup in site_markup.items():
        if placeholder not in page:
            raise ValueError(f"Missing template placeholder: {placeholder}")
        page = page.replace(placeholder, markup if on_coolcode else "")
    if re.search(r"\{\{[A-Z_]+\}\}", page):
        raise ValueError("Unresolved template placeholder in web/index.html")
    return add_search_metadata(page, tool, category="TravelApplication", datasets=datasets)


def editions(web):
    cfg=json.loads((web/"settings.json").read_text())
    files=cfg['editions']
    if files!=sorted(set(files),reverse=True) or not files:
        raise ValueError("Use unique inventory dates, latest first")
    if not 1 <= cfg['maximumStayMinutes'] <= 1440 or not 1 <= cfg['reminderMinutes'] <= 120:
        raise ValueError("Review the planning limits")
    for ix,stamp in enumerate(files):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",stamp):
            raise ValueError("Invalid inventory date")
        snapshot=json.loads((web/"editions"/(stamp+".json")).read_text())
        if stamp!=snapshot["sources"]["signs"]["date"]:
            raise ValueError("Edition date does not match the sign source")
        for source in snapshot['sources'].values():
            if not source['url'].startswith("https://donnees.montreal.ca/dataset/"):
                raise ValueError("Unexpected city source")
        ids=set()
        for pole,x,y,street,corner,stack in snapshot["poles"]:
            if pole in ids or not stack or not (-74000000<x<-73000000 and 45000000<y<46000000):
                raise ValueError("Review duplicate, empty or misplaced pole")
            ids.add(pole)
            for code,_,_ in stack:
                if code not in snapshot["codes"]:
                    raise ValueError("Missing code")
        if ix==0:
            if not cfg["examples"] or any(e["pole"] not in ids for e in cfg["examples"]):
                raise ValueError("Review examples for this edition")
    return files[0]


def language_page(raw, tool, stamp, french=False):
    page=re.sub(r'\[\[([^|\]]*)\|([^\]]*)\]\]',lambda m:m.group(2 if french else 1),raw)
    if "[[" in page or "]]" in page:
        raise ValueError("Unresolved translation")
    datasets=[]
    if is_coolcode(tool):
        base="https://coolcode.ca"+tool["url"]
        page=page.replace("</head>", f'<link rel="alternate" hreflang="en-CA" href="{base}">\n'
            f'<link rel="alternate" hreflang="fr-CA" href="{base}fr/">\n</head>')
        url=base+'editions/'+stamp+'.json'
        datasets=[{"@type":"Dataset","@id":url,"name":"Signalisation sur le Plateau · "+stamp,
             "description":"Selected municipal parking signs and nearby street centre lines in Le Plateau-Mont-Royal, Montréal.",
             "creator":{"@type":"Organization","name":"Ville de Montréal"},
             "license":"https://creativecommons.org/licenses/by/4.0/",
             "isBasedOn":["https://donnees.montreal.ca/dataset/stationnement-sur-rue-signalisation-courant",
                          "https://donnees.montreal.ca/dataset/geobase"],
             "distribution":{"@type":"DataDownload","contentUrl":url,"encodingFormat":"application/json"}}]
    if french:
        tool=dict(tool, url=tool['url']+"fr/", description="Comparez les heures d’interdiction de stationner sur le Plateau à Montréal. Vérifiez les flèches et les périodes réservées aux détenteurs de vignette.")
    out=render_page(page,tool,"../" if french else "./",datasets)
    if french:
        out=out.replace('No CoolCode account · No ads','Sans compte CoolCode · Sans publicité').replace('How CoolCode works','Fonctionnement').replace('Report an issue','Signaler un problème')
    return out


def build(root=ROOT):
    tool = metadata(root)
    output = root / "dist"
    if output.is_symlink():
        raise ValueError("dist must not be a symlink")
    web = root / "web"
    if web.is_symlink() or any(p.is_symlink() for p in web.rglob("*")):
        raise ValueError("web/ must not contain symlinks")
    with tempfile.TemporaryDirectory(prefix="coolcode-tool-") as temporary:
        stage = Path(temporary) / "site"
        shutil.copytree(web, stage)
        index = stage / "index.html"
        page = index.read_text(encoding="utf-8")
        common = read_common_pages(root)
        links = ' · '.join(f'<a href="./{entry["slug"]}/">{escape(entry["title"])}</a>' for entry in common)
        marker = "<!-- common-use-links -->"
        if common and marker not in page:
            raise ValueError("Add the common-use-links marker to the main page")
        page = page.replace(marker, f'<nav aria-label="Common uses">{links}</nav>' if common else "")
        stamp=editions(web)
        index.write_text(language_page(page,tool,stamp),encoding="utf-8")
        (stage/"fr").mkdir()
        (stage/"fr/index.html").write_text(language_page(page,tool,stamp,True),encoding="utf-8")
        for entry in common:
            directory = stage / entry["slug"]
            if directory.exists():
                raise ValueError(f"Common-use route collides with web content: {entry['slug']}")
            directory.mkdir()
            definition = root / "common-pages" / (entry["slug"] + ".html")
            if definition.is_symlink():
                raise ValueError("Common-use HTML must not be a symlink")
            preset = dict(tool, title=entry["title"], description=entry["description"],
                          url=f'{tool["url"]}{entry["slug"]}/')
            body = render_page(definition.read_text(encoding="utf-8"), preset, "../")
            (directory / "index.html").write_text(body, encoding="utf-8")
        if is_coolcode(tool):
            base="https://coolcode.ca"+tool["url"]
            pages=["","fr/"] + [e["slug"]+"/" for e in common]
            (stage/"sitemap.xml").write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+
                ''.join(f'<url><loc>{base}{part}</loc></url>' for part in pages)+'</urlset>\n',encoding='utf-8')
            finish_navigation(stage)
        (stage / ".nojekyll").touch()
        if output.exists():
            shutil.rmtree(output)
        shutil.copytree(stage, output)
    print(f'Built dist/ for {tool["id"]}')


if __name__ == "__main__":
    try:
        build()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Build failed: {exc}")
