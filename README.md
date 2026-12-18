# safer-rust blog

Research and development updates from safer-rust on RAPx, Rust Project Goals, and the Rust ecosystem.

## Publish on GitHub Pages

The [Pages workflow](.github/workflows/pages.yml) builds and deploys the blog when changes are pushed to `master`. The default site URL is <https://safer-rust.github.io/blog/>.

For first-time setup, go to [Settings → Pages](https://github.com/safer-rust/blog/settings/pages) and select **GitHub Actions** under **Build and deployment → Source**. Skip the suggested Jekyll and Static HTML templates. This repository already has its own workflow.

To start a deployment manually, open [Deploy blog to GitHub Pages](https://github.com/safer-rust/blog/actions/workflows/pages.yml), click **Run workflow**, and select `master`.

## Publish a post

Add a Markdown file to `content/posts/`. Its filename becomes part of the public URL. Use lowercase letters, digits, and hyphens.

```markdown
---
title: Post title
summary: A short description of what the post covers.
date: 2026-12-18
topic: verification
---

## Article text
```

| `topic` | Section |
| --- | --- |
| `verification` | RAPx |
| `goals` | Rust Project Goals |
| `ecosystem` | Rust Ecosystem |
| `site` | Announcements |

Dated posts appear newest first. You can omit the date for pages such as the welcome post.

Commit the Markdown file and push it to `master`, or merge it through a pull request. Follow the deployment in the [Actions tab](https://github.com/safer-rust/blog/actions/workflows/pages.yml).

## Preview locally

Run these commands from the repository root.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py
.venv/bin/python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open <http://127.0.0.1:8000/>. After editing a post, rerun the build and refresh the page.
