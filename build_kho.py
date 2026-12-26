#!/usr/bin/env python3
"""Quét các repo trong kho → templates.json cho giao diện (kho.py). Chạy lại sau khi thêm/cập nhật repo:
.venv/bin/python build_kho.py"""
import json, re, unicodedata
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
T, PV = ROOT / "templates", ROOT / "previews"
items, NEW = [], {"hyperframes", "saas-motion-kit", "bang-motion", "hyperframes-motion-library", "video-talkcraft"}
NC = {"video-talkcraft": "Bộ công cụ chỉ cho dùng phi thương mại"}
UNK = {"remotion-templates": "Repo không ghi giấy phép"}

# chủ đề → từ khoá (tên, mô tả, nhãn). Một mẫu có tối đa 3 chủ đề.
CATS = [
    ("map", r"\bmaps?\b|mapbox|globe|\broutes?\b|\btransit\b|satellite|geograph|bản đồ|vệ tinh|3d-globe"),
    ("history", r"histor|ancient|battle|war\b|medieval|archive|newsreel|parchment|empire|temple|lịch sử|cổ đại|chiến tranh|vintage|engraving|ukiyo|woodcut"),
    ("science", r"scien|space|planet|cosmos|orbit|anatom|biolog|physics|\bmath|chemi|micro(scope|be)|cell\b|how .*works|cutaway|x-?ray|khoa học|vũ trụ|đại dương|ocean|molec|explainer|teardown|mechanism|algorithm"),
    ("business", r"chart|graph\b|data|stat|financ|money|cost|econom|invest|market|metric|number|donut|dashboard|spreadsheet|tài chính|số liệu|kinh doanh|percent|revenue|counter|kpi|funnel"),
    ("product", r"product|saas|\bapp\b|\bui\b|launch|promo|demo|device|phone|laptop|keynote|bento|cursor|browser|software|brand|logo|quảng cáo|bán hàng|sản phẩm|e-?commerce|mock-ui|checkout|onboarding|pricing"),
    ("cinema", r"cinema|film|noir|documentary|essay|story|title-?card|credits|trailer|drama|letterbox|kể chuyện|phim|hồ sơ|investigat|crime|mystery|bí ẩn|lantern|movie"),
    ("3d", r"\b3d\b|three\.?js|webgl|isometric|low-?poly|diorama|voxel|perspective|2\.5d|clay|\biso-"),
    ("hand", r"hand-?(drawn|written|made)|sketch|doodle|paper|chalk|whiteboard|watercolou?r|crayon|pencil|ink\b|origami|collage|notebook|marker|vẽ tay|giấy|màu nước|illustrat|cartoon|comic|manga|toon|storybook|risograph|paint|impasto"),
    ("type", r"typograph|kinetic|\btext\b|\btype\b|caption|subtitle|headline|lower-?third|lettering|quote|word|title\b|phụ đề|chữ"),
    ("retro", r"retro|pixel|8-?bit|arcade|\bgame|vhs|crt\b|ascii|synthwave|y2k|glitch|terminal|dither|memphis|minecraft|trò chơi"),
    ("abstract", r"shader|gradient|abstract|particle|flow-?field|fluid|liquid|geometric|bauhaus|swiss|background|noise|texture|aurora|bokeh|neon|glass|halftone"),
    ("social", r"tiktok|instagram|reels?\b|shorts?\b|youtube|social|vertical|countdown|podcast|tweet|meme|viral|livestream|follow|subscribe|mạng xã hội"),
    ("transition", r"transition|wipe|swap|morph|zoom-?through|crossfade|chuyển cảnh|\bcut\b"),
]
CATS = [(k, re.compile(p, re.I)) for k, p in CATS]
STATION = {"How Things Work & 3D Cutaways": "science", "Business, Money & Global Maps": "business", "AI Workflows & Tech Reviews": "product", "Investigations, Scams & True Crime": "cinema",
           "Viral Shorts & Countdowns": "social", "Product & App Showcases": "product", "Mindset, Psychology & Books": "cinema", "Cinematic Essays & Visual Craft": "cinema"}
REEL = {"3d-and-cinematic": "3d", "data-and-charts": "business", "flat-and-sticker": "social", "game-and-retro": "retro", "paper-and-print": "hand", "pixel-dot-ascii": "retro", "ui-type-abstract": "type"}


