import os
import sqlite3
import time
from functools import wraps

from flask import Flask, request, jsonify, g
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity
)
from werkzeug.security import generate_password_hash, check_password_hash

APP_NAME = "FF LEVEL UP API"
DB_PATH = os.getenv("DATABASE_PATH", "ff_level_up.db")
JWT_SECRET = os.getenv("JWT_SECRET_KEY")
if not JWT_SECRET:
    raise RuntimeError("Set JWT_SECRET_KEY to a long random secret before starting.")

app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = JWT_SECRET
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = 60 * 60 * 12
CORS(app, resources={r"/api/*": {"origins": os.getenv("CORS_ORIGINS", "*")}})
jwt = JWTManager(app)


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        created_at INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS player_profiles (
        user_id INTEGER PRIMARY KEY,
        player_uid TEXT NOT NULL DEFAULT '',
        current_level INTEGER,
        total_xp INTEGER,
        updated_at INTEGER NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        CHECK(current_level IS NULL OR current_level >= 1),
        CHECK(total_xp IS NULL OR total_xp >= 0)
    );

    CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        started_at INTEGER NOT NULL,
        ended_at INTEGER,
        duration_seconds INTEGER,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE INDEX IF NOT EXISTS idx_sessions_user_started
    ON sessions(user_id, started_at DESC);
    """)
    connection.commit()
    connection.close()


def error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def current_user_id():
    return int(get_jwt_identity())


@app.get("/")
def health():
    return jsonify({
        "ok": True,
        "service": APP_NAME,
        "status": "running",
        "scope": "account, profile and session tracking"
    })


@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if len(email) > 254 or "@" not in email:
        return error("Enter a valid email address.")
    if len(password) < 8 or len(password) > 128:
        return error("Password must be 8 to 128 characters.")

    now = int(time.time())
    try:
        connection = db()
        cursor = connection.execute(
            "INSERT INTO users(email, password_hash, created_at) VALUES (?, ?, ?)",
            (email, generate_password_hash(password), now)
        )
        user_id = cursor.lastrowid
        connection.execute(
            "INSERT INTO player_profiles(user_id, updated_at) VALUES (?, ?)",
            (user_id, now)
        )
        connection.commit()
    except sqlite3.IntegrityError:
        return error("An account with this email already exists.", 409)

    token = create_access_token(identity=str(user_id))
    return jsonify({"ok": True, "access_token": token, "user_id": user_id}), 201


@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    user = db().execute(
        "SELECT id, password_hash FROM users WHERE email = ?", (email,)
    ).fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        return error("Email or password is incorrect.", 401)

    token = create_access_token(identity=str(user["id"]))
    return jsonify({"ok": True, "access_token": token, "user_id": user["id"]})


@app.get("/api/me")
@jwt_required()
def me():
    user_id = current_user_id()
    user = db().execute(
        "SELECT id, email, created_at FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if not user:
        return error("Account not found.", 404)
    return jsonify({"ok": True, "user": dict(user)})


@app.get("/api/profile")
@jwt_required()
def get_profile():
    row = db().execute(
        "SELECT player_uid, current_level, total_xp, updated_at "
        "FROM player_profiles WHERE user_id = ?", (current_user_id(),)
    ).fetchone()
    return jsonify({"ok": True, "profile": dict(row) if row else None})


@app.put("/api/profile")
@jwt_required()
def update_profile():
    data = request.get_json(silent=True) or {}
    uid = str(data.get("player_uid", "")).strip()
    if len(uid) > 32:
        return error("Player UID is too long.")

    level = data.get("current_level")
    xp = data.get("total_xp")
    try:
        level = None if level in (None, "") else int(level)
        xp = None if xp in (None, "") else int(xp)
    except (TypeError, ValueError):
        return error("Level and XP must be whole numbers.")
    if level is not None and not 1 <= level <= 999:
        return error("Level must be between 1 and 999.")
    if xp is not None and not 0 <= xp <= 2_000_000_000:
        return error("XP value is outside the allowed range.")

    db().execute(
        """UPDATE player_profiles
           SET player_uid=?, current_level=?, total_xp=?, updated_at=?
           WHERE user_id=?""",
        (uid, level, xp, int(time.time()), current_user_id())
    )
    db().commit()
    return jsonify({"ok": True, "message": "Profile saved."})


@app.post("/api/sessions/start")
@jwt_required()
def start_session():
    user_id = current_user_id()
    connection = db()
    active = connection.execute(
        "SELECT id FROM sessions WHERE user_id=? AND ended_at IS NULL",
        (user_id,)
    ).fetchone()
    if active:
        return error("A tracking session is already active.", 409)

    started_at = int(time.time())
    cursor = connection.execute(
        "INSERT INTO sessions(user_id, started_at) VALUES (?, ?)",
        (user_id, started_at)
    )
    connection.commit()
    return jsonify({
        "ok": True,
        "session_id": cursor.lastrowid,
        "started_at": started_at
    }), 201


@app.post("/api/sessions/stop")
@jwt_required()
def stop_session():
    data = request.get_json(silent=True) or {}
    try:
        session_id = int(data.get("session_id"))
    except (TypeError, ValueError):
        return error("A valid session_id is required.")

    connection = db()
    row = connection.execute(
        "SELECT id, started_at FROM sessions "
        "WHERE id=? AND user_id=? AND ended_at IS NULL",
        (session_id, current_user_id())
    ).fetchone()
    if not row:
        return error("Active session not found.", 404)

    ended_at = int(time.time())
    duration = max(0, ended_at - row["started_at"])
    connection.execute(
        "UPDATE sessions SET ended_at=?, duration_seconds=? "
        "WHERE id=? AND user_id=?",
        (ended_at, duration, session_id, current_user_id())
    )
    connection.commit()
    return jsonify({
        "ok": True,
        "session_id": session_id,
        "ended_at": ended_at,
        "duration_seconds": duration
    })


@app.get("/api/sessions")
@jwt_required()
def list_sessions():
    rows = db().execute(
        """SELECT id, started_at, ended_at, duration_seconds
           FROM sessions WHERE user_id=?
           ORDER BY started_at DESC LIMIT 50""",
        (current_user_id(),)
    ).fetchall()
    return jsonify({"ok": True, "sessions": [dict(row) for row in rows]})


@app.get("/api/sessions/active")
@jwt_required()
def active_session():
    row = db().execute(
        """SELECT id, started_at FROM sessions
           WHERE user_id=? AND ended_at IS NULL
           ORDER BY started_at DESC LIMIT 1""",
        (current_user_id(),)
    ).fetchone()
    return jsonify({"ok": True, "session": dict(row) if row else None})


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"ok": False, "error": "Route not found."}), 404


@app.errorhandler(500)
def server_error(_error):
    return jsonify({"ok": False, "error": "Internal server error."}), 500


init_db()

if __name__ == "__main__":
    # Local testing only. Use Gunicorn behind HTTPS in production.
    app.run(host="127.0.0.1", port=5000, debug=False)
