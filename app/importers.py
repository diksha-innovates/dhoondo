"""Turn an Instagram data export (or a list of links) into Reel objects.

Dhoondo never talks to Instagram directly (see R5 in the project brief).
Everything here works from files the user already has: the official
"Download your information" export, a CSV, a plain text list of links,
or a pasted ZIP.
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from typing import Optional

from app.models import Reel

SAVED = "saved"
REPOSTED = "reposted"
SOURCES = (SAVED, REPOSTED)

MAX_ZIP_MEMBER_BYTES = 50 * 1024 * 1024

_URL_RE = re.compile(
    r"https?://(?:www\.)?instagram\.com/(?:[A-Za-z0-9_.]+/)?"
    r"(p|reel|reels|tv)/([A-Za-z0-9_-]{5,})",
    re.IGNORECASE,
)


class ImportErrorForUser(ValueError):
    """An import failure whose message is safe to show directly in the UI."""


def parse_reel_url(url: str) -> Optional[tuple[str, str]]:
    """Validate a URL and return (canonical_url, shortcode), or None."""
    if not url:
        return None
    match = _URL_RE.search(url)
    if not match:
        return None
    kind, shortcode = match.group(1), match.group(2)
    kind = "p" if kind.lower() == "p" else "reel"
    return f"https://www.instagram.com/{kind}/{shortcode}/", shortcode


def source_from_name(name: Optional[str]) -> Optional[str]:
    """Guess saved vs. reposted from a file name or a blob of key names."""
    lower = (name or "").lower()
    if "repost" in lower:
        return REPOSTED
    if "saved" in lower:
        return SAVED
    return None


def _reel_from(
    url: str,
    creator: str,
    saved_at,
    collection: str,
    caption: str,
    notes: str,
    source: str,
) -> Reel:
    """Build a Reel, trimming and cleaning every field the same way."""
    parsed = parse_reel_url(url)
    canonical, shortcode = parsed if parsed else (url, url)
    creator = (creator or "").lstrip("@").strip()[:80]
    collection = (collection or "").strip()[:80]
    caption = (caption or "").strip()[:4000]
    notes = (notes or "").strip()[:2000]
    saved_at_ts = None
    if isinstance(saved_at, (int, float)) and not isinstance(saved_at, bool) and saved_at > 0:
        saved_at_ts = int(saved_at)
    source = source if source in SOURCES else SAVED
    return Reel(
        url=canonical,
        shortcode=shortcode,
        creator=creator,
        caption=caption,
        notes=notes,
        collection=collection,
        sources=[source],
        saved_at=saved_at_ts,
    )


def merge_duplicates(reels: list[Reel]) -> list[Reel]:
    """Collapse a list down to one Reel per shortcode.

    Later copies fill in fields the first copy left empty, and sources
    (saved/reposted) are unioned, so a reel that's both saved and
    reposted ends up as a single entry.
    """
    merged: dict[str, Reel] = {}
    order: list[str] = []
    for r in reels:
        existing = merged.get(r.shortcode)
        if existing is None:
            merged[r.shortcode] = r
            order.append(r.shortcode)
            continue
        existing.sources = sorted(set(existing.sources) | set(r.sources))
        if not existing.creator and r.creator:
            existing.creator = r.creator
        if not existing.caption and r.caption:
            existing.caption = r.caption
        if not existing.notes and r.notes:
            existing.notes = r.notes
        if not existing.collection and r.collection:
            existing.collection = r.collection
        if existing.saved_at is None and r.saved_at is not None:
            existing.saved_at = r.saved_at
    return [merged[sc] for sc in order]


def _collection_header(item: dict) -> Optional[str]:
    """Is this JSON item a saved_collections.json header (just a name)?"""
    smd = item.get("string_map_data")
    if not isinstance(smd, dict):
        return None
    name_field = smd.get("Name")
    if not isinstance(name_field, dict) or "value" not in name_field:
        return None
    has_href = any(isinstance(v, dict) and v.get("href") for v in smd.values())
    if has_href:
        return None
    return name_field.get("value", "")


def _walk_json(node, source: str, collection: str = "") -> list[Reel]:
    """Recursively pull reel links out of an Instagram export JSON tree.

    The export's shape differs by data type (saved posts, saved
    collections, reposts, ...) so this doesn't assume a fixed path -
    it just looks for the href/timestamp/title pattern Instagram uses
    everywhere, and tracks collection headers while walking a list.
    """
    reels: list[Reel] = []
    if isinstance(node, list):
        current = collection
        for item in node:
            if isinstance(item, dict):
                header = _collection_header(item)
                if header is not None:
                    current = header
                    continue
            reels.extend(_walk_json(item, source, current))
        return reels

    if isinstance(node, dict):
        smd = node.get("string_map_data")
        if isinstance(smd, dict):
            creator = node.get("title", "") or ""
            for value in smd.values():
                if isinstance(value, dict) and value.get("href"):
                    reels.append(
                        _reel_from(
                            value["href"], creator, value.get("timestamp"), collection, "", "", source
                        )
                    )
        href = node.get("href")
        if href:
            reels.append(
                _reel_from(
                    href, node.get("title", "") or "", node.get("timestamp"), collection, "", "", source
                )
            )
        for key, value in node.items():
            if key == "string_map_data":
                continue
            if isinstance(value, (dict, list)):
                reels.extend(_walk_json(value, source, collection))
        return reels

    return reels


def parse_json_bytes(data: bytes, source: Optional[str] = None) -> list[Reel]:
    try:
        obj = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        raise ImportErrorForUser("That JSON file looks broken. Re-download it from Instagram.")
    if source not in SOURCES:
        guess = None
        if isinstance(obj, dict):
            guess = source_from_name(" ".join(str(k) for k in obj.keys()))
        source = guess or SAVED
    return merge_duplicates(_walk_json(obj, source))


def parse_text_bytes(data: bytes, source: Optional[str]) -> list[Reel]:
    text = data.decode("utf-8", errors="ignore")
    use_source = source if source in SOURCES else SAVED
    reels = []
    for match in _URL_RE.finditer(text):
        parsed = parse_reel_url(match.group(0))
        if parsed:
            reels.append(_reel_from(parsed[0], "", None, "", "", "", use_source))
    return merge_duplicates(reels)


def parse_csv_bytes(data: bytes, source: Optional[str]) -> list[Reel]:
    text = data.decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = reader.fieldnames or []
    lower_map = {fn.lower(): fn for fn in fieldnames}
    if "url" not in lower_map:
        return parse_text_bytes(data, source)

    reels = []
    for row in reader:
        url = row.get(lower_map["url"], "") or ""
        parsed = parse_reel_url(url)
        if not parsed:
            continue
        row_source = source
        if "source" in lower_map:
            candidate = (row.get(lower_map["source"]) or "").strip().lower()
            if candidate in SOURCES:
                row_source = candidate
        if row_source not in SOURCES:
            row_source = SAVED
        caption = row.get(lower_map["caption"], "") if "caption" in lower_map else ""
        notes = row.get(lower_map["notes"], "") if "notes" in lower_map else ""
        creator = row.get(lower_map["creator"], "") if "creator" in lower_map else ""
        collection = row.get(lower_map["collection"], "") if "collection" in lower_map else ""
        reels.append(
            _reel_from(
                parsed[0], creator or "", None, collection or "", caption or "", notes or "", row_source
            )
        )
    return merge_duplicates(reels)


def parse_zip_bytes(data: bytes) -> list[Reel]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ImportErrorForUser("That ZIP file can't be opened. Try downloading it again.")

    reels: list[Reel] = []
    for info in zf.infolist():
        if info.is_dir() or info.file_size > MAX_ZIP_MEMBER_BYTES:
            continue
        file_source = source_from_name(info.filename)
        if file_source is None:
            continue
        lower_name = info.filename.lower()
        try:
            content = zf.read(info)
        except (zipfile.BadZipFile, OSError):
            continue
        if lower_name.endswith(".json"):
            try:
                reels.extend(parse_json_bytes(content, file_source))
            except ImportErrorForUser:
                continue
        elif lower_name.endswith(".html") or lower_name.endswith(".htm"):
            reels.extend(parse_text_bytes(content, file_source))
    return merge_duplicates(reels)


def parse_upload(filename: str, data: bytes, source: Optional[str] = None) -> list[Reel]:
    if source not in SOURCES:
        source = None
    name = (filename or "").lower()

    if name.endswith(".zip"):
        reels = parse_zip_bytes(data)
    elif name.endswith(".json"):
        reels = parse_json_bytes(data, source or source_from_name(filename))
    elif name.endswith(".csv"):
        reels = parse_csv_bytes(data, source or source_from_name(filename))
    elif name.endswith(".html") or name.endswith(".htm") or name.endswith(".txt") or not name:
        reels = parse_text_bytes(data, source or source_from_name(filename))
    else:
        raise ImportErrorForUser(
            "Upload the Instagram export (.zip or .json), a .csv, or a .txt list of links."
        )

    if not reels:
        raise ImportErrorForUser(
            "No saved or reposted reels found in that file. Make sure the export includes "
            "'Saved' (and your reposts) and that you picked JSON format."
        )
    return merge_duplicates(reels)
