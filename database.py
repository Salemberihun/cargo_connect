
import sqlite3

DB_NAME = "cargoconnect.db"

def create_tables():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Create Users table
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        email TEXT UNIQUE NOT NULL,
                        password TEXT NOT NULL,
                        role TEXT CHECK(role IN ('customer', 'driver', 'admin')) NOT NULL)''')
        
    cursor.execute('''CREATE TABLE bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                driver_id INTEGER,
                pickup TEXT NOT NULL,
                cargo_details TEXT NOT NULL,
                destination TEXT NOT NULL,
                current_location TEXT,
                status TEXT NOT NULL CHECK(status IN ('Pending', 'In Progress', 'Completed')),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY(driver_id) REFERENCES users(id) ON DELETE SET NULL
            );''')

    conn.commit()
    conn.close()

# Run this script once to create tables
if __name__ == "__main__":
    create_tables()
    print("Database and tables created successfully.")
