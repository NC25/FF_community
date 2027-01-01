"""Fill the local development database with fake users, leagues, questions and answers.

    python -m app.seed            # add sample data (players come from the small bundled sample
                                  # if you haven't loaded Sleeper's list yet)
    python -m app.seed --reset    # delete all users/leagues/posts first, then add sample data

Only runs against a database on this computer, so it can never touch a real one.
"""

import argparse
import json
import logging
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from .context import context_snapshot
from .models import (
    Answer,
    Comment,
    League,
    LeagueTransaction,
    LinkedAccount,
    Player,
    Question,
    QuestionPlayer,
    Roster,
    RosterPlayer,
    ScreenshotImport,
    User,
    Vote,
)
from .sources.sleeper import import_players

log = logging.getLogger("seed")

SAMPLE_PLAYERS = Path(__file__).resolve().parent.parent / "data" / "sleeper_players_sample.json"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", None}

USERS = ["waiver_wire_wizard", "ppr_prophet", "dynasty_dan", "bench_boss", "sunday_scaries"]

LEAGUES = [
    {
        "name": "Office League",
        "scoring_format": "ppr",
        "settings": {"teams": 12, "roster_slots": ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "K", "DEF"]},
        "rosters": {
            "waiver_wire_wizard": (
                "Waiver Wire Wizards",
                (7, 6),
                ["Patrick Mahomes", "Bijan Robinson", "Derrick Henry", "Ja'Marr Chase", "Puka Nacua", "Trey McBride",
                 "Brandon Aubrey", "Chiefs"],
                ["Jayden Daniels", "Ashton Jeanty", "Garrett Wilson"],
            ),
            "ppr_prophet": (
                "Prophets of PPR",
                (9, 4),
                ["Josh Allen", "Jahmyr Gibbs", "Saquon Barkley", "Justin Jefferson", "CeeDee Lamb", "Brock Bowers",
                 "Cameron Dicker", "Eagles"],
                ["Drake Maye", "Malik Nabers"],
            ),
        },
    },
    {
        "name": "Dynasty Degenerates",
        "scoring_format": "half_ppr",
        "settings": {"teams": 10, "superflex": True, "dynasty": True},
        "rosters": {
            "dynasty_dan": (
                "Dan's Dynasty",
                (10, 3),
                ["Lamar Jackson", "Joe Burrow", "Christian McCaffrey", "De'Von Achane", "Amon-Ra St. Brown",
                 "Jaxon Smith-Njigba", "Sam LaPorta"],
                ["Tetairoa McMillan"],
            ),
            "bench_boss": (
                "Bench Boss",
                (5, 8),
                ["Jalen Hurts", "Brock Purdy", "Saquon Barkley", "Bijan Robinson", "Malik Nabers", "Travis Kelce"],
                ["Garrett Wilson"],
            ),
        },
    },
]


def _player(db: Session, name: str) -> Player | None:
    """Find a fantasy player by exact name. Same-name players (there are two Justin Jeffersons)
    are narrowed to the one fantasy leagues use."""
    rows = db.scalars(select(Player).where(func.lower(Player.full_name) == name.lower(), Player.active.is_(True))).all()
    if len(rows) != 1:
        rows = [p for p in rows if p.position in {"QB", "RB", "WR", "TE", "K", "DEF"}]
    if len(rows) != 1:
        log.warning("skipping %s: %s matching players", name, len(rows) or "no")
        return None
    return rows[0]


def _by_team_name(db: Session, team_word: str) -> Player | None:
    return db.scalars(select(Player).where(Player.position == "DEF", Player.full_name.ilike(f"% {team_word}"))).first()


def reset(db: Session) -> None:
    """Delete users, leagues and posts. Players are kept (they come from Sleeper)."""
    for model in (Vote, Comment, Answer, QuestionPlayer, Question, LeagueTransaction, ScreenshotImport,
                  RosterPlayer, Roster, League, LinkedAccount, User):
        db.execute(delete(model))
    db.flush()


