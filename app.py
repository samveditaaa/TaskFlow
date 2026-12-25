"""TaskFlow Flask REST API: per-user projects, tasks and analytics."""
import os
import secrets
import sqlite3
from pathlib import Path
from datetime import date
from flask import Flask, g, jsonify, request, render_template, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    DATABASE=os.getenv("DATABASE_PATH", str(Path(__file__).with_name("taskflow.sqlite3"))),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("HTTPS_ONLY") == "1",
    MAX_CONTENT_LENGTH=32768,
)
PRIORITIES = {"Low", "Medium", "High"}
STATUSES = {"Pending", "In progress", "Completed"}

def db():
    if "connection" not in g:
        g.connection = sqlite3.connect(app.config["DATABASE"])
        g.connection.row_factory = sqlite3.Row
        g.connection.execute("PRAGMA foreign_keys=ON")
    return g.connection

@app.teardown_appcontext
def close_connection(_error):
    connection = g.pop("connection", None)
    if connection: connection.close()

def init_db():
    with app.app_context():
        db().executescript("""
          CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, name TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, title TEXT NOT NULL, priority TEXT NOT NULL, status TEXT NOT NULL, due TEXT NOT NULL DEFAULT '');
          CREATE INDEX IF NOT EXISTS ix_projects_user ON projects(user_id);
          CREATE INDEX IF NOT EXISTS ix_tasks_project ON tasks(project_id);
        """)
        db().commit()

def error(message, code=400):
    return jsonify(error=message), code

def payload():
    value = request.get_json(silent=True)
    return value if isinstance(value, dict) else None

@app.before_request
def guard():
    if not request.path.startswith("/api/"): return
    if request.method in {"POST","PUT","PATCH","DELETE"} and not request.is_json:
        return error("Request must contain JSON.",415)
    if request.path in {"/api/register","/api/login"}: return
    if not session.get("uid"): return error("Please sign in.",401)
    if request.method in {"POST","PUT","PATCH","DELETE"}:
        token = request.headers.get("X-CSRF-Token","")
        if not token or not secrets.compare_digest(token,session.get("csrf","")):
            return error("Invalid CSRF token.",403)

@app.get("/")
def home(): return render_template("index.html")

def authenticate(uid):
    session.clear()
    session["uid"] = uid
    session["csrf"] = secrets.token_urlsafe(32)
    return jsonify(ok=True, csrf=session["csrf"])

@app.post("/api/register")
def register():
    data = payload()
    if data is None: return error("JSON object required.")
    email = data.get("email")
    password = data.get("password")
    if not isinstance(email,str) or not (3 <= len(email) <= 254) or "@" not in email or " " in email:
        return error("Enter a valid email.")
    if not isinstance(password,str) or not 8 <= len(password) <= 128:
        return error("Password must be 8–128 characters.")
    try:
        cursor = db().execute("INSERT INTO users(email,password) VALUES(?,?)",(email.strip().lower(),generate_password_hash(password)))
        db().commit()
    except sqlite3.IntegrityError:
        return error("Email already registered.",409)
    response = authenticate(cursor.lastrowid)
    response.status_code = 201
    return response

@app.post("/api/login")
def login():
    data = payload()
    if data is None: return error("JSON object required.")
    email = str(data.get("email","")).strip().lower()
    row = db().execute("SELECT id,password FROM users WHERE email=?",(email,)).fetchone()
    if not row or not check_password_hash(row["password"],str(data.get("password",""))):
        return error("Invalid login.",401)
    return authenticate(row["id"])

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)

@app.get("/api/me")
def me():
    row = db().execute("SELECT email FROM users WHERE id=?",(session["uid"],)).fetchone()
    if not row: return error("Account not found.",401)
    return jsonify(email=row["email"],csrf=session["csrf"])

def own_project(pid):
    return db().execute("SELECT id FROM projects WHERE id=? AND user_id=?",(pid,session["uid"])).fetchone()

def own_task(tid):
    return db().execute("""SELECT t.id FROM tasks t JOIN projects p ON p.id=t.project_id
                           WHERE t.id=? AND p.user_id=?""",(tid,session["uid"])).fetchone()

