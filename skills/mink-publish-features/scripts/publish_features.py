#!/usr/bin/env python3
"""Publish MinkNote website feature files to the MinkNote website.

  python3 publish_features.py --source <features folder> --site <site>/apps/minknote [--dry-run] [--prune]

Each published feature file (no `_unpublished` tag) becomes:
  - a card in the index.html home grid (Short text), if it has `home_order`;
  - a card on features.html (Medium text; wide with the medium image);
  - its own page, features/<slug>.html (Long text).

Pages are edited in place: only feature-specific parts are replaced, so the site's head, nav and footer stay
as the site has them. A new feature's page starts as a copy of an existing feature page.
"""

import argparse
import html
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

BASE_URL = "https://muse23.com/apps/minknote"
REQUIRED_KEYS = ("order", "icon", "seo_title", "seo_description", "keywords")
SECTIONS = ("Short", "Medium", "Long")
IMAGE_LINE = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)\s*$")
LIST_ITEM = re.compile(r"^\s*[-*]\s+(.*)$")
WEBP_QUALITY = "82"
SOCIAL_WIDTH = 1200  # social preview (og:image) width in pixels
SOCIAL_QUALITY = "85"
TEXT_SUFFIXES = {".html", ".md", ".css", ".js", ".yml", ".yaml", ".txt", ".xml", ".json"}


class PublishError(Exception):
    pass


@dataclass
class Feature:
    stem: str
    front: dict
    h1: str
    sections: dict  # "Short"/"Medium"/"Long" -> (title, [("p", text) | ("ul", [items])])
    images: dict  # "Medium"/"Long" -> (alt, src)
    stroke: str = ""
    background: str = ""
    icon_shapes: list = field(default_factory=list)

    @property
    def slug(self) -> str:
        return self.stem.replace("_", "-")

    @property
    def order(self) -> int:
        return int(self.front["order"])

    @property
    def home_order(self):
        value = self.front.get("home_order")
        return int(value) if value else None

    def title(self, section: str) -> str:
        return self.sections[section][0]

    def text(self, section: str) -> str:
        """A section's text as one string; for cards and the subtitle."""
        return " ".join(b[1] if b[0] == "p" else " ".join(b[1]) for b in self.sections[section][1])


# ── Parsing ─────────────────────────────────────────────────────────────────

def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        value = value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return value


def _front_matter(lines: list) -> tuple:
    if not lines or lines[0].strip() != "---":
        return {}, [], lines
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        return {}, [], lines
    front, tags = {}, []
    for i, line in enumerate(lines[1:end], 1):
        key, sep, value = line.partition(":")
        if not sep or line.startswith((" ", "-")):
            continue
        key = key.strip()
        if key == "tags":
            value = value.strip()
            if value.startswith("["):
                tags = [_unquote(t) for t in value.strip("[]").split(",") if t.strip()]
            else:
                tags = [_unquote(item.strip()[2:]) for item in lines[i + 1:end] if item.strip().startswith("- ")]
        else:
            front[key] = _unquote(value)
    return front, tags, lines[end + 1:]


def parse_feature(stem: str, text: str, icon_svg: str) -> Feature:
    front, _, body = _front_matter(text.splitlines())
    h1, sections, images, current, block, previous = None, {}, {}, None, [], ""

    def flush():
        if current and block:
            sections[current][1].append(("p", " ".join(block)))
        block.clear()

    for line in body:
        stripped, after_blank, previous = line.strip(), not previous.strip(), line
        if line.startswith("# "):
            flush()
            h1 = line[2:].strip()
        elif line.startswith("## "):
            flush()
            name, _, title = line[3:].partition(":")
            current = name.strip()
            sections[current] = (title.strip(), [])
        elif current is None:
            continue
        elif (match := IMAGE_LINE.match(stripped)):
            flush()
            images.setdefault(current, (match.group(1), match.group(2)))
        elif not stripped or stripped.startswith("<!--"):
            flush()
        elif (match := LIST_ITEM.match(line)):
            flush()
            items = sections[current][1]
            if items and items[-1][0] == "ul" and not after_blank:
                items[-1][1].append(match.group(1).strip())
            else:
                items.append(("ul", [match.group(1).strip()]))
        else:
            block.append(stripped)
    flush()
    feature = Feature(stem, front, h1 or "", sections, images)
    feature.stroke = _svg_attribute(icon_svg, "stroke")
    feature.background = _svg_attribute(icon_svg, "data-background")
    inner = re.search(r"<svg\b[^>]*>(.*)</svg>", icon_svg, re.S)
    feature.icon_shapes = [s.strip() for s in re.findall(r"<[^>]+/>", inner.group(1))] if inner else []
    return feature


