import os
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

import psycopg
from psycopg import sql
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-only-change-me")

# The allowlist keeps dynamic CRUD identifiers under application control.
ENTITIES = {
    "departments": {"table": "department", "pk": "department_id", "fields": [("name","Name","text"),("cost_center","Cost center","text")]},
    "employees": {"table": "employee", "pk": "employee_id", "fields": [
        ("department_id","Department (ID — name)","select"),("manager_id","Manager (optional)","select"),
        ("first_name","First name","text"),("last_name","Last name","text"),("email","Email","email"),
        ("job_title","Job title","text"),("hire_date","Hire date","date"),("employment_status","Status","select")]},
    "periods": {"table": "evaluation_period", "pk": "period_id", "fields": [
        ("name","Name","text"),("start_date","Start date","date"),("end_date","End date","date"),("status","Status","select")]},
    "criteria": {"table": "criterion", "pk": "criterion_id", "fields": [
        ("name","Name","text"),("description","Description","textarea"),("weight","Weight (%)","number"),("is_active","Active","select")]},
    "evaluations": {"table": "evaluation", "pk": "evaluation_id", "fields": [
        ("employee_id","Employee (ID — name)","select"),("reviewer_id","Reviewer (ID — name)","select"),("period_id","Period (ID — name)","select"),
        ("submitted_at","Submitted at (optional ISO timestamp)","text"),("status","Status","select"),("overall_comment","Comment","textarea")]},
    "goals": {"table": "goal", "pk": "goal_id", "fields": [
        ("employee_id","Employee (ID — name)","select"),("period_id","Period (ID — name)","select"),("title","Title","text"),
        ("description","Description","textarea"),("target_date","Target date","date"),
        ("completion_percent","Completion (%)","number"),("status","Status","select")]},
}

STATUS_CHOICES = {
    "employees": ("employment_status", [("active", "Working"), ("on_leave", "On leave"), ("terminated", "Terminated")]),
    "criteria": ("is_active", [("true", "Active"), ("false", "Inactive")]),
    "periods": ("status", [("planned", "Planned"), ("open", "Open"), ("closed", "Closed")]),
    "evaluations": ("status", [("draft", "Draft"), ("submitted", "Submitted"), ("acknowledged", "Acknowledged")]),
    "goals": ("status", [("not_started", "Not started"), ("in_progress", "In progress"), ("completed", "Completed"), ("deferred", "Deferred")]),
}

ROLE_PERMISSIONS = {
    "admin": {entity: "write" for entity in ENTITIES},
    "hr": {"departments": "write", "employees": "write", "periods": "write", "criteria": "write",
           "evaluations": "read", "goals": "read"},
    "reviewer": {"employees": "read", "periods": "read", "criteria": "read",
                 "evaluations": "scoped_write", "goals": "scoped_write"},
    "standard": {},
}

@app.context_processor
def inject_navigation():
    allowed = ROLE_PERMISSIONS.get(session.get("role"), {})
    return {"nav_entities": {key: ENTITIES[key] for key in allowed}}

def get_db():
    return psycopg.connect(host="db", dbname="performance_db", user="performance_app", password=os.environ["DB_PASSWORD"])

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def role_required(*roles):
    def decorate(fn):
        @wraps(fn)
        @login_required
        def wrapped(*args, **kwargs):
            if session.get("role") not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return decorate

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

def integrity_error_message(exc, cfg, action):
    diag = getattr(exc, "diag", None)
    constraint = getattr(diag, "constraint_name", "") or ""
    column = getattr(diag, "column_name", None)
    fields = {field[0]: field[1] for field in cfg["fields"]}
    field_name = column if column in fields else next(
        (name for name in fields if f"_{name}_" in f"_{constraint}_"), None
    )
    label = fields.get(field_name, "Value")

    if constraint == "evaluation_period_check":
        return "End Date must be on or after Start Date."
    if constraint == "evaluation_check":
        return "Employee ID and Reviewer ID must be different."
    if constraint.endswith("_fkey"):
        if action == "delete":
            return "Cannot delete: this record is used by another record."
        return f"{label} does not exist."
    if constraint.endswith("_key"):
        if "employee_id_reviewer_id_period_id" in constraint:
            return "This employee already has an evaluation for that reviewer and period."
        return f"{label} is already in use."
    if constraint.endswith("_check"):
        return f"{label} has an invalid value."
    if isinstance(exc, psycopg.errors.NotNullViolation):
        return f"{label} is required."
    return "Record conflicts with existing data. Check the entered values."

