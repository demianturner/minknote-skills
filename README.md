# MinkNote Skills

Installable agent skills for MinkNote workflows.

## Install

The installer copies skills into an agent's skills folder. Choose the agent with
`--agent`:

| Agent | Installs to |
| --- | --- |
| `codex` (default) | `~/.codex/skills` |
| `claude` | `~/.claude/skills` |
| `cursor` | `.cursor/skills` in the current directory |

Install a specific skill into Codex:

```bash
npx github:demianturner/minknote-skills install <skill> --agent codex
```

Install it into Claude Code:

```bash
npx github:demianturner/minknote-skills install <skill> --agent claude
```

Install it for several agents at once by separating them with commas:

```bash
npx github:demianturner/minknote-skills install <skill> --agent codex,claude
```

Replace an existing installed copy:

```bash
npx github:demianturner/minknote-skills install <skill> --agent codex,claude --force
```

List available skills:

```bash
npx github:demianturner/minknote-skills list
```

Install every skill:

```bash
npx github:demianturner/minknote-skills install all --agent codex,claude
```

For example, install the blog post publisher for Claude Code:

```bash
npx github:demianturner/minknote-skills install mink-publish-blog-post --agent claude
```

## Skills

Two skills publish MinkNote content to a Jekyll site. They share the same
assumptions but do different jobs:

| Skill | What it publishes | Source input | Output |
| --- | --- | --- | --- |
| `mink-publish-blog-post` | One blog post | A single MinkNote article plus its `i/` images | A dated post in the blog section |
| `mink-publish-documentation` | A whole docs section | A MinkNote journal folder | A set of pages plus sidebar navigation |

**Shared assumptions.** Both skills are Jekyll-only and expect an existing site:
a Jekyll install, a layout for the target section, and the site's CSS. They
transform Markdown, copy images, and write front matter; they do not create the
Jekyll site itself.

| Skill | Source input | Output |
| --- | --- | --- |
| `mink-download-reddit-posts` | Reddit post bookmarks in a Raindrop collection | Markdown notes and images in category folders for MinkNote |
| `mink-publish-features` | MinkNote's website feature files | The MinkNote website's home grid, features list and feature pages |

### mink-publish-blog-post

Publishes a MinkNote markdown article as a dated post in a Jekyll blog section.
It derives the title, slug, and date, copies and optimises the article's `i/`
images with macOS `sips`, rewrites image links to absolute blog paths, writes the
post front matter (`hero-image`, `show-hero`), installs the
`_plugins/minknote_blog.rb` plugin when missing, and adds the post to `llms.txt`
when the site has one. Supports `--dry-run` and idempotent re-runs.

Expects a `minknote-post` layout and a blog index that lists pages marked
`minknote_blog`. Reference layout files are bundled in the skill's `assets/`
folder.

### mink-publish-documentation

Exports a target MinkNote journal folder into a Jekyll documentation section. It
converts note front matter, rewrites `minknote://open/<uuid>` links to generated
web URLs, copies images, replaces YouTube shortcodes, and writes the navigation
data file used by the Jekyll template. Root notes become Getting Started; each
top-level journal folder becomes its own sidebar section.

Expects a `minknote-docs` layout and a docs sidebar that reads the generated
navigation YAML.

### mink-download-reddit-posts

Imports Reddit post bookmarks from a chosen Raindrop collection as MinkNote
Markdown notes. Supply the Raindrop account, source and processed collections,
and destination folder. Raindrop tags select category folders; untagged posts go
in `Uncategorised`. Tags are not added to the notes. A bookmark's Raindrop note
is copied to the Markdown `description` field when available.

- Imports only new posts on repeat runs, using a manifest to avoid duplicates.
  An explicit refresh preserves existing UUIDs and folder locations.
- Preserves post text and images, including gallery images in order. Reddit-hosted
  videos use MinkNote shortcodes and are not downloaded.
- Tries Reddit RSS first. If a post cannot be retrieved, the agent uses the
  shared-browser fallback when available. Browser captures are checkpointed
  immediately and processed in batches of up to 10; incomplete posts remain
  available for retry.
- Writes primary and fallback progress to a temporary log whose path is shown at
  the start. Successfully saved notes and their required images are verified
  before their bookmarks are moved to the selected processed collection.
- Allows 30 seconds per browser page, then retries once after 5 seconds. Posts
  that still time out remain pending while the rest are processed. Persistent
  rate limits and access blocks stop automated requests.

### mink-publish-features

Publishes the MinkNote website's feature write-ups (one MinkNote note per
feature, with Short, Medium and Long sections, website front matter keys, an
SVG icon and screenshots) to the static MinkNote website. Each feature becomes a
home page grid card (if it has `home_order`), a `features.html` card (wide when
it has a medium image) and its own page. Pages are edited in place: only the
feature-specific parts are replaced, so the site's head, nav and footer stay as
they are. Page images are published as WebP (`cwebp`) and social previews as
1,200 px JPEGs (`sips`). Writes only changed files, supports `--dry-run`, and
`--prune` deletes old feature images and pages nothing refers to.

Specific to the MinkNote website's markup; the feature file conventions are
documented in the MinkNote repository.

## Repository Layout

Each folder under `skills/` is one installable skill, copied as a unit to the
chosen skills directory:

```text
skills/
  mink-publish-blog-post/       # one blog post -> blog section
    SKILL.md
    assets/                     # reference Jekyll layout files
      minknote-post.html
      minknote-blog-index.html
      minknote-blog-hero-src.html
      minknote_blog.rb.txt
    scripts/
      publish_blog.py
  mink-publish-documentation/   # journal folder -> docs section
    SKILL.md
    scripts/
      import_docs.py
  mink-publish-features/        # website feature notes -> MinkNote website
    SKILL.md
    scripts/
      publish_features.py
      tests/
bin/
  minknote-skills.js            # installer
```

`assets/` files are reference copies for site setup; the skill scripts do not
read them at run time.

## Development

Run the blog post publisher directly from the repo while iterating:

```bash
python3 skills/mink-publish-blog-post/scripts/publish_blog.py \
  --article "/path/to/Article.md" \
  --site-root "/path/to/jekyll-site" \
  --domain muse23.com \
  --dry-run
```

Run the documentation publisher directly from the repo:

```bash
python3 skills/mink-publish-documentation/scripts/import_docs.py import \
  --source "/path/to/MinkNote journal" \
  --site-root "/path/to/jekyll-site" \
  --ignore changelog.md roadmap.md
```

Test the features publisher:

```bash
python3 -m unittest discover -s skills/mink-publish-features/scripts/tests
```

Run the installer locally:

```bash
node bin/minknote-skills.js list
node bin/minknote-skills.js install mink-publish-blog-post --dest /tmp/minknote-skills-test --force
```