def _svg_attribute(svg: str, name: str) -> str:
    root = re.search(r"<svg\b[^>]*>", svg)
    match = re.search(r'\s' + re.escape(name) + r'="([^"]*)"', root.group(0)) if root else None
    return match.group(1) if match else ""


def load_features(root: Path) -> list:
    """Published features sorted by `order`. Raises PublishError listing every problem found."""
    features, problems = [], []
    for path in sorted(root.glob("*.md")):
        if path.name == "README.md":
            continue
        text = path.read_text(encoding="utf-8")
        front, tags, _ = _front_matter(text.splitlines())
        if "_unpublished" in tags:
            continue
        missing = [k for k in REQUIRED_KEYS if not front.get(k)]
        if missing:
            problems.append(f"{path.name}: missing {', '.join(missing)}")
            continue
        icon = root / "i" / f"icon_{front['icon']}.svg"
        if not icon.exists():
            problems.append(f"{path.name}: no {icon.relative_to(root)}")
            continue
        feature = parse_feature(path.stem, text, icon.read_text(encoding="utf-8"))
        if list(feature.sections) != list(SECTIONS):
            problems.append(f"{path.name}: needs exactly the H2s Short, Medium, Long")
        elif "Long" not in feature.images:
            problems.append(f"{path.name}: no image under ## Long")
        for section, (_, src) in feature.images.items():
            if not (root / src).exists():
                problems.append(f"{path.name}: {src} does not exist")
        features.append(feature)
    orders = [f.order for f in features]
    if len(set(orders)) != len(orders):
        problems.append("two features share an `order`")
    homes = [f.home_order for f in features if f.home_order]
    if len(set(homes)) != len(homes):
        problems.append("two features share a `home_order`")
    if problems:
        raise PublishError("\n".join(problems))
    return sorted(features, key=lambda f: f.order)


# ── Rendering ───────────────────────────────────────────────────────────────

def esc(text: str) -> str:
    return html.escape(text, quote=False)


def attr(text: str) -> str:
    return html.escape(text, quote=True).replace("&#x27;", "'")


def inline_html(markdown: str) -> str:
    text = esc(markdown)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<em>\1</em>", text)
    return text


def plain(markdown: str) -> str:
    """Markdown inline text without its markup, for titles and labels."""
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", markdown)
    return re.sub(r"(\*\*|\*|`)", "", text)


def h1_html(title: str) -> str:
    """Breaks a title of several sentences before its last sentence."""
    head, sep, tail = title.rpartition(". ")
    if not sep:
        return esc(title)
    return f"{esc(head)}.<br />{esc(tail)}"


def prose_html(blocks: list, indent: str) -> str:
    out = []
    for kind, value in blocks:
        if kind == "p":
            out.append(f"{indent}<p>{inline_html(value)}</p>")
        else:
            items = "\n".join(f"{indent}  <li>{inline_html(item)}</li>" for item in value)
            out.append(f"{indent}<ul>\n{items}\n{indent}</ul>")
    return "\n\n".join(out)


def replace_once(pattern: str, replacement, text: str, what: str) -> str:
    new, count = re.subn(pattern, replacement, text, flags=re.S)
    if count != 1:
        raise PublishError(f"expected one {what}, found {count}")
    return new


