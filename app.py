
import os
import sqlite3
from functools import wraps
from datetime import datetime

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    flash
)

from werkzeug.security import check_password_hash


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "hamro-nagar-development-secret-change-this"
)

app.config["DATABASE"] = os.path.join(
    app.root_path,
    "instance",
    "hamro_nagar.db"
)

ADMIN_PIN = os.environ.get("ADMIN_PIN", "1234")


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db():

    database_path = app.config["DATABASE"]

    os.makedirs(os.path.dirname(database_path), exist_ok=True)

    connection = sqlite3.connect(database_path)

    connection.row_factory = sqlite3.Row

    return connection


# ==========================================
# CREATE DATABASE TABLES
# ==========================================

def init_db():

    connection = get_db()

    cursor = connection.cursor()

    # ISSUES TABLE

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS issues (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            title TEXT NOT NULL,

            category TEXT NOT NULL,

            location TEXT NOT NULL,

            description TEXT NOT NULL,

            status TEXT DEFAULT 'Pending',

            created_at TEXT

        )
    """)

    # USERS TABLE

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            full_name TEXT,

            gender TEXT,

            dob TEXT,

            contact TEXT,

            email TEXT UNIQUE,

            province TEXT,

            district TEXT,

            municipality TEXT,

            ward TEXT,

            location TEXT,

            occupation TEXT,

            citizenship TEXT,

            created_at TEXT

        )
    """)

    connection.commit()

    connection.close()


# ==========================================
# ADMIN AUTHENTICATION DECORATOR
# ==========================================

def admin_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("admin_logged_in"):

            if request.is_json or request.path.startswith("/api/"):

                return jsonify({
                    "success": False,
                    "message": "Admin authentication required."
                }), 401

            return redirect(url_for("admin_login_page"))

        return function(*args, **kwargs)

    return wrapper


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def frontend():

    return render_template("frontend.html")


# ==========================================
# CITIZEN PROFILE PAGE
# ==========================================

@app.route("/profile")
def profile():

    return render_template("sin.html")


# Compatibility routes for older templates

@app.route("/login", methods=["GET"])
def user_login_page():

    return redirect(url_for("profile"))


@app.route("/user-login", methods=["GET"])
def user_login():

    return redirect(url_for("profile"))


# ==========================================
# SAVE CITIZEN PROFILE
# ==========================================

@app.route("/api/profile", methods=["POST"])
def save_profile():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid profile information."
        }), 400

    full_name = str(data.get("fullName", "")).strip()
    contact = str(data.get("contact", "")).strip()
    email = str(data.get("email", "")).strip()

    if not full_name or not contact:

        return jsonify({
            "success": False,
            "message": "Name and contact number are required."
        }), 400

    connection = get_db()

    try:

        cursor = connection.cursor()

        if email:

            existing_user = cursor.execute(
                "SELECT id FROM users WHERE email = ?",
                (email,)
            ).fetchone()

            if existing_user:

                cursor.execute("""
                    UPDATE users SET
                        full_name = ?,
                        gender = ?,
                        dob = ?,
                        contact = ?,
                        province = ?,
                        district = ?,
                        municipality = ?,
                        ward = ?,
                        location = ?,
                        occupation = ?,
                        citizenship = ?
                    WHERE email = ?
                """, (
                    full_name,
                    data.get("gender", ""),
                    data.get("dob", ""),
                    contact,
                    data.get("province", ""),
                    data.get("district", ""),
                    data.get("municipality", ""),
                    data.get("ward", ""),
                    data.get("location", ""),
                    data.get("occupation", ""),
                    data.get("citizenship", ""),
                    email
                ))

            else:

                cursor.execute("""
                    INSERT INTO users (
                        full_name, gender, dob, contact, email,
                        province, district, municipality, ward,
                        location, occupation, citizenship, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    full_name,
                    data.get("gender", ""),
                    data.get("dob", ""),
                    contact,
                    email,
                    data.get("province", ""),
                    data.get("district", ""),
                    data.get("municipality", ""),
                    data.get("ward", ""),
                    data.get("location", ""),
                    data.get("occupation", ""),
                    data.get("citizenship", ""),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))

        else:

            cursor.execute("""
                INSERT INTO users (
                    full_name, gender, dob, contact,
                    province, district, municipality, ward,
                    location, occupation, citizenship, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                full_name,
                data.get("gender", ""),
                data.get("dob", ""),
                contact,
                data.get("province", ""),
                data.get("district", ""),
                data.get("municipality", ""),
                data.get("ward", ""),
                data.get("location", ""),
                data.get("occupation", ""),
                data.get("citizenship", ""),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))

        connection.commit()

        return jsonify({
            "success": True,
            "message": "Profile saved successfully."
        })

    except sqlite3.Error as error:

        connection.rollback()

        return jsonify({
            "success": False,
            "message": "Database error."
        }), 500

    finally:

        connection.close()


# ==========================================
# GET CITIZEN PROFILE
# ==========================================

@app.route("/api/profile", methods=["GET"])
def get_profile():

    email = request.args.get("email", "").strip()

    if not email:

        return jsonify({
            "success": False,
            "message": "Email is required."
        }), 400

    connection = get_db()

    user = connection.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,)
    ).fetchone()

    connection.close()

    if not user:

        return jsonify({
            "success": False,
            "message": "Profile not found."
        }), 404

    return jsonify({
        "success": True,
        "profile": dict(user)
    })


