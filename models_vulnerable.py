import pymysql
import bcrypt
from config import Config
from decimal import Decimal

def get_db_connection():
    return pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )

def hash_password(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password, hashed):
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def create_user(username, password, full_name):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            hashed = hash_password(password)
            sql = "INSERT INTO users (username, password_hash, full_name) VALUES (%s, %s, %s)"
            cur.execute(sql, (username, hashed, full_name))
            return True
    except pymysql.IntegrityError:
        return False
    finally:
        conn.close()

# ========== RENTAN SQL INJECTION ==========
def get_user_by_username(username):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = "SELECT * FROM users WHERE username = '" + username + "'"
            print(f"[DEBUG] SQL: {sql}")  # Untuk melihat query di terminal
            cur.execute(sql)
            return cur.fetchone()
    finally:
        conn.close()

def get_user_by_id(user_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = "SELECT * FROM users WHERE id = %s"
            cur.execute(sql, (user_id,))
            return cur.fetchone()
    finally:
        conn.close()

def update_saldo(user_id, new_saldo):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # Pastikan new_saldo adalah float atau Decimal
            sql = "UPDATE users SET saldo = %s WHERE id = %s"
            cur.execute(sql, (new_saldo, user_id))
    finally:
        conn.close()

def add_transaction(user_id, amount, trans_type, description='', related_user_id=None):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                INSERT INTO transactions (user_id, amount, type, description, related_user_id)
                VALUES (%s, %s, %s, %s, %s)
            """
            cur.execute(sql, (user_id, amount, trans_type, description, related_user_id))
    finally:
        conn.close()

def get_transactions(user_id, limit=10):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT t.*, u.username as related_username
                FROM transactions t
                LEFT JOIN users u ON t.related_user_id = u.id
                WHERE t.user_id = %s
                ORDER BY t.timestamp DESC
                LIMIT %s
            """
            cur.execute(sql, (user_id, limit))
            transactions = cur.fetchall()
            for t in transactions:
                if t.get('timestamp'):
                    t['timestamp_str'] = t['timestamp'].strftime('%d-%m-%Y %H:%M')
                else:
                    t['timestamp_str'] = '-'
            return transactions
    finally:
        conn.close()

# ========== TRANSFER DENGAN PERBAIKAN ==========
def transfer(sender_id, recipient_username, amount, description=''):
    sender = get_user_by_id(sender_id)
    if not sender:
        return False, "Pengirim tidak ditemukan"

    recipient = get_user_by_username(recipient_username)
    if not recipient:
        return False, "Penerima tidak ditemukan"

    # Konversi saldo ke float (jika None atau Decimal)
    sender_saldo = float(sender['saldo'] or 0)
    recipient_saldo = float(recipient['saldo'] or 0)

    if sender_saldo < amount:
        return False, "Saldo tidak cukup"

    if sender_id == recipient['id']:
        return False, "Tidak dapat transfer ke diri sendiri"

    new_sender_saldo = sender_saldo - amount
    new_recipient_saldo = recipient_saldo + amount

    update_saldo(sender_id, new_sender_saldo)
    update_saldo(recipient['id'], new_recipient_saldo)

    add_transaction(sender_id, -amount, 'transfer', description, recipient['id'])
    add_transaction(recipient['id'], amount, 'deposit', f"Transfer dari {sender['username']}", sender_id)

    return True, "Transfer berhasil"

def get_all_users():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, username, full_name, saldo, role, created_at FROM users ORDER BY id")
            return cur.fetchall()
    finally:
        conn.close()

def get_all_transactions(limit=50):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT t.*, u.username as user_username, u.full_name as user_full_name,
                       ru.username as related_username
                FROM transactions t
                JOIN users u ON t.user_id = u.id
                LEFT JOIN users ru ON t.related_user_id = ru.id
                ORDER BY t.timestamp DESC
                LIMIT %s
            """
            cur.execute(sql, (limit,))
            transactions = cur.fetchall()
            for t in transactions:
                if t.get('timestamp'):
                    t['timestamp_str'] = t['timestamp'].strftime('%d-%m-%Y %H:%M')
                else:
                    t['timestamp_str'] = '-'
            return transactions
    finally:
        conn.close()

def admin_add_balance(user_id, amount):
    user = get_user_by_id(user_id)
    if not user:
        return False, "User tidak ditemukan"
    new_saldo = float(user['saldo'] or 0) + amount
    update_saldo(user_id, new_saldo)
    add_transaction(user_id, amount, 'deposit', f"Penambahan saldo oleh admin", None)
    return True, "Saldo berhasil ditambahkan"

def create_admin_if_not_exists():
    admin = get_user_by_username('admin')
    if not admin:
        hashed = hash_password('admin123')
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                sql = """
                    INSERT INTO users (username, password_hash, full_name, role, saldo)
                    VALUES (%s, %s, %s, %s, %s)
                """
                cur.execute(sql, ('admin', hashed, 'Administrator', 'admin', 1000000.00))
                print("Akun admin default berhasil dibuat (username: admin, password: admin123)")
        finally:
            conn.close()