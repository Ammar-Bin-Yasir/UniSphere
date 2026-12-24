import os, re, secrets, sqlite3, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from flask import Flask, g, request, session, redirect, abort, flash, render_template
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.exceptions import HTTPException

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "instance"
PROOFS = DATA / "proofs"
PROOFS.mkdir(parents=True, exist_ok=True)
DOMAIN = os.getenv("UNISPHERE_DOMAIN", "student.uet.edu.pk").lower()
ROLL = os.getenv("UNISPHERE_ROLL", r"[0-9]{4}-[A-Z]{2,8}-[0-9]{1,5}")
PKT = timezone(timedelta(hours=5))
key = DATA / "secret"
if not key.exists():
    key.write_bytes(secrets.token_bytes(32))
app = Flask(__name__)
app.config.update(SECRET_KEY=key.read_bytes(), SESSION_COOKIE_SECURE=True,
                  SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=6*1024**2)

def connect():
    db = sqlite3.connect(DATA / "unisphere.db", timeout=6)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def sql(query, *params):
    return g.db.execute(query, params)

def one(query, *params):
    return sql(query, *params).fetchone()

def many(query, *params):
    return sql(query, *params).fetchall()

def audit(action, entity, record, actor=None):
    sql("INSERT INTO audit(actor,action,entity,record) VALUES(?,?,?,?)",
        actor or g.user["id"], action, entity, record)

def now():
    return datetime.now(PKT).strftime("%Y-%m-%dT%H:%M")

@app.template_filter("date")
def date(value):
    return datetime.fromisoformat(value).strftime("%a, %d %b %Y · %I:%M %p")

@app.template_filter("money")
def money(value):
    return f"PKR {value/100:,.2f}" if value else "Free"

class Invalid(Exception):
    pass

def require(ok, message):
    if not ok:
        raise Invalid(message)

def allow(ok):
    if not ok:
        abort(403)

def field(name, limit=150, minimum=1):
    value = request.form.get(name, "").strip()
    require(minimum <= len(value) <= limit,
            f"{name.replace('_',' ').capitalize()} must contain {minimum}–{limit} characters.")
    return value

def email_address(value):
    return re.fullmatch(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", value, re.ASCII)

def student():
    allow(not g.user["admin"])

def admin():
    allow(g.user["admin"])

def assigned(sid):
    allow(any(s["id"] == sid for s in g.societies))

def find_student():
    identity = field("identity",254)
    row = one("SELECT id,name,email,roll FROM users WHERE admin=0 AND (email=? OR roll=?)",identity,identity)
    require(row,"Enter an existing student's university email or roll number.")
    return row

def done(message, location):
    flash(message)
    return {"next":location}

@app.before_request
def start():
    if request.endpoint == "static":
        return
    g.db = connect()
    g.societies = []
    g.user = None
    session.setdefault("csrf", secrets.token_hex(24))
    if request.method == "POST":
        allow(request.headers.get("X-CSRF") == session["csrf"])
        g.db.execute("BEGIN IMMEDIATE")
    else:
        g.db.execute("BEGIN")
    g.user = one("""SELECT u.* FROM users u JOIN sessions s ON s.uid=u.id
                    WHERE s.token=? AND s.expires>?""",session.get("token"),int(time.time()))
    if not g.user and request.endpoint not in ("login","signup"):
        if request.method == "POST":
            abort(401)
        return redirect("/login")
    if g.user:
        g.societies = many("""SELECT s.* FROM societies s JOIN assignments a ON a.sid=s.id
                             WHERE a.uid=? AND active=1 ORDER BY name""",g.user["id"])
        if request.endpoint in ("login","signup"):
            return redirect("/")

@app.after_request
def finish(response):
    response.headers.update({"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff",
        "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
        "Referrer-Policy":"no-referrer"})
    if g.get("db") and response.status_code < 400:
        g.db.commit()
        g.saved = True
    return response

@app.teardown_request
def close(error):
    if g.get("db"):
        g.db.close()
    if g.get("proof") and not g.get("saved"):
        g.proof.unlink(missing_ok=True)

@app.errorhandler(Exception)
def failure(error):
    status = 422
    if isinstance(error, Invalid):
        msg = str(error)
    elif isinstance(error, sqlite3.IntegrityError):
        msg = "That record already exists or conflicts with another entry. Check your details."
    elif isinstance(error, HTTPException):
        status = error.code
        msg = {401:"Session expired. Please sign in again.",403:"Access denied. Check your permissions or reload this page.",
               404:"This record is unavailable.",413:"Upload one PNG or JPEG up to 5 MiB."}.get(status,error.description)
    else:
        status = 500
        app.logger.error("Request failed: %s",type(error).__name__)
        msg = "Unable to complete this request. Please try again."
    if request.method == "POST":
        return {"error":msg}, status
    return render_template("message.html",message=msg), status

@app.route("/signup", methods=["GET","POST"])
def signup():
    if request.method == "GET":
        return render_template("auth.html", signup=True, domain=DOMAIN, pattern=ROLL)
    name = field("full_name",100,2)
    email = field("email",254).lower()
    roll = field("roll_number",40).upper()
    require(email_address(email) and email.endswith("@"+DOMAIN), "Use your @"+DOMAIN+" email.")
    require(re.fullmatch(ROLL, roll),"Check your roll number format.")
    pw = request.form.get("password","")
    require(8 <= len(pw) <= 128 and pw==request.form.get("confirm"),"Passwords must match and contain 8–128 characters.")
    require(not one("SELECT id FROM users WHERE email=? OR roll=?",email,roll),"Email or roll number already registered. Please sign in.")
    sql("INSERT INTO users(name,display,email,roll,password) VALUES(?,?,?,?,?)",name,name,email,roll,generate_password_hash(pw))
    return done("Account created. Sign in to continue.","/login")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "GET":
        return render_template("auth.html")
    identity = field("email",254)
    row = one("SELECT * FROM users WHERE email=? OR roll=?",identity,identity)
    pw = request.form.get("password","")
    require(row and len(pw)<=128 and check_password_hash(row["password"],pw),"Incorrect account or password.")
    session.clear()
    session["token"] = secrets.token_hex(32)
    sql("DELETE FROM sessions WHERE expires<=?",int(time.time()))
    sql("INSERT INTO sessions VALUES(?,?,?)",session["token"],row["id"],int(time.time())+28800)
    return {"next":"/admin" if row["admin"] else "/"}

@app.post("/logout")
def logout():
    sql("DELETE FROM sessions WHERE token=?",session["token"])
    session.clear()
    return {"next":"/login"}

@app.route("/profile", methods=["GET","POST"])
def profile():
    student()
    if request.method=="POST":
        allow(set(request.form)=={"display_name"})
        sql("UPDATE users SET display=? WHERE id=?",field("display_name",100,2),g.user["id"])
        return done("Display name updated.","/profile")
    return render_template("profile.html")
