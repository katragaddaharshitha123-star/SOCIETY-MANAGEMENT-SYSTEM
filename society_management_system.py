from flask import Flask, request, redirect, url_for, session, flash, render_template_string
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import date

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-real-use"
DB_NAME = "society.db"


def db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    con = db()
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'resident',
        flat TEXT,
        phone TEXT
    );
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        month TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending',
        paid_on TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Submitted',
        created_on TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS visitors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        visitor_name TEXT NOT NULL,
        flat TEXT NOT NULL,
        purpose TEXT,
        visit_date TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS notices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        created_on TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        description TEXT,
        expense_date TEXT NOT NULL
    );
    """)
    admin = cur.execute("SELECT id FROM users WHERE username='admin'").fetchone()
    if not admin:
        cur.execute(
            "INSERT INTO users(name,username,password,role,flat,phone) VALUES(?,?,?,?,?,?)",
            ("Society Admin", "admin", generate_password_hash("admin123"), "admin", "-", "-")
        )
    con.commit()
    con.close()


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin permission required.")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapper


BASE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Society Management System</title>
<style>
*{box-sizing:border-box} body{margin:0;font-family:Arial,sans-serif;background:#f3f6f8;color:#24323d}
header{background:#174c43;color:white;padding:18px 5%;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap}
header a{color:white;text-decoration:none;margin-left:14px}
main{max-width:1100px;margin:28px auto;padding:0 16px}
h1,h2{color:#174c43}.nav{display:flex;gap:12px;flex-wrap:wrap;margin:0 0 22px}
.nav a,.btn{background:#176b5b;color:white;padding:10px 14px;border:0;border-radius:6px;text-decoration:none;cursor:pointer;display:inline-block}
.card{background:white;padding:20px;border-radius:10px;box-shadow:0 2px 9px #0000000d;margin-bottom:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}
.stat{font-size:27px;font-weight:bold;color:#176b5b}
input,select,textarea{width:100%;padding:11px;margin:7px 0 14px;border:1px solid #cbd5d1;border-radius:6px}
label{font-weight:bold}button{font-size:14px}table{width:100%;border-collapse:collapse;background:white}
th,td{padding:11px;border-bottom:1px solid #e5eae8;text-align:left}th{background:#e5efeb}
.notice{background:#fff5d8;padding:12px;border-radius:6px;margin-bottom:10px}
.muted{color:#687780}.danger{background:#a63737}.inline{display:inline}
@media(max-width:600px){header{gap:10px}header a{margin:0 8px 0 0}table{font-size:13px}}
</style>
</head>
<body>
<header><strong>🏢 Society Management System</strong>
<div>{% if session.get('user_id') %}Welcome, {{session.get('name')}} | <a href="{{url_for('dashboard')}}">Dashboard</a> <a href="{{url_for('logout')}}">Logout</a>{% endif %}</div></header>
<main>
{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}
{% if session.get('user_id') %}
<nav class="nav">
<a href="{{url_for('dashboard')}}">Dashboard</a>
<a href="{{url_for('complaints')}}">Complaints</a>
<a href="{{url_for('payments')}}">Maintenance</a>
<a href="{{url_for('notices')}}">Notices</a>
{% if session.get('role')=='admin' %}
<a href="{{url_for('residents')}}">Residents</a><a href="{{url_for('visitors')}}">Visitors</a><a href="{{url_for('expenses')}}">Expenses</a>
{% endif %}
</nav>
{% endif %}
{{body|safe}}
</main>
</body></html>
"""


def page(body, **context):
    inner = render_template_string(body, **context)
    return render_template_string(BASE, body=inner)


