"""Core-logic tests: importing, topics, search and storage.

These run against the Dhoondo service directly, with no HTTP server,
so a failure here points straight at the broken layer.
"""

from __future__ import annotations

import json
import sqlite3
import zipfile
from io import BytesIO

import pytest

from app.config import Settings
from app.importers import (
    ImportErrorForUser,
    parse_csv_bytes,
    parse_json_bytes,
    parse_reel_url,
    parse_text_bytes,
    parse_upload,
    parse_zip_bytes,
)
from app.service import DEMO_WORKSPACE, Dhoondo, NotAllowed
from app.store import SQLiteReelStore
from app.topics import detect_topics

WS = "test-workspace-1234"
OTHER_WS = "other-workspace-567"


@pytest.fixture
def core():
    settings = Settings(ai_api_key="")
    store = SQLiteReelStore(":memory:")
    d = Dhoondo(settings, store=store)
    d.seed_demo()
    return d


@pytest.fixture
def export_bytes():
    return json.dumps(
        {
            "saved_saved_media": [
                {
                    "title": "fitwithananya",
                    "string_map_data": {
                        "Saved on": {
                            "href": "https://www.instagram.com/reel/AAAAA11111/",
                            "timestamp": 1700000000,
                        }
                    },
                },
                {
                    "title": "wander.with.kabir",
                    "string_map_data": {
                        "Saved on": {
                            "href": "https://www.instagram.com/p/BBBBB22222/",
                            "timestamp": 1700000100,
                        }
                    },
                },
            ]
        }
    ).encode()


@pytest.fixture
def collections_bytes():
    return json.dumps(
        {
            "saved_saved_collections": [
                {"string_map_data": {"Name": {"value": "Gym"}}},
                {
                    "title": "fitwithananya",
                    "string_map_data": {
                        "Saved on": {
                            "href": "https://www.instagram.com/reel/AAAAA11111/",
                            "timestamp": 1700000000,
                        }
                    },
                },
            ]
        }
    ).encode()


@pytest.fixture
def reposts_bytes():
    return json.dumps(
        {
            "reposts_media": [
                {
                    "title": "coach.rohit.moves",
                    "string_map_data": {
                        "Shared on": {
                            "href": "https://www.instagram.com/reel/RRRRR11111/",
                            "timestamp": 1700000200,
                        }
                    },
                },
                {
                    "title": "fitwithananya",
                    "string_map_data": {
                        "Shared on": {
                            "href": "https://www.instagram.com/reel/AAAAA11111/",
                            "timestamp": 1700000300,
                        }
                    },
                },
            ]
        }
    ).encode()


def make_zip(files: dict[str, bytes]) -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return buf.getvalue()


# 1. parse_reel_url -----------------------------------------------------


def test_parse_reel_url_strips_query():
    parsed = parse_reel_url("https://www.instagram.com/reel/AAAAA11111/?utm_source=ig")
    assert parsed == ("https://www.instagram.com/reel/AAAAA11111/", "AAAAA11111")


def test_parse_reel_url_requires_scheme():
    assert parse_reel_url("instagram.com/p/AAAAA11111") is None


def test_parse_reel_url_with_username_segment():
    parsed = parse_reel_url("https://www.instagram.com/someone/reel/AAAAA11111/")
    assert parsed[1] == "AAAAA11111"


def test_parse_reel_url_rejects_other_domains():
    assert parse_reel_url("https://www.youtube.com/watch?v=AAAAA11111") is None


# 2. official export format ---------------------------------------------


def test_saved_posts_format_parses_creator_and_timestamp(export_bytes):
    reels = parse_json_bytes(export_bytes)
    aaaa = next(r for r in reels if r.shortcode == "AAAAA11111")
    assert aaaa.creator == "fitwithananya"
    assert aaaa.saved_at == 1700000000


# 3. zip merges saved + collections --------------------------------------


def test_zip_merges_saved_posts_and_collections(export_bytes, collections_bytes):
    data = make_zip(
        {
            "saved_posts.json": export_bytes,
            "saved_collections.json": collections_bytes,
            "messages/inbox/messages.json": b'{"irrelevant": true}',
        }
    )
    reels = parse_zip_bytes(data)
    assert len(reels) == 2
    aaaa = next(r for r in reels if r.shortcode == "AAAAA11111")
    assert aaaa.collection == "Gym"


