"""TaskTracker - small Flask app used as the system under test for SQE Assignment 3."""  # module description
import re  # regular expressions for username/email checks
import sqlite3  # built-in database
from flask import Flask, request, session, redirect, url_for, render_template, jsonify  # Flask tools
from werkzeug.security import generate_password_hash, check_password_hash  # password hashing

app = Flask(__name__)  # create the Flask application
app.secret_key = "sqe-assignment-3-secret"  # secret key needed for login sessions
DB_PATH = "tasktracker.db"  # database file name (tests may change it)
MAX_FAILED_LOGINS = 3  # account locks after this many wrong passwords in a row
PRIORITIES = ("low", "medium", "high")  # allowed task priorities
ALLOWED_TRANSITIONS = {  # state machine for task status
    "todo": ["inprogress"],  # todo can only move to inprogress
    "inprogress": ["done", "todo"],  # inprogress can finish or go back to todo
    "done": [],  # done is a final state
}


def get_db():  # open a database connection
    conn = sqlite3.connect(DB_PATH)  # connect to the sqlite file
    conn.row_factory = sqlite3.Row  # allow access to columns by name
    return conn  # give the connection back


def init_db():  # create tables if they do not exist
    conn = get_db()  # open connection
    conn.executescript(  # run several SQL statements
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            failed_logins INTEGER DEFAULT 0,
            locked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'todo');
        """
    )
    conn.commit()  # save changes
    conn.close()  # close connection


def validate_password(pw):  # WHITE-BOX TARGET (Task 2): contains conditions and a loop
    errors = []  # list of problems found
    if len(pw) < 8:  # decision 1: too short
        errors.append("Password must be at least 8 characters")  # record error
    elif len(pw) > 16:  # decision 2: too long
        errors.append("Password must be at most 16 characters")  # record error
    has_digit = False  # becomes True when a digit is found
    has_upper = False  # becomes True when an uppercase letter is found
    for ch in pw:  # decision 3: loop over every character
        if ch.isdigit():  # decision 4: character is a digit
            has_digit = True  # remember it
        elif ch.isupper():  # decision 5: character is uppercase
            has_upper = True  # remember it
    if not has_digit:  # decision 6: no digit found
        errors.append("Password must contain a digit")  # record error
    if not has_upper:  # decision 7: no uppercase found
        errors.append("Password must contain an uppercase letter")  # record error
    return errors  # empty list means valid


def validate_registration(username, password, email):  # check all registration fields
    errors = []  # collect errors
    if not re.fullmatch(r"[A-Za-z0-9]{4,12}", username or ""):  # 4-12 letters/digits only
        errors.append("Username must be 4-12 letters or digits")  # record error
    errors += validate_password(password or "")  # add password errors
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", email or ""):  # simple email pattern
        errors.append("Invalid email address")  # record error
    return errors  # return all errors


def register_user(username, password, email):  # create a user, returns (ok, message, http_code)
    errors = validate_registration(username, password, email)  # validate inputs
    if errors:  # any validation problem
        return False, "; ".join(errors), 400  # bad request
    conn = get_db()  # open database
    try:  # try to insert
        conn.execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",
                     (username, email, generate_password_hash(password)))  # save user
        conn.commit()  # save changes
    except sqlite3.IntegrityError:  # username already exists
        return False, "Username already taken", 409  # conflict
    finally:  # always run
        conn.close()  # close connection
    return True, "Registered", 201  # success


def login_user(username, password):  # check credentials, returns (ok, message, code, user_id)
    conn = get_db()  # open database
    user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()  # find user
    if user is None:  # unknown username
        conn.close()  # close connection
        return False, "Invalid credentials", 401, None  # unauthorized
    if user["locked"]:  # account is locked
        conn.close()  # close connection
        return False, "Account locked", 423, None  # locked
    if check_password_hash(user["password_hash"], password or ""):  # password correct
        conn.execute("UPDATE users SET failed_logins=0 WHERE id=?", (user["id"],))  # reset counter
        conn.commit()  # save
        conn.close()  # close
        return True, "Logged in", 200, user["id"]  # success
    fails = user["failed_logins"] + 1  # one more wrong attempt
    locked = 1 if fails >= MAX_FAILED_LOGINS else 0  # lock at the limit
    conn.execute("UPDATE users SET failed_logins=?, locked=? WHERE id=?", (fails, locked, user["id"]))  # store
    conn.commit()  # save
    conn.close()  # close
    return False, "Invalid credentials", 401, None  # unauthorized


def validate_task(title, priority):  # check task fields
    if not title or not title.strip():  # empty title
        return "Title is required"  # error text
    if len(title) > 50:  # too long
        return "Title must be at most 50 characters"  # error text
    if priority not in PRIORITIES:  # unknown priority
        return "Priority must be low, medium or high"  # error text
    return None  # no error


def current_user():  # id of the logged-in user or None
    return session.get("user_id")  # read from session


# ----------------------------- HTML pages -----------------------------
@app.route("/")  # home page
def home():  # redirect to tasks or login
    return redirect(url_for("tasks_page" if current_user() else "login_page"))  # choose target


@app.route("/register", methods=["GET", "POST"])  # registration page
def register_page():  # show form / handle submit
    if request.method == "POST":  # form submitted
        ok, msg, code = register_user(request.form.get("username", ""), request.form.get("password", ""),
                                      request.form.get("email", ""))  # try to register
        if ok:  # success
            return redirect(url_for("login_page", registered=1))  # go to login
        return render_template("register.html", error=msg), code  # show error
    return render_template("register.html", error=None)  # empty form


@app.route("/login", methods=["GET", "POST"])  # login page
def login_page():  # show form / handle submit
    if request.method == "POST":  # form submitted
        ok, msg, code, uid = login_user(request.form.get("username", ""), request.form.get("password", ""))  # check
        if ok:  # success
            session["user_id"] = uid  # remember user
            return redirect(url_for("tasks_page"))  # go to tasks
        return render_template("login.html", error=msg, registered=False), code  # show error
    return render_template("login.html", error=None, registered=request.args.get("registered"))  # form


@app.route("/logout")  # logout link
def logout():  # clear session
    session.clear()  # forget the user
    return redirect(url_for("login_page"))  # back to login


@app.route("/tasks", methods=["GET", "POST"])  # task list page
def tasks_page():  # list and create tasks
    uid = current_user()  # who is logged in
    if not uid:  # nobody
        return redirect(url_for("login_page"))  # must log in
    error = None  # no error yet
    code = 200  # default status
    conn = get_db()  # open database
    if request.method == "POST":  # add-task form
        title = request.form.get("title", "")  # read title
        priority = request.form.get("priority", "low")  # read priority
        error = validate_task(title, priority)  # validate
        if error:  # invalid
            code = 400  # bad request
        else:  # valid
            conn.execute("INSERT INTO tasks(user_id,title,priority) VALUES(?,?,?)", (uid, title, priority))  # save
            conn.commit()  # save changes
    rows = conn.execute("SELECT * FROM tasks WHERE user_id=? ORDER BY id", (uid,)).fetchall()  # load tasks
    conn.close()  # close
    return render_template("tasks.html", tasks=rows, error=error), code  # show page


@app.route("/tasks/<int:tid>/delete", methods=["POST"])  # delete from the page
def delete_task_page(tid):  # remove task
    uid = current_user()  # who is logged in
    if not uid:  # nobody
        return redirect(url_for("login_page"))  # must log in
    conn = get_db()  # open database
    conn.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (tid, uid))  # delete own task
    conn.commit()  # save
    conn.close()  # close
    return redirect(url_for("tasks_page"))  # back to list


# ------------------------------ REST API ------------------------------
@app.route("/api/register", methods=["POST"])  # API: register
def api_register():  # JSON registration
    d = request.get_json(silent=True) or {}  # read JSON body
    ok, msg, code = register_user(d.get("username", ""), d.get("password", ""), d.get("email", ""))  # register
    return jsonify(success=ok, message=msg), code  # JSON answer


@app.route("/api/login", methods=["POST"])  # API: login
def api_login():  # JSON login
    d = request.get_json(silent=True) or {}  # read JSON body
    ok, msg, code, uid = login_user(d.get("username", ""), d.get("password", ""))  # check
    if ok:  # success
        session["user_id"] = uid  # cookie session
    return jsonify(success=ok, message=msg), code  # JSON answer


@app.route("/api/tasks", methods=["GET", "POST"])  # API: list / create
def api_tasks():  # collection endpoint
    uid = current_user()  # who is logged in
    if not uid:  # nobody
        return jsonify(message="Login required"), 401  # unauthorized
    conn = get_db()  # open database
    if request.method == "POST":  # create
        d = request.get_json(silent=True) or {}  # read body
        error = validate_task(d.get("title"), d.get("priority", "low"))  # validate
        if error:  # invalid
            conn.close()  # close
            return jsonify(message=error), 400  # bad request
        cur = conn.execute("INSERT INTO tasks(user_id,title,priority) VALUES(?,?,?)",
                           (uid, d["title"], d.get("priority", "low")))  # insert
        conn.commit()  # save
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (cur.lastrowid,)).fetchone()  # reload
        conn.close()  # close
        return jsonify(dict(row)), 201  # created
    rows = conn.execute("SELECT * FROM tasks WHERE user_id=? ORDER BY id", (uid,)).fetchall()  # list
    conn.close()  # close
    return jsonify([dict(r) for r in rows]), 200  # all tasks


@app.route("/api/tasks/<int:tid>", methods=["GET", "PUT", "DELETE"])  # API: single task
def api_task(tid):  # item endpoint
    uid = current_user()  # who is logged in
    if not uid:  # nobody
        return jsonify(message="Login required"), 401  # unauthorized
    conn = get_db()  # open database
    row = conn.execute("SELECT * FROM tasks WHERE id=? AND user_id=?", (tid, uid)).fetchone()  # find own task
    if row is None:  # missing
        conn.close()  # close
        return jsonify(message="Task not found"), 404  # not found
    if request.method == "GET":  # read
        conn.close()  # close
        return jsonify(dict(row)), 200  # the task
    if request.method == "DELETE":  # delete
        conn.execute("DELETE FROM tasks WHERE id=?", (tid,))  # remove
        conn.commit()  # save
        conn.close()  # close
        return jsonify(message="Deleted"), 200  # ok
    d = request.get_json(silent=True) or {}  # PUT body
    title = d.get("title", row["title"])  # new or old title
    priority = d.get("priority", row["priority"])  # new or old priority
    status = d.get("status", row["status"])  # new or old status
    error = validate_task(title, priority)  # validate fields
    if error:  # invalid
        conn.close()  # close
        return jsonify(message=error), 400  # bad request
    if status != row["status"] and status not in ALLOWED_TRANSITIONS.get(row["status"], []):  # illegal move
        conn.close()  # close
        return jsonify(message=f"Cannot move from {row['status']} to {status}"), 409  # conflict
    conn.execute("UPDATE tasks SET title=?, priority=?, status=? WHERE id=?", (title, priority, status, tid))  # save
    conn.commit()  # save
    updated = conn.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()  # reload
    conn.close()  # close
    return jsonify(dict(updated)), 200  # updated task


init_db()  # make sure tables exist at start-up

if __name__ == "__main__":  # run directly
    app.run(host="127.0.0.1", port=5000)  # local server on port 5000
