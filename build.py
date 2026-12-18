"""Build the safer-rust blog as a directory of static files."""

import posixpath
import re
import shutil
from datetime import date
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "dist"

TOPICS = {
    "verification": {
        "name": "RAPx",
        "description": "How RAPx checks standard library safety contracts, what the analysis covers, and what we have found so far.",
        "resource": ("Standard library verification repository", "https://github.com/safer-rust/rapx-verify-rust-std"),
    },
    "goals": {
        "name": "Rust Project Goals",
        "description": "Updates on the upstream Rust Project Goals that intersect with safer-rust’s work.",
        "resource": ("Rust Project Goals website", "https://goals.rust-lang.org/"),
    },
    "ecosystem": {
        "name": "Rust Ecosystem",
        "description": "Bug analyses, upstream fixes, and lessons from reviewing Rust crates.",
    },
}


def read_post(path):
    try:
        source = path.read_text(encoding="utf-8")
        front_matter, delimiter, body = source[4:].partition("\n---\n")
        if not source.startswith("---\n") or not delimiter:
            raise ValueError("expected Markdown front matter enclosed by ---")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path.stem):
            raise ValueError("use lowercase letters, digits and hyphens in filenames")
        metadata = yaml.safe_load(front_matter)
        title = metadata["title"]
        summary = metadata["summary"]
        topic = metadata["topic"]
        published = date.fromisoformat(str(metadata["date"])) if "date" in metadata else None
        if topic not in {*TOPICS, "site"} or not all(
            isinstance(value, str) and value.strip() for value in (title, summary, body)
        ):
            raise ValueError("invalid article metadata or empty body")
    except (KeyError, TypeError, ValueError, yaml.YAMLError) as error:
        raise SystemExit(f"{path.relative_to(ROOT)}: {error}") from error

    return {
        "title": title,
        "summary": summary,
        "topic": topic,
        "date": published,
        "path": f"posts/{path.stem}/",
        "body": Markup(markdown.markdown(body, extensions=["fenced_code", "tables"])),
    }


def build():
    env = Environment(loader=FileSystemLoader(str(ROOT / "templates")), autoescape=select_autoescape())
    env.globals.update(topics=TOPICS, topic_name=lambda topic: TOPICS.get(topic, {}).get("name", "Announcements"))
    posts = sorted(
        (read_post(path) for path in sorted((ROOT / "content/posts").glob("*.md"))),
        key=lambda post: post["date"] or date.min,
        reverse=True,
    )
    pages = {}

    def render(path, template, **context):
        def href(target=""):
            relative = posixpath.relpath(target or ".", start=path or ".")
            return relative + "/" if not target or target.endswith("/") else relative

        pages[path + "index.html"] = env.get_template(template).render(href=href, **context)

    render("", "home.html", posts=posts[:5])
    render("posts/", "archive.html", title="All posts", posts=posts)
    for topic, details in TOPICS.items():
        render(
            f"topics/{topic}/",
            "archive.html",
            title=details["name"],
            posts=[post for post in posts if post["topic"] == topic],
            current_topic=topic,
            details=details,
        )
    for post in posts:
        render(post["path"], "post.html", title=post["title"], post=post)

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    shutil.copytree(ROOT / "assets", OUTPUT / "assets")
    for path, html in pages.items():
        destination = OUTPUT / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(html, encoding="utf-8")

    print(f"Built {len(pages)} pages in {OUTPUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    build()
