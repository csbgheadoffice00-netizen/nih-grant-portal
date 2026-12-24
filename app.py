#!/usr/bin/env python3
"""NIH National Institute of Health Grant - Professional Portal with Email Notifications."""

import csv
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import sqlite3
import time
import unicodedata
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if os.environ.get("RENDER"):
    DB_PATH = os.path.join(BASE_DIR, "lottery.db")
else:
    DB_PATH = os.environ.get("LOTTERY_DB", os.path.join(BASE_DIR, "lottery.db"))

INSTANCE = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE, exist_ok=True)

MIN_AGE = 18
COUNTRIES = ["Afghanistan", "Albania", "Algeria", "Andorra", "Angola", "Antigua and Barbuda", "Argentina", "Armenia", "Australia", "Austria", "Azerbaijan", "Bahamas", "Bahrain", "Bangladesh", "Barbados", "Belarus", "Belgium", "Belize", "Benin", "Bhutan", "Bolivia", "Bosnia and Herzegovina", "Botswana", "Brazil", "Brunei", "Bulgaria", "Burkina Faso", "Burundi", "Cabo Verde", "Cambodia", "Cameroon", "Canada", "Central African Republic", "Chad", "Chile", "China", "Colombia", "Comoros", "Congo", "Costa Rica", "Croatia", "Cuba", "Cyprus", "Czechia", "Denmark", "Djibouti", "Dominica", "Dominican Republic", "Ecuador", "Egypt", "El Salvador", "Equatorial Guinea", "Eritrea", "Estonia", "Eswatini", "Ethiopia", "Fiji", "Finland", "France", "Gabon", "Gambia", "Georgia", "Germany", "Ghana", "Greece", "Grenada", "Guatemala", "Guinea", "Guinea-Bissau", "Guyana", "Haiti", "Honduras", "Hungary", "Iceland", "India", "Indonesia", "Iran", "Iraq", "Ireland", "Israel", "Italy", "Jamaica", "Japan", "Jordan", "Kazakhstan", "Kenya", "Kiribati", "Kuwait", "Kyrgyzstan", "Laos", "Latvia", "Lebanon", "Lesotho", "Liberia", "Libya", "Liechtenstein", "Lithuania", "Luxembourg", "Madagascar", "Malawi", "Malaysia", "Maldives", "Mali", "Malta", "Marshall Islands", "Mauritania", "Mauritius", "Mexico", "Micronesia", "Moldova", "Monaco", "Mongolia", "Montenegro", "Morocco", "Mozambique", "Myanmar", "Namibia", "Nauru", "Nepal", "Netherlands", "New Zealand", "Nicaragua", "Niger", "Nigeria", "North Korea", "North Macedonia", "Norway", "Oman", "Pakistan", "Palau", "Palestine", "Panama", "Papua New Guinea", "Paraguay", "Peru", "Philippines", "Poland", "Portugal", "Qatar", "Romania", "Russia", "Rwanda", "Saint Kitts and Nevis", "Saint Lucia", "Saint Vincent and the Grenadines", "Samoa", "San Marino", "Sao Tome and Principe", "Saudi Arabia", "Senegal", "Serbia", "Seychelles", "Sierra Leone", "Singapore", "Slovakia", "Slovenia", "Solomon Islands", "Somalia", "South Africa", "South Korea", "South Sudan", "Spain", "Sri Lanka", "Sudan", "Suriname", "Sweden", "Switzerland", "Syria", "Taiwan", "Tajikistan", "Tanzania", "Thailand", "Timor-Leste", "Togo", "Tonga", "Trinidad and Tobago", "Tunisia", "Turkey", "Turkmenistan", "Tuvalu", "Uganda", "Ukraine", "United Arab Emirates", "United Kingdom", "United States", "Uruguay", "Uzbekistan", "Vanuatu", "Vatican City", "Venezuela", "Vietnam", "Yemen", "Zambia", "Zimbabwe"]