# 4. csv and txt ----------------------------------------------------------


def test_csv_with_notes():
    csv_bytes = b"url,notes\nhttps://www.instagram.com/reel/AAAAA11111/,great recipe\n"
    reels = parse_csv_bytes(csv_bytes, None)
    assert len(reels) == 1
    assert reels[0].notes == "great recipe"


def test_txt_duplicate_link_merges_to_one():
    text = (
        b"check this https://www.instagram.com/reel/AAAAA11111/ "
        b"and again https://www.instagram.com/reel/AAAAA11111/"
    )
    reels = parse_text_bytes(text, "saved")
    assert len(reels) == 1


# 5. broken inputs ---------------------------------------------------------


def test_broken_json_raises_user_error():
    with pytest.raises(ImportErrorForUser):
        parse_json_bytes(b"{not valid json")


def test_json_with_no_reels_raises_user_error():
    with pytest.raises(ImportErrorForUser):
        parse_upload("saved_posts.json", b'{"saved_saved_media": []}')


def test_png_upload_raises_user_error():
    with pytest.raises(ImportErrorForUser):
        parse_upload("photo.png", b"binarydata")


# 6. topics -----------------------------------------------------------------


def test_detect_topics():
    assert "Weight loss" in detect_topics("10-min HIIT to burn belly fat")
    assert "Travel" in detect_topics("Bangkok itinerary: flights, hotels and a budget trip")
    assert detect_topics("") == []


# 7-10. demo search ----------------------------------------------------------


def test_weight_loss_search_on_demo(core):
    results = core.search(DEMO_WORKSPACE, "weight loss")
    assert len(results) >= 6
    top8 = " ".join(r["caption"].lower() for r in results[:8])
    for term in ["meal prep", "hiit", "water", "10k steps", "sleep"]:
        assert term in top8
    assert "vada pav" not in top8


def test_typo_tolerant_search(core):
    results = core.search(DEMO_WORKSPACE, "protien brekfast")
    assert results
    assert "protein breakfast" in results[0]["caption"].lower()


def test_synonym_search(core):
    results = core.search(DEMO_WORKSPACE, "that cheap thailand trip")
    assert results
    assert "bangkok" in results[0]["caption"].lower()


def test_topic_browse_and_nonsense_query(core):
    travel = core.search(DEMO_WORKSPACE, "", topic="Travel")
    assert travel
    assert all("Travel" in r["topics"] for r in travel)
    assert core.search(DEMO_WORKSPACE, "zzzqqq xylophone") == []


# 11-12. workspaces & demo read-only -----------------------------------------


def test_workspaces_are_private(core):
    core.add_reel(WS, "https://www.instagram.com/reel/PRIVATE111/")
    assert len(core.recent(WS)) == 1
    assert len(core.recent(OTHER_WS)) == 0


def test_demo_is_read_only(core):
    with pytest.raises(NotAllowed):
        core.add_reel(DEMO_WORKSPACE, "https://www.instagram.com/reel/XXXXX99999/")


# 13. idempotent import -------------------------------------------------------


def test_import_same_file_twice(core, export_bytes):
    first = core.import_file(WS, "saved_posts.json", export_bytes)
    assert first["added"] == 2
    second = core.import_file(WS, "saved_posts.json", export_bytes)
    assert second["added"] == 0
    assert second["already_had"] == 2


# 14. notes make a reel findable ---------------------------------------------


def test_notes_make_reel_findable(core):
    reel = core.add_reel(
        WS, "https://www.instagram.com/reel/BIRYANI111/", notes="hyderabadi biryani recipe"
    )
    results = core.search(WS, "biryani")
    assert any(r["id"] == reel.id for r in results)


# 15. demo stats + wipe --------------------------------------------------------


def test_demo_stats(core):
    stats = core.stats(DEMO_WORKSPACE)
    assert stats["total"] == 61
    assert stats["read_only"] is True
    assert stats["reposted"] == 15
    assert stats["saved"] == 49
    assert any(t["name"] == "Weight loss" for t in stats["topics"])


