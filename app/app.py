import os
import re
import pymysql

from decimal import Decimal
from flask import (
    Flask, request, render_template,
    redirect, jsonify, abort
)

app = Flask(__name__)

DB = dict(
    host=os.environ.get("DB_HOST", "db"),
    user=os.environ.get("DB_USER", "app"),
    password=os.environ.get("DB_PASSWORD", ""),
    database=os.environ.get("DB_NAME", "expenses"),
    port=int(os.environ.get("DB_PORT", "3306")),
    charset="utf8mb4",
    autocommit=True,
    connect_timeout=3,
    read_timeout=3
)

CATEGORIES = [
    "Питание",
    "Транспорт",
    "Покупки",
    "Развлечения",
    "Здоровье",
    "Образование",
    "Другое"
]


def get_conn():
    return pymysql.connect(
        **DB,
        cursorclass=pymysql.cursors.DictCursor
    )


def init_db():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    amount DECIMAL(10, 2) NOT NULL,
                    category VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) DEFAULT CHARSET=utf8mb4
            """)


@app.route("/")
def index():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT * FROM expenses
                ORDER BY id DESC
            """)
            expenses = cur.fetchall()

            cur.execute("""
                SELECT COALESCE(SUM(amount), 0) AS total
                FROM expenses
            """)
            total = cur.fetchone()["total"]

    return render_template(
        "index.html",
        expenses=expenses,
        categories=CATEGORIES,
        total=total
    )


@app.route("/add", methods=["POST"])
def add():
    title = request.form.get("title", "").strip()
    amount = request.form.get("amount", "").strip()
    category = request.form.get("category", "")

    amount = amount.replace(",", ".")

    if not title or len(title) > 255:
        abort(400, "Некорректное название расхода")

    if category not in CATEGORIES:
        abort(400, "Некорректная категория")

    if not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,2})?", amount):
        abort(400, "Некорректная сумма")

    amount = Decimal(amount)

    if amount <= 0:
        abort(400, "Сумма должна быть больше нуля")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO expenses (title, amount, category)
                VALUES (%s, %s, %s)
            """, (title, amount, category))

    return redirect("/")


@app.route("/delete/<int:expense_id>", methods=["POST"])
def delete(expense_id):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM expenses WHERE id = %s",
                (expense_id,)
            )

    return redirect("/")


@app.route("/health")
def health():
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")

        return jsonify({
            "status": "ok",
            "database": "connected"
        }), 200

    except pymysql.MySQLError:
        return jsonify({
            "status": "error",
            "database": "disconnected"
        }), 503


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8000)