from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import hashlib
import os
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": ["*", "https://pool-backend-nmuz.onrender.com", "http://localhost:5173"]}})

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'pool.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            phone TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            available_slots INTEGER NOT NULL DEFAULT 10,
            total_slots INTEGER NOT NULL DEFAULT 10,
            trainer_name TEXT,
            specialization TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            session_id INTEGER NOT NULL,
            status TEXT DEFAULT 'active',
            booked_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            tariff_id INTEGER NOT NULL,
            tariff_name TEXT NOT NULL,
            category TEXT NOT NULL,
            price TEXT NOT NULL,
            sessions_count INTEGER NOT NULL,
            used_sessions INTEGER DEFAULT 0,
            purchase_date TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            type TEXT DEFAULT 'info',
            is_read INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    today = datetime.now().date()
    cursor.execute("SELECT COUNT(*) FROM sessions")
    if cursor.fetchone()[0] == 0:
        test_sessions = []
        trainers = [
            ("Иванов И.И.", "Плавание"),
            ("Петрова А.С.", "Акваэробика"),
            ("Сидоров С.С.", "Детское плавание"),
            ("Козлова Е.В.", "Обучение плаванию"),
            ("Васильев В.В.", "Оздоровительное плавание"),
            ("Морозова М.М.", "Спортивное плавание"),
        ]
        times = [("07:00", "08:00"), ("08:30", "09:30"), ("10:00", "11:00"), 
                 ("14:00", "15:00"), ("16:00", "17:00"), ("18:00", "19:00"), ("19:30", "20:30")]
        
        for day_offset in range(7):
            date_str = (today + timedelta(days=day_offset)).isoformat()
            for i, (start, end) in enumerate(times):
                trainer = trainers[i % len(trainers)]
                slots = 10 if day_offset > 0 else max(1, 10 - i * 2)
                test_sessions.append((date_str, start, end, slots, 10, trainer[0], trainer[1]))
        
        cursor.executemany('''
            INSERT INTO sessions (session_date, start_time, end_time, available_slots, total_slots, trainer_name, specialization)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', test_sessions)
    
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

@app.route('/auth', methods=['POST', 'OPTIONS'])
def auth_handler():
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()
    action = data.get('action')
    if action == 'register':
        return register_user(data)
    elif action == 'login':
        return login_user(data)
    else:
        return jsonify({'error': 'Invalid action'}), 400

def register_user(data):
    email = data.get('email')
    password = data.get('password')
    first_name = data.get('firstName')
    last_name = data.get('lastName')
    phone = data.get('phone', '')
    if not all([email, password, first_name, last_name]):
        return jsonify({'error': 'Missing required fields'}), 400
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
    if cursor.fetchone():
        conn.close()
        return jsonify({'error': 'Email already registered'}), 400
    password_hash = hash_password(password)
    cursor.execute('''
        INSERT INTO users (email, password_hash, first_name, last_name, phone)
        VALUES (?, ?, ?, ?, ?)
    ''', (email, password_hash, first_name, last_name, phone))
    user_id = cursor.lastrowid
    cursor.execute('''
        INSERT INTO notifications (user_id, title, message, type)
        VALUES (?, ?, ?, ?)
    ''', (user_id, 'Добро пожаловать!', 'Вы успешно зарегистрировались в приложении АкваТОГУ. Запишитесь на первое занятие!', 'success'))
    conn.commit()
    cursor.execute("SELECT id, email, first_name, last_name, phone FROM users WHERE id = ?", (user_id,))
    user = dict(cursor.fetchone())
    conn.close()
    return jsonify({'success': True, 'user': user}), 201

def login_user(data):
    email = data.get('email')
    password = data.get('password')
    if not all([email, password]):
        return jsonify({'error': 'Missing email or password'}), 400
    conn = get_db()
    cursor = conn.cursor()
    password_hash = hash_password(password)
    cursor.execute('''
        SELECT id, email, first_name, last_name, phone 
        FROM users WHERE email = ? AND password_hash = ?
    ''', (email, password_hash))
    user = cursor.fetchone()
    conn.close()
    if not user:
        return jsonify({'error': 'Invalid credentials'}), 401
    return jsonify({'success': True, 'user': dict(user)}), 200

@app.route('/bookings', methods=['GET', 'POST', 'OPTIONS'])
def bookings_handler():
    if request.method == 'OPTIONS':
        return '', 200
    if request.method == 'GET':
        date = request.args.get('date')
        user_id = request.args.get('userId')
        if user_id:
            return get_user_bookings(int(user_id))
        else:
            return get_sessions(date)
    elif request.method == 'POST':
        data = request.get_json()
        action = data.get('action')
        if action == 'book':
            return book_session(data)
        elif action == 'cancel':
            return cancel_booking(data)
        else:
            return jsonify({'error': 'Invalid action'}), 400

def get_sessions(date=None):
    conn = get_db()
    cursor = conn.cursor()
    if date:
        cursor.execute("SELECT * FROM sessions WHERE session_date = ? ORDER BY start_time", (date,))
    else:
        today = datetime.now().date().isoformat()
        cursor.execute('SELECT * FROM sessions WHERE session_date >= ? ORDER BY session_date, start_time', (today,))
    sessions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify({'sessions': sessions})

def get_user_bookings(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT b.id, b.status, b.booked_at, 
               s.session_date, s.start_time, s.end_time, 
               s.trainer_name, s.specialization
        FROM bookings b
        JOIN sessions s ON b.session_id = s.id
        WHERE b.user_id = ? AND b.status = 'active'
        ORDER BY s.session_date, s.start_time
    ''', (user_id,))
    bookings = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify({'bookings': bookings})