# ==========================================
# ADMIN LOGIN PAGE
# ==========================================

@app.route(
    "/admin-login",
    methods=["GET", "POST"],
    endpoint="admin_login_page"
)
def admin_login_page():

    if session.get("admin_logged_in"):

        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":

        entered_pin = (
            request.form.get("pin")
            or request.form.get("admin_pin")
            or request.form.get("adminPin")
            or ""
        ).strip()

        if entered_pin == ADMIN_PIN:

            session.clear()

            session["admin_logged_in"] = True

            return redirect(url_for("admin_dashboard"))

        return render_template(
            "admin/admin_login.html",
            error="Incorrect PIN. Please try again."
        )

    return render_template("admin/admin_login.html")


# Compatibility endpoint for older templates

@app.route("/admin-login-legacy", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        return admin_login_page()

    return redirect(url_for("admin_login_page"))


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():

    connection = get_db()

    issues = connection.execute(
        "SELECT * FROM issues ORDER BY id DESC"
    ).fetchall()

    total_issues = connection.execute(
        "SELECT COUNT(*) FROM issues"
    ).fetchone()[0]

    pending_issues = connection.execute(
        "SELECT COUNT(*) FROM issues WHERE status = 'Pending'"
    ).fetchone()[0]

    resolved_issues = connection.execute(
        "SELECT COUNT(*) FROM issues WHERE status = 'Resolved'"
    ).fetchone()[0]

    total_users = connection.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    connection.close()

    return render_template(
        "admin/dashboard.html",
        issues=issues,
        total_issues=total_issues,
        pending_issues=pending_issues,
        resolved_issues=resolved_issues,
        total_users=total_users
    )


# ==========================================
# GET ALL ISSUES API
# ==========================================

@app.route("/api/issues", methods=["GET"])
def get_issues():

    connection = get_db()

    issues = connection.execute(
        "SELECT * FROM issues ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return jsonify([
        dict(issue) for issue in issues
    ])


# ==========================================
# SUBMIT NEW ISSUE API
# ==========================================

@app.route("/api/issues", methods=["POST"])
def create_issue():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400

    title = str(data.get("title", "")).strip()
    category = str(data.get("category", "")).strip()
    location = str(data.get("location", "")).strip()
    description = str(data.get("description", "")).strip()

    if not all([title, category, location, description]):

        return jsonify({
            "success": False,
            "message": "Please fill in all fields."
        }), 400

    connection = get_db()

    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO issues (
            title,
            category,
            location,
            description,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        title,
        category,
        location,
        description,
        "Pending",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    issue_id = cursor.lastrowid

    connection.commit()

    connection.close()

    return jsonify({
        "success": True,
        "message": "Issue submitted successfully.",
        "issue_id": issue_id
    }), 201


# ==========================================
# ADMIN UPDATE ISSUE STATUS
# ==========================================

@app.route(
    "/api/admin/issues/<int:issue_id>/status",
    methods=["PUT"]
)
@admin_required
def update_issue_status(issue_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400

    status = data.get("status")

    if status not in ["Pending", "Resolved"]:

        return jsonify({
            "success": False,
            "message": "Invalid issue status."
        }), 400

    connection = get_db()

    cursor = connection.cursor()

    cursor.execute("""
        UPDATE issues
        SET status = ?
        WHERE id = ?
    """, (status, issue_id))

    if cursor.rowcount == 0:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Issue not found."
        }), 404

    connection.commit()

    connection.close()

    return jsonify({
        "success": True,
        "message": "Issue status updated successfully."
    })


# ==========================================
# ADMIN GET ISSUES
# ==========================================

@app.route("/api/admin/issues", methods=["GET"])
@admin_required
def admin_get_issues():

    connection = get_db()

    issues = connection.execute(
        "SELECT * FROM issues ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return jsonify([
        dict(issue) for issue in issues
    ])


# ==========================================
# STATISTICS API
# ==========================================

@app.route("/api/stats", methods=["GET"])
def get_statistics():

    connection = get_db()

    total = connection.execute(
        "SELECT COUNT(*) FROM issues"
    ).fetchone()[0]

    pending = connection.execute(
        "SELECT COUNT(*) FROM issues WHERE status = 'Pending'"
    ).fetchone()[0]

    resolved = connection.execute(
        "SELECT COUNT(*) FROM issues WHERE status = 'Resolved'"
    ).fetchone()[0]

    users = connection.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    connection.close()

    return jsonify({
        "total_issues": total,
        "pending_issues": pending,
        "resolved_issues": resolved,
        "total_users": users
    })


# ==========================================
# ADMIN LOGOUT
# ==========================================

@app.route("/admin/logout", methods=["GET", "POST"])
def admin_logout():

    session.clear()

    return redirect(url_for("admin_login_page"))


# ==========================================
# MAIN APPLICATION
# ==========================================

if __name__ == "__main__":

    init_db()

    print("-----------------------------------")
    print("       HAMRO NAGAR PORTAL")
    print("-----------------------------------")
    print("Homepage: http://127.0.0.1:5000/")
    print("Profile:  http://127.0.0.1:5000/profile")
    print("Admin:    http://127.0.0.1:5000/admin-login")
    print("-----------------------------------")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
