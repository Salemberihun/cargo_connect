from flask import Flask,render_template,request,redirect,session,flash,url_for,abort
import sqlite3
from flask_bcrypt import Bcrypt
from flask_wtf.csrf import CSRFProtect
app = Flask(__name__)
bcrypt = Bcrypt()


app.secret_key = "sdsdsDSDASasa34#$@#!@!SDSsdadaadDADAASA"
@app.route("/")
def index():
    username = session.get('username')
    role = session.get('role')
    return render_template("index.html", username=username, role=role)

def register_user(username,email, password, role="customer"):

    hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')
    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (username,email, password, role) VALUES (?, ?, ?, ?)", (username, email,hashed_pw, role))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False  # Username already exists
    finally:
        conn.close()
@app.route("/register",methods=["GET","POST"])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']  # Get role from form
        if role not in ['customer', 'driver', 'admin']:
            return "Invalid role selected!"
        if register_user(username,email, password, role):
            return redirect('/login')
        return "Username already exists!"

    return render_template("register.html")

def authenticate_user(username, password):
    """Verifies user credentials and returns user ID and role."""
    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, password, role FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()

    if user and bcrypt.check_password_hash(user[1], password):
        return user[0], user[2]  # Return user_id and role
    return None, None

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        user_id, role = authenticate_user(username, password)

        if role:
            session["user_id"] = user_id  # Store user ID in session
            session["username"] = username
            session["role"] = role
            return redirect("/")
        return "Invalid credentials!"
    
    return render_template("login.html", username=session.get("username"), role=session.get("role"))


@app.route('/logout')
def logout():
    session.pop('username', None)
    session.pop('role', None)
    return redirect('/')

@app.route('/book', methods=['GET', 'POST'])
def book_transport():
    if 'username' not in session or session['role'] != 'customer':
        return redirect('/login')

    if request.method == 'POST':
        pickup = request.form['pickup']
        destination = request.form['destination']
        cargo_details = request.form['cargo_details']
        
        conn = sqlite3.connect("cargoconnect.db")
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM users WHERE username = ?", (session['username'],))
        user_id = cursor.fetchone()[0]
        status = "Pending"
        cursor.execute("INSERT INTO bookings (user_id, pickup, destination, cargo_details,status) VALUES (?, ?,?, ?, ?)",
                       (user_id, pickup, destination, cargo_details,status))
        conn.commit()
        conn.close()
        
        return redirect('/my_bookings')

    return render_template("book.html", username=session.get('username'), role=session.get('role'))

@app.route('/my_bookings')
def my_bookings():
    if 'username' not in session or session['role'] != 'customer':
        return redirect('/login')

    user_id = session.get('user_id')
    if not user_id:
        return "Error: User ID not found. Please log in again."

    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()
    cursor.execute("SELECT pickup, destination, cargo_details, status FROM bookings WHERE user_id = ?", (user_id,))
    bookings = cursor.fetchall()
    conn.close()

    return render_template('my_bookings.html', bookings=bookings, username=session.get('username'), role=session.get('role'))

@app.route('/driver_dashboard')
def driver_dashboard():
    if 'username' not in session or session['role'] != 'driver':
        return redirect('/login')

    driver_id = session['user_id']

    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()

    # Fetch available bookings (not yet assigned to a driver)
    cursor.execute("SELECT id, pickup, destination, cargo_details FROM bookings WHERE status = 'Pending' AND driver_id IS NULL")
    available_bookings = cursor.fetchall()

    # Fetch assigned bookings
    cursor.execute("SELECT id, pickup, destination, cargo_details, status FROM bookings WHERE driver_id = ?", (driver_id,))
    assigned_bookings = cursor.fetchall()

    conn.close()

    return render_template('driver_dashboard.html', available_bookings=available_bookings, assigned_bookings=assigned_bookings, username=session.get('username'), role=session.get('role'))

@app.route('/accept_booking/<int:booking_id>')
def accept_booking(booking_id):
    if 'username' not in session or session['role'] != 'driver':
        return redirect('/login')

    driver_id = session['user_id']

    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()

    # Assign the booking to the driver
    cursor.execute("UPDATE bookings SET driver_id = ?, status = 'In Progress' WHERE id = ? AND driver_id IS NULL", (driver_id, booking_id))

    conn.commit()
    conn.close()

    return redirect('/driver_dashboard')

@app.route('/update_booking_status/<int:booking_id>/<status>', methods=['POST'])
def update_booking_status(booking_id, status):
    # Authentication check
    if 'username' not in session or session['role'] != 'driver':
        flash('Please login as driver to perform this action', 'error')
        return redirect(url_for('login'))

    # Validate allowed status transitions
    allowed_transitions = {
        'Pending': ['In Progress'],
        'In Progress': ['Completed']
    }
    
    try:
        conn = sqlite3.connect("cargoconnect.db")
        cursor = conn.cursor()

        # Get current status and assigned driver
        cursor.execute("""
            SELECT status, driver 
            FROM bookings 
            WHERE id = ?
        """, (booking_id,))
        result = cursor.fetchone()
        
        if not result:
            flash('Shipment not found', 'error')
            return redirect(url_for('driver_dashboard'))

        current_status, assigned_driver = result

        # Validate driver assignment
        if assigned_driver != session['username']:
            flash('You are not assigned to this shipment', 'error')
            return redirect(url_for('driver_dashboard'))

        # Validate status transition
        if status not in allowed_transitions.get(current_status, []):
            flash(f'Invalid status transition from {current_status} to {status}', 'error')
            return redirect(url_for('driver_dashboard'))

        # Update status
        cursor.execute("""
            UPDATE bookings 
            SET status = ? 
            WHERE id = ?
        """, (status, booking_id))
        
        conn.commit()
        flash(f'Status updated to {status} successfully', 'success')

    except sqlite3.Error as e:
        conn.rollback()
        flash('Database error occurred', 'error')
        app.logger.error(f"Database error: {str(e)}")
        
    finally:
        conn.close()

    return redirect(url_for('driver_dashboard'))