def book_session(data):
    user_id = data.get('userId')
    session_id = data.get('sessionId')
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT available_slots FROM sessions WHERE id = ?", (session_id,))
    session = cursor.fetchone()
    if not session or session['available_slots'] <= 0:
        conn.close()
        return jsonify({'error': 'No available slots'}), 400
    cursor.execute("INSERT INTO bookings (user_id, session_id) VALUES (?, ?)", (user_id, session_id))
    cursor.execute("UPDATE sessions SET available_slots = available_slots - 1 WHERE id = ?", (session_id,))
    cursor.execute("SELECT session_date, start_time FROM sessions WHERE id = ?", (session_id,))
    sess = cursor.fetchone()
    cursor.execute('''
        INSERT INTO notifications (user_id, title, message, type)
        VALUES (?, ?, ?, ?)
    ''', (user_id, 'Запись подтверждена', f"Вы записаны на {sess['session_date']} в {sess['start_time'][:5]}. Оплатите занятие на месте.", 'success'))
    conn.commit()
    conn.close()
    return jsonify({'success': True}), 201

def cancel_booking(data):
    booking_id = data.get('bookingId')
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, session_id FROM bookings WHERE id = ?", (booking_id,))
    booking = cursor.fetchone()
    if not booking:
        conn.close()
        return jsonify({'error': 'Booking not found'}), 404
    cursor.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    cursor.execute("UPDATE sessions SET available_slots = available_slots + 1 WHERE id = ?", (booking['session_id'],))
    cursor.execute('''
        INSERT INTO notifications (user_id, title, message, type)
        VALUES (?, ?, ?, ?)
    ''', (booking['user_id'], 'Запись отменена', 'Ваша запись на занятие была отменена.', 'warning'))
    conn.commit()
    conn.close()
    return jsonify({'success': True}), 200