def render_page(page: str, f: Feature, prev: Feature, nxt: Feature, size: tuple) -> str:
    title = f"{f.front['seo_title']} — MinkNote"
    description = f.front["seo_description"]
    url = f"{BASE_URL}/features/{f.slug}.html"
    image = f"{BASE_URL}/features/screenshots/{f.slug}.jpg"
    page = replace_once(r"<title>.*?</title>", lambda m: f"<title>{esc(title)}</title>", page, "<title>")
    metas = {
        r'name="description"': description, r'property="og:title"': title, r'property="og:description"': description,
        r'property="og:url"': url, r'property="og:image"': image, r'name="twitter:title"': title,
        r'name="twitter:description"': description, r'name="twitter:image"': image,
    }
    for key, value in metas.items():
        page = replace_once(r'(<meta ' + key + r' content=")[^"]*(")', lambda m, v=value: m.group(1) + attr(v) + m.group(2),
                            page, f"meta {key}")
    svg = f'<svg viewBox="0 0 24 24" style="stroke:{f.stroke}">{"".join(f.icon_shapes)}</svg>'
    page = replace_once(r'(<div class="fd-icon" style="background:)[^"]*(">\s*)<svg\b.*?</svg>',
                        lambda m: m.group(1) + f.background + m.group(2) + svg, page, "fd-icon")
    page = replace_once(r'(<span class="eyebrow"[^>]*>).*?(</span>)', lambda m: m.group(1) + esc(f.h1) + m.group(2),
                        page, "eyebrow")
    page = replace_once(r"(<h1(?:\s[^>]*)?>).*?(</h1>)", lambda m: m.group(1) + h1_html(f.title("Long")) + m.group(2),
                        page, "<h1>")
    page = replace_once(r'(<p class="fd-subtitle">).*?(</p>)', lambda m: m.group(1) + inline_html(f.text("Medium")) + m.group(2),
                        page, "fd-subtitle")
    alt = f.images["Long"][0]
    image_tag = (f'<img class="fd-screen-image" loading="lazy" width="{size[0]}" height="{size[1]}" '
                 f'src="screenshots/webp/{f.slug}.webp" alt="{attr(alt)}" />')
    page = replace_once(r'<img class="fd-screen-image"[^>]*/>', lambda m: image_tag, page, "fd-screen-image")
    for neighbour, cls, label in ((prev, "fd-nav-prev", "Previous"), (nxt, "fd-nav-next", "Next")):
        page = replace_once(
            r'<a href="[^"]*" class="fd-nav-arrow ' + cls + r'" aria-label="[^"]*">',
            lambda m, n=neighbour, c=cls, l=label: f'<a href="{n.slug}.html" class="fd-nav-arrow {c}" '
                                                   f'aria-label="{l}: {attr(plain(n.title("Long")))}">',
            page, cls)
    page = replace_once(r"(All features\s*</a>\n).*?(\n[ \t]*</div>\s*</div>\s*</section>)",
                        lambda m: m.group(1) + "\n" + prose_html(f.sections["Long"][1], " " * 8) + "\n" + m.group(2),
                        page, "page body")
    page = replace_once(
        r'<a href="[^"]*" class="fd-bottom-link">(\s*<svg\b.*?</svg>\s*<span>\s*<em>Previous</em>\s*).*?(\s*</span>)',
        lambda m: f'<a href="{prev.slug}.html" class="fd-bottom-link">' + m.group(1) + esc(plain(prev.title("Long"))) + m.group(2),
        page, "bottom previous link")
    page = replace_once(
        r'<a href="[^"]*" class="fd-bottom-link" style="text-align:right">(\s*<span>\s*<em>Next</em>\s*).*?(\s*</span>)',
        lambda m: f'<a href="{nxt.slug}.html" class="fd-bottom-link" style="text-align:right">' + m.group(1)
        + esc(plain(nxt.title("Long"))) + m.group(2),
        page, "bottom next link")
    return page


def _icon_block(f: Feature, cls: str, indent: str) -> str:
    shapes = "\n".join(f"{indent}    {s}" for s in f.icon_shapes)
    return (f'{indent}<div class="{cls}" style="background:{f.background}">\n'
            f'{indent}  <svg viewBox="0 0 24 24" style="stroke:{f.stroke}">\n{shapes}\n{indent}  </svg>\n{indent}</div>')


