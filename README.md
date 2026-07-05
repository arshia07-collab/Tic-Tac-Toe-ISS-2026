ButWhy-Multiplayer Tic-Tac-Toe Arena

We built a full-stack multiplayer web app where you log in with your **face** instead of a password, challenge classmates to Tic-Tac-Toe in real time, and climb a live Elo leaderboard.

Built for CS6.201: Introduction to Software Systems.

---

## What we built

| Phase | What it does |
|-------|-------------|
| 1 — Scraper | Reads a CSV of students, scrapes their profile photos, stores everything in MySQL + MongoDB |
| 2 — Auth | Replaces passwords with facial recognition. Look at the camera, get in. |
| 3 — Arena | Live lobby with WebSockets. Challenge someone, play Tic-Tac-Toe in real time. |
| 4 — Rankings | Elo ratings update after every match. Disconnect mid-game? That's a forfeit. |

---

## What you'll need

- Python 3.11+
- `uv` (package manager)
- MariaDB or MySQL
- MongoDB
- ngrok (only if testing across devices)

---

## Getting it running

### Step 1 — Install dependencies

We use `uv` as our package manager. All dependencies are listed in `pyproject.toml`. Install everything with:

```bash
uv add fastapi "uvicorn[standard]" starlette itsdangerous python-multipart \
       mysql-connector-python pymongo python-dotenv requests \
       face-recognition numpy Pillow
```

Or if you already have a `uv.lock` file in the repo:

```bash
uv sync
```

### Step 2 — Set up your `.env`

Create a `.env` file in the project root and fill in your database credentials:

```bash
touch .env
```

It should contain:

```env
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password_here
MYSQL_DATABASE=arena_db

MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=arena_images

SECRET_KEY=pick-any-random-string
```


### Step 3 — Start your databases

**On WSL / Linux:**
```bash
sudo service mariadb start
sudo service mongod start
```

**On Mac:**
```bash
brew services start mariadb
brew services start mongodb-community
```

### Step 4 — Create the database (first time only)

```bash
# WSL/Linux
sudo mariadb -u root -p

# Mac
mysql -u root -p
```

Then run:
```sql
CREATE DATABASE arena_db;
EXIT;
```

### Step 5 — Create the tables (first time only)

```bash
uv run python -m backend.models
```

### Step 6 — Scrape student data (first time only)

This reads `data/batch_data.csv`, downloads each student's profile photo, and populates both databases. It's fault-tolerant — if one student's photo fails, it logs it and moves on.

```bash
uv run python -m backend.scraper
```

### Step 7 — Start the server

**For local development (single machine):**
```bash
uv run uvicorn backend.main:app --reload --port 8000
```
Open `http://127.0.0.1:8000`.

**When using ngrok (multi-device):**
```bash
uv run uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```
Binding to `0.0.0.0` makes the server listen on all network interfaces, which is required for ngrok to tunnel traffic through to it correctly.

---

## Testing with multiple players

**Same machine:** Open a normal browser window and an incognito window. Each has a separate session cookie, so they're treated as two different users.

**Across devices (ngrok):** ngrok creates a public HTTPS URL that tunnels to your local server. Anyone on any network can use it — no shared WiFi needed.

```bash
# First time only — sign up free at ngrok.com and grab your token
ngrok config add-authtoken YOUR_TOKEN_HERE

# Then in a second terminal while your server is already running:
ngrok http 8000
```

ngrok will print something like:
```
Forwarding  https://a1b2c3d4.ngrok-free.app -> http://localhost:8000
```

Share that URL with your teammates. It works for both the website and WebSockets — our frontend automatically switches to `wss://` when the page is served over HTTPS, so the real-time lobby and game both work through the tunnel without any extra config.

> The URL changes every time you restart ngrok on the free plan. Just reshare it each session.

---

## Database schemas

### MySQL — `arena_db`

**`users`** — one row per student

| Column | Type | Default |
|--------|------|---------|
| uid | VARCHAR(50) | PRIMARY KEY |
| name | VARCHAR(100) | — |
| elo_rating | INT | 1200 |
| is_online | BOOLEAN | FALSE |

**`match_history`** — one row per completed game

| Column | Type | Notes |
|--------|------|-------|
| id | INT AUTO_INCREMENT | PRIMARY KEY |
| room_id | VARCHAR(32) | Random 8-char ID |
| player_x / player_o | VARCHAR(50) | Foreign keys → users.uid |
| winner | VARCHAR(50) | NULL if draw |
| result | ENUM | `win`, `draw`, or `forfeit` |
| elo_x/o_before/after | INT | Ratings snapshot before and after |
| played_at | DATETIME | Auto-set |

### MongoDB — `arena_images`

One document per student:
```json
{ "uid": "202510114X", "image": "<base64 encoded JPEG>" }
```

We used upsert when writing to Mongo, so the scraper is safe to run multiple times without creating duplicates.

---

## A few things worth mentioning:

- **We used MariaDB instead of MySQL atleast in Fedora Linux** It's a fully compatible drop-in — same syntax, same driver (`mysql-connector-python`), same everything.
- **Game state lives on the server, not the client.** The board is never updated client-side. Every move is sent to the server, validated, and broadcast back to both players. This is how we satisfy the anti-cheat requirement.
- **Restarting the server resets all online status.** In-memory state (lobby connections, active games, online users) is wiped on restart. We handle this by automatically clearing all `is_online` flags in MySQL at startup so nothing is left in a broken state.