PRIZE_AMOUNTS = ["$100,000", "$250,000", "$500,000", "$750,000", "$1,000,000"]
GRANT_OPTIONS = ["Housing Grant", "Business Startup Grant", "Education Grant", "Healthcare Grant", "None"]
REFERRAL_SOURCES = ["Social Media (Facebook/Instagram)", "Search Engine (Google/Bing)", "Email Newsletter", "Friend or Family", "Community Organization", "News Article"]
CURRENCIES = {
    "United States": {"symbol": "$", "rate": 1.0}, "United Kingdom": {"symbol": "£", "rate": 0.79},
    "Canada": {"symbol": "C$", "rate": 1.36}, "Australia": {"symbol": "A$", "rate": 1.52},
    "India": {"symbol": "₹", "rate": 83.50}, "South Africa": {"symbol": "R", "rate": 18.50},
    "Nigeria": {"symbol": "₦", "rate": 1500.00}, "Germany": {"symbol": "€", "rate": 0.92},
    "France": {"symbol": "€", "rate": 0.92}, "Japan": {"symbol": "¥", "rate": 150.00},
    "Brazil": {"symbol": "R$", "rate": 5.10}, "Mexico": {"symbol": "Mex$", "rate": 17.00},
    "China": {"symbol": "¥", "rate": 7.20}, "Pakistan": {"symbol": "₨", "rate": 278.00},
    "Philippines": {"symbol": "₱", "rate": 56.00}, "Kenya": {"symbol": "KSh", "rate": 135.00},
    "Ghana": {"symbol": "GH₵", "rate": 13.50},
}

def seed_fake_winners(con):
    cur = con.cursor()
    count = cur.execute("SELECT COUNT(*) FROM entries WHERE status = 'winner'").fetchone()[0]
    if count > 0:
        return

    first_names = ["James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda", "William", "Elizabeth", "David", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen", "Emma", "Liam", "Olivia", "Noah", "Ava", "Lucas", "Sophia", "Mason", "Isabella", "Ethan", "Mia", "Logan", "Charlotte", "Amelia", "Harper", "Evelyn", "Abigail", "Emily", "Ella", "Aria", "Chloe", "Camila", "Penelope", "Riley", "Layla", "Lillian", "Nora", "Zoey", "Mila", "Aubrey", "Hannah", "Lily", "Addison", "Eleanor", "Natalie", "Luna", "Savannah", "Brooklyn", "Leah", "Zoe", "Stella", "Hazel", "Ellie", "Paisley", "Audrey", "Skylar", "Violet", "Claire", "Bella", "Aurora", "Lucy", "Anna", "Samantha", "Katherine", "Christine", "Debra", "Rachel", "Carolyn", "Janet", "Catherine", "Maria", "Heather", "Diane", "Ruth", "Julie", "Olivia", "Joyce", "Virginia", "Victoria", "Kelly", "Lauren", "Christina", "Joan", "Evelyn", "Judith", "Megan", "Andrea", "Cheryl", "Hannah", "Jacqueline", "Martha", "Madison", "Teresa", "Gloria", "Sara", "Janice", "Ann", "Kathryn", "Abigail", "Sophia", "Frances", "Jean", "Alice", "Judy", "Isabella", "Julia", "Grace", "Amber", "Denise", "Danielle", "Marilyn", "Beverly", "Charlotte", "Natalie", "Theresa", "Diana", "Brittany", "Doris", "Kayla", "Alexis", "Lori", "Marie"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts"]

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    
    cur.execute("""INSERT INTO draws (created_at, prize, winners_count, status, seed, seed_hash, drawn_at)
                   VALUES (?, 'Global Impact Grant ($1,000,000)', 150, 'drawn', 'fake', 'fake', ?)""", (now, now))
    draw_id = cur.lastrowid

    for i in range(150):
        name = f"{secrets.choice(first_names)} {secrets.choice(last_names)}"
        country = secrets.choice(COUNTRIES)
        grant = secrets.choice(GRANT_OPTIONS[:-1])
        email = f"user{i}_{secrets.token_hex(3)}@example.com"
        code = f"APP-2026-{i:04d}"
        
        cur.execute("""INSERT INTO entries 
                       (code, full_name, name_key, email, email_key, community, grant_choice, publicity, created_at, status, draw_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, 'winner', ?)""",
                    (code, name, name.lower(), email, email, country, grant, now, draw_id))
        
        if i == 0:
            winners_json = []
        winners_json.append({"code": code, "rank": i + 1})

    cur.execute("UPDATE draws SET winners_json = ?, participants_json = '[]' WHERE id = ?",
                (json.dumps(winners_json), draw_id))
    con.commit()
    
