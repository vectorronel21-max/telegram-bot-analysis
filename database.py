import sqlite3

def init_db():
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            user_id INTEGER UNIQUE,
            ism TEXT,
            telefon TEXT,
            biznes_turi TEXT,
            reg_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def add_user(user_id, ism, telefon, biznes_turi):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO users (user_id, ism, telefon, biznes_turi)
        VALUES (?, ?, ?, ?)
    ''', (user_id, ism, telefon, biznes_turi))
    conn.commit()
    conn.close()