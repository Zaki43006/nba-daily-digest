"""
game_score.py - Ranks the night's best performances using Game Score.

Game Score was created by John Hollinger. It squeezes a whole box score
into one number, so you can compare players with different kinds of games.
Roughly: 10 is an average game, 20+ is very good, 30+ is a big night,
40+ is rare.

Formula:
    PTS + 0.4*FGM - 0.7*FGA - 0.4*(FTA - FTM) + 0.7*OREB + 0.3*DREB
    + STL + 0.7*AST + 0.7*BLK - 0.4*PF - TOV

Missed shots (FGA without FGM) and turnovers pull the score down,
so a player who scores 30 on 30 shots won't beat an efficient 28.
"""


def calculate_game_score(player: dict) -> float:
    """Calculate Game Score for one player's stat line."""
    p = player
    missed_free_throws = p["fta"] - p["ftm"]
    return (
        p["pts"]
        + 0.4 * p["fgm"]
        - 0.7 * p["fga"]
        - 0.4 * missed_free_throws
        + 0.7 * p["oreb"]
        + 0.3 * p["dreb"]
        + p["stl"]
        + 0.7 * p["ast"]
        + 0.7 * p["blk"]
        - 0.4 * p["pf"]
        - p["tov"]
    )


def rank_performances(players: list[dict], top_n: int = 5) -> list[dict]:
    """Return the top_n players by Game Score, best first.

    Each returned player dict gets a new "game_score" key.
    """
    scored = []
    for player in players:
        with_score = dict(player)  # copy, so we don't change the original
        with_score["game_score"] = calculate_game_score(player)
        scored.append(with_score)

    # sorted() uses the key function to decide the order;
    # reverse=True puts the highest score first
    scored = sorted(scored, key=lambda p: p["game_score"], reverse=True)
    return scored[:top_n]