def _secret_key() -> str:
    path = os.path.join(INSTANCE, "secret.key")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(secrets.token_hex(32))
        os.chmod(path, 0o600)
    with open(path, encoding="utf-8") as fh:
        return fh.read().strip()

app = Flask(__name__)
app.secret_key = _secret_key()

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB limit
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def send_email(to_email, subject, html_content):
    sender_email = os.environ.get("EMAIL_USER", "your_email@yourdomain.com")
    sender_password = os.environ.get("EMAIL_PASSWORD", "") 
    
    if not sender_password:
        print(f"Skipping email to {to_email}: EMAIL_PASSWORD not set.")
        return

    msg = MIMEMultipart()
    msg['From'] = f"National Institute of Health Grant <{sender_email}>"
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.attach(MIMEText(html_content, 'html'))
    
    try:
        server = smtplib.SMTP('webhost.dynadot.com', 587, timeout=30)
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(sender_email, sender_password)
        server.send_message(msg)
        server.quit()
        print(f"Successfully sent email to {to_email}")
    except Exception as e:
        print(f"Failed to send email: {e}")

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL,
    name_key TEXT NOT NULL, email TEXT NOT NULL, email_key TEXT UNIQUE NOT NULL, phone TEXT,
    community TEXT NOT NULL, grant_choice TEXT, referral_source TEXT, publicity INTEGER NOT NULL DEFAULT 0,
    ip_hash TEXT, created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'entered', draw_id INTEGER
);
CREATE TABLE IF NOT EXISTS draws (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, prize TEXT NOT NULL,
    winners_count INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'committed', seed TEXT,
    seed_hash TEXT NOT NULL, participants_hash TEXT, participants_json TEXT, winners_json TEXT, drawn_at TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, entry_id INTEGER NOT NULL, sender TEXT NOT NULL,
    message TEXT NOT NULL, image_path TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
);
"""

def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db() -> None:
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    
    # Seed admin password
    admin_pw = con.execute("SELECT value FROM settings WHERE key = 'admin_password'").fetchone()
    if not admin_pw:
        default_pw = os.environ.get("LOTTERY_ADMIN_PASSWORD", "admin123")
        con.execute("INSERT INTO settings (key, value) VALUES ('admin_password', ?)", (default_pw,))
        
    con.commit()
    con.close()

init_db()

def get_admin_password():
    db = get_db()
    row = db.execute("SELECT value FROM settings WHERE key = 'admin_password'").fetchone()
    return row["value"] if row else "admin123"

def normalize_name(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", value.strip().lower())

def new_code() -> str:
    year = datetime.now().year
    return f"APP-{year}-{secrets.token_hex(2).upper()}"

def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()

def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def client_ip() -> str:
    return (request.remote_addr or "0.0.0.0").strip()

BUCKETS = {}
def rate_limited(key, limit, window=600):
    now = time.time()
    hits = [t for t in BUCKETS.get(key, []) if now - t < window]
    hits.append(now)
    BUCKETS[key] = hits
    return len(hits) > limit

def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]

def require_csrf():
    sent = request.form.get("csrf", "")
    if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
        abort(400, "Invalid form token.")

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return {
        "csrf_token": csrf_token(), "countries": COUNTRIES, "min_age": MIN_AGE,
        "prize_amounts": PRIZE_AMOUNTS, "grant_options": GRANT_OPTIONS,
        "referral_sources": REFERRAL_SOURCES,
    }

STATUS_LABELS = {
    "entered": ("Under Review", "pill-info"),
    "winner": ("Approved", "pill-ok"),
    "not_selected": ("Waitlisted", "pill-mut"),
    "void": ("Voided", "pill-bad"),
}

@app.get("/")
def index():
    return render_template("index.html")

@app.route("/terms")
def terms():
    return render_template("terms.html")

@app.route("/enter", methods=["GET", "POST"])
def enter():
    error = None
    created = None
    if request.method == "POST":
        require_csrf()
        if rate_limited("enter:" + client_ip(), limit=8):
            error = "Too many submissions."
        else:
            full_name = (request.form.get("full_name") or "").strip()[:120]
            email = (request.form.get("email") or "").strip().lower()[:200]
            phone = (request.form.get("phone") or "").strip()[:40]
            community = request.form.get("community") or ""
            grant_choice = request.form.get("grant_choice") or "None"
            referral_source = request.form.get("referral_source") or "Not Specified"
            publicity = 1 if request.form.get("publicity") else 0
            
            if len(full_name) < 3 or " " not in full_name or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", email) or community not in COUNTRIES:
                error = "Please check your name, email, and country."
            else:
                db = get_db()
                dupe = db.execute("SELECT * FROM entries WHERE email_key = ?", (email,)).fetchone()
                if dupe:
                    error = f"You already applied! Your reference is {dupe['code']}."
                else:
                    code = new_code()
                    db.execute("""INSERT INTO entries (code, full_name, name_key, email, email_key, phone, community, grant_choice, referral_source, publicity, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                               (code, full_name, normalize_name(full_name), email, email, phone, community, grant_choice, referral_source, publicity, utcnow()))
                    db.commit()
                    created = {"code": code}
                    
                    # --- ADMIN NOTIFICATION ---
                    admin_email = os.environ.get("EMAIL_USER")
                    if admin_email:
                        subject = "New Application Received"
                        body = f"<h3>New Application</h3><p>Name: {full_name}<br>Country: {community}<br>Grant: {grant_choice}<br>Code: {code}</p>"
                        send_email(admin_email, subject, body)

    return render_template("enter.html", error=error, created=created, form=request.form)

