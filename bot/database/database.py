import sqlite3
from contextlib import contextmanager
from datetime import datetime
import pytz


@contextmanager
def get_connection():
    connection = sqlite3.connect("bot.db")
    cursor = connection.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS Bot (id INTEGER PRIMARY KEY, admin TEXT, status TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS Access (id INTEGER PRIMARY KEY, status TEXT)''')
    cursor.execute('INSERT OR IGNORE INTO Bot (id, admin, status) VALUES (?, ?, ?)', (1, 'crow', 'ACTIVE'))
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS Props (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, props TEXT, status TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS Users (id INTEGER PRIMARY KEY, username TEXT, xid INTEGER, points INTEGER, current_payment INTEGER)''')
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS Payments (id INTEGER PRIMARY KEY, date TEXT, user_id INTEGER, username TEXT, xid INTEGER, sum INTEGER, method TEXT, status TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS Withdraws (id INTEGER PRIMARY KEY, date TEXT, user_id INTEGER, username TEXT, xid INTEGER, sum INTEGER, code INTEGER, method TEXT, props TEXT, status TEXT)''')

    try:
        yield connection
        connection.commit() 
    finally:
        connection.close() 


def give_access(id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Access (id, status) VALUES (?, ?)", (id, "YES"))

def delete_access(id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Access WHERE id = ?", (id,))
        
def update_acess(id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Access SET status = ? WHERE id = ?", ("NO", id))
        
def get_access():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, status FROM Access")
        rows = cursor.fetchall()
        return rows

def get_access_by_id(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM Access WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        if not row:
         return None
        else:
         return row[0]

        

def get_bot_data():
    with get_connection() as conn:
        cursor = conn.cursor()  
        cursor.execute("SELECT admin, status FROM Bot")
        row = cursor.fetchone()

        if row:
            return {
                "admin": row[0],
                "status": row[1]
            }
        else:
            return {"admin": None, "status": None}


def update_bot_status(status):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Bot SET status = ? WHERE id = ?", (status, 1))

def update_admin(new_admin):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Bot SET admin = ? WHERE id = ?", (new_admin, 1))


def get_props():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, props, status FROM Props")
        rows = cursor.fetchall()
        return rows


def update_props(name, props_id, new_props):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Props SET name = ?, props = ?, status = ? WHERE id = ?", (name, new_props, "ACTIVE", props_id))

def update_props_status(status, props_id):
     with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Props SET status = ? WHERE id = ?", (status, props_id))
        
def delete_props(props_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Props WHERE id = ?", (props_id,))
  
 
def add_props(name, new_props):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''INSERT INTO Props (name, props, status) VALUES (?, ?, ?)''', (name, new_props, "ACTIVE"))        

def get_user_data(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT xid FROM Users WHERE id = ?", (user_id,))
        result = cursor.fetchone()
        if not result:
         return None
        else:
         return result[0]

def get_username(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor = conn.cursor()
        cursor.execute("SELECT username FROM Users WHERE id = ?", (user_id,))
        result = cursor.fetchone()
        if not result:
         return None
        else:
         return result[0]
        
def update_user(user_id: int, username: str, xid: int):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT xid FROM Users WHERE id = ?", (user_id,))
        result = cursor.fetchone()

        if not result:
            cursor.execute(
                "INSERT INTO Users (id, username, xid, points) VALUES (?, ?, ?, ?)",
                (user_id, username, xid, 0)
            )
        else:
            current_xid = result[0]
            if current_xid != xid:
                cursor.execute("UPDATE Users SET xid = ? WHERE id = ?",(xid, user_id))

def update_user_current_payment(user_id, payment_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Users SET current_payment = ? WHERE id = ?", (payment_id, user_id))

def get_user_current_payment(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        return user

def update_user_points(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(Users)")
        columns = [row[1] for row in cursor.fetchall()]
        if 'points' not in columns:
            cursor.execute("ALTER TABLE Users ADD COLUMN points INTEGER")
            
        cursor.execute("SELECT points FROM Users WHERE id = ?", (user_id,))
        row = cursor.fetchone()

        if row is not None:
            current_points = row[0] or 0
            cursor.execute("UPDATE Users SET points = ? WHERE id = ?", (current_points + 1, user_id))
        else:
            print(f"User with id {user_id} not found.")

def get_user_points(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT points FROM Users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        return row[0]


def check_qr_column():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(BOT)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if 'qr' not in columns:
            cursor.execute("ALTER TABLE BOT ADD COLUMN qr TEXT")
                
def update_qr(link: str):
    check_qr_column()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE BOT SET qr = ? WHERE id = ?",(link, 1))          

def generate_unique_id(rand_id):
    with get_connection() as conn:
     cursor = conn.cursor()
     while True:
        cursor.execute("SELECT 1 FROM Payments WHERE id = ?", (rand_id,))
        if not cursor.fetchone():
            return rand_id
                
def update_payment_history(payment_id, user_id, username, xid, amount, method):
    with get_connection() as conn:
        cursor = conn.cursor()
        
        tz = pytz.timezone("Asia/Bishkek")
        time = datetime.now(tz)
        date = time.strftime("%d.%m.%Y-%H:%M")         
        cursor.execute("""INSERT INTO Payments (id, date, user_id, username, xid, sum, method, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", (payment_id, date, user_id, username, xid, amount, method, "pending"))

def update_payment_status_by_id(payment_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Payments SET status = ? WHERE id = ?", ("accepted", payment_id))

def delete_payment(payment_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Payments WHERE id = ?", (payment_id,))

def get_payment_by_id(payment_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Payments WHERE id = ?", (payment_id,))
        payment = cursor.fetchone()
        return payment

def get_user_payments(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Payments WHERE user_id = ?", (user_id,))
        payments = cursor.fetchall()
        return payments

def get_all_payments():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Payments")
        payments = cursor.fetchall()  
        return payments         
        
        
def update_withdraw_history(payment_id, user_id, username, xid, amount, code, method, props):
    with get_connection() as conn:
        cursor = conn.cursor()
        tz = pytz.timezone("Asia/Bishkek")
        time = datetime.now(tz)
        date = time.strftime("%d.%m.%Y-%H:%M")          
        cursor.execute("""INSERT INTO Withdraws (id, date, user_id, username, xid, sum, code, method, props, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (payment_id, date, user_id, username, xid, amount, code, method, props, "pending"))

def update_withdraw_status_by_id(payment_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Withdraws SET status = ? WHERE id = ?", ("accepted", payment_id))

def get_withdraw_by_id(withdraw_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Withdraws WHERE id = ?", (withdraw_id,))
        withdraws = cursor.fetchone()
        return withdraws

def get_user_withdraws(user_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Withdraws WHERE user_id = ?", (user_id,))
        payments = cursor.fetchall()
        return payments

def get_all_withdraws():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Withdraws")
        payments = cursor.fetchall()  
        return payments     

def delete_withdraw(withdraw_id):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Withdraws WHERE id = ?", (withdraw_id,))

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
        