import sqlite3

def get_connection():
    con = sqlite3.connect("foodcycle.db")
    con.row_factory = sqlite3.Row
    return con

def create_tables():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS food_items (
            food_id INTEGER PRIMARY KEY AUTOINCREMENT,
            donor_id INTEGER,
            food_name TEXT NOT NULL,
            quantity TEXT,
            location TEXT DEFAULT 'Default Location',
            expiry TEXT,
            status TEXT DEFAULT 'available'
        )
    """)
    conn.commit()
    conn.close()

def add_food(donor_id, food_name, quantity, location, expiry):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO food_items (donor_id, food_name, quantity, location, expiry, status) VALUES (?, ?, ?, ?, ?, 'available')",
        (donor_id, food_name, quantity, location, expiry)
    )
    conn.commit()
    conn.close()

def get_all_food():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT food_id, food_name, quantity, location, expiry, status FROM food_items")
    rows = cursor.fetchall()
    conn.close()
    return rows

def delete_food(food_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM food_items WHERE food_id = ?", (food_id,))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    create_tables()
    print("Database tables created successfully.")