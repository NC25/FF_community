"""Loading NFL players from Sleeper (PLAN.md Phase 1). Uses a saved sample, never the live API."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import DataImport, Player
from app.sources import sleeper

pytestmark = pytest.mark.db

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "data" / "sleeper_players_sample.json").read_text())


def test_only_fantasy_players_are_kept(db):
    saved = sleeper.import_players(db, SAMPLE)
    players = {p.id: p for p in db.scalars(select(Player))}
    assert saved == len(players) == 33
    positions = {p.position for p in players.values()}
    assert positions == {"QB", "RB", "WR", "TE", "K", "DEF"}  # no linemen, punters or defenders
    assert all(p.active for p in players.values())  # retired players skipped


def test_same_name_players_are_told_apart(db):
    sleeper.import_players(db, SAMPLE)
    jeffersons = db.scalars(select(Player).where(Player.full_name == "Justin Jefferson")).all()
    assert [p.position for p in jeffersons] == ["WR"]  # the linebacker isn't a fantasy player
    mahomes = db.get(Player, "4046")
    assert (mahomes.full_name, mahomes.team, mahomes.fantasy_positions) == ("Patrick Mahomes", "KC", ["QB"])


def test_team_defenses_get_readable_names(db):
    sleeper.import_players(db, SAMPLE)
    assert db.get(Player, "KC").full_name == "Kansas City Chiefs"


def test_reloading_updates_players_and_marks_missing_ones_inactive(db):
    sleeper.import_players(db, SAMPLE)
    changed = json.loads(json.dumps(SAMPLE))
    changed["4046"]["team"] = "NYJ"  # traded
    changed["4046"]["injury_status"] = "Questionable"
    del changed["9509"]  # dropped out of Sleeper's list
    sleeper.import_players(db, changed)
    assert db.get(Player, "4046").team == "NYJ" and db.get(Player, "4046").injury_status == "Questionable"
    assert db.get(Player, "9509").active is False  # kept for old questions, but inactive


def test_the_live_list_is_fetched_at_most_once_a_day(db, monkeypatch):
    calls = []
    monkeypatch.setattr(sleeper, "fetch_players", lambda: calls.append(1) or SAMPLE)
    db.add(DataImport(name=sleeper.PLAYERS_IMPORT, last_run_at=datetime.now(timezone.utc) - timedelta(hours=3)))
    db.flush()
    assert sleeper.import_players(db) is None and calls == []  # loaded 3 hours ago: skip
    assert sleeper.import_players(db, force=True) == 33 and calls == [1]  # --force reloads

    db.get(DataImport, sleeper.PLAYERS_IMPORT).last_run_at = datetime.now(timezone.utc) - timedelta(hours=25)
    db.flush()
    assert sleeper.import_players(db) == 33 and calls == [1, 1]  # a day later: reload