@app.route("/check", methods=["GET", "POST"])
def check():
    error = None
    result = None
    draw = None
    label, css = "", "pill-mut"
    local_amount = "$0"

    if request.method == "POST":
        require_csrf()
        code = (request.form.get("code") or "").strip().upper()
        email = (request.form.get("email") or "").strip().lower()
        db = get_db()
        result = db.execute("SELECT * FROM entries WHERE upper(code) = ? AND email_key = ?", (code, email)).fetchone()
        
        if not result:
            error = "No application found with that reference and email."
        else:
            label, css = STATUS_LABELS.get(result["status"], ("Unknown", "pill-mut"))
            if result["status"] == "winner" and result["draw_id"]:
                draw = db.execute("SELECT * FROM draws WHERE id = ?", (result["draw_id"],)).fetchone()
                country = result["community"]
                curr_info = CURRENCIES.get(country, {"symbol": "$", "rate": 1.0})
                usd_amount_str = draw["prize"].split("(")[-1].replace(")", "").replace("$", "").replace(",", "") if "(" in draw["prize"] else "1000000"
                local_amount = f"{curr_info['symbol']}{float(usd_amount_str) * curr_info['rate']:,.0f}"

    return render_template("check.html", error=error, result=result, draw=draw, label=label, css=css, form=request.form, local_amount=local_amount)

@app.get("/certificate/<code>")
def certificate(code):
    db = get_db()
    result = db.execute("SELECT * FROM entries WHERE code = ? AND status = 'winner'", (code,)).fetchone()
    if not result: abort(404)
    draw = db.execute("SELECT * FROM draws WHERE id = ?", (result["draw_id"],)).fetchone()
    
    country = result["community"]
    curr_info = CURRENCIES.get(country, {"symbol": "$", "rate": 1.0})
    usd_amount_str = draw["prize"].split("(")[-1].replace(")", "").replace("$", "").replace(",", "") if "(" in draw["prize"] else "1000000"
    amount = f"{curr_info['symbol']}{float(usd_amount_str) * curr_info['rate']:,.0f}"
    return render_template("certificate.html", result=result, draw=draw, amount=amount)

