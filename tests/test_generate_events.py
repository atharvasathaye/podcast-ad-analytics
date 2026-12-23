"""Checks on the synthetic event generator: planted defects exist and the
impression logic respects campaign windows."""
import json
import os
import sys
from datetime import date, datetime, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ingestion"))
import generate_events as ge  # noqa: E402


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setattr(ge, "OUTPUT_DIR", str(tmp_path))
    ge.seed_everything(7)
    return tmp_path


def _episodes(n=40):
    start = date.today() - timedelta(days=90)
    return [{"episode_id": f"e{i}", "podcast_id": f"p{i % 4}",
             "publish_date": (start + timedelta(days=i)).isoformat()} for i in range(n)]


def test_seed_makes_runs_repeatable(tmp_path, monkeypatch):
    monkeypatch.setattr(ge, "OUTPUT_DIR", str(tmp_path))
    ge.seed_everything(1)
    first = ge.generate_advertisers(5)
    ge.seed_everything(1)
    assert ge.generate_advertisers(5) == first


def test_campaigns_end_after_they_start(out):
    camps = ge.generate_campaigns(ge.generate_advertisers(10), [])
    assert camps
    for c in camps:
        gap = (date.fromisoformat(c["end_date"]) - date.fromisoformat(c["start_date"])).days
        assert 14 <= gap <= 60
    assert json.loads((out / "campaigns.json").read_text()) == camps


def test_events_plant_defects_and_respect_campaign_windows(out):
    camps = ge.generate_campaigns(ge.generate_advertisers(20), [])
    ge.generate_events(_episodes(), camps)
    downloads = json.loads((out / "downloads.json").read_text())
    impressions = json.loads((out / "impressions.json").read_text())

    ids = [d["download_id"] for d in downloads]
    assert any(d["listener_id"] is None for d in downloads), "null listener_id defect missing"
    assert len(ids) > len(set(ids)), "duplicate download defect missing"

    by_dl = {d["download_id"]: d for d in downloads}
    by_camp = {c["campaign_id"]: c for c in camps}
    assert impressions
    for imp in impressions:
        dl = by_dl[imp["download_id"]]  # every impression points at a real download
        camp = by_camp[imp["campaign_id"]]
        day = datetime.fromisoformat(dl["download_timestamp"]).date()
        assert date.fromisoformat(camp["start_date"]) <= day <= date.fromisoformat(camp["end_date"])
        lag = datetime.fromisoformat(imp["impression_timestamp"]) - datetime.fromisoformat(dl["download_timestamp"])
        assert timedelta(seconds=1) <= lag <= timedelta(seconds=60)
