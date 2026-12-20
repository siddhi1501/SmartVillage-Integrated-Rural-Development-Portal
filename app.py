
from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from functools import wraps
import re

app = Flask(__name__)

app.secret_key = "smartvillage-demo-secret-change-this"

DATABASE = "smartvillage.db"

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "Smart@123"


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE TABLE
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            mobile TEXT NOT NULL,
            email TEXT NOT NULL,
            village TEXT NOT NULL,
            application_type TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# HOME PAGE
@app.route("/")
def home():
    return render_template("index.html", active="home")


# GOVERNMENT SCHEMES
@app.route("/schemes")
def schemes():
    return render_template("schemes.html", active="schemes")


# HEALTHCARE
@app.route("/healthcare")
def healthcare():
    return render_template("healthcare.html", active="healthcare")


# AGRICULTURE
@app.route("/agriculture")
def agriculture():
    return render_template("agriculture.html", active="agriculture")


# EDUCATION
@app.route("/education")
def education():
    return render_template("education.html", active="education")


# JOBS
@app.route("/jobs")
def jobs():
    return render_template("jobs.html", active="jobs")


# APPLICATION FORM
@app.route("/apply", methods=["GET", "POST"])
def apply():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        email = request.form.get("email", "").strip()
        village = request.form.get("village", "").strip()
        application_type = request.form.get("application_type", "").strip()
        message = request.form.get("message", "").strip()

        if not all([name, mobile, email, village, application_type, message]):
            flash("Please complete all fields.", "error")
            return redirect(url_for("apply"))

        if not mobile.isdigit() or len(mobile) != 10:
            flash("Enter a valid 10-digit mobile number.", "error")
            return redirect(url_for("apply"))

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Enter a valid email address.", "error")
            return redirect(url_for("apply"))

        allowed_types = [
            "Government Scheme",
            "Healthcare Support",
            "Farmer Support",
            "Education Support",
            "Job Application",
            "Feedback"
        ]

        if application_type not in allowed_types:
            flash("Please select a valid application type.", "error")
            return redirect(url_for("apply"))

        conn = get_db()

        conn.execute("""
            INSERT INTO applications
            (name, mobile, email, village, application_type, message)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            name,
            mobile,
            email,
            village,
            application_type,
            message
        ))

        conn.commit()
        conn.close()

        flash("Your application has been submitted successfully!", "success")

        return redirect(url_for("apply"))

    return render_template("apply.html", active="apply")


# ADMIN LOGIN PROTECTION
def admin_required(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        if not session.get("admin"):
            return redirect(url_for("admin_login"))

        return func(*args, **kwargs)

    return wrapper


# ADMIN LOGIN
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if session.get("admin"):
        return redirect(url_for("admin"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:

            session.clear()
            session["admin"] = True

            flash("Login successful!", "success")

            return redirect(url_for("admin"))

        flash("Invalid username or password. Please try again.", "error")

    return render_template("admin_login.html")


# ADMIN DASHBOARD WITH SEARCH AND FILTERS
@app.route("/admin")
@admin_required
def admin():

    search = request.args.get("search", "").strip()
    selected_type = request.args.get("application_type", "").strip()
    selected_status = request.args.get("status", "").strip()

    conn = get_db()

    # TOTAL APPLICATION STATISTICS
    all_applications = conn.execute(
        "SELECT status FROM applications"
    ).fetchall()

    total = len(all_applications)

    pending = sum(
        1 for item in all_applications
        if item["status"] == "Pending"
    )

    completed = sum(
        1 for item in all_applications
        if item["status"] == "Approved"
    )

    rejected = sum(
        1 for item in all_applications
        if item["status"] == "Rejected"
    )

    # SEARCH AND FILTER QUERY
    query = "SELECT * FROM applications WHERE 1=1"
    params = []

    if search:
        query += """
            AND (
                name LIKE ?
                OR mobile LIKE ?
                OR email LIKE ?
                OR village LIKE ?
            )
        """
        search_value = f"%{search}%"
        params.extend([
            search_value,
            search_value,
            search_value,
            search_value
        ])

    allowed_types = [
        "Government Scheme",
        "Healthcare Support",
        "Farmer Support",
        "Education Support",
        "Job Application",
        "Feedback"
    ]

    if selected_type in allowed_types:
        query += " AND application_type = ?"
        params.append(selected_type)
    else:
        selected_type = ""

    allowed_statuses = ["Pending", "Approved", "Rejected"]

    if selected_status in allowed_statuses:
        query += " AND status = ?"
        params.append(selected_status)
    else:
        selected_status = ""

    query += " ORDER BY id DESC"

    applications = conn.execute(query, params).fetchall()

    conn.close()

    return render_template(
        "admin.html",
        applications=applications,
        total=total,
        pending=pending,
        completed=completed,
        rejected=rejected,
        search=search,
        selected_type=selected_type,
        selected_status=selected_status
    )


# UPDATE APPLICATION STATUS
@app.route("/admin/status/<int:application_id>", methods=["POST"])
@admin_required
def update_status(application_id):

    status = request.form.get("status", "")

    if status not in ["Pending", "Approved", "Rejected"]:
        flash("Invalid status.", "error")
        return redirect(url_for("admin"))

    conn = get_db()

    conn.execute(
        "UPDATE applications SET status = ? WHERE id = ?",
        (status, application_id)
    )

    conn.commit()
    conn.close()

    flash("Application status updated successfully!", "success")

    return redirect(url_for("admin"))


# ADMIN LOGOUT
@app.route("/admin/logout")
@admin_required
def admin_logout():

    session.clear()

    flash("You have logged out successfully.", "success")

    return redirect(url_for("home"))


# RUN APPLICATION
if __name__ == "__main__":

    init_db()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