def seed(db: Session) -> dict:
    if not db.scalar(select(func.count()).select_from(Player)):
        import_players(db, json.loads(SAMPLE_PLAYERS.read_text()))

    users = {}
    for name in USERS:
        user = db.scalar(select(User).where(User.username == name))
        if user is None:
            user = User(username=name, email=f"{name}@example.com")
            db.add(user)
        users[name] = user
    db.flush()

    rosters = {}
    for spec in LEAGUES:
        league = League(platform="manual", season=2026, name=spec["name"], scoring_format=spec["scoring_format"],
                        settings=spec["settings"], created_by_user_id=users[next(iter(spec["rosters"]))].id)
        db.add(league)
        for owner, (team_name, (wins, losses), starters, bench) in spec["rosters"].items():
            roster = Roster(league=league, user_id=users[owner].id, team_name=team_name, wins=wins, losses=losses)
            db.add(roster)
            for slot, names in (("starter", starters), ("bench", bench)):
                for name in names:
                    p = _player(db, name) if name not in {"Chiefs", "Eagles", "49ers"} else _by_team_name(db, name)
                    if p and all(rp.player_id != p.id for rp in roster.players):
                        roster.players.append(RosterPlayer(player=p, player_id=p.id, slot=slot))
            rosters[owner] = roster
    db.flush()

    def ask(author, title, body, tags, players, roster=None):
        q = Question(author_id=users[author].id, title=title, body=body, tags=tags,
                     league_id=roster.league_id if roster else None,
                     context_snapshot=context_snapshot(roster) if roster else None)
        for name in players:
            if p := _player(db, name):
                q.players.append(QuestionPlayer(player_id=p.id))
        db.add(q)
        db.flush()
        return q

    def answer(q, author, body, best=False):
        a = Answer(question_id=q.id, author_id=users[author].id, body=body, is_best=best)
        db.add(a)
        q.answer_count += 1
        if best:
            q.status = "answered"
        db.flush()
        return a

    def vote(voter, target, value=1):
        kind = "question" if isinstance(target, Question) else "answer"
        db.add(Vote(user_id=users[voter].id, target_type=kind, target_id=target.id, value=value))
        target.score += value
        if kind == "answer" and value > 0:
            db.get(User, target.author_id).reputation += 10

    q1 = ask("waiver_wire_wizard", "Start Derrick Henry or Garrett Wilson in my FLEX?",
             "Full PPR. Henry has a tough run defense this week, Wilson's QB situation is shaky. Who goes in the FLEX?",
             ["start-sit"], ["Derrick Henry", "Garrett Wilson"], rosters["waiver_wire_wizard"])
    a1 = answer(q1, "ppr_prophet", "Wilson in full PPR. Volume floor beats a tough matchup for Henry.", best=True)
    answer(q1, "bench_boss", "Henry. Touchdown upside is still there even in a bad matchup.")
    vote("ppr_prophet", q1)
    vote("waiver_wire_wizard", a1)
    vote("sunday_scaries", a1)

    q2 = ask("dynasty_dan", "Trade offer: my Joe Burrow for his Jalen Hurts + a 2027 1st?",
             "Superflex dynasty, I'm 10-3 and contending. Do I take it?",
             ["trade", "dynasty", "superflex"], ["Joe Burrow", "Jalen Hurts"], rosters["dynasty_dan"])
    a2 = answer(q2, "bench_boss", "If you're contending, Hurts' rushing floor plus a 1st is a win now and later.")
    db.add(Comment(answer_id=a2.id, author_id=users["dynasty_dan"].id, body="Good point about the rushing floor."))
    vote("dynasty_dan", a2)

    ask("bench_boss", "Superflex: start Jalen Hurts and Brock Purdy, or bench one for Garrett Wilson?",
        "Half PPR, 5-8 and need a win for the playoff push.", ["start-sit", "superflex"],
        ["Jalen Hurts", "Brock Purdy", "Garrett Wilson"], rosters["bench_boss"])
    ask("sunday_scaries", "Is Travis Kelce still a must-start TE?",
        "No league attached, just curious what people think.", ["start-sit", "te"], ["Travis Kelce"])
    db.commit()

    counts = {m.__tablename__: db.scalar(select(func.count()).select_from(m))
              for m in (User, Player, League, Roster, RosterPlayer, Question, Answer, Comment, Vote)}
    log.info("seeded: %s", counts)
    return counts


def _check_local(db: Session) -> None:
    host = make_url(str(db.get_bind().url)).host
    if host not in LOCAL_HOSTS:
        raise SystemExit(f"Refusing to seed a database on {host!r}: seed only runs against a local database.")


def main():
    logging.basicConfig(level=logging.INFO, format="%(name)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reset", action="store_true", help="delete users, leagues and posts first")
    a = ap.parse_args()
    from .db import SessionLocal

    with SessionLocal() as db:
        _check_local(db)
        if a.reset:
            reset(db)
        seed(db)


if __name__ == "__main__":
    main()
