import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import random

import pytz

DB_PATH = Path(__file__).resolve().parents[2] / "bot.db"
TZ = pytz.timezone("Asia/Bishkek")


@contextmanager
def get_connection():
    connection = sqlite3.connect(DB_PATH)
    try:
        with connection:  # commit при успехе, rollback при ошибке
            yield connection
    finally:
        connection.close()


def _execute(query, params=()):
    """Изменяющий запрос. Возвращает количество затронутых строк."""
    with get_connection() as conn:
        return conn.execute(query, params).rowcount


def _fetchone(query, params=()):
    with get_connection() as conn:
        return conn.execute(query, params).fetchone()


def _fetchall(query, params=()):
    with get_connection() as conn:
        return conn.execute(query, params).fetchall()


def _now():
    return datetime.now(TZ).strftime("%d.%m.%Y-%H:%M")


def init_db():
    """Создаёт таблицы и индексы один раз при запуске."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS Bot (id INTEGER PRIMARY KEY, admin TEXT, status TEXT);
            CREATE TABLE IF NOT EXISTS Access (id INTEGER PRIMARY KEY, status TEXT);
            CREATE TABLE IF NOT EXISTS Props (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, props TEXT, status TEXT);
            CREATE TABLE IF NOT EXISTS Users (id INTEGER PRIMARY KEY, username TEXT, xid INTEGER, points INTEGER, current_payment INTEGER);
            CREATE TABLE IF NOT EXISTS Payments (id INTEGER PRIMARY KEY, date TEXT, user_id INTEGER, username TEXT, xid INTEGER, sum INTEGER, method TEXT, status TEXT);
            CREATE TABLE IF NOT EXISTS Withdraws (id INTEGER PRIMARY KEY, date TEXT, user_id INTEGER, username TEXT, xid INTEGER, sum INTEGER, code INTEGER, method TEXT, props TEXT, status TEXT);
            CREATE TABLE IF NOT EXISTS Subscribers (id INTEGER PRIMARY KEY, username TEXT, date TEXT, blocked INTEGER NOT NULL DEFAULT 0);
            CREATE INDEX IF NOT EXISTS idx_payments_user ON Payments (user_id);
            CREATE INDEX IF NOT EXISTS idx_withdraws_user ON Withdraws (user_id);
            INSERT OR IGNORE INTO Bot (id, admin, status) VALUES (1, 'crow', 'ACTIVE');
            INSERT OR IGNORE INTO Subscribers (id) SELECT id FROM Users;
            INSERT OR IGNORE INTO Subscribers (id) SELECT user_id FROM Payments;
            INSERT OR IGNORE INTO Subscribers (id) SELECT user_id FROM Withdraws;
        """)
        columns = [row[1] for row in conn.execute("PRAGMA table_info(Users)")]
        if "points" not in columns:
            conn.execute("ALTER TABLE Users ADD COLUMN points INTEGER")


# ---------- Доступы ----------

def give_access(id):
    _execute("INSERT INTO Access (id, status) VALUES (?, ?)", (id, "YES"))

def delete_access(id):
    return _execute("DELETE FROM Access WHERE id = ?", (id,))

def update_acess(id):
    _execute("UPDATE Access SET status = ? WHERE id = ?", ("NO", id))

def get_access():
    return _fetchall("SELECT id, status FROM Access")

def get_access_by_id(user_id):
    row = _fetchone("SELECT id FROM Access WHERE id = ?", (user_id,))
    return row[0] if row else None


# ---------- Настройки бота ----------

def get_bot_data():
    row = _fetchone("SELECT admin, status FROM Bot WHERE id = 1")
    return {"admin": row[0], "status": row[1]} if row else {"admin": None, "status": None}

def update_bot_status(status):
    _execute("UPDATE Bot SET status = ? WHERE id = 1", (status,))

def update_admin(new_admin):
    _execute("UPDATE Bot SET admin = ? WHERE id = 1", (new_admin,))

def check_qr_column():
    with get_connection() as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(Bot)")]
        if "qr" not in columns:
            conn.execute("ALTER TABLE Bot ADD COLUMN qr TEXT")

def update_qr(link: str):
    check_qr_column()
    _execute("UPDATE Bot SET qr = ? WHERE id = 1", (link,))


# ---------- Реквизиты ----------

def get_props():
    return _fetchall("SELECT id, name, props, status FROM Props")

def get_props_by_id(props_id):
    return _fetchone("SELECT id, name, props, status FROM Props WHERE id = ?", (props_id,))