def validate_form_value(name, label, kind, raw, table):
    if name.endswith("_id") and raw:
        try:
            if int(raw) < 1:
                return f"{label} must be a whole number above 0."
        except ValueError:
            return f"{label} must be a whole number above 0."
    if name == "hire_date" and not raw:
        return None
    if kind == "date" and raw:
        try:
            date.fromisoformat(raw)
        except ValueError:
            return f"{label} must be a valid date."
    if kind == "number" and raw:
        try:
            number = Decimal(raw)
            if not number.is_finite():
                raise InvalidOperation
        except InvalidOperation:
            return f"{label} must be a number."
        if name == "weight" and not Decimal("0") < number <= Decimal("100"):
            return "Weight (%) must be between 0 and 100."
        if name == "completion_percent" and not Decimal("0") <= number <= Decimal("100"):
            return "Completion (%) must be between 0 and 100."
    if name == "email" and raw and ("@" not in raw or "." not in raw.rsplit("@", 1)[-1]):
        return "Email must be a valid email address."
    allowed_options = {
        "employee": {"employment_status": ("active", "on_leave", "terminated")},
        "evaluation_period": {"status": ("planned", "open", "closed")},
        "evaluation": {"status": ("draft", "submitted", "acknowledged")},
        "goal": {"status": ("not_started", "in_progress", "completed", "deferred")},
        "criterion": {"is_active": ("true", "false")},
    }
    options = allowed_options.get(table, {}).get(name)
    if options and raw and raw.lower() not in options:
        return f"{label} must be: {', '.join(options)}."
    return None

@app.before_request
def csrf_seed():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)

@app.get("/")
def index():
    if "user_id" not in session:
        return render_template("welcome.html")
    if session.get("role") in {"admin", "hr", "reviewer"}:
        return redirect(url_for("admin_home"))
    return redirect(url_for("my_profile"))

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "user_id" in session:
        return redirect(url_for("index"))
    if request.method == "POST":
        csrf_check()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")

        if len(username) < 3 or len(username) > 60:
            flash("Username must be 3–60 characters.", "error")
        elif "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            flash("Enter a valid work email address.", "error")
        elif len(password) < 10:
            flash("Password must be at least 10 characters.", "error")
        elif password != password_confirm:
            flash("Passwords do not match.", "error")
        else:
            try:
                with get_db() as conn:
                    employee = conn.execute("""
                        SELECT e.employee_id, e.first_name, e.last_name
                        FROM employee e
                        LEFT JOIN user_account u USING (employee_id)
                        WHERE LOWER(e.email) = %s AND u.user_id IS NULL
                    """, (email,)).fetchone()
                    if not employee:
                        flash("Ask HR to create your employee profile before signing up.", "error")
                    else:
                        user = conn.execute("""
                            INSERT INTO user_account (employee_id, username, password_hash, app_role)
                            VALUES (%s, %s, %s, 'standard')
                            RETURNING user_id
                        """, (employee[0], username, generate_password_hash(password, method="pbkdf2:sha256:600000"))).fetchone()
                        session.clear()
                        session.update(user_id=user[0], employee_id=employee[0], username=username,
                                       role="standard", display_name=f"{employee[1]} {employee[2]}",
                                       csrf=secrets.token_urlsafe(24))
                        return redirect(url_for("index"))
            except psycopg.errors.UniqueViolation:
                flash("That username or email is already registered.", "error")
    return render_template("signup.html", csrf=session["csrf"])

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("index"))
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
    averages = [float(row[3]) for row in evaluations
                if row[3] is not None and row[1] in {"submitted", "acknowledged"}]
    profile_average = round(sum(averages) / len(averages), 2) if averages else None
    goal_average = round(sum(row[1] for row in goals) / len(goals)) if goals else 0
    return render_template("profile.html", employee=employee, evaluations=evaluations, goals=goals,
                           profile_average=profile_average, goal_average=goal_average)