def test_wipe_a_workspace(core):
    core.add_reel(WS, "https://www.instagram.com/reel/WIPEME1111/")
    assert core.stats(WS)["total"] == 1
    deleted = core.wipe(WS)
    assert deleted == 1
    assert core.stats(WS)["total"] == 0


# 16. reposts detected from a zip ---------------------------------------------


def test_zip_with_saved_and_reposts_folders(export_bytes, reposts_bytes):
    data = make_zip({"saved_posts.json": export_bytes, "reposts_media.json": reposts_bytes})
    reels = {r.shortcode: r for r in parse_zip_bytes(data)}
    assert reels["RRRRR11111"].sources == ["reposted"]
    assert reels["BBBBB22222"].sources == ["saved"]
    assert reels["AAAAA11111"].sources == ["reposted", "saved"]


# 17. source detection ----------------------------------------------------------


def test_source_detection(export_bytes, reposts_bytes):
    saved_reels = parse_json_bytes(export_bytes)
    assert all(r.sources == ["saved"] for r in saved_reels)

    repost_reels = parse_json_bytes(reposts_bytes)
    assert all(r.sources == ["reposted"] for r in repost_reels)

    txt_reels = parse_text_bytes(b"https://www.instagram.com/reel/TXTREP1111/", "reposted")
    assert txt_reels[0].sources == ["reposted"]

    csv_reels = parse_csv_bytes(
        b"url,source\nhttps://www.instagram.com/reel/CSVREP1111/,reposted\n", None
    )
    assert csv_reels[0].sources == ["reposted"]


# 18. source filter on demo -------------------------------------------------------


def test_source_filter_on_demo(core):
    reposted = core.search(DEMO_WORKSPACE, "", source="reposted")
    assert len(reposted) == 15

    reposted_weight_loss = core.search(DEMO_WORKSPACE, "weight loss", source="reposted")
    assert any("hiit" in r["caption"].lower() for r in reposted_weight_loss)

    saved_weight_loss = core.search(DEMO_WORKSPACE, "weight loss", source="saved")
    assert not any("hiit" in r["caption"].lower() for r in saved_weight_loss)


# 19. import saved then reposts later -----------------------------------------------


def test_import_saved_then_reposts_later(core, export_bytes, reposts_bytes):
    first = core.import_file(WS, "saved_posts.json", export_bytes)
    assert first["added"] == 2

    second = core.import_file(WS, "reposts_media.json", reposts_bytes)
    assert second["added"] == 1
    assert second["already_had"] == 1

    aaaa = next(r for r in core.store.all(WS) if r.shortcode == "AAAAA11111")
    assert sorted(aaaa.sources) == ["reposted", "saved"]
    assert core.stats(WS)["reposted"] == 2


# 20. add_reel source validation ------------------------------------------------------


def test_add_reel_with_source(core):
    reel = core.add_reel(WS, "https://www.instagram.com/reel/ADDREP1111/", source="reposted")
    assert reel.sources == ["reposted"]
    with pytest.raises(ImportErrorForUser):
        core.add_reel(WS, "https://www.instagram.com/reel/ADDBAD11111/", source="liked")


# 21. old-format database migrates on open --------------------------------------------


def test_old_format_database_migrates(tmp_path):
    db_path = tmp_path / "old.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE reels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id TEXT NOT NULL,
            shortcode TEXT NOT NULL,
            url TEXT NOT NULL,
            creator TEXT NOT NULL DEFAULT '',
            caption TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            collection TEXT NOT NULL DEFAULT '',
            saved_at INTEGER,
            topics TEXT NOT NULL DEFAULT '[]',
            summary TEXT NOT NULL DEFAULT '',
            embedding TEXT,
            UNIQUE(workspace_id, shortcode)
        )
        """
    )
    conn.execute(
        "INSERT INTO reels (workspace_id, shortcode, url) VALUES (?, ?, ?)",
        ("old-ws-12345", "OLDCODE111", "https://www.instagram.com/reel/OLDCODE111/"),
    )
    conn.commit()
    conn.close()

    store = SQLiteReelStore(str(db_path))
    reel = store.get("old-ws-12345", 1)
    assert reel is not None
    assert reel.sources == ["saved"]