def update_props(name, props_id, new_props):
    _execute("UPDATE Props SET name = ?, props = ?, status = ? WHERE id = ?", (name, new_props, "ACTIVE", props_id))

def update_props_status(status, props_id):
    _execute("UPDATE Props SET status = ? WHERE id = ?", (status, props_id))

def delete_props(props_id):
    _execute("DELETE FROM Props WHERE id = ?", (props_id,))

def add_props(name, new_props):
    _execute("INSERT INTO Props (name, props, status) VALUES (?, ?, ?)", (name, new_props, "ACTIVE"))


# ---------- Пользователи ----------

def get_user_data(user_id):
    row = _fetchone("SELECT xid FROM Users WHERE id = ?", (user_id,))
    return row[0] if row else None

def get_username(user_id):
    row = _fetchone("SELECT username FROM Users WHERE id = ?", (user_id,))
    return row[0] if row else None

def update_user(user_id: int, username: str, xid: int):
    _execute(
        "INSERT INTO Users (id, username, xid, points) VALUES (?, ?, ?, 0) "
        "ON CONFLICT(id) DO UPDATE SET username = excluded.username, xid = excluded.xid",
        (user_id, username, xid),
    )

def update_user_current_payment(user_id, payment_id):
    _execute("UPDATE Users SET current_payment = ? WHERE id = ?", (payment_id, user_id))

def get_user_current_payment(user_id):
    return _fetchone("SELECT * FROM Users WHERE id = ?", (user_id,))

def has_pending_request(user_id):
    """Есть ли у пользователя необработанная заявка (один запрос вместо трёх)."""
    return _fetchone(
        "SELECT 1 FROM Users u WHERE u.id = ? AND ("
        "EXISTS (SELECT 1 FROM Payments p WHERE p.id = u.current_payment AND p.status = 'pending') OR "
        "EXISTS (SELECT 1 FROM Withdraws w WHERE w.id = u.current_payment AND w.status = 'pending'))",
        (user_id,),
    ) is not None

def cancel_pending(user_id):
    for table in ("Payments", "Withdraws"):
        _execute(f"UPDATE {table} SET status = 'cancelled' WHERE user_id = ? AND status = 'pending'", (user_id,))

def update_user_points(user_id):
    _execute("UPDATE Users SET points = COALESCE(points, 0) + 1 WHERE id = ?", (user_id,))

def get_user_points(user_id):
    row = _fetchone("SELECT points FROM Users WHERE id = ?", (user_id,))
    return row[0] if row else None


# ---------- Подписчики (для рассылки) ----------

def add_subscriber(user_id, username):
    _execute(
        "INSERT INTO Subscribers (id, username, date) VALUES (?, ?, ?) "
        "ON CONFLICT(id) DO UPDATE SET username = excluded.username, blocked = 0",
        (user_id, username, _now()),
    )

def get_subscribers():
    return [row[0] for row in _fetchall("SELECT id FROM Subscribers WHERE blocked = 0")]

def set_subscriber_blocked(user_id):
    _execute("UPDATE Subscribers SET blocked = 1 WHERE id = ?", (user_id,))

def get_stats():
    users, blocked = _fetchone("SELECT COUNT(*), COALESCE(SUM(blocked), 0) FROM Subscribers")
    stats = {"users": users, "blocked": blocked}
    today = _now().split("-")[0] + "%"
    for key, table in (("payments", "Payments"), ("withdraws", "Withdraws")):
        stats[key] = _fetchone(
            f"SELECT COUNT(*), COALESCE(SUM(sum), 0), "
            f"COALESCE(SUM(CASE WHEN date LIKE ? THEN sum END), 0) "
            f"FROM {table} WHERE status = 'accepted'",
            (today,),
        )
        stats[key + "_pending"] = _fetchone(f"SELECT COUNT(*) FROM {table} WHERE status = 'pending'")[0]
    return stats


# ---------- Заявки ----------

def generate_unique_id(rand_id):
    """Номер, не занятый ни в пополнениях, ни в выводах."""
    query = "SELECT 1 FROM Payments WHERE id = ? UNION SELECT 1 FROM Withdraws WHERE id = ?"
    while _fetchone(query, (rand_id, rand_id)):
        rand_id = random.randint(100000, 999999)
    return rand_id

def update_payment_history(payment_id, user_id, username, xid, amount, method):
    _execute(
        "INSERT INTO Payments (id, date, user_id, username, xid, sum, method, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (payment_id, _now(), user_id, username, xid, amount, method, "pending"),
    )

