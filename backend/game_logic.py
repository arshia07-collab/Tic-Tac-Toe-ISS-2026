"""
game_logic.py
-------------
Phase 3 & 4: Authoritative server-side game state.
Clients never modify the board — only the server does.

Board layout (flat list, index 0-8):
  0 | 1 | 2
  3 | 4 | 5
  6 | 7 | 8

Each cell: None, "X", or "O"
"""

from backend.database import get_mysql_connection
from backend.elo import compute_elo

WIN_PATTERNS = [
    [0, 1, 2], [3, 4, 5], [6, 7, 8],
    [0, 3, 6], [1, 4, 7], [2, 5, 8],
    [0, 4, 8], [2, 4, 6],
]


class GameRoom:
    def __init__(self, room_id: str, player_x: str, player_o: str):
        self.room_id      = room_id
        self.player_x     = player_x
        self.player_o     = player_o
        self.board        = [None] * 9
        self.current_turn = player_x
        self.status       = "ongoing"
        self.elo_at_start = self._fetch_elos()

    def _fetch_elos(self) -> dict:
        conn   = get_mysql_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT uid, elo_rating FROM users WHERE uid IN (%s, %s)",
                (self.player_x, self.player_o)
            )
            return {row["uid"]: row["elo_rating"] for row in cursor.fetchall()}
        finally:
            cursor.close()
            conn.close()

    def make_move(self, uid: str, cell: int) -> tuple:
        if self.status != "ongoing":
            return False, "Game already over."
        if uid != self.current_turn:
            return False, "Not your turn."
        if not (0 <= cell <= 8):
            return False, "Invalid cell index."
        if self.board[cell] is not None:
            return False, "Cell already taken."

        mark             = "X" if uid == self.player_x else "O"
        self.board[cell] = mark

        if self._has_won(mark):
            self.status = f"win:{uid}"
            self._finalise(winner_uid=uid, result="win")
            return True, f"{uid} wins!"

        if all(c is not None for c in self.board):
            self.status = "draw"
            self._finalise(winner_uid=None, result="draw")
            return True, "Draw!"

        self.current_turn = (
            self.player_o if uid == self.player_x else self.player_x
        )
        return True, "OK"

    def forfeit(self, disconnected_uid: str):
        """Called by websocket_manager when a player disconnects mid-game."""
        if self.status != "ongoing":
            return
        winner_uid  = self.player_o if disconnected_uid == self.player_x else self.player_x
        self.status = f"forfeit:{winner_uid}"
        self._finalise(winner_uid=winner_uid, result="forfeit")

    def _has_won(self, mark: str) -> bool:
        return any(all(self.board[i] == mark for i in p) for p in WIN_PATTERNS)

    def _finalise(self, winner_uid: str | None, result: str):
        """
        Update Elo ratings for both players and record match history.
        Uses ratings captured at the START of the match (self.elo_at_start)
        so neither player's calculation is polluted by the other's update.
        """
        r_x = self.elo_at_start.get(self.player_x, 1200)
        r_o = self.elo_at_start.get(self.player_o, 1200)

        # Determine winner mark for elo.py ("X", "O", or None)
        if winner_uid is None:
            winner_mark = None
        elif winner_uid == self.player_x:
            winner_mark = "X"
        else:
            winner_mark = "O"

        new_x, new_o = compute_elo(r_x, r_o, winner_mark)

        conn   = get_mysql_connection()
        cursor = conn.cursor()
        try:
            # Update ratings
            cursor.execute(
                "UPDATE users SET elo_rating=%s WHERE uid=%s",
                (new_x, self.player_x)
            )
            cursor.execute(
                "UPDATE users SET elo_rating=%s WHERE uid=%s",
                (new_o, self.player_o)
            )

            # Record match history (Phase 4)
            cursor.execute(
                """
                INSERT INTO match_history
                    (room_id, player_x, player_o, winner, result,
                     elo_x_before, elo_o_before, elo_x_after, elo_o_after)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    self.room_id,
                    self.player_x,
                    self.player_o,
                    winner_uid,
                    result,
                    r_x, r_o,
                    new_x, new_o,
                )
            )
            conn.commit()
        finally:
            cursor.close()
            conn.close()