@app.route("/chat", methods=["GET", "POST"])
def chat():
    error = None
    messages = []
    entry = None
    
    if request.method == "POST" and "login" in request.form:
        require_csrf()
        code = (request.form.get("code") or "").strip().upper()
        email = (request.form.get("email") or "").strip().lower()
        db = get_db()
        entry = db.execute("SELECT * FROM entries WHERE upper(code) = ? AND email_key = ? AND status = 'winner'", (code, email)).fetchone()
        if entry:
            session["chat_entry_id"] = entry["id"]
        else:
            error = "Invalid reference/email, or grant not approved."
            
    if "chat_entry_id" in session:
        db = get_db()
        entry = db.execute("SELECT * FROM entries WHERE id = ?", (session["chat_entry_id"],)).fetchone()
        if not entry or entry["status"] != "winner":
            session.pop("chat_entry_id", None)
            return redirect(url_for("chat"))
            
        if request.method == "POST" and "send_msg" in request.form:
            require_csrf()
            msg_text = (request.form.get("message") or "").strip()[:1000]
            file = request.files.get("image")
            filename = None
            if file and allowed_file(file.filename):
                filename = f"{secrets.token_hex(4)}_{secure_filename(file.filename)}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

            if msg_text or filename:
                db.execute("INSERT INTO messages (entry_id, sender, message, image_path, created_at) VALUES (?, 'user', ?, ?, ?)",
                           (entry["id"], msg_text, filename, utcnow()))
                db.commit()
                
                # --- ADMIN NOTIFICATION ---
                admin_email = os.environ.get("EMAIL_USER")
                if admin_email:
                    send_email(admin_email, "New Chat Message", f"<p>User {entry['code']} sent a message: {msg_text}</p>")
                    
            return redirect(url_for("chat"))
            
        messages = db.execute("SELECT * FROM messages WHERE entry_id = ? ORDER BY id ASC", (entry["id"],)).fetchall()
        
    return render_template("chat.html", error=error, entry=entry, messages=messages)

@app.post("/chat/logout")
def chat_logout():
    require_csrf()
    session.pop("chat_entry_id", None)
    return redirect(url_for("chat"))

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == "POST":
        require_csrf()
        if hmac.compare_digest(request.form.get("password", ""), get_admin_password()):
            session["admin"] = True
            return redirect(url_for("admin"))
        else:
            error = "Wrong password."
    return render_template("login.html", error=error)

@app.post("/admin/logout")
@admin_required
def admin_logout():
    require_csrf()
    session.pop("admin", None)
    return redirect(url_for("index"))

@app.route("/admin/password", methods=["POST"])
@admin_required
def admin_password():
    require_csrf()
    new_pw = request.form.get("new_password", "")
    if len(new_pw) < 8:
        flash("Password must be at least 8 characters.")
    else:
        db = get_db()
        db.execute("UPDATE settings SET value = ? WHERE key = 'admin_password'", (new_pw,))
        db.commit()
        flash("Admin password updated successfully!")
    return redirect(url_for("admin"))

@app.get("/admin")
@admin_required
def admin():
    db = get_db()
    rows = db.execute("SELECT * FROM entries ORDER BY id DESC LIMIT 200").fetchall()
    stats = db.execute("SELECT COUNT(*) AS total, SUM(status = 'winner') AS winners, SUM(status = 'entered') AS pending, SUM(status = 'void') AS voided FROM entries").fetchone()
    draws = db.execute("SELECT * FROM draws ORDER BY id DESC").fetchall()
    
    chat_messages, chat_user = [], None
    chat_with_id = request.args.get("chat_with")
    if chat_with_id:
        chat_user = db.execute("SELECT * FROM entries WHERE id = ?", (chat_with_id,)).fetchone()
        if chat_user:
            chat_messages = db.execute("SELECT * FROM messages WHERE entry_id = ? ORDER BY id ASC", (chat_with_id,)).fetchall()
            
    return render_template("admin.html", rows=rows, stats=stats, draws=draws, chat_user=chat_user, chat_messages=chat_messages)

@app.post("/admin/chat/<int:entry_id>")
@admin_required
def admin_chat(entry_id):
    require_csrf()
    db = get_db()
    msg_text = (request.form.get("message") or "").strip()[:1000]
    file = request.files.get("image")
    filename = None
    if file and allowed_file(file.filename):
        filename = f"{secrets.token_hex(4)}_{secure_filename(file.filename)}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    if msg_text or filename:
        db.execute("INSERT INTO messages (entry_id, sender, message, image_path, created_at) VALUES (?, 'admin', ?, ?, ?)",
                   (entry_id, msg_text, filename, utcnow()))
        db.commit()
        
        user = db.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone()
        if user and user['email']:
            subject = "New Message from your Grant Officer"
            body = f"<p>Hello {user['full_name']}, you have a new message in your portal.</p><a href='https://nationalinstituteofhealthgrant.online/chat'>View Message</a>"
            send_email(user['email'], subject, body)

    return redirect(url_for("admin", chat_with=entry_id) + "#chat-box")

