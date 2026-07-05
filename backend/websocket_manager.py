"""
websocket_manager.py
--------------------
Phase 3 & 4: All WebSocket state lives here.

In-memory stores (reset on server restart):
  online_users       — set of uids who are logged in and active (any page)
  lobby_connections  — uid → WebSocket (only users on lobby page)
  game_connections   — room_id → {uid: WebSocket}
  rooms              — room_id → GameRoom
  pending_challenges — challenger_uid → target_uid
"""

import json
import uuid
from fastapi import WebSocket
from backend.game_logic import GameRoom

# Source of truth for online status — covers lobby, game, and leaderboard pages.
# Added on login (main.py), removed on logout or all WebSocket disconnects.
online_users:       set[str]             = set()

lobby_connections:  dict[str, WebSocket] = {}
game_connections:   dict[str, dict]      = {}
rooms:              dict[str, GameRoom]  = {}
pending_challenges: dict[str, str]       = {}


# ── Internal helpers ──────────────────────────────────────────

async def _send(ws: WebSocket, data: dict):
    """Send JSON to one WebSocket. Silently swallow errors (stale connections)."""
    try:
        await ws.send_text(json.dumps(data))
    except Exception:
        pass


async def _broadcast_lobby():
    """Send the current online user list (with name + elo) to every lobby connection."""
    conn   = None
    details = {}
    try:
        from backend.database import get_mysql_connection
        uids = list(lobby_connections.keys())
        if uids:
            conn   = get_mysql_connection()
            cursor = conn.cursor(dictionary=True)
            fmt    = ",".join(["%s"] * len(uids))
            cursor.execute(f"SELECT uid, name, elo_rating FROM users WHERE uid IN ({fmt})", uids)
            for row in cursor.fetchall():
                details[row["uid"]] = {"name": row["name"], "elo_rating": row["elo_rating"]}
            cursor.close()
    except Exception:
        pass
    finally:
        if conn:
            conn.close()

    users_detailed = [
        {"uid": uid, "name": details.get(uid, {}).get("name", uid),
         "elo_rating": details.get(uid, {}).get("elo_rating", None)}
        for uid in lobby_connections.keys()
    ]
    msg = {"type": "lobby_update", "users": list(lobby_connections.keys()), "users_detailed": users_detailed}
    for ws in list(lobby_connections.values()):
        await _send(ws, msg)


async def _broadcast_game(room_id: str, data: dict):
    """Send a message to both players in a game room."""
    for ws in list(game_connections.get(room_id, {}).values()):
        await _send(ws, data)


def _room_state(room: GameRoom) -> dict:
    """Serialize a GameRoom into a message dict for the frontend."""
    return {
        "type":     "game_update",
        "board":    room.board,
        "turn":     room.current_turn,
        "status":   room.status,
        "player_x": room.player_x,
        "player_o": room.player_o,
    }


# ── Lobby ─────────────────────────────────────────────────────

async def lobby_connect(uid: str, ws: WebSocket):
    """Called when a user opens lobby.html."""
    await ws.accept()
    lobby_connections[uid] = ws
    online_users.add(uid)
    await _broadcast_lobby()


async def lobby_disconnect(uid: str):
    """
    Called when a user leaves lobby.html.
    Only remove from online_users if they are NOT in an active game —
    otherwise a player navigating to /game would flash as offline.
    """
    lobby_connections.pop(uid, None)

    # Check if they have an active game WebSocket still open
    in_game = any(uid in conns for conns in game_connections.values())
    if not in_game:
        online_users.discard(uid)

    await _broadcast_lobby()


# ── Challenge protocol ────────────────────────────────────────

async def challenge_send(challenger_uid: str, challenger_name: str, target_uid: str):
    """User A clicked on User B — send B a challenge notification."""
    if target_uid not in lobby_connections:
        if challenger_uid in lobby_connections:
            await _send(lobby_connections[challenger_uid], {
                "type":    "error",
                "message": f"{target_uid} is no longer online.",
            })
        return

    pending_challenges[challenger_uid] = target_uid

    await _send(lobby_connections[target_uid], {
        "type":      "challenge",
        "from_uid":  challenger_uid,
        "from_name": challenger_name,
    })


async def challenge_respond(target_uid: str, challenger_uid: str, accepted: bool):
    """User B accepted or declined the challenge."""
    pending_challenges.pop(challenger_uid, None)

    if not accepted:
        if challenger_uid in lobby_connections:
            await _send(lobby_connections[challenger_uid], {
                "type": "challenge_declined",
                "by":   target_uid,
            })
        return

    # Both must still be online
    if challenger_uid not in lobby_connections or target_uid not in lobby_connections:
        return

    # Create isolated game room
    room_id = uuid.uuid4().hex[:8]
    rooms[room_id] = GameRoom(
        room_id=room_id,
        player_x=challenger_uid,
        player_o=target_uid,
    )

    msg = {
        "type":     "challenge_accepted",
        "room_id":  room_id,
        "player_x": challenger_uid,
        "player_o": target_uid,
    }
    await _send(lobby_connections[challenger_uid], msg)
    await _send(lobby_connections[target_uid],    msg)


# ── Game room ─────────────────────────────────────────────────

async def game_connect(room_id: str, uid: str, ws: WebSocket):
    """Called when a player opens game.html."""
    await ws.accept()

    if room_id not in game_connections:
        game_connections[room_id] = {}
    game_connections[room_id][uid] = ws

    # Still online — just on the game page now
    online_users.add(uid)

    # Send current board state immediately on connect
    room = rooms.get(room_id)
    if room:
        await _send(ws, _room_state(room))


async def game_disconnect(room_id: str, uid: str):
    """
    Phase 4: Player disconnects mid-game → forfeit.
    GameRoom.forfeit() handles Elo update + match history recording.
    """
    if room_id in game_connections:
        game_connections[room_id].pop(uid, None)

    # Only mark offline if they also left the lobby
    in_lobby = uid in lobby_connections
    if not in_lobby:
        online_users.discard(uid)

    room = rooms.get(room_id)
    if room and room.status == "ongoing":
        room.forfeit(disconnected_uid=uid)
        await _broadcast_game(room_id, _room_state(room))


async def game_move(room_id: str, uid: str, cell: int):
    """Called when a player sends a move. Server validates — client is never trusted."""
    room = rooms.get(room_id)
    if not room:
        return

    room.make_move(uid, cell)
    await _broadcast_game(room_id, _room_state(room))