# Add these routes in app.py
@app.route('/admin_dashboard')
def admin_dashboard():
    if 'username' not in session or session['role'] != 'admin':
        return redirect('/login')

    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()

    # Fetch all users
    cursor.execute("SELECT id, username, email, role FROM users")
    all_users = cursor.fetchall()

    # Fetch drivers with additional stats
    cursor.execute("""
        SELECT u.id, u.username, 
               COUNT(b.id) FILTER (WHERE b.status = 'Completed') as completed,
               COUNT(b.id) FILTER (WHERE b.status = 'In Progress') as in_progress
        FROM users u
        LEFT JOIN bookings b ON u.id = b.driver_id
        WHERE u.role = 'driver'
        GROUP BY u.id
    """)
    drivers = cursor.fetchall()
    cursor.execute("""
        SELECT b.id, b.pickup, b.destination, b.status, u.username as customer, d.username as driver
        FROM bookings b
        LEFT JOIN users u ON b.user_id = u.id
        LEFT JOIN users d ON b.driver_id = d.id
    """)
    all_bookings = cursor.fetchall()

    # Existing bookings and driver activity queries...
    
    return render_template('admin_dashboard.html', 
                         all_users=all_users,
                         drivers=drivers,
                         all_bookings=all_bookings,
                         username=session.get('username'), 
                         role=session.get('role')
                         # existing variables...
                         )

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect('/login')
    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT b.id, b.pickup, b.destination 
        FROM bookings b 
        WHERE b.user_id = ? OR b.driver_id = ?
    """, (user_id, user_id))
    associated_bookings = cursor.fetchall()
    if associated_bookings:
        flash(f'User has {len(associated_bookings)} associated bookings', 'error')
        return redirect(url_for('admin_dashboard'))
    try:
        conn = sqlite3.connect("cargoconnect.db")
        cursor = conn.cursor()
        
        # Check for associated bookings
        cursor.execute("SELECT COUNT(*) FROM bookings WHERE user_id = ? OR driver_id = ?", 
                      (user_id, user_id))
        booking_count = cursor.fetchone()[0]
        
        if booking_count > 0:
            flash('Cannot delete user with active bookings', 'error')
            return redirect(url_for('admin_dashboard'))
            
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        flash('User deleted successfully', 'success')
        
    except sqlite3.Error as e:
        conn.rollback()
        flash('Error deleting user', 'error')
    finally:
        conn.close()
        
    return redirect(url_for('admin_dashboard'))


@app.route('/delete_booking/<int:booking_id>', methods=['POST'])
def delete_booking(booking_id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect('/login')

    try:
        conn = sqlite3.connect("cargoconnect.db")
        cursor = conn.cursor()
        cursor.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        conn.commit()
        flash('Booking deleted successfully', 'success')
    except sqlite3.Error as e:
        conn.rollback()
        flash('Error deleting booking', 'error')
    finally:
        conn.close()
        
    return redirect(url_for('admin_dashboard'))


@app.route('/track/<int:booking_id>')
def track_shipment(booking_id):
    # In both routes

    if 'username' not in session:
        return redirect('/login')
    
    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT b.*, u.username as customer, d.username as driver 
        FROM bookings b
        LEFT JOIN users u ON b.user_id = u.id
        LEFT JOIN users d ON b.driver_id = d.id
        WHERE b.id = ?
    """, (booking_id,))
    
    booking = cursor.fetchone()
    conn.close()
    
    if not booking:
        abort(404)
        
    return render_template('tracking.html', booking=booking)

@app.route('/bookings/<int:booking_id>')
def booking_details(booking_id):
    # In both routes
    if session.get('role') == 'customer' and booking.user_id != session['user_id']:
        abort(403)
    elif session.get('role') == 'driver' and booking.driver_id != session['user_id']:
        abort(403)
    if 'username' not in session:
        return redirect('/login')
    
    conn = sqlite3.connect("cargoconnect.db")
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT b.*, u.username as customer, d.username as driver,
               b.pickup_time, b.delivery_time, b.cargo_weight,
               b.cargo_dimensions, b.special_instructions
        FROM bookings b
        LEFT JOIN users u ON b.user_id = u.id
        LEFT JOIN users d ON b.driver_id = d.id
        WHERE b.id = ?
    """, (booking_id,))
    
    booking = cursor.fetchone()
    conn.close()
    
    if not booking:
        abort(404)
        
    return render_template('booking_details.html', 
                         booking=booking,
                         role=session.get('role'))
@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact")
def contact():
    return render_template("contact.html")

if __name__ == "__main__":
    app.run(debug=True)