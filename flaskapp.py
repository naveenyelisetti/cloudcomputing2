from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash
import sqlite3
import os
from werkzeug.utils import secure_filename

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "users.db")
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
app.config["UPLOAD_FOLDER"] = UPLOAD_DIR
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2MB


def init_db():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            firstname TEXT NOT NULL,
            lastname TEXT NOT NULL,
            email TEXT NOT NULL,
            address TEXT NOT NULL,
            uploaded_filename TEXT
        )
    """)
    conn.commit()
    conn.close()


def get_user(username):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT username, password, firstname, lastname, email, address, uploaded_filename
        FROM users
        WHERE username = ?
    """, (username,))
    row = c.fetchone()
    conn.close()
    return row


def insert_user(username, password, firstname, lastname, email, address):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO users (username, password, firstname, lastname, email, address)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (username, password, firstname, lastname, email, address))
    conn.commit()
    conn.close()


def set_uploaded_file(username, filename):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE users SET uploaded_filename=? WHERE username=?", (filename, username))
    conn.commit()
    conn.close()


def count_words(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    return len(text.split())


@app.route("/")
def home():
    return render_template("register.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    firstname = request.form.get("firstname", "").strip()
    lastname = request.form.get("lastname", "").strip()
    email = request.form.get("email", "").strip()
    address = request.form.get("address", "").strip()

    if not all([username, password, firstname, lastname, email, address]):
        flash("All fields are required.")
        return redirect(url_for("home"))

    try:
        insert_user(username, password, firstname, lastname, email, address)
    except sqlite3.IntegrityError:
        flash("Username already exists. Please choose a different username.")
        return redirect(url_for("home"))

    return redirect(url_for("profile", username=username))


@app.route("/profile/<username>")
def profile(username):
    user = get_user(username)
    if not user:
        return "User not found", 404

    uploaded_filename = user[6]
    wc = None
    if uploaded_filename:
        filepath = os.path.join(UPLOAD_DIR, uploaded_filename)
        if os.path.exists(filepath):
            wc = count_words(filepath)

    return render_template("profile.html", user=user, wordcount=wc)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()

    user = get_user(username)
    if not user or user[1] != password:
        flash("Invalid username or password.")
        return redirect(url_for("login"))

    return redirect(url_for("profile", username=username))


@app.route("/upload/<username>", methods=["POST"])
def upload(username):
    user = get_user(username)
    if not user:
        return "User not found", 404

    if "file" not in request.files:
        flash("No file selected.")
        return redirect(url_for("profile", username=username))

    f = request.files["file"]
    if f.filename == "":
        flash("No file selected.")
        return redirect(url_for("profile", username=username))

    filename = secure_filename(f.filename)

    if not filename.lower().endswith(".txt"):
        flash("Upload must be a .txt file (example: Limerick.txt).")
        return redirect(url_for("profile", username=username))

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    save_path = os.path.join(UPLOAD_DIR, filename)
    f.save(save_path)

    set_uploaded_file(username, filename)
    flash("File uploaded successfully.")
    return redirect(url_for("profile", username=username))


@app.route("/download/<username>")
def download(username):
    user = get_user(username)
    if not user or not user[6]:
        return "No file uploaded for this user.", 404

    return send_from_directory(UPLOAD_DIR, user[6], as_attachment=True)


# Run init when loaded by mod_wsgi
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
