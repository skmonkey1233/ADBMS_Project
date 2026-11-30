"""Student Management System - Flask backend with SQLite."""
import os
import re
import sqlite3

from flask import Flask, jsonify, render_template, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__)


# ---------------------------------------------------------------- database
def get_db():
    """Open a database connection with foreign keys switched on."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables (if missing) and add sample data on first run."""
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS courses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            course_name TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS students (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT NOT NULL,
            email     TEXT NOT NULL,
            phone     TEXT NOT NULL,
            course_id INTEGER NOT NULL,
            marks     REAL NOT NULL CHECK (marks >= 0 AND marks <= 100),
            FOREIGN KEY (course_id) REFERENCES courses (id)
        );
        """
    )

    if conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 0:
        courses = [
            "Computer Science",
            "Mathematics",
            "Physics",
            "Business Administration",
            "English Literature",
        ]
        conn.executemany(
            "INSERT INTO courses (course_name) VALUES (?)", [(c,) for c in courses]
        )
        students = [
            ("Aarav Sharma", "aarav.sharma@example.com", "9876543210", 1, 88),
            ("Priya Verma", "priya.verma@example.com", "9812345678", 2, 92.5),
            ("Rohan Gupta", "rohan.gupta@example.com", "9823456789", 3, 74),
            ("Sneha Iyer", "sneha.iyer@example.com", "9834567890", 1, 95),
            ("Karan Mehta", "karan.mehta@example.com", "9845678901", 4, 67.5),
            ("Ananya Singh", "ananya.singh@example.com", "9856789012", 5, 81),
            ("Vikram Rao", "vikram.rao@example.com", "9867890123", 2, 59),
            ("Meera Nair", "meera.nair@example.com", "9878901234", 4, 90),
        ]
        conn.executemany(
            "INSERT INTO students (name, email, phone, course_id, marks) "
            "VALUES (?, ?, ?, ?, ?)",
            students,
        )
    conn.commit()
    conn.close()


# -------------------------------------------------------------- validation
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,15}$")


def validate_student(data):
    """Return (clean_data, error_message). error_message is None if valid."""
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    phone = str(data.get("phone", "")).strip()
    course_id = data.get("course_id")
    marks = data.get("marks")

    if not name:
        return None, "Student name is required."
    if not email or not EMAIL_RE.match(email):
        return None, "Please enter a valid email address."
    if not phone or not PHONE_RE.match(phone):
        return None, "Please enter a valid phone number (7-15 digits)."
    try:
        course_id = int(course_id)
    except (TypeError, ValueError):
        return None, "Please select a course."
    try:
        marks = float(marks)
    except (TypeError, ValueError):
        return None, "Marks must be a number."
    if marks < 0 or marks > 100:
        return None, "Marks must be between 0 and 100."

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "course_id": course_id,
        "marks": marks,
    }, None


# ------------------------------------------------------------------ pages
@app.route("/")
def index():
    return render_template("index.html")


# ------------------------------------------------------------- stats API
@app.route("/api/stats")
def stats():
    conn = get_db()
    total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    total_courses = conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
    avg = conn.execute("SELECT AVG(marks) FROM students").fetchone()[0]
    conn.close()
    return jsonify(
        total_students=total_students,
        total_courses=total_courses,
        average_marks=round(avg, 1) if avg is not None else 0,
    )


# ----------------------------------------------------------- courses API
@app.route("/api/courses", methods=["GET"])
def list_courses():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT c.id, c.course_name, COUNT(s.id) AS student_count
        FROM courses c
        LEFT JOIN students s ON s.course_id = c.id
        GROUP BY c.id
        ORDER BY c.course_name
        """
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/courses", methods=["POST"])
def add_course():
    data = request.get_json(silent=True) or {}
    name = str(data.get("course_name", "")).strip()
    if not name:
        return jsonify(error="Course name is required."), 400
    conn = get_db()
    try:
        conn.execute("INSERT INTO courses (course_name) VALUES (?)", (name,))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify(error="That course already exists."), 409
    conn.close()
    return jsonify(message="Course added successfully."), 201


@app.route("/api/courses/<int:course_id>", methods=["DELETE"])
def delete_course(course_id):
    conn = get_db()
    in_use = conn.execute(
        "SELECT COUNT(*) FROM students WHERE course_id = ?", (course_id,)
    ).fetchone()[0]
    if in_use:
        conn.close()
        return (
            jsonify(error="This course is assigned to students and cannot be deleted."),
            409,
        )
    cur = conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify(error="Course not found."), 404
    return jsonify(message="Course deleted successfully.")


# ---------------------------------------------------------- students API
STUDENT_SELECT = """
    SELECT s.id, s.name, s.email, s.phone, s.course_id,
           c.course_name AS course, s.marks
    FROM students s
    JOIN courses c ON c.id = s.course_id
"""


@app.route("/api/students", methods=["GET"])
def list_students():
    q = request.args.get("q", "").strip()
    conn = get_db()
    if q:
        # Search by name, or by ID (accepts "3" or "S003").
        id_part = q.upper().lstrip("S")
        id_value = int(id_part) if id_part.isdigit() else -1
        rows = conn.execute(
            STUDENT_SELECT + " WHERE s.name LIKE ? OR s.id = ? ORDER BY s.id",
            (f"%{q}%", id_value),
        ).fetchall()
    else:
        rows = conn.execute(STUDENT_SELECT + " ORDER BY s.id").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/students/next-id")
def next_student_id():
    conn = get_db()
    row = conn.execute("SELECT seq FROM sqlite_sequence WHERE name = 'students'").fetchone()
    conn.close()
    return jsonify(next_id=(row["seq"] if row else 0) + 1)


@app.route("/api/students", methods=["POST"])
def add_student():
    clean, error = validate_student(request.get_json(silent=True) or {})
    if error:
        return jsonify(error=error), 400
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO students (name, email, phone, course_id, marks) "
            "VALUES (?, ?, ?, ?, ?)",
            (clean["name"], clean["email"], clean["phone"],
             clean["course_id"], clean["marks"]),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify(error="The selected course does not exist."), 400
    conn.close()
    return jsonify(message="Student added successfully."), 201


@app.route("/api/students/<int:student_id>", methods=["PUT"])
def update_student(student_id):
    clean, error = validate_student(request.get_json(silent=True) or {})
    if error:
        return jsonify(error=error), 400
    conn = get_db()
    try:
        cur = conn.execute(
            "UPDATE students SET name = ?, email = ?, phone = ?, "
            "course_id = ?, marks = ? WHERE id = ?",
            (clean["name"], clean["email"], clean["phone"],
             clean["course_id"], clean["marks"], student_id),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify(error="The selected course does not exist."), 400
    conn.close()
    if cur.rowcount == 0:
        return jsonify(error="Student not found."), 404
    return jsonify(message="Student updated successfully.")


@app.route("/api/students/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    conn = get_db()
    cur = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()
    if cur.rowcount == 0:
        return jsonify(error="Student not found."), 404
    return jsonify(message="Student deleted successfully.")


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
