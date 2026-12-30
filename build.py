"""Build the safer-rust blog as a directory of static files."""

import posixpath
import re
import shutil
from datetime import date
from pathlib import Path

import markdown
import yaml
from markdown.extensions.toc import slugify_unicode
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup


ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
OUTPUT = ROOT / "dist"


def read_post(path):
    try:
        source = path.read_text(encoding="utf-8")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path.stem):
            raise ValueError("use lowercase letters, digits and hyphens in filenames")
        metadata = {}
        body = source
        if source.startswith("---\n"):
            front_matter, delimiter, body = source[4:].partition("\n---\n")
            if not delimiter:
                raise ValueError("missing closing --- for Markdown front matter")
            metadata = yaml.safe_load(front_matter)
            if not isinstance(metadata, dict):
                raise ValueError("expected a YAML mapping")
        published = date.fromisoformat(str(metadata["date"])) if "date" in metadata else None
        title = metadata.get("title")
        if title is None:
            heading, _, body = body.lstrip().partition("\n")
            if not heading.startswith("# "):
                raise ValueError("expected a # title or a title in YAML front matter")
            title = heading[2:].strip()
        summary = metadata.get("summary")
        if summary is None:
            summary = next(
                (line.strip() for line in body.splitlines() if line.strip() and not line.lstrip().startswith("#")),
                "",
            )
        if not all(
            isinstance(value, str) and value.strip() for value in (title, summary, body)
        ):
            raise ValueError("invalid article metadata or empty body")
    except (KeyError, TypeError, ValueError, yaml.YAMLError) as error:
        raise SystemExit(f"{path.relative_to(ROOT)}: {error}") from error

    parser = markdown.Markdown(
        extensions=["fenced_code", "codehilite", "tables", "toc"],
        extension_configs={
            "codehilite": {"guess_lang": False},
            "toc": {"toc_depth": "2-2", "slugify": slugify_unicode},
        },
    )
    html = parser.convert(body)
    return {
        "title": title,
        "summary": summary,
        "show_summary": "summary" in metadata,
        "date": published,
        "path": f"posts/{path.stem}/",
        "images": CONTENT / "images" / path.stem,
        "body": Markup(html),
        "toc": Markup(parser.toc) if parser.toc_tokens else None,
    }


def build():
    env = Environment(loader=FileSystemLoader(str(ROOT / "templates")), autoescape=select_autoescape())
    posts = sorted(
        (read_post(path) for path in sorted(CONTENT.glob("*.md")) if path.stat().st_size),
        key=lambda post: post["date"] or date.min,
        reverse=True,
    )
    pages = {}

    def render(path, template, **context):
        def href(target=""):
            relative = posixpath.relpath(target or ".", start=path or ".")
            return relative + "/" if not target or target.endswith("/") else relative

        pages[path + "index.html"] = env.get_template(template).render(href=href, **context)

    render("", "archive.html", posts=posts)
    render("posts/", "archive.html", title="Posts", posts=posts)
    for post in posts:
        render(post["path"], "post.html", title=post["title"], post=post)

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    shutil.copytree(ROOT / "assets", OUTPUT / "assets")
    # Preserve each post's relative Markdown image paths under its public URL.
    for post in posts:
        images = post["images"]
        if images.is_dir():
            shutil.copytree(images, OUTPUT / post["path"] / "images" / images.name)
    for path, html in pages.items():
        destination = OUTPUT / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(html, encoding="utf-8")

    print(f"Built {len(pages)} pages in {OUTPUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    build()
