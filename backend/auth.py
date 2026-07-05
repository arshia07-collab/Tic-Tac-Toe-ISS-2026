"""
auth.py
-------
Phase 2: Biometric Authentication Gateway.

Responsibilities:
  - Receive webcam image from frontend
  - Fetch all profile images from MongoDB  (collection: "images", field: "image")
  - Build an encodings cache via build_encodings_cache() from facial_recognition_module
  - Call find_closest_match() with the precomputed cache
  - Cross-reference matched uid with MySQL
  - Set is_online = TRUE and establish session
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'utils'))

from facial_recognition_module import build_encodings_cache, find_closest_match
from backend.database import get_mysql_connection, get_mongo_db


# ──────────────────────────────────────────────
# Image fetching from MongoDB
# ──────────────────────────────────────────────

def fetch_all_profile_images() -> dict:
    """
    Fetches all stored profile images from MongoDB.

    scraper.py stores docs as: { uid: "...", image: "<base64 string>" }
    in the "images" collection — this reads from exactly that same collection.

    Returns { uid: base64_string } — passed to build_encodings_cache().
    """
    db = get_mongo_db()

    images = {}
    for doc in db["images"].find({}, {"uid": 1, "image": 1, "_id": 0}):
        images[doc["uid"]] = doc["image"]

    return images


# ──────────────────────────────────────────────
# Encodings cache
# ──────────────────────────────────────────────

# Module-level cache: built once per server process (or rebuilt on demand).
# Stores { uid: 128-d face encoding } — avoids re-encoding DB images on
# every login attempt, which was the bottleneck in the old approach.
_encodings_cache: dict = {}


def _get_encodings_cache(rebuild: bool = False) -> dict:
    """
    Returns the module-level encodings cache, building it if necessary.

    Args:
        rebuild: Force a full rebuild from MongoDB even if the cache is
                 already populated.  Pass True when the scraper may have
                 added new users since the last login.
    """
    global _encodings_cache
    if rebuild or not _encodings_cache:
        db_images = fetch_all_profile_images()
        _encodings_cache = build_encodings_cache(db_images)
    return _encodings_cache


# ──────────────────────────────────────────────
# MySQL helpers
# ──────────────────────────────────────────────

def get_user_by_uid(uid: str) -> dict | None:
    """
    Looks up a user in MySQL by uid.
    Returns a dict with user data, or None if not found.
    """
    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT uid, name, elo_rating, is_online FROM users WHERE uid = %s",
            (uid,)
        )
        return cursor.fetchone()
    finally:
        cursor.close()
        conn.close()


def set_user_online(uid: str, online: bool = True):
    """
    Sets is_online flag in MySQL for the given uid.
    Called with online=True on login, online=False on logout/disconnect.
    """
    conn = get_mysql_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE users SET is_online = %s WHERE uid = %s",
            (online, uid)
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


# ──────────────────────────────────────────────
# Core login function — called by main.py
# ──────────────────────────────────────────────
def attempt_login(login_image_data: str, cache: dict) -> dict:
    """
    Fast login pipeline using precomputed cache.
    """

    if not cache:
        return {"success": False, "reason": "No profile images found. Has the scraper been run?"}

    # Strip base64 prefix if present
    if login_image_data.startswith("data:"):
        login_image_data = login_image_data.split(",", 1)[1]

    # 🔥 Use prebuilt cache (FAST)
    matched_uid = find_closest_match(login_image_data, cache)

    if matched_uid is None:
        return {"success": False, "reason": "Face not recognised. Please try again."}

    # Check MySQL
    user = get_user_by_uid(matched_uid)

    if user is None:
        return {"success": False, "reason": "Matched face but no user record found in MySQL."}

    # Mark online
    set_user_online(matched_uid, online=True)

    return {
        "success":    True,
        "uid":        user["uid"],
        "name":       user["name"],
        "elo_rating": user["elo_rating"],
    }