def features_grid(features: list, medium_images: dict) -> str:
    """Cards for features.html. medium_images maps slug -> (ext, (width, height))."""
    cards = []
    for n, f in enumerate(features, 1):
        medium = medium_images.get(f.slug) if "Medium" in f.images else None
        title = plain(f.title("Medium"))
        lines = [
            f"        <!-- ─── {n}: {title}{' — WIDE' if medium else ''} ─── -->",
            f'        <a href="features/{f.slug}.html" class="feat-card{" feat-card--wide" if medium else ""}"',
            f'           data-keywords="{attr(f.front["keywords"])}">',
            _icon_block(f, "feat-icon", " " * 10),
            f"          <h3>{esc(title)}</h3>",
        ]
        if medium:
            ext, (width, height) = medium
            lines += [
                '          <div class="feat-img">',
                f'            <img src="features/screenshots-small/{f.slug}.{ext}" alt="{attr(f.images["Medium"][0])}" '
                f'loading="lazy" decoding="async" width="{width}" height="{height}">',
                "          </div>",
            ]
        lines += [
            f"          <p>{inline_html(f.text('Medium'))}</p>",
            '          <span class="feat-more">Learn more',
            '            <svg viewBox="0 0 24 24"><polyline points="9 18 15 12 9 6"/></svg>',
            "          </span>",
            "        </a>",
        ]
        cards.append("\n".join(lines))
    return "\n\n".join(cards)


def home_grid(features: list) -> str:
    """Cards for the index.html grid, for features with `home_order`, in that order."""
    home = sorted((f for f in features if f.home_order), key=lambda f: f.home_order)
    cards = []
    for i, f in enumerate(home):
        cards.append("\n".join([
            f"        <!-- {i + 1} -->",
            f'        <a href="features/{f.slug}.html" class="feature-card" data-aos="fade-up" data-aos-delay="{(i % 4) * 40}">',
            _icon_block(f, "card-icon", " " * 10),
            f"          <h3>{esc(plain(f.title('Short')))}</h3>",
            f"          <p>{inline_html(f.text('Short'))}</p>",
            "        </a>",
        ]))
    return "\n\n".join(cards)


# ── Files ───────────────────────────────────────────────────────────────────

def image_size(path: Path) -> tuple:
    out = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                         capture_output=True, text=True, check=True).stdout
    width = re.search(r"pixelWidth:\s*(\d+)", out)
    height = re.search(r"pixelHeight:\s*(\d+)", out)
    if not (width and height):
        raise PublishError(f"could not read the size of {path}")
    return int(width.group(1)), int(height.group(1))


