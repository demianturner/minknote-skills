import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from publish_features import (  # noqa: E402
    PublishError, Writer, _orphans, features_grid, h1_html, home_grid, inline_html, load_features, parse_feature, prose_html,
    render_page, replace_once,
)

NOTE = '''---
uuid: X
title: "Note Linking"
tags: ["writing_and_editing"]
order: 2
home_order: 1
icon: note_linking
seo_title: "Link Notes"
seo_description: "Link one note to \\"another\\"."
keywords: "links wiki"
---
# Note Linking

<!-- Image suggestion -->

## Short: Link Your Notes

Connect ideas.

## Medium: Link Your Notes. Build Knowledge.

![Small shot](i/note_linking_med.png)

MinkNote links notes.

## Long: Link Your Notes. Build Knowledge.

![Big shot](i/note_linking_long.png)

See [the guide](https://x.com) for **more** & less.

- **Search:** find it
- Jump
'''

ICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#00796B" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" data-background="#E0F7FA">\n  <path d="M1 1"/>\n  <line x1="2"/>\n</svg>\n')

PAGE = '''<html><head>
  <title>Old — MinkNote</title>
  <meta name="description" content="old" />
  <meta property="og:title" content="Old — MinkNote" />
  <meta property="og:description" content="old" />
  <meta property="og:url" content="https://muse23.com/apps/minknote/features/old.html" />
  <meta property="og:image" content="https://muse23.com/apps/minknote/features/screenshots/old.png" />
  <meta name="twitter:title" content="Old — MinkNote" />
  <meta name="twitter:description" content="old" />
  <meta name="twitter:image" content="https://muse23.com/apps/minknote/features/screenshots/old.png" />
</head><body>
        <div class="fd-icon" style="background:#000000">
          <svg viewBox="0 0 24 24" style="stroke:#111111"><path d="M9 9"/></svg>
        </div>
        <span class="eyebrow" style="margin-bottom:0">Old</span>
      <h1>Old</h1>
      <p class="fd-subtitle">Old.</p>
    <a href="a.html" class="fd-nav-arrow fd-nav-prev" aria-label="Previous: A">
        <img class="fd-screen-image" loading="lazy" width="1" height="1" src="screenshots/webp/old.webp" alt="old" />
    <a href="b.html" class="fd-nav-arrow fd-nav-next" aria-label="Next: B">
        <a href="../features.html" class="fd-back">
          <svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6"/></svg>
          All features
        </a>

        <p>Old body.</p>

      </div>
    </div>
  </section>
      <a href="a.html" class="fd-bottom-link">
        <svg viewBox="0 0 24 24"><polyline points="15 18 9 12 15 6"/></svg>
        <span>
          <em>Previous</em>
          A
        </span>
      </a>
      <a href="b.html" class="fd-bottom-link" style="text-align:right">
        <span>
          <em>Next</em>
          B
        </span>
      </a>
</body></html>
'''


def feature(stem="note_linking", text=NOTE):
    return parse_feature(stem, text, ICON)


class ParseTests(unittest.TestCase):
    def test_parse_reads_front_matter_sections_images_and_icon(self):
        f = feature()
        self.assertEqual((f.slug, f.order, f.home_order), ("note-linking", 2, 1))
        self.assertEqual(f.front["seo_description"], 'Link one note to "another".')
        self.assertEqual(f.h1, "Note Linking")
        self.assertEqual(f.sections["Short"], ("Link Your Notes", [("p", "Connect ideas.")]))
        self.assertEqual(f.sections["Medium"][1], [("p", "MinkNote links notes.")])
        self.assertEqual(f.sections["Long"][1], [
            ("p", "See [the guide](https://x.com) for **more** & less."), ("ul", ["**Search:** find it", "Jump"])])
        self.assertEqual(f.images, {"Medium": ("Small shot", "i/note_linking_med.png"),
                                    "Long": ("Big shot", "i/note_linking_long.png")})
        self.assertEqual((f.stroke, f.background), ("#00796B", "#E0F7FA"))
        self.assertEqual(f.icon_shapes, ['<path d="M1 1"/>', '<line x1="2"/>'])

    def test_load_skips_unpublished_and_sorts_by_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "i").mkdir()
            (root / "i" / "icon_note_linking.svg").write_text(ICON)
            (root / "i" / "icon_b.svg").write_text(ICON)
            for name in ("note_linking_med.png", "note_linking_long.png"):
                (root / "i" / name).write_text("x")
            (root / "note_linking.md").write_text(NOTE)
            (root / "b.md").write_text(NOTE.replace("order: 2\nhome_order: 1", "order: 1").replace("icon: note_linking", "icon: b"))
            (root / "c.md").write_text('---\ntitle: "C"\ntags: ["_unpublished"]\n---\n# C\n')
            (root / "README.md").write_text("# Index\n")
            self.assertEqual([f.stem for f in load_features(root)], ["b", "note_linking"])

    def test_load_rejects_missing_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_text('---\ntitle: "A"\ntags: ["x"]\n---\n# A\n')
            with self.assertRaises(PublishError):
                load_features(root)


