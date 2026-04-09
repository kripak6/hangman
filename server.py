import os
from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_from_directory
import psycopg2
import psycopg2.extras

load_dotenv()

app = Flask(__name__, static_folder=".")

DB = dict(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", 5432)),
    dbname=os.getenv("DB_NAME", "hangman"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD", ""),
)


def get_conn():
    return psycopg2.connect(**DB)


# ── Serve game ────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/audit")
def audit():
    return send_from_directory(".", "audit.html")


@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory(".", filename)


# ── Save a completed game ──────────────────────────────────────
@app.route("/api/game", methods=["POST"])
def save_game():
    data = request.get_json()
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO game_sessions (word, category, result, wrong_guesses, total_guesses, hint_used, duration_s)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, played_at
            """,
            (
                data["word"],
                data["category"],
                data["result"],
                data["wrong_guesses"],
                data["total_guesses"],
                data["hint_used"],
                data.get("duration_s"),
            ),
        )
        row = cur.fetchone()
    return jsonify({"id": row[0], "played_at": row[1].isoformat()}), 201


# ── Audit / stats endpoints ────────────────────────────────────
@app.route("/api/stats/summary")
def summary():
    with get_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT
                COUNT(*)                                          AS total_games,
                SUM(CASE WHEN result='win'  THEN 1 ELSE 0 END)   AS wins,
                SUM(CASE WHEN result='loss' THEN 1 ELSE 0 END)   AS losses,
                ROUND(AVG(wrong_guesses)::numeric, 2)            AS avg_wrong,
                ROUND(AVG(total_guesses)::numeric, 2)            AS avg_guesses,
                SUM(CASE WHEN hint_used THEN 1 ELSE 0 END)       AS hints_used,
                ROUND(AVG(duration_s)::numeric, 1)               AS avg_duration_s
            FROM game_sessions
        """)
        row = cur.fetchone()
    return jsonify(dict(row))


@app.route("/api/stats/by_category")
def by_category():
    with get_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT
                category,
                COUNT(*)                                        AS games,
                SUM(CASE WHEN result='win' THEN 1 ELSE 0 END)  AS wins,
                ROUND(100.0 * SUM(CASE WHEN result='win' THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_pct
            FROM game_sessions
            GROUP BY category
            ORDER BY games DESC
        """)
        rows = cur.fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/stats/hardest_words")
def hardest_words():
    with get_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT
                word,
                category,
                COUNT(*)                                          AS attempts,
                SUM(CASE WHEN result='loss' THEN 1 ELSE 0 END)   AS losses,
                ROUND(AVG(wrong_guesses)::numeric, 2)            AS avg_wrong
            FROM game_sessions
            GROUP BY word, category
            HAVING COUNT(*) > 0
            ORDER BY avg_wrong DESC, losses DESC
            LIMIT 10
        """)
        rows = cur.fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/stats/recent")
def recent():
    limit = min(int(request.args.get("limit", 20)), 100)
    with get_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT id, word, category, result, wrong_guesses, total_guesses,
                   hint_used, duration_s,
                   to_char(played_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') AS played_at
            FROM game_sessions
            ORDER BY played_at DESC
            LIMIT %s
        """, (limit,))
        rows = cur.fetchall()
    return jsonify([dict(r) for r in rows])


if __name__ == "__main__":
    port = int(os.getenv("FLASK_PORT", 5050))
    app.run(port=port, debug=False)