class Writer:
    """Writes only changed files and records what changed; in dry-run mode it records without writing."""

    def __init__(self, dry_run: bool):
        self.dry_run, self.changed = dry_run, []

    def text(self, path: Path, content: str):
        if path.exists() and path.read_text(encoding="utf-8") == content:
            return
        self.changed.append(path)
        if not self.dry_run:
            path.write_text(content, encoding="utf-8")

    def copy(self, source: Path, target: Path):
        if target.exists() and target.read_bytes() == source.read_bytes():
            return
        self.changed.append(target)
        if not self.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

    def derived(self, target: Path, make):
        """Runs make(path) to produce the file in a scratch folder; writes it only if its bytes differ."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / target.name
            make(out)
            if target.exists() and target.read_bytes() == out.read_bytes():
                return
            self.changed.append(target)
            if not self.dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(out, target)


def make_webp(source: Path):
    def make(out: Path):
        if source.suffix.lower() == ".webp":
            shutil.copyfile(source, out)
        else:
            subprocess.run(["cwebp", "-quiet", "-q", WEBP_QUALITY, "-metadata", "none", str(source), "-o", str(out)],
                           check=True)
    return make


def make_social_jpeg(source: Path):
    def make(out: Path):
        resize = ["--resampleWidth", str(SOCIAL_WIDTH)] if image_size(source)[0] > SOCIAL_WIDTH else []
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", SOCIAL_QUALITY, *resize, str(source),
                        "--out", str(out)], capture_output=True, check=True)
    return make


def publish(source: Path, site: Path, dry_run: bool = False, prune: bool = False) -> int:
    features = load_features(source)
    pages_dir = site / "features"
    shots, webp_dir, small = pages_dir / "screenshots", pages_dir / "screenshots" / "webp", pages_dir / "screenshots-small"
    writer, produced, medium_images = Writer(dry_run), set(), {}

    for f in features:
        long_src = source / f.images["Long"][1]
        writer.derived(shots / f"{f.slug}.jpg", make_social_jpeg(long_src))
        writer.derived(webp_dir / f"{f.slug}.webp", make_webp(long_src))
        produced |= {shots / f"{f.slug}.jpg", webp_dir / f"{f.slug}.webp"}
        if "Medium" in f.images:
            med_src = source / f.images["Medium"][1]
            med_ext = med_src.suffix.lower().lstrip(".")
            writer.copy(med_src, small / f"{f.slug}.{med_ext}")
            produced.add(small / f"{f.slug}.{med_ext}")
            medium_images[f.slug] = (med_ext, image_size(med_src))

    existing_pages = [pages_dir / f"{f.slug}.html" for f in features if (pages_dir / f"{f.slug}.html").exists()]
    if not existing_pages:
        raise PublishError(f"no existing feature page in {pages_dir} to use as a template")
    for i, f in enumerate(features):
        page_path = pages_dir / f"{f.slug}.html"
        template = (page_path if page_path.exists() else existing_pages[0]).read_text(encoding="utf-8")
        prev, nxt = features[i - 1], features[(i + 1) % len(features)]
        size = image_size(source / f.images["Long"][1])
        try:
            writer.text(page_path, render_page(template, f, prev, nxt, size))
        except PublishError as error:
            raise PublishError(f"{page_path.name}: {error}") from error
        produced.add(page_path)

    listing = site / "features.html"
    writer.text(listing, replace_once(
        r'(<div class="feat-grid" id="feat-grid">\n).*?(\n[ \t]*</div><!-- /\.feat-grid -->)',
        lambda m: m.group(1) + "\n" + features_grid(features, medium_images) + "\n" + m.group(2),
        listing.read_text(encoding="utf-8"), "features.html grid"))

    index = site / "index.html"
    home = replace_once(r'(<div class="feature-grid">\n).*?(\n[ \t]*</div>\s*<div class="grid-footer")',
                        lambda m: m.group(1) + "\n" + home_grid(features) + "\n" + m.group(2),
                        index.read_text(encoding="utf-8"), "index.html feature grid")
    home = replace_once(r"View all \d+ features", f"View all {len(features)} features", home, "'View all N features' link")
    writer.text(index, home)

    for path in writer.changed:
        print(f"{'would update' if dry_run else 'updated'}: {path.relative_to(site)}")
    print(f"{len(features)} features; {len(writer.changed)} files {'would change' if dry_run else 'changed'}.")

    orphans = _orphans(site, produced, [pages_dir.glob("*.html"), shots.glob("*.*"), webp_dir.glob("*.*"), small.glob("*.*")])
    for path, referenced in orphans:
        if prune and not referenced and not dry_run:
            path.unlink()
            print(f"deleted: {path.relative_to(site)}")
        else:
            note = f" (still referenced by {referenced})" if referenced else ""
            print(f"not produced by any feature: {path.relative_to(site)}{note}")
    updated = [f.stem for f in features if "_updated" in _front_matter((source / f"{f.stem}.md").read_text().splitlines())[1]]
    if updated:
        print("tagged _updated (remove the tag once published): " + ", ".join(updated))
    return 0


def _orphans(site: Path, produced: set, globs: list) -> list:
    """(path, first referencing file or None) for each feature-area file no feature produced."""
    candidates = sorted(p for g in globs for p in g if p.is_file() and p not in produced and not p.name.startswith("."))
    if not candidates:
        return []
    texts = [(p, p.read_text(encoding="utf-8", errors="ignore")) for p in site.parent.parent.rglob("*")
             if p.is_file() and p.suffix in TEXT_SUFFIXES and "_site" not in p.parts and ".git" not in p.parts
             and p not in candidates]
    result = []
    for path in candidates:
        # Match the folder and file name, so a same-named file in a sibling folder does not count.
        name = re.compile(r"(?<![\w.-])" + re.escape(f"{path.parent.name}/{path.name}") + r"(?![\w.-])")
        referenced = next((str(p.relative_to(site.parent.parent)) for p, text in texts if name.search(text)), None)
        result.append((path, referenced))
    return result


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, type=Path, help="docs/_features-for-website/features")
    parser.add_argument("--site", required=True, type=Path, help="the website's apps/minknote folder")
    parser.add_argument("--dry-run", action="store_true", help="list changes without writing")
    parser.add_argument("--prune", action="store_true", help="delete unreferenced files no feature produced")
    args = parser.parse_args(argv[1:])
    try:
        return publish(args.source.resolve(), args.site.resolve(), args.dry_run, args.prune)
    except PublishError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