@app.post("/admin/draws")
@admin_required
def admin_commit_draw():
    require_csrf()
    db = get_db()
    prize_name = (request.form.get("prize") or "Community Grant").strip()[:120]
    prize_amount = request.form.get("prize_amount") or ""
    prize = f"{prize_name} ({prize_amount})"
    n = max(1, min(int(request.form.get("winners_count", "1")), 50))

    seed = secrets.token_hex(32)
    db.execute("INSERT INTO draws (created_at, prize, winners_count, status, seed, seed_hash) VALUES (?,?,?,?,?,?)",
               (utcnow(), prize, n, "committed", seed, sha256_hex(seed)))
    db.commit()
    flash("Draw committed.")
    return redirect(url_for("admin"))

@app.post("/admin/draws/<int:draw_id>/reveal")
@admin_required
def admin_reveal_draw(draw_id):
    require_csrf()
    db = get_db()
    d = db.execute("SELECT * FROM draws WHERE id = ?", (draw_id,)).fetchone()
    if d["status"] != "committed": return redirect(url_for("admin"))

    rows = db.execute("SELECT code, full_name, name_key FROM entries WHERE status = 'entered' ORDER BY code").fetchall()
    participants = [{"code": r["code"], "full_name": r["full_name"], "name_key": r["name_key"]} for r in rows]
    if len(participants) < d["winners_count"]:
        flash("Not enough entries."); return redirect(url_for("admin"))

    ordered = sorted(participants, key=lambda p: sha256_hex(f"{d['seed']}:{p['code']}"))
    winners = [{"code": p["code"], "rank": i + 1} for i, p in enumerate(ordered[:d["winners_count"]])]
    
    db.execute("UPDATE draws SET status = 'drawn', participants_json = ?, winners_json = ?, drawn_at = ? WHERE id = ?",
               (json.dumps(participants), json.dumps(winners), utcnow(), draw_id))
    db.execute("UPDATE entries SET status = 'not_selected' WHERE status = 'entered'")
    
    for w in winners:
        db.execute("UPDATE entries SET status = 'winner', draw_id = ? WHERE code = ?", (draw_id, w["code"]))
        user = db.execute("SELECT * FROM entries WHERE code = ?", (w["code"],)).fetchone()
        if user:
            send_email(user['email'], "Congratulations! Your Grant is Approved", 
                       f"<h2>Congratulations, {user['full_name']}!</h2><p>Your application for {d['prize']} has been approved.</p><a href='https://nationalinstituteofhealthgrant.online/chat'>Access Secure Chat</a>")

    db.commit()
    flash(f"{len(winners)} winner(s) approved.")
    return redirect(url_for("draw_detail", draw_id=draw_id))

@app.post("/admin/entries/<int:entry_id>/void")
@admin_required
def admin_void_entry(entry_id):
    require_csrf()
    db = get_db()
    db.execute("UPDATE entries SET status = 'void', draw_id = NULL WHERE id = ?", (entry_id,))
    db.commit()
    return redirect(url_for("admin"))

@app.get("/draws/<int:draw_id>")
def draw_detail(draw_id):
    db = get_db()
    d = db.execute("SELECT * FROM draws WHERE id = ?", (draw_id,)).fetchone()
    return render_template("draw.html", d=d)

@app.get("/winners")
def winners():
    db = get_db()
    rows = db.execute("SELECT * FROM draws WHERE status = 'drawn' ORDER BY id DESC").fetchall()
    items = []
    for d in rows:
        codes = json.loads(d["winners_json"] or "[]")
        resolved = [{"rank": w["rank"], "entry": dict(db.execute("SELECT * FROM entries WHERE code = ?", (w["code"],)).fetchone())} for w in codes]
        items.append({"draw": d, "winners": resolved})
    return render_template("winners.html", draws=items)

@app.get("/admin/export.csv")
@admin_required
def admin_export():
    db = get_db()
    rows = db.execute(
        """SELECT code, full_name, email, phone, community, grant_choice, referral_source, publicity,
                  created_at, status, draw_id
           FROM entries ORDER BY id""").fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["code", "full_name", "email", "phone", "country", "grant_choice",
                "referral_source", "publicity", "created_at", "status", "draw_id"])
    for r in rows:
        w.writerow([r[k] for k in r.keys()])
    return Response(
        buf.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=applicants.csv"})

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)