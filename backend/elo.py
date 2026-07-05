"""
elo.py
------
Phase 4: Elo Rating System.

Standalone module — no database calls here.
Import compute_elo() wherever ratings need updating.

Formula (standard Elo):
  E = 1 / (1 + 10^((R_opponent - R_player) / 400))
  R_new = R_old + K * (S - E)

  K = 32
  S = 1.0  (win)  |  0.5  (draw)  |  0.0  (loss)

IMPORTANT: Always pass ratings from the START of the match.
           Do not feed an already-updated value for the second player.
"""

K = 32


def _expected(rating_player: int, rating_opponent: int) -> float:
    """Expected win probability for `rating_player` against `rating_opponent`."""
    return 1 / (1 + 10 ** ((rating_opponent - rating_player) / 400))


def compute_elo(
    rating_x: int,
    rating_o: int,
    winner: str | None,   # "X", "O", or None for draw
) -> tuple[int, int]:
    """
    Compute new Elo ratings for both players.

    Args:
        rating_x:  Player X's rating at the START of the match.
        rating_o:  Player O's rating at the START of the match.
        winner:    "X" if X won, "O" if O won, None if draw.

    Returns:
        (new_rating_x, new_rating_o)
    """
    e_x = _expected(rating_x, rating_o)
    e_o = _expected(rating_o, rating_x)

    if winner is None:          # draw
        s_x, s_o = 0.5, 0.5
    elif winner == "X":         # X wins
        s_x, s_o = 1.0, 0.0
    else:                       # O wins
        s_x, s_o = 0.0, 1.0

    new_x = round(rating_x + K * (s_x - e_x))
    new_o = round(rating_o + K * (s_o - e_o))

    return new_x, new_o