@app.route("/api/projects",methods=["GET","POST"])
@app.route("/api/projects/<int:pid>",methods=["PUT","DELETE"])
def projects(pid=None):
    if request.method=="GET":
        rows=db().execute("""SELECT p.id,p.name,COUNT(t.id) task_count,
            SUM(CASE WHEN t.status='Completed' THEN 1 ELSE 0 END) completed_count
            FROM projects p LEFT JOIN tasks t ON t.project_id=p.id
            WHERE p.user_id=? GROUP BY p.id ORDER BY p.id DESC""",(session["uid"],)).fetchall()
        return jsonify([dict(r) for r in rows])
    if pid is not None and not own_project(pid): return error("Project not found.",404)
    if request.method=="DELETE":
        db().execute("DELETE FROM projects WHERE id=?",(pid,))
        db().commit()
        return jsonify(ok=True)
    data=payload()
    name=data.get("name") if data else None
    if not isinstance(name,str) or not 1<=len(name.strip())<=120: return error("Project name must be 1–120 characters.")
    if pid is None:
        pid=db().execute("INSERT INTO projects(user_id,name) VALUES(?,?)",(session["uid"],name.strip())).lastrowid
        code=201
    else:
        db().execute("UPDATE projects SET name=? WHERE id=?",(name.strip(),pid))
        code=200
    db().commit()
    return jsonify(id=pid,name=name.strip()),code

@app.route("/api/tasks",methods=["GET","POST"])
@app.route("/api/tasks/<int:tid>",methods=["PUT","DELETE"])
def tasks(tid=None):
    if request.method=="GET":
        rows=db().execute("""SELECT t.*,p.name project FROM tasks t JOIN projects p ON p.id=t.project_id
             WHERE p.user_id=? ORDER BY t.id DESC""",(session["uid"],)).fetchall()
        return jsonify([dict(r) for r in rows])
    if tid is not None and not own_task(tid): return error("Task not found.",404)
    if request.method=="DELETE":
        db().execute("DELETE FROM tasks WHERE id=?",(tid,))
        db().commit()
        return jsonify(ok=True)
    data=payload()
    if data is None: return error("JSON object required.")
    title,priority,status=data.get("title"),data.get("priority"),data.get("status")
    pid,due=data.get("project_id"),data.get("due","")
    if not isinstance(title,str) or not 1<=len(title.strip())<=200: return error("Task title must be 1–200 characters.")
    if priority not in PRIORITIES or status not in STATUSES: return error("Invalid status or priority.")
    if not isinstance(pid,int) or not own_project(pid): return error("Project not found.",404)
    if not isinstance(due,str): return error("Invalid date.")
    if due:
        try:
            if date.fromisoformat(due).isoformat()!=due: raise ValueError()
        except ValueError: return error("Use a valid YYYY-MM-DD date.")
    if tid is None:
        tid=db().execute("INSERT INTO tasks(project_id,title,priority,status,due) VALUES(?,?,?,?,?)",
                         (pid,title.strip(),priority,status,due)).lastrowid
        code=201
    else:
        db().execute("UPDATE tasks SET project_id=?,title=?,priority=?,status=?,due=? WHERE id=?",
                     (pid,title.strip(),priority,status,due,tid))
        code=200
    db().commit()
    return jsonify(id=tid),code

@app.get("/api/summary")
def summary():
    rows=db().execute("""SELECT t.status,COUNT(*) amount FROM tasks t JOIN projects p ON p.id=t.project_id
                          WHERE p.user_id=? GROUP BY t.status""",(session["uid"],)).fetchall()
    counts={"Pending":0,"In progress":0,"Completed":0}
    counts.update({r["status"]:r["amount"] for r in rows})
    total=sum(counts.values())
    return jsonify(total=total,statuses=counts,completion_rate=round(100*counts["Completed"]/total) if total else 0)

@app.errorhandler(413)
def oversized(_e): return error("Request too large.",413)

init_db()
if __name__=="__main__":
    app.run(debug=os.getenv("FLASK_DEBUG")=="1")
