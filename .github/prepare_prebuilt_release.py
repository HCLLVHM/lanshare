#!/usr/bin/env python3
"""Prepare metadata for publishing prebuilt assets to a GitHub Release."""
import json
import os
import pathlib
import re

root = pathlib.Path(__file__).resolve().parent.parent
cfg = json.loads((root / ".github" / "prebuilt-release.json").read_text(encoding="utf-8"))
tag = str(cfg.get("tag", "")).strip()
if not re.fullmatch(r"v[0-9]+([.][0-9]+)+", tag):
    raise SystemExit("invalid release tag: %r" % tag)
assets = cfg.get("assets") or []
if not assets:
    raise SystemExit("no assets configured")
lines = []
seen = set()
for item in assets:
    name = str(item.get("name", "")).strip()
    url = str(item.get("url", "")).strip()
    sha = str(item.get("sha256", "")).strip().lower()
    if not name or not re.match(r"^[A-Za-z0-9._-]+$", name) or name in seen:
        raise SystemExit("invalid or duplicate asset name: %r" % name)
    if not url.startswith("https://"):
        raise SystemExit("asset URL must be https: %r" % url)
    if not re.match(r"^[0-9a-f]{64}$", sha):
        raise SystemExit("invalid sha256 for %s" % name)
    seen.add(name)
    lines.append("\t".join((url, name, sha)))
(root / "release-assets.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
notes = str(cfg.get("notes", "")).strip()
(root / "release-notes.md").write_text(notes + "\n" if notes else "", encoding="utf-8")
title = str(cfg.get("title") or tag).replace("\n", " ").strip()
with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
    out.write("tag=%s\n" % tag)
    out.write("title=%s\n" % title)
print("Prepared %s with %d asset(s)" % (tag, len(lines)))