@app.route("/")
def home():
    return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        flat = request.form.get("flat", "").strip()
        phone = request.form.get("phone", "").strip()
        if not all([name, username, password, flat]):
            flash("Please fill in all required fields.")
        else:
            con = db()
            try:
                con.execute(
                    "INSERT INTO users(name,username,password,role,flat,phone) VALUES(?,?,?,?,?,?)",
                    (name, username, generate_password_hash(password), "resident", flat, phone)
                )
                con.commit()
                flash("Registration successful. Please log in.")
                con.close()
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That username is already taken.")
            con.close()
    return page("""
    <div class="card" style="max-width:520px;margin:auto"><h1>Resident Registration</h1>
    <form method="post">
    <label>Full name *</label><input name="name" required>
    <label>Username *</label><input name="username" required>
    <label>Password *</label><input type="password" name="password" required>
    <label>Flat number *</label><input name="flat" required placeholder="e.g. A-101">
    <label>Phone</label><input name="phone">
    <button class="btn">Register</button>
    </form><p>Already registered? <a href="{{url_for('login')}}">Login</a></p></div>
    """)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        con = db()
        user = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        con.close()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            session["flat"] = user["flat"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.")
    return page("""
    <div class="card" style="max-width:460px;margin:auto"><h1>Login</h1>
    <form method="post"><label>Username</label><input name="username" required>
    <label>Password</label><input type="password" name="password" required>
    <button class="btn">Login</button></form>
    <p>New resident? <a href="{{url_for('register')}}">Create an account</a></p>
    <p class="muted">Demo admin: username <b>admin</b>, password <b>admin123</b></p></div>
    """)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    con = db()
    if session["role"] == "admin":
        residents = con.execute("SELECT COUNT(*) n FROM users WHERE role='resident'").fetchone()["n"]
        pending = con.execute("SELECT COUNT(*) n FROM complaints WHERE status!='Resolved'").fetchone()["n"]
        due = con.execute("SELECT COALESCE(SUM(amount),0) n FROM payments WHERE status='Pending'").fetchone()["n"]
        expense_total = con.execute("SELECT COALESCE(SUM(amount),0) n FROM expenses").fetchone()["n"]
        recent = con.execute("""SELECT complaints.*,users.name,users.flat FROM complaints
                                JOIN users ON users.id=complaints.user_id ORDER BY complaints.id DESC LIMIT 5""").fetchall()
        con.close()
        return page("""
        <h1>Admin Dashboard</h1><div class="grid">
        <div class="card">Residents<div class="stat">{{residents}}</div></div>
        <div class="card">Open complaints<div class="stat">{{pending}}</div></div>
        <div class="card">Pending maintenance (₹)<div class="stat">{{'%.2f'|format(due)}}</div></div>
        <div class="card">Recorded expenses (₹)<div class="stat">{{'%.2f'|format(expense_total)}}</div></div></div>
        <div class="card"><h2>Recent Complaints</h2>
        {% if recent %}<table><tr><th>Resident</th><th>Flat</th><th>Issue</th><th>Status</th></tr>
        {% for r in recent %}<tr><td>{{r.name}}</td><td>{{r.flat}}</td><td>{{r.category}}: {{r.description}}</td><td>{{r.status}}</td></tr>{% endfor %}</table>
        {% else %}<p>No complaints yet.</p>{% endif %}</div>
        """, residents=residents, pending=pending, due=due, expense_total=expense_total, recent=recent)
    user_id = session["user_id"]
    payments = con.execute("SELECT * FROM payments WHERE user_id=? ORDER BY id DESC LIMIT 5", (user_id,)).fetchall()
    complaints = con.execute("SELECT * FROM complaints WHERE user_id=? ORDER BY id DESC LIMIT 5", (user_id,)).fetchall()
    notices = con.execute("SELECT * FROM notices ORDER BY id DESC LIMIT 4").fetchall()
    con.close()
    return page("""
    <h1>Resident Dashboard</h1>
    <div class="grid"><div class="card"><h2>My Flat</h2><div class="stat">{{flat}}</div></div>
    <div class="card"><h2>My Complaints</h2><div class="stat">{{complaints|length}}</div></div></div>
    <div class="card"><h2>Recent Maintenance Records</h2>
    {% if payments %}<table><tr><th>Month</th><th>Amount</th><th>Status</th></tr>{% for p in payments %}<tr><td>{{p.month}}</td><td>₹{{'%.2f'|format(p.amount)}}</td><td>{{p.status}}</td></tr>{% endfor %}</table>{% else %}<p>No maintenance records available.</p>{% endif %}</div>
    <div class="card"><h2>My Complaints</h2>{% for c in complaints %}<p>#{{c.id}} — {{c.category}} — {{c.status}}</p>{% else %}<p>No complaints submitted.</p>{% endfor %}</div>
    <div class="card"><h2>Latest Notices</h2>{% for n in notices %}<h3>{{n.title}}</h3><p>{{n.message}}</p><small>{{n.created_on}}</small>{% else %}<p>No notices yet.</p>{% endfor %}</div>
    """, flat=session.get("flat"), payments=payments, complaints=complaints, notices=notices)


@app.route("/residents")
@login_required
@admin_required
def residents():
    con = db()
    rows = con.execute("SELECT id,name,username,flat,phone FROM users WHERE role='resident' ORDER BY name").fetchall()
    con.close()
    return page("""
    <div class="card"><h1>Resident and Flat Management</h1>
    <table><tr><th>Name</th><th>Username</th><th>Flat</th><th>Phone</th></tr>
    {% for r in rows %}<tr><td>{{r.name}}</td><td>{{r.username}}</td><td>{{r.flat}}</td><td>{{r.phone}}</td></tr>{% else %}<tr><td colspan="4">No residents registered.</td></tr>{% endfor %}</table></div>
    """, rows=rows)


@app.route("/complaints", methods=["GET", "POST"])
@login_required
def complaints():
    con = db()
    if request.method == "POST":
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        if category and description:
            con.execute("INSERT INTO complaints(user_id,category,description,status,created_on) VALUES(?,?,?,?,?)",
                        (session["user_id"], category, description, "Submitted", str(date.today())))
            con.commit()
            flash("Complaint submitted successfully.")
        else:
            flash("Enter both category and description.")
    if session["role"] == "admin":
        rows = con.execute("""SELECT complaints.*,users.name,users.flat FROM complaints
                              JOIN users ON users.id=complaints.user_id ORDER BY complaints.id DESC""").fetchall()
    else:
        rows = con.execute("SELECT * FROM complaints WHERE user_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
    con.close()
    return page("""
    <div class="card"><h1>Complaint Management</h1>
    {% if session.get('role')=='resident' %}<form method="post">
    <label>Category</label><select name="category" required><option value="">Select category</option>
    <option>Water</option><option>Electricity</option><option>Cleaning</option><option>Security</option><option>Plumbing</option><option>Other</option></select>
    <label>Description</label><textarea name="description" rows="3" required></textarea><button class="btn">Submit Complaint</button></form>{% endif %}
    <h2>Complaint Records</h2><table><tr><th>ID</th>{% if session.get('role')=='admin' %}<th>Resident / Flat</th>{% endif %}<th>Category</th><th>Description</th><th>Date</th><th>Status</th>{% if session.get('role')=='admin' %}<th>Update</th>{% endif %}</tr>
    {% for r in rows %}<tr><td>{{r.id}}</td>{% if session.get('role')=='admin' %}<td>{{r.name}} / {{r.flat}}</td>{% endif %}<td>{{r.category}}</td><td>{{r.description}}</td><td>{{r.created_on}}</td><td>{{r.status}}</td>
    {% if session.get('role')=='admin' %}<td><form method="post" action="{{url_for('update_complaint',cid=r.id)}}"><select name="status"><option>Submitted</option><option>Under Review</option><option>In Progress</option><option>Resolved</option></select><button class="btn">Save</button></form></td>{% endif %}</tr>{% else %}<tr><td colspan="7">No records.</td></tr>{% endfor %}</table></div>
    """, rows=rows)


@app.route("/complaints/<int:cid>/update", methods=["POST"])
@login_required
@admin_required
def update_complaint(cid):
    status = request.form.get("status", "Submitted")
    if status not in ["Submitted", "Under Review", "In Progress", "Resolved"]:
        status = "Submitted"
    con = db()
    con.execute("UPDATE complaints SET status=? WHERE id=?", (status, cid))
    con.commit()
    con.close()
    flash("Complaint status updated.")
    return redirect(url_for("complaints"))


@app.route("/payments", methods=["GET", "POST"])
@login_required
def payments():
    con = db()
    if request.method == "POST" and session["role"] == "admin":
        try:
            user_id = int(request.form["user_id"])
            amount = float(request.form["amount"])
            month = request.form["month"].strip()
            if amount <= 0 or not month:
                raise ValueError()
            con.execute("INSERT INTO payments(user_id,amount,month,status) VALUES(?,?,?,?)",
                        (user_id, amount, month, "Pending"))
            con.commit()
            flash("Maintenance record added.")
        except (ValueError, KeyError):
            flash("Enter valid maintenance details.")
    if session["role"] == "admin":
        rows = con.execute("""SELECT payments.*,users.name,users.flat FROM payments
                              JOIN users ON users.id=payments.user_id ORDER BY payments.id DESC""").fetchall()
        users = con.execute("SELECT id,name,flat FROM users WHERE role='resident' ORDER BY name").fetchall()
    else:
        rows = con.execute("SELECT * FROM payments WHERE user_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
        users = []
    con.close()
    return page("""
    <div class="card"><h1>Maintenance Management</h1>
    {% if session.get('role')=='admin' %}<h2>Add Maintenance Due</h2><form method="post">
    <label>Resident</label><select name="user_id" required>{% for u in users %}<option value="{{u.id}}">{{u.name}} ({{u.flat}})</option>{% endfor %}</select>
    <label>Amount (₹)</label><input type="number" name="amount" min="1" step="0.01" required>
    <label>Billing month</label><input name="month" placeholder="December 2026" required>
    <button class="btn">Add Record</button></form>{% endif %}
    <h2>Maintenance Records</h2><table><tr><th>Month</th>{% if session.get('role')=='admin' %}<th>Resident / Flat</th>{% endif %}<th>Amount</th><th>Status</th>{% if session.get('role')=='admin' %}<th>Action</th>{% endif %}</tr>
    {% for p in rows %}<tr><td>{{p.month}}</td>{% if session.get('role')=='admin' %}<td>{{p.name}} / {{p.flat}}</td>{% endif %}<td>₹{{'%.2f'|format(p.amount)}}</td><td>{{p.status}}</td>
    {% if session.get('role')=='admin' %}<td>{% if p.status=='Pending' %}<form method="post" action="{{url_for('mark_paid',pid=p.id)}}"><button class="btn">Mark Paid</button></form>{% else %}Paid{% endif %}</td>{% endif %}</tr>{% else %}<tr><td colspan="5">No maintenance records.</td></tr>{% endfor %}</table></div>
    """, rows=rows, users=users)


@app.route("/payments/<int:pid>/paid", methods=["POST"])
@login_required
@admin_required
def mark_paid(pid):
    con = db()
    con.execute("UPDATE payments SET status='Paid',paid_on=? WHERE id=?", (str(date.today()), pid))
    con.commit()
    con.close()
    flash("Payment marked as paid.")
    return redirect(url_for("payments"))


@app.route("/visitors", methods=["GET", "POST"])
@login_required
@admin_required
def visitors():
    con = db()
    if request.method == "POST":
        name = request.form.get("visitor_name", "").strip()
        flat = request.form.get("flat", "").strip()
        purpose = request.form.get("purpose", "").strip()
        if name and flat:
            con.execute("INSERT INTO visitors(visitor_name,flat,purpose,visit_date) VALUES(?,?,?,?)",
                        (name, flat, purpose, str(date.today())))
            con.commit()
            flash("Visitor entry saved.")
        else:
            flash("Visitor name and flat are required.")
    rows = con.execute("SELECT * FROM visitors ORDER BY id DESC").fetchall()
    con.close()
    return page("""
    <div class="card"><h1>Visitor Management</h1><form method="post">
    <label>Visitor name</label><input name="visitor_name" required><label>Flat number</label><input name="flat" required>
    <label>Purpose</label><input name="purpose"><button class="btn">Add Visitor</button></form>
    <h2>Visitor Log</h2><table><tr><th>Name</th><th>Flat</th><th>Purpose</th><th>Date</th></tr>
    {% for v in rows %}<tr><td>{{v.visitor_name}}</td><td>{{v.flat}}</td><td>{{v.purpose}}</td><td>{{v.visit_date}}</td></tr>{% else %}<tr><td colspan="4">No visitor entries.</td></tr>{% endfor %}</table></div>
    """, rows=rows)


@app.route("/notices", methods=["GET", "POST"])
@login_required
def notices():
    con = db()
    if request.method == "POST" and session["role"] == "admin":
        title = request.form.get("title", "").strip()
        message = request.form.get("message", "").strip()
        if title and message:
            con.execute("INSERT INTO notices(title,message,created_on) VALUES(?,?,?)",
                        (title, message, str(date.today())))
            con.commit()
            flash("Notice published.")
        else:
            flash("Enter notice title and message.")
    rows = con.execute("SELECT * FROM notices ORDER BY id DESC").fetchall()
    con.close()
    return page("""
    <div class="card"><h1>Notices and Announcements</h1>
    {% if session.get('role')=='admin' %}<form method="post"><label>Title</label><input name="title" required>
    <label>Message</label><textarea name="message" rows="3" required></textarea><button class="btn">Publish Notice</button></form>{% endif %}
    {% for n in rows %}<div class="notice"><h2>{{n.title}}</h2><p>{{n.message}}</p><small>{{n.created_on}}</small></div>{% else %}<p>No announcements.</p>{% endfor %}</div>
    """, rows=rows)


@app.route("/expenses", methods=["GET", "POST"])
@login_required
@admin_required
def expenses():
    con = db()
    if request.method == "POST":
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        try:
            amount = float(request.form.get("amount", ""))
            if not category or amount <= 0:
                raise ValueError()
            con.execute("INSERT INTO expenses(category,amount,description,expense_date) VALUES(?,?,?,?)",
                        (category, amount, description, str(date.today())))
            con.commit()
            flash("Expense recorded.")
        except ValueError:
            flash("Enter a category and a valid positive amount.")
    rows = con.execute("SELECT * FROM expenses ORDER BY id DESC").fetchall()
    total = con.execute("SELECT COALESCE(SUM(amount),0) total FROM expenses").fetchone()["total"]
    con.close()
    return page("""
    <div class="card"><h1>Society Expense Management</h1><form method="post">
    <label>Category</label><input name="category" required placeholder="Cleaning / Electricity / Repairs">
    <label>Amount (₹)</label><input type="number" name="amount" min="0.01" step="0.01" required>
    <label>Description</label><textarea name="description"></textarea><button class="btn">Record Expense</button></form>
    <h2>Expense Records</h2><p><b>Total expenses: ₹{{'%.2f'|format(total)}}</b></p>
    <table><tr><th>Category</th><th>Amount</th><th>Description</th><th>Date</th></tr>
    {% for e in rows %}<tr><td>{{e.category}}</td><td>₹{{'%.2f'|format(e.amount)}}</td><td>{{e.description}}</td><td>{{e.expense_date}}</td></tr>{% else %}<tr><td colspan="4">No expenses recorded.</td></tr>{% endfor %}</table></div>
    """, rows=rows, total=total)


if __name__ == "__main__":
    init_db()
    print("Society Management System is starting...")
    print("Admin login: username=admin, password=admin123")
    app.run(debug=True)
