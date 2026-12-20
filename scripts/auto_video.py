#!/usr/bin/env python3
"""Prepare briefs and publish Cinetic video outputs as a static catalog."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
KIT_NEW_FILM = ROOT / "skills" / "cinetic" / "kit" / "scripts" / "new-film.mjs"
WEB = ROOT / "web"
CATALOG = WEB / "videos.json"

REQUIRED = ("title", "audience", "promise", "format", "duration_seconds", "language")


def fail(message: str) -> None:
    raise ValueError(message)


def load_brief(path: Path) -> dict:
    try:
        brief = json.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        fail(f"brief not found: {path}")
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON in {path}: {exc}")
    if not isinstance(brief, dict):
        fail("brief must be a JSON object")
    missing = [
        key for key in ("title", "audience", "promise", "format", "language")
        if not isinstance(brief.get(key), str) or not brief[key].strip()
    ]
    if brief.get("duration_seconds") is None:
        missing.append("duration_seconds")
    if "duration_seconds" in brief and isinstance(brief["duration_seconds"], str):
        try:
            brief["duration_seconds"] = int(brief["duration_seconds"])
        except ValueError:
            pass
    if missing:
        fail("missing or empty brief fields: " + ", ".join(missing))
    if not isinstance(brief["duration_seconds"], int) or not 5 <= brief["duration_seconds"] <= 300:
        fail("duration_seconds must be an integer between 5 and 300")
    return brief


def slug(value: str) -> str:
    result = "".join(char.lower() if char.isalnum() else "-" for char in value)
    return "-".join(part for part in result.split("-") if part)


def brief_markdown(brief: dict) -> str:
    features = brief.get("features", [])
    if isinstance(features, str):
        features = [part.strip() for part in features.split(",") if part.strip()]
    feature_lines = "\n".join(f"- {feature}" for feature in features) if features else "- [Add the features worth demonstrating]"
    restrictions = "\n".join(f"- {item}" for item in brief.get("restrictions", [])) if brief.get("restrictions") else "- None specified"
    return (
        f"# {brief['title']}\n\n"
        f"- Product: {brief['title']}\n"
        f"- Audience: {brief['audience']}\n"
        f"- Promise: {brief['promise']}\n"
        f"- Format: {brief['format']}\n"
        f"- Duration: {brief['duration_seconds']} seconds\n"
        f"- Language: {brief['language']}\n"
        f"- Destination: {brief.get('destination', 'website')}\n\n"
        "## Features\n\n"
        f"{feature_lines}\n\n"
        "## Restrictions\n\n"
        f"{restrictions}\n"
    )


def beats_markdown(brief: dict) -> str:
    duration = brief["duration_seconds"]
    return (
        "# Story and beats\n\n"
        f"## Story\n\n"
        f"{brief['audience']} needs {brief['promise']}. Show the input, the action and the useful result.\n\n"
        "## Concept\n\n"
        "Follow one task from a recognizable starting state to a clear result. "
        "Reject disconnected feature tours and decorative mockups.\n\n"
        "## Beats\n\n"
        f"| Frames | Composition | Picture and action | Join | Sound |\n"
        f"|---|---|---|---|---|\n"
        f"| 0-{duration * 30 // 5} | opening | Establish the promise and the actual subject | - | Main idea |\n"
        f"| - | feature proof | Show the most important consequence | carry shared object | Accented action |\n"
        f"| - | output-big | Hold the result until it is readable | return to signature | Resolve |\n"
    )


def prepare(args: argparse.Namespace) -> int:
    brief_path = Path(args.brief).resolve()
    brief = load_brief(brief_path)
    name = slug(args.name or brief["title"])
    if not name:
        fail("the brief title does not produce a usable project name")
    out = Path(args.out).resolve() if args.out else ROOT / "films" / name
    if out.exists() and any(out.iterdir()):
        fail(f"project directory is not empty: {out}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "brief.json").write_text(json.dumps(brief, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "BRIEF.md").write_text(brief_markdown(brief), encoding="utf-8")
    (out / "BEATS.md").write_text(beats_markdown(brief), encoding="utf-8")
    (out / "CREDITS.md").write_text("# Credits\n\nAdd every sound, image, font and license used in the final film.\n", encoding="utf-8")

    if args.scaffold:
        if not KIT_NEW_FILM.exists():
            fail(f"Cinetic kit is missing: {KIT_NEW_FILM}")
        subprocess.run(
            ["node", str(KIT_NEW_FILM), str(out / "kit"), "--name", brief["title"], "--no-install"],
            check=True,
        )
    print(out)
    return 0


def read_catalog() -> list[dict]:
    if not CATALOG.exists():
        return []
    data = json.loads(CATALOG.read_text("utf-8"))
    if not isinstance(data, list):
        fail(f"catalog must contain a JSON list: {CATALOG}")
    return data


def publish(args: argparse.Namespace) -> int:
    video = Path(args.video).resolve()
    if not video.is_file():
        fail(f"video not found: {video}")
    if video.suffix.lower() not in {".mp4", ".webm"}:
        fail("publish only supports .mp4 or .webm video files")

    brief_path = Path(args.brief).resolve() if args.brief else None
    brief = load_brief(brief_path) if brief_path else {
        "title": args.title or video.stem,
        "audience": args.audience or "General audience",
        "promise": args.promise or "",
        "format": args.format or "update",
        "duration_seconds": args.duration_seconds,
        "language": args.language or "English",
    }

    name = slug(args.name or brief["title"])
    out_dir = WEB / "public" / "videos"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{name}{video.suffix.lower()}"
    shutil.copy2(video, target)

    poster = None
    if args.poster:
        poster_path = Path(args.poster).resolve()
        if not poster_path.is_file():
            fail(f"poster not found: {poster_path}")
        if poster_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            fail("poster must be JPG, PNG or WebP")
        poster_dir = WEB / "public" / "posters"
        poster_dir.mkdir(parents=True, exist_ok=True)
        poster = poster_dir / f"{name}{poster_path.suffix.lower()}"
        shutil.copy2(poster_path, poster)

    catalog = read_catalog()
    entry = next((item for item in catalog if item.get("slug") == name), None)
    updated = {
        "slug": name,
        "title": brief["title"],
        "audience": brief["audience"],
        "promise": brief["promise"],
        "format": brief["format"],
        "duration_seconds": brief["duration_seconds"],
        "language": brief["language"],
        "video": f"public/videos/{target.name}",
        "poster": f"public/posters/{poster.name}" if poster else None,
    }
    if entry is None:
        catalog.insert(0, updated)
    else:
        catalog[catalog.index(entry)] = updated
    CATALOG.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(target)
    return 0


def validate(args: argparse.Namespace) -> int:
    catalog = read_catalog()
    errors: list[str] = []
    for index, entry in enumerate(catalog):
        for key in ("slug", "title", "video"):
            if not isinstance(entry, dict) or not entry.get(key):
                errors.append(f"catalog entry {index} missing {key}")
        if isinstance(entry, dict) and entry.get("video"):
            video = WEB / entry["video"]
            if not video.is_file():
                errors.append(f"missing video: {video}")
        if isinstance(entry, dict) and entry.get("poster"):
            poster = WEB / entry["poster"]
            if not poster.is_file():
                errors.append(f"missing poster: {poster}")
    if errors:
        fail("\n".join(errors))
    print(f"catalog valid: {len(catalog)} videos")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    prepare_parser = sub.add_parser("prepare", help="Create BRIEF.md, BEATS.md and a project brief")
    prepare_parser.add_argument("brief", help="Input brief JSON")
    prepare_parser.add_argument("--out", help="Output project directory")
    prepare_parser.add_argument("--name", help="Project slug")
    prepare_parser.add_argument("--scaffold", action="store_true", help="Copy the Cinetic Remotion kit")
    prepare_parser.set_defaults(func=prepare)

    publish_parser = sub.add_parser("publish", help="Copy a rendered video into the static website catalog")
    publish_parser.add_argument("video", help="Rendered MP4 or WebM")
    publish_parser.add_argument("--brief", help="Brief JSON used to populate catalog metadata")
    publish_parser.add_argument("--poster", help="Optional JPG, PNG or WebP poster")
    publish_parser.add_argument("--name", help="Catalog slug")
    publish_parser.add_argument("--title")
    publish_parser.add_argument("--audience")
    publish_parser.add_argument("--promise")
    publish_parser.add_argument("--format")
    publish_parser.add_argument("--duration-seconds", dest="duration_seconds", type=int, default=30)
    publish_parser.add_argument("--language")
    publish_parser.set_defaults(func=publish)

    validate_parser = sub.add_parser("validate", help="Check catalog entries and local media")
    validate_parser.set_defaults(func=validate)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