@app.route('/purchases', methods=['GET', 'POST', 'OPTIONS'])
def purchases_handler():
    if request.method == 'OPTIONS':
        return '', 200
    if request.method == 'GET':
        user_id = request.args.get('userId')
        if not user_id:
            return jsonify({'error': 'Missing userId'}), 400
        return get_user_purchases(int(user_id))
    elif request.method == 'POST':
        data = request.get_json()
        action = data.get('action')
        if action == 'add':
            return add_purchase(data)
        elif action == 'use_session':
            return use_purchase_session(data)
        else:
            return jsonify({'error': 'Invalid action'}), 400

def get_user_purchases(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, user_id, tariff_id, tariff_name, category, price, sessions_count, used_sessions, purchase_date
        FROM purchases
        WHERE user_id = ?
        ORDER BY purchase_date DESC
    ''', (user_id,))
    purchases = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(purchases)

def add_purchase(data):
    user_id = data.get('userId')
    tariff_id = data.get('tariffId')
    tariff_name = data.get('tariffName')
    category = data.get('category')
    price = data.get('price')
    sessions_count = data.get('sessionsCount', 1)
    if not all([user_id, tariff_id, tariff_name, category, price, sessions_count]):
        return jsonify({'error': 'Missing required fields'}), 400
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO purchases (user_id, tariff_id, tariff_name, category, price, sessions_count, used_sessions)
        VALUES (?, ?, ?, ?, ?, ?, 0)
    ''', (user_id, tariff_id, tariff_name, category, price, sessions_count))
    purchase_id = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM purchases WHERE id = ?", (purchase_id,))
    purchase = dict(cursor.fetchone())
    conn.close()
    return jsonify(purchase), 201

def use_purchase_session(data):
    user_id = data.get('userId')
    purchase_id = data.get('purchaseId')
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT used_sessions, sessions_count FROM purchases WHERE id = ? AND user_id = ?", (purchase_id, user_id))
    purchase = cursor.fetchone()
    if not purchase:
        conn.close()
        return jsonify({'error': 'Purchase not found'}), 404
    if purchase['used_sessions'] >= purchase['sessions_count']:
        conn.close()
        return jsonify({'error': 'No sessions remaining'}), 400
    cursor.execute("UPDATE purchases SET used_sessions = used_sessions + 1 WHERE id = ?", (purchase_id,))
    conn.commit()
    cursor.execute("SELECT * FROM purchases WHERE id = ?", (purchase_id,))
    updated_purchase = dict(cursor.fetchone())
    conn.close()
    return jsonify(updated_purchase), 200

@app.route('/notifications', methods=['GET', 'POST', 'OPTIONS'])
def notifications_handler():
    if request.method == 'OPTIONS':
        return '', 200
    if request.method == 'GET':
        user_id = request.args.get('userId')
        if not user_id:
            return jsonify({'error': 'Missing userId'}), 400
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, title, message, type, is_read, created_at 
            FROM notifications 
            WHERE user_id = ? 
            ORDER BY created_at DESC
        ''', (int(user_id),))
        notifications = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(notifications)
    elif request.method == 'POST':
        data = request.get_json()
        action = data.get('action')
        if action == 'markRead':
            notif_id = data.get('notificationId')
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
            conn.commit()
            conn.close()
            return jsonify({'success': True})
        elif action == 'markAllRead':
            user_id = data.get('userId')
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
            conn.commit()
            conn.close()
            return jsonify({'success': True})
        elif action == 'add':
            return add_notification(data)
        else:
            return jsonify({'error': 'Invalid action'}), 400

def add_notification(data):
    user_id = data.get('userId')
    title = data.get('title')
    message = data.get('message')
    notif_type = data.get('type', 'info')
    if not all([user_id, title, message]):
        return jsonify({'error': 'Missing required fields'}), 400
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO notifications (user_id, title, message, type)
        VALUES (?, ?, ?, ?)
    ''', (user_id, title, message, notif_type))
    conn.commit()
    conn.close()
    return jsonify({'success': True}), 201

if __name__ == '__main__':
    init_db()
    print("Server starting on http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=True)