def slug(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def pretty(s):
    return re.sub(r"^\d+[_-]", "", s).replace("_", " ").replace("-", " ").strip().capitalize()


def rel(p):
    return str(p.relative_to(ROOT)) if p and p.exists() else ""


def still(p, key):
    """Ảnh động → một khung tĩnh cho lưới; bản động chỉ chạy khi rê chuột."""
    if not p or not p.exists():
        return None, None
    try:
        with Image.open(p) as im:
            n = getattr(im, "n_frames", 1)
            if n < 2:
                return p, None
            out = PV / "still" / f"{key}.webp"
            if not out.exists() or out.stat().st_mtime < p.stat().st_mtime:
                out.parent.mkdir(parents=True, exist_ok=True)
                im.seek(min(n - 1, n // 2)); im.convert("RGB").save(out, quality=82)
            return out, p
    except OSError:
        return None, None


def add(src, skill, name, desc, img, path, kind="style", clip=None, tags="", cat=None):
    assert path.exists(), path
    key = slug(f"{src}-{name}")
    k2, n = key, 2
    while any(i["id"] == k2 for i in items):
        k2 = f"{key}-{n}"; n += 1
    img, anim = still(img, k2)
    text = f"{name} {desc} {tags} {path.name if path.is_dir() else path.parent.name}"
    hits = sorted(((len(rx.findall(text)) + (2 if rx.search(name) else 0), -o, k) for o, (k, rx) in enumerate(CATS) if rx.search(text)), reverse=True)
    cats = ([cat] if cat else []) + [k for *_, k in hits if k != cat]
    items.append(dict(id=k2, src=src, skill=skill, kind=kind, name=name, desc=desc.strip(), img=rel(img), clip=rel(clip) or rel(anim), path=rel(path), cats=cats[:3] or ["abstract"],
                      new=src in NEW, note=NC.get(src) or UNK.get(src, "")))


ev = ROOT / "engines/explainer-video"
for f in sorted(ev.glob("styles/*/style.json")):
    d = json.loads(f.read_text())
    add("explainer-video", "explainer-video", d["titleEn"], d["taglineEn"], ev / f"docs/cards/{d['id']}.webp", f.parent / "STYLE.md", tags=" ".join(d.get("bestForEn", [])) + " " + d["id"], cat=STATION.get(d["stationTitleEn"]))

lemo = T / "lemo-opuscar"
for f in sorted(lemo.glob("styles/[!_]*/STYLE.md")):
    s = f.read_text(); h = re.search(r"^# (.+?)(?: — .*)?$", s, re.M); q = re.search(r"^> (?!References)(.+)$", s, re.M)
    desc = re.sub(r"[*`]|\([^)]*[\u4e00-\u9fff][^)]*\)", "", q[1]) if q else ""
    add("lemo-opuscar", "lemo-opuscar", re.sub(r"\s*[·(]?\s*[\u4e00-\u9fff].*$", "", h[1]).strip() if h else pretty(f.parent.name), desc[:220].rsplit(" ", 1)[0] + "…" if len(desc) > 220 else desc, lemo / f"docs/readme/cards/{f.parent.name}-poster.webp", f, tags=f.parent.name)

for d in sorted((T / "saas-motion-kit/docs/themes/data").glob("*.json")):
    j = json.loads(d.read_text()); b = T / "saas-motion-kit/docs/themes"
    add("saas-motion-kit", "(đọc playbook)", j["name"], j["summary"], b / f"thumbs/{j['id']}.jpg", d, tags=j["category"] + " " + j["slug"], cat="product")

bang = T / "bang-motion"
for img, name, kind, desc in re.findall(r'<img src="(docs/gallery/\d[^"]+)"[^>]*><br><b>([^<]+)</b>\s*·?\s*([^<]*)<br><sub>([^<]+)</sub>', (bang / "README.md").read_text()):
    add("bang-motion", "(đọc SKILL)", name, desc, bang / img, bang / "README.md", tags=kind) if "many more" not in name else None

lum = T / "lumreels/templates"
for d in json.loads((lum / "catalog.json").read_text()):
    add("lumreels", "(app riêng)", d["name"], d["blurb"], lum / f"thumbs/{d['id']}.webp", lum / "guidance", tags=f"{d['genre']} {d.get('name_en', '')} {d.get('blurb_en', '')} {d['category']}")

for f in sorted((T / "animation-styles/media/thumbs").glob("*.webp")):
    add("animation-styles", "animation-styles", pretty(f.stem), "", f, T / "animation-styles/src/styles", clip=T / f"animation-styles/media/videos/{f.stem}.mp4")
shows = {p.stem: p for p in (T / "reel-skills/showcase").rglob("*.mp4")}
for f in sorted((T / "reel-skills/styles").rglob("SKILL.md")):
    m = f.parent; img = next(iter(sorted([*m.rglob("*.webp"), *m.rglob("*.jpg"), *m.rglob("*.png")])), None)
    q = re.search(r"^description:\s*[\"']?(.+?)[\"']?$", f.read_text(), re.M)
    add("reel-skills", "(đọc SKILL)", pretty(m.name), (q[1][:200] if q and len(q[1]) > 3 else ""), img, f, clip=shows.get(m.name), cat=REEL.get(m.parent.name))
for f in sorted((T / "codefilm-studio/styles").iterdir()):
    add("codefilm-studio", "codefilm-studio", pretty(f.name), "", next(iter(sorted(f.rglob("*.webp"))), None), f)
for f in sorted((T / "html-video/templates").iterdir()):
    if f.is_dir():
        add("html-video", "hyperframes", pretty(re.sub("^frame-", "", f.name)), "", next((p for p in [T / f"html-video/docs/assets/templates/{f.name}.png", *sorted(f.glob("*.png"))] if p.exists()), None), f)

hf = T / "hyperframes"
for d in json.loads((hf / "docs/public/catalog-index.json").read_text()):
    base = hf / "registry" / ("components" if d["type"] == "component" else "blocks") / d["name"]
    if not base.exists():
        base = hf / "registry/examples" / d["name"]
    if base.exists():
        whole = "ad-template" in d["tags"] or base.parent.name == "examples"
        add("hyperframes", "hyperframes", d["title"], d["description"], PV / f"hf/{d['name']}.webp", base, kind="style" if whole else "block", clip=PV / f"hf/{d['name']}.mp4", tags=" ".join(d["tags"]))
for f in sorted((T / "hyperframes-motion-library/templates").iterdir()):
    r = T / "hyperframes-motion-library/renders" / f.name / "sample.mp4"
    add("hyperframes-motion-library", "hyperframes", pretty(f.name), "", PV / f"nut/{f.name}.webp", f, kind="block", clip=r)
for f in sorted((T / "video-shotcraft/gallery/media/poster").glob("*")):
    add("video-shotcraft", "video-shotcraft", pretty(f.stem), "", f, T / "video-shotcraft/references/shots", kind="block")
for f in sorted((T / "free-remotion-templates/docs/thumbs").glob("*.gif")):
    add("free-remotion-templates", "remotion", pretty(f.stem), "", f, T / "free-remotion-templates/src/components", kind="block")
tc = T / "video-talkcraft"
for d in json.loads((tc / "references/cards-index.json").read_text())["cards"]:
    g = tc / f"gallery/i18n/en/{d['slug']}.md"; q = re.search(r"^title:\s*(.+)$", g.read_text(), re.M) if g.exists() else None
    add("video-talkcraft", "(đọc SKILL)", pretty(d["slug"]), re.sub(r"[*`]", "", q[1])[:200] if q else "", tc / f"gallery/thumbs/{d['slug']}.png", tc / d["code"], kind="block")
for f in sorted((T / "remotion-templates/templates").glob("*.tsx")):
    add("remotion-templates", "remotion", pretty(f.stem), "", None, f, kind="block")
for f in sorted((T / "claude-animation-skills/skills").iterdir()):
    add("claude-animation-skills", "(đọc SKILL)", pretty(f.name), "", None, f, kind="block")

count = lambda k: {v: sum(i[k] == v for i in items) for v in dict.fromkeys(i[k] for i in items)}
assert count("src")["explainer-video"] == 132 and len({i["id"] for i in items}) == len(items)
(ROOT / "templates.json").write_text(json.dumps(items, ensure_ascii=False))
print(len(items), "mẫu;", count("kind"), "| không ảnh:", sum(not i["img"] for i in items), "| có clip:", sum(bool(i["clip"]) for i in items))
print(count("src")); print({k: sum(k in i["cats"] and i["kind"] == "style" for i in items) for k, _ in CATS})
