import os
import secrets
from functools import wraps

import psycopg
from psycopg import sql
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-only-change-me")

# The allowlist keeps dynamic CRUD identifiers under application control.
ENTITIES = {
    "departments": {"table": "department", "pk": "department_id", "fields": [("name","Name","text"),("cost_center","Cost center","text")]},
    "employees": {"table": "employee", "pk": "employee_id", "fields": [
        ("department_id","Department ID","number"),("manager_id","Manager ID (optional)","number"),
        ("first_name","First name","text"),("last_name","Last name","text"),("email","Email","email"),
        ("job_title","Job title","text"),("hire_date","Hire date","date"),("employment_status","Status","text")]},
    "periods": {"table": "evaluation_period", "pk": "period_id", "fields": [
        ("name","Name","text"),("start_date","Start date","date"),("end_date","End date","date"),("status","Status: planned/open/closed","text")]},
    "criteria": {"table": "criterion", "pk": "criterion_id", "fields": [
        ("name","Name","text"),("description","Description","textarea"),("weight","Weight (%)","number"),("is_active","Active (true/false)","text")]},
    "evaluations": {"table": "evaluation", "pk": "evaluation_id", "fields": [
        ("employee_id","Employee ID","number"),("reviewer_id","Reviewer ID","number"),("period_id","Period ID","number"),
        ("submitted_at","Submitted at (optional ISO timestamp)","text"),("status","Status: draft/submitted/acknowledged","text"),("overall_comment","Comment","textarea")]},
    "goals": {"table": "goal", "pk": "goal_id", "fields": [
        ("employee_id","Employee ID","number"),("period_id","Period ID","number"),("title","Title","text"),
        ("description","Description","textarea"),("target_date","Target date","date"),
        ("completion_percent","Completion (%)","number"),("status","Status: not_started/in_progress/completed/deferred","text")]},
}

def get_db():
    return psycopg.connect(host="db", dbname="performance_db", user="performance_app", password=os.environ["DB_PASSWORD"])

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin":
            abort(403)
        return fn(*args, **kwargs)
    return wrapped

def csrf_check():
    if not secrets.compare_digest(session.get("csrf", ""), request.form.get("csrf", "")):
        abort(400, "Invalid form token")

@app.before_request
def csrf_seed():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)

@app.get("/")
def index():
    if "user_id" not in session:
        return redirect(url_for("login"))
    if session.get("role") == "admin":
        return redirect(url_for("admin_home"))
    return redirect(url_for("my_profile"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        csrf_check()
        username, password = request.form.get("username","").strip(), request.form.get("password","")
        with get_db() as conn:
            row = conn.execute("""
                SELECT u.user_id,u.employee_id,u.username,u.password_hash,u.app_role,e.first_name,e.last_name
                FROM user_account u JOIN employee e USING(employee_id)
                WHERE u.username=%s AND u.is_active=TRUE
            """, (username,)).fetchone()
        if row and check_password_hash(row[3], password):
            session.clear()
            session.update(user_id=row[0], employee_id=row[1], username=row[2], role=row[4],
                           display_name=f"{row[5]} {row[6]}", csrf=secrets.token_urlsafe(24))
            return redirect(url_for("index"))
        flash("Invalid username or password.", "error")
    return render_template("login.html", csrf=session["csrf"])

@app.post("/logout")
@login_required
def logout():
    csrf_check()
    session.clear()
    return redirect(url_for("login"))

@app.get("/me")
@login_required
def my_profile():
    with get_db() as conn:
        employee = conn.execute("""
            SELECT e.employee_id,e.first_name,e.last_name,e.email,e.job_title,e.hire_date,e.employment_status,d.name
            FROM employee e JOIN department d USING(department_id) WHERE e.employee_id=%s
        """, (session["employee_id"],)).fetchone()
        evaluations = conn.execute("""
            SELECT p.name,ev.status,ev.submitted_at,round(avg(es.score)::numeric,2) AS average
            FROM evaluation ev JOIN evaluation_period p USING(period_id)
            LEFT JOIN evaluation_score es USING(evaluation_id)
            WHERE ev.employee_id=%s GROUP BY p.name,ev.status,ev.submitted_at ORDER BY p.name
        """, (session["employee_id"],)).fetchall()
        goals = conn.execute("SELECT title,completion_percent,status,target_date FROM goal WHERE employee_id=%s ORDER BY target_date", (session["employee_id"],)).fetchall()
    return render_template("profile.html", employee=employee, evaluations=evaluations, goals=goals)

@app.get("/admin")
@admin_required
def admin_home():
    return render_template("admin.html", entities=ENTITIES)

@app.route("/admin/<entity>", methods=["GET","POST"])
@admin_required
def entity_list(entity):
    cfg = ENTITIES.get(entity)
    if not cfg: abort(404)
    table, pk = cfg["table"], cfg["pk"]
    field_names = [f[0] for f in cfg["fields"]]
    if request.method == "POST":
        csrf_check()
        action = request.form.get("action")
        if action == "delete":
            row_id = request.form.get("id", type=int)
            with get_db() as conn:
                conn.execute(sql.SQL("DELETE FROM {} WHERE {}=%s").format(sql.Identifier(table), sql.Identifier(pk)), (row_id,))
            flash("Record deleted.", "success")
            return redirect(url_for("entity_list", entity=entity))
        if action == "save":
            row_id = request.form.get("id", type=int)
            values=[]
            for name, label, kind in cfg["fields"]:
                raw=request.form.get(name, "").strip()
                values.append(None if raw == "" else raw)
            with get_db() as conn:
                if row_id:
                    assignments=sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(n)) for n in field_names)
                    conn.execute(sql.SQL("UPDATE {} SET {} WHERE {}=%s").format(sql.Identifier(table), assignments, sql.Identifier(pk)), (*values,row_id))
                else:
                    columns=sql.SQL(",").join(map(sql.Identifier,field_names))
                    placeholders=sql.SQL(",").join(sql.Placeholder() for _ in field_names)
                    conn.execute(sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(sql.Identifier(table),columns,placeholders),values)
            flash("Record saved.", "success")
            return redirect(url_for("entity_list", entity=entity))
        abort(400)
    edit_id=request.args.get("edit", type=int)
    edit_row=None
    with get_db() as conn:
        rows=conn.execute(sql.SQL("SELECT {},{} FROM {} ORDER BY {}").format(sql.Identifier(pk),sql.SQL(",").join(map(sql.Identifier,field_names)),sql.Identifier(table),sql.Identifier(pk))).fetchall()
        if edit_id:
            edit_row=conn.execute(sql.SQL("SELECT {} FROM {} WHERE {}=%s").format(sql.SQL(",").join(map(sql.Identifier,field_names)),sql.Identifier(table),sql.Identifier(pk)),(edit_id,)).fetchone()
    return render_template("entity.html", entity=entity, cfg=cfg, rows=rows, edit_id=edit_id, edit_row=edit_row, csrf=session["csrf"])

@app.errorhandler(403)
def forbidden(_):
    return render_template("message.html", title="Access denied", message="This account does not have permission to perform that action."),403

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
