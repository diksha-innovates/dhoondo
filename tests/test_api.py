"""HTTP-layer tests against the FastAPI app, using TestClient.

The DB path and AI key env vars must be set before app.main is
imported, since Settings() is built at import time.
"""

from __future__ import annotations

import json
import os
import tempfile

import pytest

_db_dir = tempfile.mkdtemp()
os.environ["DHOONDO_DB_PATH"] = os.path.join(_db_dir, "test.db")
os.environ["DHOONDO_AI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

WS_HEADER = {"X-Workspace": "api-test-workspace-1"}
DEMO_HEADER = {"X-Workspace": "demo"}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_root_and_health(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Dhoondo" in resp.text

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True


def test_missing_or_invalid_workspace(client):
    assert client.get("/api/stats").status_code == 400
    assert client.get("/api/stats", headers={"X-Workspace": "x"}).status_code == 400


def test_demo_search_and_read_only(client):
    resp = client.get("/api/search", params={"q": "weight loss"}, headers=DEMO_HEADER)
    assert resp.status_code == 200
    assert resp.json()["count"] >= 6

    post_resp = client.post(
        "/api/reels", json={"url": "https://www.instagram.com/reel/APIDEMO111/"}, headers=DEMO_HEADER
    )
    assert post_resp.status_code == 403


def test_import_edit_search_delete(client):
    payload = json.dumps(
        {
            "saved_saved_media": [
                {
                    "title": "apitester",
                    "string_map_data": {
                        "Saved on": {
                            "href": "https://www.instagram.com/reel/APIJSON111/",
                            "timestamp": 1700000000,
                        }
                    },
                }
            ]
        }
    ).encode()
    files = {"file": ("saved_posts.json", payload, "application/json")}
    resp = client.post("/api/import", files=files, headers=WS_HEADER)
    assert resp.status_code == 200
    assert resp.json()["added"] == 1

    reel_id = client.get("/api/reels", headers=WS_HEADER).json()["results"][0]["id"]

    patch_resp = client.patch(
        f"/api/reels/{reel_id}", json={"notes": "paneer recipe mom liked"}, headers=WS_HEADER
    )
    assert patch_resp.status_code == 200

    search_resp = client.get("/api/search", params={"q": "paneer"}, headers=WS_HEADER)
    assert search_resp.json()["count"] >= 1

    assert client.delete(f"/api/reels/{reel_id}", headers=WS_HEADER).status_code == 204
    assert client.get("/api/stats", headers=WS_HEADER).json()["total"] == 0


def test_broken_json_and_bad_link(client):
    files = {"file": ("saved_posts.json", b"{broken", "application/json")}
    resp = client.post("/api/import", files=files, headers=WS_HEADER)
    assert resp.status_code == 400
    assert "broken" in resp.json()["detail"]

    bad_link_resp = client.post(
        "/api/reels", json={"url": "https://example.com/not-a-reel"}, headers=WS_HEADER
    )
    assert bad_link_resp.status_code == 400


def test_source_filter_and_reposted(client):
    resp = client.get("/api/search", params={"source": "reposted"}, headers=DEMO_HEADER)
    assert resp.json()["count"] == 15

    bad_source_resp = client.get("/api/search", params={"source": "liked"}, headers=DEMO_HEADER)
    assert bad_source_resp.status_code == 422

    txt_files = {"file": ("reposts.txt", b"https://www.instagram.com/reel/APITXTREP1/", "text/plain")}
    import_resp = client.post(
        "/api/import", data={"source": "reposted"}, files=txt_files, headers=WS_HEADER
    )
    assert import_resp.json()["reposted"] == 1

    post_resp = client.post(
        "/api/reels",
        json={"url": "https://www.instagram.com/reel/APIPOSTREP1/", "source": "reposted"},
        headers=WS_HEADER,
    )
    assert post_resp.status_code == 201
    assert post_resp.json()["sources"] == ["reposted"]
