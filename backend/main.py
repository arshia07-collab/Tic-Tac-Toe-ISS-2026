"""
main.py
-------
FastAPI entry point.

Run from project root (hackstreet/):
  uv run uvicorn backend.main:app --reload --port 8000
"""

import os
import asyncio
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv

from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel

from backend.auth import attempt_login, set_user_online, fetch_all_profile_images
from facial_recognition_module import build_encodings_cache
from backend.database import get_mysql_connection
import backend.websocket_manager as wsm

load_dotenv()

app = FastAPI()

app.add_middleware(SessionMiddleware,
                   secret_key=os.getenv("SECRET_KEY", "dev-secret-change-in-production"))

app.add_middleware(CORSMiddleware,
                   allow_origins=["*"],
                   allow_credentials=True,
                   allow_methods=["*"],
                   allow_headers=["*"])

app.mount("/static", StaticFiles(directory="frontend"), name="static")

# Module-level cache — built once at startup, reused on every login
_encodings_cache: dict = {}


# ── Startup ───────────────────────────────────────────────────

def _build_cache_sync():
    """
    Runs all blocking startup work in a background thread so it
    doesn't block the async event loop.
    """
    # Reset stale online flags from previous run
    conn   = get_mysql_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET is_online = FALSE")
    conn.commit()
    cursor.close()
    conn.close()

    # Fetch images and build encodings cache
    db_images = fetch_all_profile_images()
    print(f"Fetched {len(db_images)} images from MongoDB")
    try:
        cache = build_encodings_cache(db_images)
    except Exception as e:
        print(f"ERROR building encodings cache: {e}")
        cache = {}
    return cache


@app.on_event("startup")
async def startup():
    """
    On every server start, runs _build_cache_sync() in a thread pool
    so the blocking DB + face encoding work doesn't stall uvicorn startup.
    """
    global _encodings_cache
    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor() as pool:
        _encodings_cache = await loop.run_in_executor(pool, _build_cache_sync)
    print(f"Startup complete. Cache has {len(_encodings_cache)} encodings.")


# ── Schemas ───────────────────────────────────────────────────

class LoginRequest(BaseModel):
    image: str


# ── HTML pages ────────────────────────────────────────────────

@app.get("/")
async def serve_login():
    return FileResponse("frontend/index.html")

@app.get("/lobby")
async def serve_lobby():
    return FileResponse("frontend/lobby.html")

@app.get("/game")
async def serve_game():
    return FileResponse("frontend/game.html")

@app.get("/leaderboard")
async def serve_leaderboard():
    return FileResponse("frontend/leaderboard.html")


# ── Auth (Phase 2) ────────────────────────────────────────────

@app.post("/login")
async def login(payload: LoginRequest, request: Request):
    result = attempt_login(payload.image, _encodings_cache)  # ✅ correct now

    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["reason"])

    request.session["uid"]  = result["uid"]
    request.session["name"] = result["name"]

    set_user_online(result["uid"], online=True)
    wsm.online_users.add(result["uid"])

    return JSONResponse({
        "uid":        result["uid"],
        "name":       result["name"],
        "elo_rating": result["elo_rating"],
    })


@app.post("/logout")
async def logout(request: Request):
    uid = request.session.get("uid")
    if uid:
        set_user_online(uid, online=False)
        wsm.online_users.discard(uid)
        request.session.clear()
    return JSONResponse({"message": "Logged out."})


@app.get("/me")
async def me(request: Request):
    uid = request.session.get("uid")
    if not uid:
        raise HTTPException(status_code=401, detail="Not logged in.")
    return JSONResponse({"uid": uid, "name": request.session.get("name")})


# ── Leaderboard API (Phase 4) ─────────────────────────────────

@app.get("/api/leaderboard")
async def leaderboard_data(request: Request):
    uid = request.session.get("uid")
    if not uid:
        raise HTTPException(status_code=401, detail="Not logged in.")

    conn   = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT uid, name, elo_rating FROM users ORDER BY elo_rating DESC"
        )
        players = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    for p in players:
        p["is_online"] = p["uid"] in wsm.online_users

    return JSONResponse({"players": players, "self_uid": uid})


# ── WebSocket: Lobby (Phase 3) ────────────────────────────────

@app.websocket("/ws/lobby/{uid}")
async def lobby_ws(websocket: WebSocket, uid: str):
    await wsm.lobby_connect(uid, websocket)
    try:
        while True:
            data = await websocket.receive_json()

            if data.get("type") == "challenge":
                await wsm.challenge_send(
                    challenger_uid=uid,
                    challenger_name=data.get("challenger_name", uid),
                    target_uid=data["target_uid"],
                )

            elif data.get("type") == "challenge_response":
                await wsm.challenge_respond(
                    target_uid=uid,
                    challenger_uid=data["challenger_uid"],
                    accepted=data["accepted"],
                )

    except WebSocketDisconnect:
        await wsm.lobby_disconnect(uid)
        set_user_online(uid, online=False)


# ── WebSocket: Game (Phase 3 & 4) ────────────────────────────

@app.websocket("/ws/game/{room_id}/{uid}")
async def game_ws(websocket: WebSocket, room_id: str, uid: str):
    await wsm.game_connect(room_id, uid, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "move":
                await wsm.game_move(room_id, uid, int(data["cell"]))

    except WebSocketDisconnect:
        await wsm.game_disconnect(room_id, uid)