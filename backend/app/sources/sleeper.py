"""Sleeper's public API (https://docs.sleeper.com). Read-only, no key needed.

Sleeper's rules we follow (DESIGN.md "Sleeper integration"):
- The full player list (~15 MB) is fetched at most once a day; we keep our own copy.
- Stay well under 1000 calls per minute.
- Free for non-commercial use only.

    python -m app.sources.sleeper players          # refresh players (skips if done in the last 24h)
    python -m app.sources.sleeper players --force  # refresh anyway
"""

import argparse
import logging
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models import DataImport, Player

log = logging.getLogger("sleeper")

BASE_URL = "https://api.sleeper.app/v1"
USER_AGENT = "FF_community/0.1"
FANTASY_POSITIONS = {"QB", "RB", "WR", "TE", "K", "DEF"}
PLAYERS_IMPORT = "sleeper_players"
PLAYERS_MIN_INTERVAL = timedelta(hours=24)


def fetch_players() -> dict:
    with httpx.Client(base_url=BASE_URL, headers={"User-Agent": USER_AGENT}, timeout=60) as client:
        r = client.get("/players/nfl")
        r.raise_for_status()
        return r.json()


def to_player_row(pid: str, p: dict) -> dict | None:
    """One Sleeper entry -> a players row, or None if fantasy leagues don't use it."""
    positions = [x for x in (p.get("fantasy_positions") or []) if x in FANTASY_POSITIONS]
    if not positions or not p.get("active"):
        return None
    if p.get("position") == "DEF":
        name = f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()  # "Kansas City Chiefs"
    else:
        name = p.get("full_name") or f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()
    if not name:
        return None
    return {
        "id": pid,
        "full_name": name[:100],
        "position": p.get("position") or positions[0],
        "fantasy_positions": positions,
        "team": p.get("team"),
        "number": p.get("number"),
        "status": p.get("status"),
        "injury_status": p.get("injury_status"),
        "active": True,
    }


def import_players(db: Session, data: dict | None = None, force: bool = False) -> int | None:
    """Upsert fantasy-relevant players. Returns how many were saved, or None if skipped
    because the list was already loaded in the last 24 hours (Sleeper asks for at most daily)."""
    now = datetime.now(timezone.utc)
    last = db.get(DataImport, PLAYERS_IMPORT)
    if data is None and not force and last and now - last.last_run_at < PLAYERS_MIN_INTERVAL:
        log.info("players already loaded at %s; skipping (use --force to reload)", last.last_run_at)
        return None
    if data is None:
        data = fetch_players()

    rows = [r for pid, p in data.items() if (r := to_player_row(pid, p))]
    seen = {r["id"] for r in rows}
    for start in range(0, len(rows), 1000):
        stmt = insert(Player).values(rows[start : start + 1000])
        stmt = stmt.on_conflict_do_update(
            index_elements=[Player.id],
            set_={c: stmt.excluded[c] for c in rows[0] if c != "id"} | {"updated_at": now},
        )
        db.execute(stmt)
    # Players who dropped out of the list (retired, released from the fantasy pool) are kept, since old
    # questions and rosters refer to them, but marked inactive.
    for player in db.scalars(select(Player).where(Player.active.is_(True), Player.id.not_in(seen))):
        player.active = False

    if last:
        last.last_run_at, last.rows = now, len(rows)
    else:
        db.add(DataImport(name=PLAYERS_IMPORT, last_run_at=now, rows=len(rows)))
    db.commit()
    log.info("saved %d players", len(rows))
    return len(rows)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["players"])
    ap.add_argument("--force", action="store_true", help="reload even if loaded in the last 24 hours")
    a = ap.parse_args()
    from ..db import SessionLocal

    with SessionLocal() as db:
        import_players(db, force=a.force)


if __name__ == "__main__":
    main()
