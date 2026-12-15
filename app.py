from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import Flask, g, jsonify, request
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash

import rules
from config import Config
from db import close_conn, execute, fetch_all, fetch_one

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)  # Mengizinkan frontend (HTML/JS/Capacitor) memanggil API
app.teardown_appcontext(close_conn)


# ------------------------------------------------------------
# Autentikasi (JWT sederhana)
# ------------------------------------------------------------
def make_token(user_id):
    payload = {
        "sub": str(user_id),  # PyJWT versi baru mewajibkan 'sub' berupa string
        "exp": datetime.now(timezone.utc) + timedelta(hours=app.config["JWT_EXPIRE_HOURS"]),
    }
    return jwt.encode(payload, app.config["SECRET_KEY"], algorithm="HS256")


def token_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify(error="Token tidak ditemukan"), 401
        try:
            payload = jwt.decode(header[7:], app.config["SECRET_KEY"], algorithms=["HS256"])
        except jwt.PyJWTError:
            return jsonify(error="Token tidak valid atau sudah kedaluwarsa"), 401
        g.user_id = int(payload["sub"])
        return view(*args, **kwargs)
    return wrapper


def parse_deadline(value):
    """Mengubah string ISO 8601 menjadi datetime naive (waktu lokal server)."""
    return datetime.fromisoformat(value).replace(tzinfo=None)


# ------------------------------------------------------------
# Auth
# ------------------------------------------------------------
@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not username or not email or len(password) < 6:
        return jsonify(error="username, email wajib diisi; password minimal 6 karakter"), 400

    if fetch_one("SELECT id FROM users WHERE username=%s OR email=%s", (username, email)):
        return jsonify(error="Username atau email sudah terdaftar"), 409

    user_id = execute(
        "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
        (username, email, generate_password_hash(password)),
    )
    return jsonify(message="Registrasi berhasil", user_id=user_id), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("email") or data.get("username") or "").strip()
    password = data.get("password") or ""

    user = fetch_one(
        "SELECT id, username, email, password_hash FROM users WHERE email=%s OR username=%s",
        (identifier, identifier),
    )
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Email/username atau password salah"), 401

    return jsonify(
        token=make_token(user["id"]),
        user={"id": user["id"], "username": user["username"], "email": user["email"]},
    ), 200


# ------------------------------------------------------------
# Tugas
# ------------------------------------------------------------
@app.get("/api/tasks")
@token_required
def list_tasks():
    now = datetime.now()
    rows = fetch_all(
        "SELECT * FROM tasks WHERE user_id=%s ORDER BY deadline_at ASC",
        (g.user_id,),
    )
    return jsonify(
        server_time=now.isoformat(),
        tasks=[rules.build_task_view(r, now) for r in rows],
    ), 200


@app.post("/api/tasks")
@token_required
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify(error="title wajib diisi"), 400

    try:
        deadline = parse_deadline(data.get("deadline_at", ""))
    except (TypeError, ValueError):
        return jsonify(error="deadline_at harus format ISO 8601, contoh 2026-12-20T23:59:00"), 400

    now = datetime.now()
    if deadline <= now:
        return jsonify(error="deadline_at harus di masa depan"), 400

    priority = (data.get("priority") or "MEDIUM").upper()
    if priority not in rules.VALID_PRIORITIES:
        return jsonify(error="priority harus LOW, MEDIUM, atau HIGH"), 400

    interval = data.get("spam_interval_mins", 60)
    if interval not in rules.VALID_SPAM_INTERVALS:
        return jsonify(error="spam_interval_mins harus salah satu dari 5, 15, 30, 60, 180, 360"), 400

    task_id = execute(
        """
        INSERT INTO tasks
            (user_id, title, course_name, deadline_at, priority,
             is_lock_enabled, spam_interval_mins, morning_reminder, notes)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            g.user_id,
            title,
            data.get("course_name"),
            deadline,
            priority,
            bool(data.get("is_lock_enabled", False)),
            interval,
            bool(data.get("morning_reminder", False)),
            data.get("notes"),
        ),
    )
    row = fetch_one("SELECT * FROM tasks WHERE id=%s", (task_id,))
    return jsonify(rules.build_task_view(row, now)), 201


@app.put("/api/tasks/<int:task_id>/complete")
@token_required
def complete_task(task_id):
    owned = fetch_one(
        "SELECT id FROM tasks WHERE id=%s AND user_id=%s",
        (task_id, g.user_id),
    )
    if not owned:
        return jsonify(error="Tugas tidak ditemukan"), 404

    # Menandai selesai sekaligus menghapus tenggang, sehingga spam & lock mati
    execute(
        "UPDATE tasks SET is_completed=TRUE, next_unlock_until=NULL WHERE id=%s",
        (task_id,),
    )
    row = fetch_one("SELECT * FROM tasks WHERE id=%s", (task_id,))
    return jsonify(rules.build_task_view(row, datetime.now())), 200


@app.post("/api/tasks/unlock")
@token_required
def unlock_tasks():
    data = request.get_json(silent=True) or {}
    method = data.get("method")
    now = datetime.now()

    if method == "BOOK_SCAN":
        minutes = rules.BOOK_SCAN_MINUTES
    elif method == "EMERGENCY":
        # Validasi teks persis sama (tanpa toleransi huruf/spasi)
        if data.get("confirmation_text") != rules.EMERGENCY_PHRASE:
            return jsonify(error="Teks konfirmasi darurat tidak sesuai"), 400
        minutes = rules.EMERGENCY_MINUTES
    else:
        return jsonify(error="method harus BOOK_SCAN atau EMERGENCY"), 400

    # Hanya tugas yang BENAR-BENAR sedang di fase LOCK_SCREEN yang dibuka
    rows = fetch_all(
        "SELECT * FROM tasks WHERE user_id=%s AND is_completed=FALSE AND is_lock_enabled=TRUE",
        (g.user_id,),
    )
    locked_ids = [r["id"] for r in rows if rules.compute_phase(r, now) == "LOCK_SCREEN"]

    if not locked_ids:
        return jsonify(message="Tidak ada tugas yang sedang terkunci", unlocked_count=0), 200

    until = now + timedelta(minutes=minutes)
    placeholders = ",".join(["%s"] * len(locked_ids))  # hanya berisi %s, aman dari SQL injection
    execute(
        f"UPDATE tasks SET next_unlock_until=%s WHERE user_id=%s AND id IN ({placeholders})",
        (until, g.user_id, *locked_ids),
    )

    return jsonify(
        message=f"{len(locked_ids)} tugas dibuka selama {minutes} menit",
        unlocked_count=len(locked_ids),
        next_unlock_until=until.isoformat(),
    ), 200


if __name__ == "__main__":
    app.run(debug=True, port=5000)