"""
models.py
---------
Creates MySQL tables. Run once before the scraper.

From project root:
    uv run python -m backend.models
"""

from backend.database import get_mysql_connection

CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    uid        VARCHAR(50)  PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    elo_rating INT          NOT NULL DEFAULT 1200,
    is_online  BOOLEAN      NOT NULL DEFAULT FALSE
);
"""

# Phase 4: match history for audit trail + future stats
CREATE_MATCH_HISTORY_TABLE = """
CREATE TABLE IF NOT EXISTS match_history (
    id           INT          AUTO_INCREMENT PRIMARY KEY,
    room_id      VARCHAR(32)  NOT NULL,
    player_x     VARCHAR(50)  NOT NULL,
    player_o     VARCHAR(50)  NOT NULL,
    winner       VARCHAR(50),          -- NULL = draw
    result       ENUM('win','draw','forfeit') NOT NULL,
    elo_x_before INT          NOT NULL,
    elo_o_before INT          NOT NULL,
    elo_x_after  INT          NOT NULL,
    elo_o_after  INT          NOT NULL,
    played_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (player_x) REFERENCES users(uid),
    FOREIGN KEY (player_o) REFERENCES users(uid)
);
"""


def initialise_database():
    conn   = get_mysql_connection()
    cursor = conn.cursor()
    cursor.execute(CREATE_USERS_TABLE)
    cursor.execute(CREATE_MATCH_HISTORY_TABLE)
    conn.commit()
    cursor.close()
    conn.close()
    print("[models.py] MySQL tables initialised successfully.")


if __name__ == "__main__":
    initialise_database()