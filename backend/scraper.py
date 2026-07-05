"""
scraper.py
----------
Phase 1: The Polyglot Harvester.
Run once before starting the server.

From project root:
    uv run python -m backend.scraper
"""

import csv
import base64
import logging
import os
import requests

from backend.database import get_mysql_connection, get_mongo_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger(__name__)

CSV_PATH        = os.path.join(os.path.dirname(__file__), "..", "data", "batch_data.csv")
REQUEST_TIMEOUT = 10


def insert_user_mysql(conn, uid: str, name: str):
    cursor = conn.cursor()
    cursor.execute(
        "INSERT IGNORE INTO users (uid, name, elo_rating, is_online) VALUES (%s, %s, 1200, FALSE)",
        (uid, name)
    )
    conn.commit()
    cursor.close()


def upsert_image_mongo(db, uid: str, image_base64: str):
    db["images"].update_one(
        {"uid": uid},
        {"$set": {"uid": uid, "image": image_base64}},
        upsert=True
    )


def scrape_and_store():
    logger.info("========== Scraper started ==========")
    mysql_conn = get_mysql_connection()
    mongo_db   = get_mongo_db()
    success_count = failure_count = 0

    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            uid         = row["uid"].strip()
            name        = row["name"].strip()
            website_url = row["website_url"].strip().rstrip("/")

            if not website_url.startswith("http"):
                website_url = "https://" + website_url

            image_url = f"{website_url}/images/pfp.jpg"

            try:
                response = requests.get(image_url, timeout=REQUEST_TIMEOUT)
                if response.status_code == 404:
                    raise ValueError(f"HTTP 404 at {image_url}")
                response.raise_for_status()
                if not response.content:
                    raise ValueError("Empty response body")

                insert_user_mysql(mysql_conn, uid, name)
                upsert_image_mongo(mongo_db, uid, base64.b64encode(response.content).decode())

                logger.info(f"[OK]   {uid} | {name}")
                success_count += 1

            except requests.exceptions.Timeout:
                logger.error(f"[FAIL] {uid} | timeout")
                failure_count += 1
            except requests.exceptions.ConnectionError:
                logger.error(f"[FAIL] {uid} | connection error")
                failure_count += 1
            except requests.exceptions.HTTPError as e:
                logger.error(f"[FAIL] {uid} | HTTP error: {e}")
                failure_count += 1
            except ValueError as e:
                logger.error(f"[FAIL] {uid} | {e}")
                failure_count += 1
            except Exception as e:
                logger.error(f"[FAIL] {uid} | unexpected: {e}")
                failure_count += 1

    mysql_conn.close()
    logger.info(f"========== Done — OK: {success_count} | FAIL: {failure_count} ==========")


if __name__ == "__main__":
    scrape_and_store()