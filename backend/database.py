"""
database.py
-----------
Opens and exports connections to both databases.
All other backend files import `mysql_conn` and `mongo_db` from here.
"""

import os
from dotenv import load_dotenv
import mysql.connector
from pymongo import MongoClient

load_dotenv()
# ──────────────────────────────────────────────
# MySQL config 
# ──────────────────────────────────────────────
MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST"),
    "port": int(os.getenv("MYSQL_PORT")),
    "user": os.getenv("MYSQL_USER"),
    "password": os.getenv("MYSQL_PASSWORD"),
    "database": os.getenv("MYSQL_DATABASE"),
}

# ──────────────────────────────────────────────
# MongoDB config
# ──────────────────────────────────────────────
MONGO_URI = "mongodb://localhost:27017"
MONGO_DB_NAME = "arena_images" 


def get_mysql_connection():
    """
    Returns a fresh MySQL connection.
    Call this wherever you need to run a query.
    Always close the connection after use (or use a context manager).
    """
    conn = mysql.connector.connect(**MYSQL_CONFIG)
    return conn


def get_mongo_db():
    """
    Returns the MongoDB database object.
    Access collections via:  db = get_mongo_db()
                             db["images"].find_one(...)
    """
    client = MongoClient(MONGO_URI)
    return client[MONGO_DB_NAME]