def update_payment_status_by_id(payment_id):
    """True только для первого одобрения: повторное нажатие ничего не изменит."""
    return _execute("UPDATE Payments SET status = 'accepted' WHERE id = ? AND status = 'pending'", (payment_id,)) == 1

def delete_payment(payment_id):
    return _execute("DELETE FROM Payments WHERE id = ? AND status = 'pending'", (payment_id,)) == 1

def get_payment_by_id(payment_id):
    return _fetchone("SELECT * FROM Payments WHERE id = ?", (payment_id,))

def get_user_payments(user_id):
    return _fetchall("SELECT * FROM Payments WHERE user_id = ?", (user_id,))

def get_all_payments():
    return _fetchall("SELECT * FROM Payments")

def update_withdraw_history(payment_id, user_id, username, xid, amount, code, method, props):
    _execute(
        "INSERT INTO Withdraws (id, date, user_id, username, xid, sum, code, method, props, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (payment_id, _now(), user_id, username, xid, amount, code, method, props, "pending"),
    )

def update_withdraw_status_by_id(payment_id):
    return _execute("UPDATE Withdraws SET status = 'accepted' WHERE id = ? AND status = 'pending'", (payment_id,)) == 1

def get_withdraw_by_id(withdraw_id):
    return _fetchone("SELECT * FROM Withdraws WHERE id = ?", (withdraw_id,))

def get_user_withdraws(user_id):
    return _fetchall("SELECT * FROM Withdraws WHERE user_id = ?", (user_id,))

def get_all_withdraws():
    return _fetchall("SELECT * FROM Withdraws")

def delete_withdraw(withdraw_id):
    return _execute("DELETE FROM Withdraws WHERE id = ? AND status = 'pending'", (withdraw_id,)) == 1


init_db()


# ---------- Розыгрыши (отключены) ----------

# def create_contest(title, description):
#     with get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("INSERT INTO Contest (title, description, winner, status) VALUES (?, ?, ?, ?)", (title, description, None, "active"))
        
        
# def update_contest_info(title, description, contest_id):
#     with get_connection() as conn:
#         cursor = conn.cursor()
#         if title and not description:
#          cursor.execute("UPDATE Contest SET title = ? WHERE id = ?", (title, contest_id))
#         if description and not title:
#          cursor.execute("UPDATE Contest SET description = ? WHERE id = ?", (description, contest_id))
#         else:
#          cursor.execute("UPDATE Contest SET title = ?, description = ? WHERE id = ?", (title, description, contest_id))   

# def update_contest_winner(contest_id, winner):
#     with get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("UPDATE Contest SET winner = ?, status = ? WHERE id = ?", (winner, "finished", contest_id))
#         cursor.execute(f"DROP TABLE Contest{contest_id}")

# def get_all_contests():
#     with get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("SELECT * FROM Contest")
#         row = cursor.fetchall()
#         return row

# def get_active_contest():
#     with get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("SELECT id, title, description, winner FROM Contest WHERE status = ?", ("active",))
#         row = cursor.fetchone()
#         return row

# def insert_to_or_create_table_for_current_contest(contest_id, chat_id, username, full_name, user_answer):
#     with get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute(f"CREATE TABLE IF NOT EXISTS Contest{contest_id} (id INTEGER PRIMARY KEY, username TEXT, full_name TEXT, answer TEXT)")
#         cursor.execute(f"INSERT OR IGNORE INTO Contest{contest_id} (id, username, full_name, answer) VALUES (?, ?, ?, ?)", (chat_id, username, full_name, user_answer))

# def get_current_contest_all_participants(contest_id):
#     with get_connection() as conn:
#         try:
#          cursor = conn.cursor()
#          cursor.execute(f"SELECT id, username, full_name, answer FROM Contest{contest_id}")
#          row = cursor.fetchall()
#          if not row:
#             return None
#          else:
#             return row
#         except Exception:
#             return None

# def get_current_contest_participant(contest_id, chat_id):
#     with get_connection() as conn:
#         try: 
#          cursor = conn.cursor()
#          cursor.execute(f"SELECT id, username, full_name, answer FROM Contest{contest_id} WHERE id = ?", (chat_id,))
#          row = cursor.fetchone()
#          if not row:
#             return None
#          else:
#             return row
#         except Exception:
#             return None

# def delete_contest(contest_id):
#     with get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("DELETE FROM Contest WHERE id = ?", (contest_id,))
#         try:
#          cursor.execute(f"DROP TABLE Contest{contest_id}")
#         except Exception:
#           return None
