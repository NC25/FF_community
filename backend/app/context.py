"""League context attached to questions (DESIGN.md section 1: set up your leagues once,
attach context in one click)."""

from .models import Roster


def context_snapshot(roster: Roster) -> dict:
    """A copy of a team's league settings, record and roster right now. Saved with the question,
    so it doesn't change when the roster changes later."""
    league = roster.league
    return {
        "league": {
            "name": league.name,
            "platform": league.platform,
            "season": league.season,
            "scoring_format": league.scoring_format,
            "settings": dict(league.settings or {}),
        },
        "team_name": roster.team_name,
        "record": {"wins": roster.wins, "losses": roster.losses, "ties": roster.ties},
        "roster": [
            {
                "id": rp.player.id,
                "name": rp.player.full_name,
                "position": rp.player.position,
                "team": rp.player.team,
                "slot": rp.slot,
            }
            for rp in sorted(roster.players, key=lambda rp: (rp.slot != "starter", rp.player.position, rp.player.full_name))
        ],
    }