@app.get("/admin")
@role_required("admin", "hr", "reviewer")
def admin_home():
    allowed = ROLE_PERMISSIONS.get(session.get("role"), {})
    role = session.get("role")
    with get_db() as conn:
        if role == "reviewer":
            employee_count = conn.execute("SELECT COUNT(*) FROM employee WHERE manager_id=%s", (session["employee_id"],)).fetchone()[0]
            pending_count = conn.execute("SELECT COUNT(*) FROM evaluation WHERE reviewer_id=%s AND status='draft'", (session["employee_id"],)).fetchone()[0]
            active_goal_count = conn.execute("SELECT COUNT(*) FROM goal g JOIN employee e USING(employee_id) WHERE e.manager_id=%s AND g.status <> 'completed'", (session["employee_id"],)).fetchone()[0]
        else:
            employee_count = conn.execute("SELECT COUNT(*) FROM employee").fetchone()[0]
            pending_count = conn.execute("SELECT COUNT(*) FROM evaluation WHERE status='draft'").fetchone()[0]
            active_goal_count = conn.execute("SELECT COUNT(*) FROM goal WHERE status <> 'completed'").fetchone()[0]
        department_count = conn.execute("SELECT COUNT(*) FROM department").fetchone()[0]
        open_period_count = conn.execute("SELECT COUNT(*) FROM evaluation_period WHERE status='open'").fetchone()[0]
    stats = [
        {"label": "Employees" if role != "reviewer" else "Direct reports", "value": employee_count, "tone": "sage"},
        {"label": "Departments", "value": department_count, "tone": "clay"},
        {"label": "Open review cycles", "value": open_period_count, "tone": "gold"},
        {"label": "Pending evaluations", "value": pending_count, "tone": "plum"},
    ]
    return render_template("admin.html", entities={key: ENTITIES[key] for key in allowed}, stats=stats, active_goal_count=active_goal_count)

