import mysql.connector
from flask import current_app, g


def get_conn():
    """Satu koneksi MySQL per request (disimpan di flask.g)."""
    if "db_conn" not in g:
        cfg = current_app.config
        g.db_conn = mysql.connector.connect(
            host=cfg["MYSQL_HOST"],
            port=cfg["MYSQL_PORT"],
            user=cfg["MYSQL_USER"],
            password=cfg["MYSQL_PASSWORD"],
            database=cfg["MYSQL_DB"],
        )
    return g.db_conn


def close_conn(exc=None):
    conn = g.pop("db_conn", None)
    if conn is not None and conn.is_connected():
        conn.close()


def fetch_one(sql, params=()):
    cur = get_conn().cursor(dictionary=True)
    cur.execute(sql, params)
    row = cur.fetchone()
    cur.close()
    return row


def fetch_all(sql, params=()):
    cur = get_conn().cursor(dictionary=True)
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    return rows


def execute(sql, params=()):
    """Untuk INSERT/UPDATE/DELETE. Mengembalikan lastrowid (ID baru untuk INSERT)."""
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(sql, params)
    conn.commit()
    last_id = cur.lastrowid
    cur.close()
    return last_id