class RenderTests(unittest.TestCase):
    def test_h1_breaks_before_last_sentence_and_escapes(self):
        self.assertEqual(h1_html("No Migration. No Import. Just Open and Write."),
                         "No Migration. No Import.<br />Just Open and Write.")
        self.assertEqual(h1_html("Refined Appearance & Interface"), "Refined Appearance &amp; Interface")

    def test_inline_html_converts_links_emphasis_and_escapes(self):
        self.assertEqual(inline_html("See [the guide](https://x.com) for **more** & *less* `x`."),
                         'See <a href="https://x.com">the guide</a> for <strong>more</strong> &amp; <em>less</em> <code>x</code>.')

    def test_prose_html_renders_paragraphs_and_lists(self):
        self.assertEqual(prose_html([("p", "One."), ("ul", ["A", "B"])], "  "),
                         "  <p>One.</p>\n\n  <ul>\n    <li>A</li>\n    <li>B</li>\n  </ul>")

    def test_render_page_replaces_feature_parts(self):
        f = feature()
        prev, nxt = feature("a", NOTE.replace("Build Knowledge.", "Prev.")), feature("b")
        page = render_page(PAGE, f, prev, nxt, (3000, 2000))
        self.assertIn("<title>Link Notes — MinkNote</title>", page)
        self.assertIn('<meta name="description" content="Link one note to &quot;another&quot;." />', page)
        self.assertIn('og:url" content="https://muse23.com/apps/minknote/features/note-linking.html"', page)
        self.assertIn('og:image" content="https://muse23.com/apps/minknote/features/screenshots/note-linking.jpg"', page)
        self.assertEqual(page.count("screenshots/note-linking.jpg"), 2)
        self.assertIn('<div class="fd-icon" style="background:#E0F7FA">\n          <svg viewBox="0 0 24 24" style="stroke:#00796B">'
                      '<path d="M1 1"/><line x1="2"/></svg>', page)
        self.assertIn('<span class="eyebrow" style="margin-bottom:0">Note Linking</span>', page)
        self.assertIn("<h1>Link Your Notes.<br />Build Knowledge.</h1>", page)
        self.assertIn('<p class="fd-subtitle">MinkNote links notes.</p>', page)
        self.assertIn('width="3000" height="2000" src="screenshots/webp/note-linking.webp" alt="Big shot" />', page)
        self.assertIn('<a href="a.html" class="fd-nav-arrow fd-nav-prev" aria-label="Previous: Link Your Notes. Prev.">', page)
        self.assertIn('<a href="b.html" class="fd-nav-arrow fd-nav-next" aria-label="Next: Link Your Notes. Build Knowledge.">', page)
        self.assertIn("All features\n        </a>\n\n        <p>See <a", page)
        self.assertIn("<li>Jump</li>\n        </ul>\n\n      </div>", page)
        self.assertNotIn("Old", page)
        self.assertIn("<em>Previous</em>\n          Link Your Notes. Prev.\n        </span>", page)

    def test_render_page_keeps_h1_attributes(self):
        page = render_page(PAGE.replace("<h1>Old</h1>", '<h1 style="max-width:900px">Old</h1>'),
                           feature(), feature("a"), feature("b"), (1, 1))
        self.assertIn('<h1 style="max-width:900px">Link Your Notes.<br />Build Knowledge.</h1>', page)

    def test_replace_once_requires_exactly_one_match(self):
        with self.assertRaises(PublishError):
            replace_once(r"<p>", "x", "<p><p>", "paragraph")

    def test_features_grid_marks_cards_with_medium_image_wide(self):
        f, plain = feature(), feature("b", NOTE.replace("![Small shot](i/note_linking_med.png)\n\n", ""))
        grid = features_grid([f, plain], {"note-linking": ("png", (800, 400))})
        self.assertIn('<!-- ─── 1: Link Your Notes. Build Knowledge. — WIDE ─── -->\n'
                      '        <a href="features/note-linking.html" class="feat-card feat-card--wide"\n'
                      '           data-keywords="links wiki">', grid)
        self.assertIn('<img src="features/screenshots-small/note-linking.png" alt="Small shot" loading="lazy" '
                      'decoding="async" width="800" height="400">', grid)
        self.assertIn('<a href="features/b.html" class="feat-card"\n', grid)
        self.assertEqual(grid.count("feat-img"), 1)

    def test_home_grid_uses_short_text_in_home_order(self):
        grid = home_grid([feature()])
        self.assertIn('<a href="features/note-linking.html" class="feature-card" data-aos="fade-up" data-aos-delay="0">', grid)
        self.assertIn("<h3>Link Your Notes</h3>\n          <p>Connect ideas.</p>", grid)
        self.assertIn('<div class="card-icon" style="background:#E0F7FA">', grid)


class WriterTests(unittest.TestCase):
    def test_derived_file_is_written_only_when_its_bytes_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out" / "a.jpg"
            writer = Writer(dry_run=False)
            writer.derived(target, lambda out: out.write_bytes(b"one"))
            writer.derived(target, lambda out: out.write_bytes(b"one"))
            self.assertEqual(writer.changed, [target])
            writer.derived(target, lambda out: out.write_bytes(b"two"))
            self.assertEqual((writer.changed, target.read_bytes()), ([target, target], b"two"))


class OrphanTests(unittest.TestCase):
    def test_reference_must_include_the_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "apps" / "minknote"
            shots = site / "features" / "screenshots"
            shots.mkdir(parents=True)
            (shots / "a.png").write_text("x")
            (site / "features.html").write_text('<img src="features/screenshots-small/a.png">')
            self.assertEqual(_orphans(site, set(), [shots.glob("*.*")]), [(shots / "a.png", None)])

    def test_reference_must_be_the_whole_file_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "apps" / "minknote"
            shots = site / "features" / "screenshots"
            shots.mkdir(parents=True)
            (shots / "tools.png").write_text("x")
            (shots / "kept.png").write_text("x")
            (site / "page.html").write_text('<img src="x/apple-tools.png"> <img src="features/screenshots/kept.png">')
            self.assertEqual(_orphans(site, set(), [shots.glob("*.*")]),
                             [(shots / "kept.png", "apps/minknote/page.html"), (shots / "tools.png", None)])


if __name__ == "__main__":
    unittest.main()
