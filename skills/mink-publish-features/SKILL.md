---
name: mink-publish-features
description: >-
  Publish MinkNote's website feature files (docs/_features-for-website/features in the ProjectJournal repo)
  to the MinkNote website: the home page feature grid, the features.html cards and each feature's own page,
  with WebP page images and JPEG social previews. Use when the user wants to publish, sync or update
  website features, or after editing a feature file.
---

# Publish website features

The feature files in `ProjectJournal/docs/_features-for-website/features/` are the source of truth. Their conventions (sections, front matter keys, image lines, icons) are in `ProjectJournal/docs/_developer_docs/product/website_features.md`; read it before changing a feature file.

The website is a separate repository: `demianturner.github.io/apps/minknote` (beside ProjectJournal). Never hand-edit the parts this skill writes; change the feature file and publish again.

## What the script writes

For each feature without the `_unpublished` tag, in `order`:

| Website file | What is written |
| --- | --- |
| `index.html` | The feature grid cards (Short title and text), for features with `home_order`, and the "View all N features" count |
| `features.html` | Everything inside `#feat-grid`: one card per feature (Medium title and text, keywords, icon); a card with a medium image is wide |
| `features/<slug>.html` | `<title>`, meta description, og/twitter tags, icon, eyebrow (H1), `<h1>` (Long title), subtitle (Medium text), page image, body (Long text), previous/next links (wrapping around) |
| `features/screenshots/webp/<slug>.webp` | Page image: the long original, converted with `cwebp` unless it is already WebP |
| `features/screenshots/<slug>.jpg` | Social preview image: the long original as a JPEG, at most 1,200 px wide |
| `features/screenshots-small/<slug>.<ext>` | Medium image, copied as is |

Everything else in a page (head links, CSS versions, nav, footer, scripts) belongs to the site and is kept. A new feature's page starts as a copy of an existing feature page. A Long title of several sentences breaks before its last sentence (`No Migration. No Import.<br />Just Open and Write.`); other titles do not break.

Files are written only when their content changes, so a second run reports 0 changes.

## Steps

Run from the ProjectJournal repository root.

1. Check the source: `python3 scripts/docs_check.py index`. Fix every problem it prints before publishing.
2. Preview: run the script with `--dry-run` and read the list.
   ```bash
   python3 -I ~/.claude/skills/mink-publish-features/scripts/publish_features.py \
     --source docs/_features-for-website/features \
     --site ../demianturner.github.io/apps/minknote --dry-run
   ```
3. Publish: the same command without `--dry-run`.
4. Verify: `python3 scripts/docs_check.py website` must say all feature notes match. Run the publish command once more; it must report 0 files changed.
5. The script lists features tagged `_updated`. Remove that tag from those feature files now that they are published, then rerun `docs_check.py index`.
6. Leftovers: the script lists files in the feature folders that no feature produced. Those marked "still referenced by" are used elsewhere and stay. Ask the owner before deleting the rest; `--prune` deletes only unreferenced leftovers.
7. Report what changed. Do not commit or push either repository; the owner reviews `git diff` in the website repository and commits.

If the script stops with `expected one …, found 0`, a page's markup no longer matches what the script edits. Look at that part of the page and update the pattern in `render_page` (and its test) rather than editing the page by hand.

## Requirements

macOS `sips` (image sizes and JPEG conversion) and `cwebp` (`brew install webp`).

## Tests

```bash
python3 -m unittest discover -s ~/.claude/skills/mink-publish-features/scripts/tests
```
