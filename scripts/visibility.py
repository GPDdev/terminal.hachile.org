"""Apply the Terminal's publication scope to new crawls and restored data."""
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

HIDDEN = frozenset({"sky", "skyblue", "gallery", "bronymap", "cloud", "cloudsdale", "pony", "ponylonia", "furpony"})
HIDDEN_HOSTS = {f"{name}.hachile.org" for name in HIDDEN}
PROFILE = re.compile(
    r"小[马馬]|[马馬]圈|天[马馬]|[马馬]迷|[机機]器[马馬]|云中城|雲中城|天蓝晨风|天藍晨風|"
    r"skyblue|mornbreeze|pegasus|bluie|equestria|cloudsdale|ponylonia|furpony|ponsona|"
    r"cloud\.hachile\.org|sky\.hachile\.org|/skyblue/|mlp交流群|/mlpol/|"
    r"skyfilly|gunpowdertwi|r6hdrqgz|5331523714|2717887212|derpibooru|fimtale\.net|"
    r"gallery|[画畫]廊|图像与收藏|图库与各个个人站点",
    re.I,
)
FANDOM = re.compile(r"brony|bronies|pon(?:y|ies)", re.I)
PROJECT = re.compile(r"brony\s*map|fellow pony fans", re.I)
# A bare "Sky" in a club name and MLP in an ML article are unrelated.
DIRECTORIES = {"home", "2", "site", "status", "portal", "1", "old", "bot"}
SOCIAL_ICON = re.compile(r"/social/(?:tieba|netease|discord)\.", re.I)


def hidden_source(url):
    parts = urlsplit(url)
    return (parts.hostname in HIDDEN_HOSTS or
            "skyblue" in unquote(parts.path).lower().split("/"))


def hidden(site, value):
    value = unquote(value)
    if PROFILE.search(value):
        return True
    if site in DIRECTORIES and re.search(r"\b(?:sky|MLP)\b", value, re.I):
        return True
    if site in {"home", "2"} and SOCIAL_ICON.search(value):
        return True
    # Only the developer portfolio may link to the map. Never mount its own site.
    if site == "dev":
        value = PROJECT.sub("", value)
    return bool(FANDOM.search(value))


def clean_text(site, text):
    # The stored snapshots are plain text. Drop entire sections, including group
    # numbers, not just their headings, when restoring a previous daily index.
    if site in {"cv", "resume", "research"}:
        # A cached CV may contain a label and value on separate lines.
        text = re.sub(r"(?im)^[ \t]*(?:学号|學號|Student[ \t]+ID)[ \t:：]*(?:\r?\n[ \t]*)?"
                      r"\d{5,16}[ \t]*(?:\r?\n|$)", "", text)
    if site == "groups":
        text = re.sub(r"(?ms)^\d+ / MLP\b.*?(?=^\d+ / [A-Z]|\Z)", "", text)
    elif site == "portal":
        text = re.sub(r"(?m)^03\n(?:找我扩列|Connect With Me)[^\n]*\n?", "", text)
    elif site == "old":
        text = re.sub(r"(?ms)^\[Pegasus Bluie avatar\].*?^Enter [^\n]*\n?", "", text)
        text = re.sub(r"(?ms)^Hachile Gallery\n.*?^View Gallery[^\n]*\n?", "", text)
    elif site == "bot":
        text = re.sub(r"(?ms)^BOT / \d+ 机器马.*?(?=^BOT / |\Z)", "", text)
    if site in {"home", "site", "status"}:
        # Each release is a version/date, heading and description.
        text = re.sub(r"(?m)^v[\d.]+ \d{4} / \d\d / \d\d\n[^\n]*\n[^\n]*\n?",
                      lambda m: "" if hidden(site, m[0]) else m[0], text)
    if site in {"old", "portal"}:
        text = re.sub(r"(?m)^Check another Identity[^\n]*\n?", "", text)
    return "\n".join(line for line in text.split("\n") if not hidden(site, line))


def clean_doc(site, doc):
    if site in HIDDEN or any(hidden(site, doc[key]) for key in ("url", "title", "path")):
        return None
    links = []
    for label, url in doc["links"]:
        if hidden(site, url):
            continue
        if hidden(site, label):
            if urlsplit(url).hostname not in {"bot.hachile.org", "hachile.org"}:
                continue
            label = "Bot Lab" if urlsplit(url).hostname == "bot.hachile.org" else "Hachile Portal"
        links.append([label, url])
    return {**doc, "text": clean_text(site, doc["text"]), "links": links}


def sanitize(folder):
    """Also run on push, when the crawler is skipped and its cache is restored."""
    path = folder / "catalog.json"
    catalog = json.loads(path.read_bytes())
    sites = []
    for entry in catalog["sites"]:
        site = entry["id"]
        if not re.fullmatch(r"[a-z0-9-]+", site):
            raise ValueError("Invalid site id")
        if site in HIDDEN or hidden_source(entry["url"]):
            continue
        if hidden(site, entry["description"]):
            entry["description"] = {"portal": "个人简历与主页入口。", "bot": "QQ 机器人与社群管理工具。"}.get(site, "")
        volume = folder / (site + ".json")
        docs = json.loads(volume.read_bytes())
        visible = [clean for doc in docs if (clean := clean_doc(site, doc))]
        if docs != visible:
            write_json(volume, visible)
        entry["count"] = len(visible)
        sites.append(entry)
    # A cache restore overlays the checkout. Unlisted old volumes would still
    # be downloadable directly even though the shell no longer mounts them.
    for site in HIDDEN:
        (folder / (site + ".json")).unlink(missing_ok=True)
    write_json(path, {**catalog, "sites": sites})


def write_json(path, data):
    path.write_bytes((json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))


if __name__ == "__main__":
    sanitize(Path(__file__).resolve().parents[1] / "public/data")
