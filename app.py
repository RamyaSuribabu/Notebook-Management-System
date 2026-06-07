from flask import Flask, render_template, request, redirect, session, flash, url_for
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail, Message
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature

app = Flask(__name__)
app.secret_key = "myverysecretkey"

# ---------------- MAIL CONFIG ----------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'katururamya8@gmail.com'
app.config['MAIL_PASSWORD'] = 'ygroipozdyceqltx'

mail = Mail(app)
s = URLSafeTimedSerializer(app.secret_key)

# ---------------- DATABASE ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    ''')

    cur.execute('''
    CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        user_id INTEGER,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    ''')

    conn.commit()
    conn.close()

# ---------------- HOME ----------------
@app.route('/')
def home():
    return redirect('/login')

# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("SELECT * FROM users WHERE username=?", (username,))
        if cur.fetchone():
            flash("Username already exists", "danger")
            return redirect('/register')

        cur.execute("INSERT INTO users(username,email,password) VALUES(?,?,?)",
                    (username, email, password))
        conn.commit()

        conn.close()
        flash("Registered successfully", "success")
        return redirect('/login')

    return render_template("register.html")

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("SELECT * FROM users WHERE username=?", (username,))
        user = cur.fetchone()

        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash("Login successful", "success")
            return redirect('/dashboard')
        else:
            flash("Invalid login", "danger")

    return render_template("login.html")

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template("dashboard.html")

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out", "info")
    return redirect('/login')

# ---------------- ABOUT ----------------
@app.route('/about')
def about():
    return render_template('about.html')

# ---------------- CONTACT ----------------
@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        try:
            name = request.form['name']
            email = request.form['email']
            message = request.form['message']

            msg = Message(
                subject=f"New Contact Message from {name}",
                sender=app.config['MAIL_USERNAME'],
                recipients=['admin@gmail.com']
            )

            msg.body = f"""
Name: {name}
Email: {email}
Message: {message}
"""

            mail.send(msg)
            flash("Message sent successfully!", "success")
            return redirect('/contact')

        except Exception as e:
            print("Error:", e)
            flash("Failed to send message!", "danger")

    return render_template('contact.html')

# ---------------- SEARCH ----------------
@app.route('/search')
def search():
    if 'user_id' not in session:
        return redirect('/login')

    keyword = request.args.get('keyword', '')

    conn = get_db_connection()
    cur = conn.cursor()

    query = """
        SELECT id, title, content, created_at
        FROM notes
        WHERE user_id = ?
        AND (title LIKE ? OR content LIKE ?)
        ORDER BY created_at DESC
    """

    search_term = f"%{keyword}%"
    cur.execute(query, (session['user_id'], search_term, search_term))
    notes = cur.fetchall()

    conn.close()
    return render_template("viewnotes.html", notes=notes)

# ---------------- FORGOT PASSWORD ----------------
@app.route('/forgot', methods=['GET','POST'])
def forgot():
    if request.method == 'POST':
        email = request.form['email']

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE email=?", (email,))
        user = cur.fetchone()

        if not user:
            flash("Email not registered", "danger")
            return redirect('/forgot')

        token = s.dumps(email, salt='password-reset-salt')
        link = url_for('reset', token=token, _external=True)

        msg = Message("Password Reset",
                      sender=app.config['MAIL_USERNAME'],
                      recipients=[email])

        msg.body = f"Click to reset password:\n{link}"

        try:
            mail.send(msg)
            print("RESET LINK:", link)
        except Exception as e:
            print("MAIL ERROR:", e)
            print(link)

        flash("Reset link sent!", "info")
        return redirect('/login')

    return render_template("forgot.html")

# ---------------- RESET ----------------
@app.route('/reset/<token>', methods=['GET','POST'])
def reset(token):
    try:
        email = s.loads(token, salt='password-reset-salt', max_age=1800)
    except SignatureExpired:
        return "Link expired"
    except BadSignature:
        return "Invalid link"

    if request.method == 'POST':
        password = generate_password_hash(request.form['password'])

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("UPDATE users SET password=? WHERE email=?",
                    (password, email))
        conn.commit()

        conn.close()
        flash("Password updated", "success")
        return redirect('/login')

    return render_template("reset.html")

# ---------------- ADD NOTE ----------------
@app.route('/addnote', methods=['GET','POST'])
def addnote():
    if 'user_id' not in session:
        return redirect('/login')

    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']

        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("INSERT INTO notes(title,content,user_id) VALUES(?,?,?)",
                    (title, content, session['user_id']))
        conn.commit()

        conn.close()
        flash("Note added", "success")
        return redirect('/viewall')

    return render_template("addnote.html")

# ---------------- VIEW ALL ----------------
@app.route('/viewall')
def viewall():
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT id, title, content, created_at
        FROM notes
        WHERE user_id=?
        ORDER BY created_at DESC
    """, (session['user_id'],))

    notes = cur.fetchall()
    conn.close()

    return render_template("viewnotes.html", notes=notes)

@app.route('/viewnotes/<int:note_id>')
def viewnotes(note_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT * FROM notes
        WHERE id=? AND user_id=?
    """, (note_id, session['user_id']))

    note = cur.fetchone()
    conn.close()

    return render_template("singlenote.html", note=note)

# ---------------- DELETE ----------------
@app.route('/deletenote/<int:id>', methods=['POST'])
def deletenote(id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("DELETE FROM notes WHERE id=? AND user_id=?",
                (id, session['user_id']))
    conn.commit()

    conn.close()
    flash("Note deleted", "info")
    return redirect('/viewall')

# ---------------- RUN ----------------
if __name__ == "__main__":
    init_db()   # 🔥 creates tables automatically
    app.run(debug=True)