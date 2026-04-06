import sqlite3
import os

def setup_db():
    db_path = os.path.join('data', 'inventory.db')
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Table creation (Library context)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS books (
            book_id INTEGER PRIMARY KEY,
            title TEXT,
            author_name TEXT,
            stock_count INTEGER,
            price REAL
        )
    ''')

    # Dummy Data Insert
    books = [
        (1, 'Clean Code', 'Robert Martin', 10, 450.0),
        (2, 'Design Patterns', 'Erich Gamma', 5, 800.0),
        (3, 'Effective Java', 'Joshua Bloch', 12, 600.0)
    ]
    cursor.executemany('INSERT OR REPLACE INTO books VALUES (?,?,?,?,?)', books)
    
    conn.commit()
    conn.close()
    print("Database and 'books' table created successfully!")

if __name__ == "__main__":
    setup_db()