@app.route("/admin/<entity>", methods=["GET","POST"])
@role_required("admin", "hr", "reviewer")
def entity_list(entity):
    cfg = ENTITIES.get(entity)
    if not cfg: abort(404)
    role = session.get("role")
    permission = ROLE_PERMISSIONS.get(role, {}).get(entity)
    if permission is None:
        abort(403)
    can_write = permission in {"write", "scoped_write"}
    can_delete = role == "admin" or (role == "hr" and permission == "write")
    table, pk = cfg["table"], cfg["pk"]
    field_names = [f[0] for f in cfg["fields"]]
    if request.method == "POST":
        csrf_check()
        action = request.form.get("action")
        if action in {"save", "delete"} and not can_write:
            abort(403)
        if action == "delete" and not can_delete:
            abort(403)
        if action == "delete":
            row_id = request.form.get("id", type=int)
            try:
                with get_db() as conn:
                    conn.execute(sql.SQL("DELETE FROM {} WHERE {}=%s").format(sql.Identifier(table), sql.Identifier(pk)), (row_id,))
            except psycopg.IntegrityError as exc:
                flash(integrity_error_message(exc, cfg, action), "error")
                return redirect(url_for("entity_list", entity=entity))
            flash("Record deleted.", "success")
            return redirect(url_for("entity_list", entity=entity))
        if action == "save":
            row_id = request.form.get("id", type=int)
            values=[]
            if role == "reviewer" and row_id:
                with get_db() as conn:
                    if entity == "evaluations":
                        owned = conn.execute("SELECT 1 FROM evaluation WHERE evaluation_id=%s AND reviewer_id=%s", (row_id, session["employee_id"])).fetchone()
                    else:
                        owned = conn.execute("SELECT 1 FROM goal g JOIN employee e USING(employee_id) WHERE g.goal_id=%s AND e.manager_id=%s", (row_id, session["employee_id"])).fetchone()
                if not owned:
                    abort(403)
            for name, label, kind in cfg["fields"]:
                raw = str(session["employee_id"]) if role == "reviewer" and entity == "evaluations" and name == "reviewer_id" else request.form.get(name, "").strip()
                value_error = validate_form_value(name, label, kind, raw, table)
                if value_error:
                    flash(value_error, "error")
                    return redirect(url_for("entity_list", entity=entity))
                if role == "reviewer" and name == "employee_id" and raw:
                    with get_db() as conn:
                        is_report = conn.execute("SELECT 1 FROM employee WHERE employee_id=%s AND manager_id=%s", (raw, session["employee_id"])).fetchone()
                    if not is_report:
                        flash("Employee ID is not your direct report.", "error")
                        return redirect(url_for("entity_list", entity=entity))
                if name == "hire_date" and not raw:
                    raw = date.today().isoformat()
                values.append(None if raw == "" else raw)
            try:
                with get_db() as conn:
                    if row_id:
                        assignments=sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(n)) for n in field_names)
                        conn.execute(sql.SQL("UPDATE {} SET {} WHERE {}=%s").format(sql.Identifier(table), assignments, sql.Identifier(pk)), (*values,row_id))
                    else:
                        columns=sql.SQL(",").join(map(sql.Identifier,field_names))
                        placeholders=sql.SQL(",").join(sql.Placeholder() for _ in field_names)
                        conn.execute(sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(sql.Identifier(table),columns,placeholders),values)
            except psycopg.IntegrityError as exc:
                flash(integrity_error_message(exc, cfg, action), "error")
                return redirect(url_for("entity_list", entity=entity))
            flash("Record saved.", "success")
            return redirect(url_for("entity_list", entity=entity))
        abort(400)
    edit_id=request.args.get("edit", type=int)
    if edit_id and not can_write:
        abort(403)
    edit_row=None
    select_options = {}
    reference_names = {}
    status_filter_field, status_filter_options = STATUS_CHOICES.get(entity, (None, []))
    with get_db() as conn:
        scope = sql.SQL("")
        scope_params = ()
        if role == "reviewer" and entity == "employees":
            scope, scope_params = sql.SQL(" AND manager_id=%s"), (session["employee_id"],)
        elif role == "reviewer" and entity == "evaluations":
            scope, scope_params = sql.SQL(" AND reviewer_id=%s"), (session["employee_id"],)
        elif role == "reviewer" and entity == "goals":
            scope, scope_params = sql.SQL(" AND employee_id IN (SELECT employee_id FROM employee WHERE manager_id=%s)"), (session["employee_id"],)
        rows=conn.execute(sql.SQL("SELECT {},{} FROM {} WHERE TRUE{} ORDER BY {}").format(sql.Identifier(pk),sql.SQL(",").join(map(sql.Identifier,field_names)),sql.Identifier(table),scope,sql.Identifier(pk)), scope_params).fetchall()
        if edit_id:
            edit_row=conn.execute(sql.SQL("SELECT {} FROM {} WHERE TRUE{} AND {}=%s").format(sql.SQL(",").join(map(sql.Identifier,field_names)),sql.Identifier(table),scope,sql.Identifier(pk)),(*scope_params,edit_id)).fetchone()
            if not edit_row:
                abort(404)

        if entity == "employees":
            departments = conn.execute("SELECT department_id, name FROM department ORDER BY name").fetchall()
            managers = conn.execute("SELECT employee_id, first_name, last_name FROM employee WHERE employee_id <> %s ORDER BY first_name,last_name", (edit_id or 0,)).fetchall()
            select_options["department_id"] = [(r[0], f"{r[0]} — {r[1]}") for r in departments]
            select_options["manager_id"] = [(r[0], f"{r[0]} — {r[1]} {r[2]}") for r in managers]
            reference_names["department_id"] = {r[0]: r[1] for r in departments}
            reference_names["manager_id"] = {r[0]: f"{r[1]} {r[2]}" for r in conn.execute("SELECT employee_id,first_name,last_name FROM employee").fetchall()}
        elif entity in {"evaluations", "goals"}:
            employee_sql = "SELECT employee_id,first_name,last_name FROM employee"
            employee_params = ()
            if role == "reviewer":
                employee_sql += " WHERE manager_id=%s"
                employee_params = (session["employee_id"],)
            employee_sql += " ORDER BY first_name,last_name"
            people = conn.execute(employee_sql, employee_params).fetchall()
            periods = conn.execute("SELECT period_id,name FROM evaluation_period ORDER BY start_date DESC").fetchall()
            people_options = [(r[0], f"{r[0]} — {r[1]} {r[2]}") for r in people]
            select_options["employee_id"] = people_options
            select_options["period_id"] = [(r[0], f"{r[0]} — {r[1]}") for r in periods]
            if entity == "evaluations" and role != "reviewer":
                reviewers = conn.execute("SELECT employee_id,first_name,last_name FROM employee ORDER BY first_name,last_name").fetchall()
                select_options["reviewer_id"] = [(r[0], f"{r[0]} — {r[1]} {r[2]}") for r in reviewers]
                reference_names["reviewer_id"] = {r[0]: f"{r[1]} {r[2]}" for r in reviewers}
            reference_names["employee_id"] = {r[0]: f"{r[1]} {r[2]}" for r in conn.execute("SELECT employee_id,first_name,last_name FROM employee").fetchall()}
            reference_names["period_id"] = {r[0]: r[1] for r in periods}

        if status_filter_field:
            select_options[status_filter_field] = status_filter_options
    display_rows = []
    for row in rows:
        display_row = list(row)
        for index, name in enumerate(field_names, start=1):
            if name in reference_names and row[index] is not None:
                display_row[index] = f"{row[index]} — {reference_names[name].get(row[index], 'Unknown')}"
        display_rows.append(display_row)
    status_column = field_names.index(status_filter_field) + 1 if status_filter_field else None
    return render_template("entity.html", entity=entity, cfg=cfg, rows=display_rows, edit_id=edit_id, edit_row=edit_row,
                           csrf=session["csrf"], can_write=can_write, can_delete=can_delete,
                           select_options=select_options, status_filter_field=status_filter_field,
                           status_filter_options=status_filter_options, status_column=status_column)

@app.errorhandler(403)
def forbidden(_):
    return render_template("message.html", title="Access denied", message="This account does not have permission to perform that action."),403

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
