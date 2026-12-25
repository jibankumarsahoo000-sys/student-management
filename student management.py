"""Student Management System - Python + MySQL (console version)

Features: add / view / search / update / delete students,
          enter marks, view result card with total, percentage and grade.
"""

import getpass
import hashlib
import hmac
import os

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from mysql.connector import Error

from db import run_query

from mysql.connector import Error

from db import run_query

MAX_STUDENTS = 50

# ---------- ADMIN LOGIN & ROLES ----------
CURRENT_USER = None  # set after login


def setup_admin_table():
    run_query(
        "CREATE TABLE IF NOT EXISTS admins ("
        " id INT AUTO_INCREMENT PRIMARY KEY,"
        " username VARCHAR(50) NOT NULL UNIQUE,"
        " password_hash VARCHAR(255) NOT NULL,"
        " full_name VARCHAR(100) NOT NULL,"
        " role ENUM('admin','staff') NOT NULL DEFAULT 'staff',"
        " created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
    )


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password, stored):
    salt_hex, digest_hex = stored.split(":")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(),
                                 bytes.fromhex(salt_hex), 200_000)
    return hmac.compare_digest(digest.hex(), digest_hex)


def ask_new_password(label="Password"):
    while True:
        pw = getpass.getpass(f"{label} (min 6 chars): ")
        if len(pw) < 6:
            print("  Too short.")
            continue
        if pw != getpass.getpass("Confirm password: "):
            print("  Passwords do not match.")
            continue
        return pw


def create_user(role):
    username = ask("Username: ").lower()
    if run_query("SELECT id FROM admins WHERE username = %s", (username,), fetch=True):
        print("That username is already taken.")
        return
    full_name = ask("Full name: ")
    password = ask_new_password()
    run_query(
        "INSERT INTO admins (username, password_hash, full_name, role) "
        "VALUES (%s, %s, %s, %s)",
        (username, hash_password(password), full_name, role),
    )
    print(f"\n{role.title()} account '{username}' created.")


def login():
    global CURRENT_USER
    if not run_query("SELECT id FROM admins LIMIT 1", fetch=True):
        print("\nNo admin account found. Create the first admin.")
        create_user("admin")

    print("\n===== LOGIN =====")
    for left in (2, 1, 0):
        username = ask("Username: ").lower()
        password = getpass.getpass("Password: ")
        rows = run_query("SELECT * FROM admins WHERE username = %s",
                         (username,), fetch=True)
        if rows and verify_password(password, rows[0]["password_hash"]):
            CURRENT_USER = rows[0]
            print(f"\nWelcome, {CURRENT_USER['full_name']} ({CURRENT_USER['role']})")
            return True
        print(f"  Wrong username or password. {left} attempt(s) left.")
    print("Too many failed attempts.")
    return False


def manage_users():
    while True:
        print("\n--- USER MANAGEMENT ---")
        print("1. Add admin\n2. Add staff\n3. View users\n4. Remove user\n0. Back")
        choice = input("Choose: ").strip()
        if choice == "1":
            create_user("admin")
        elif choice == "2":
            create_user("staff")
        elif choice == "3":
            rows = run_query("SELECT * FROM admins ORDER BY role, username", fetch=True)
            print(f"\n{'ID':<4}{'Username':<16}{'Name':<24}{'Role':<8}")
            print("-" * 52)
            for r in rows:
                print(f"{r['id']:<4}{r['username']:<16}{r['full_name']:<24}{r['role']:<8}")
        elif choice == "4":
            username = ask("Username to remove: ").lower()
            if username == CURRENT_USER["username"]:
                print("You cannot remove your own account.")
            else:
                run_query("DELETE FROM admins WHERE username = %s", (username,))
                print("Done (if the user existed).")
        elif choice == "0":
            return
        else:
            print("Invalid option.")


def change_password():
    old = getpass.getpass("Current password: ")
    if not verify_password(old, CURRENT_USER["password_hash"]):
        print("Wrong current password.")
        return
    new_hash = hash_password(ask_new_password("New password"))
    run_query("UPDATE admins SET password_hash = %s WHERE id = %s",
              (new_hash, CURRENT_USER["id"]))
    CURRENT_USER["password_hash"] = new_hash
    print("\nPassword changed.")


def print_overview():
    total = run_query("SELECT COUNT(*) AS c FROM students", fetch=True)[0]["c"]
    res = run_query(
        "SELECT COUNT(*) AS evaluated, AVG(a) AS overall, SUM(a >= 40) AS passed "
        "FROM (SELECT AVG(marks) AS a FROM marks GROUP BY student_id) t",
        fetch=True,
    )[0]
    evaluated = res["evaluated"] or 0
    overall = float(res["overall"] or 0)
    passed = int(res["passed"] or 0)
    pass_rate = passed / evaluated * 100 if evaluated else 0

    print("\n" + "=" * 42)
    print("        ADMIN DASHBOARD OVERVIEW")
    print("=" * 42)
    print(f" Students enrolled : {total} / {MAX_STUDENTS}")
    print(f" Seats available   : {MAX_STUDENTS - total}")
    print(f" Results entered   : {evaluated}")
    print(f" Overall average   : {overall:.2f}%")
    print(f" Pass rate         : {pass_rate:.1f}%")
    print("=" * 42)

# ---------- input helpers ----------
def ask(prompt, required=True):
    while True:
        value = input(prompt).strip()
        if value or not required:
            return value
        print("  This field cannot be empty.")


def ask_int(prompt, low, high):
    while True:
        try:
            number = int(input(prompt))
            if low <= number <= high:
                return number
        except ValueError:
            pass
        print(f"  Enter a whole number between {low} and {high}.")


def ask_float(prompt, low, high):
    while True:
        try:
            number = float(input(prompt))
            if low <= number <= high:
                return number
        except ValueError:
            pass
        print(f"  Enter a number between {low} and {high}.")


# ---------- helpers ----------
def get_student(roll_no):
    rows = run_query("SELECT * FROM students WHERE roll_no = %s", (roll_no,), fetch=True)
    return rows[0] if rows else None


def print_students(rows):
    if not rows:
        print("\nNo students found.")
        return
    print(f"\n{'ID':<4}{'Roll No':<12}{'Name':<24}{'Sem':<5}{'Phone':<14}Email")
    print("-" * 75)
    for r in rows:
        print(f"{r['id']:<4}{r['roll_no']:<12}{r['name']:<24}{r['semester']:<5}"
              f"{(r['phone'] or '-'):<14}{r['email'] or '-'}")
    print(f"\nTotal shown: {len(rows)}")


def grade_for(percentage):
    if percentage >= 80:
        return "A"
    if percentage >= 60:
        return "B"
    if percentage >= 40:
        return "C"
    return "Fail"


# ---------- features ----------
def add_student():
    count = run_query("SELECT COUNT(*) AS c FROM students", fetch=True)[0]["c"]
    if count >= MAX_STUDENTS:
        print(f"\nLimit reached: only {MAX_STUDENTS} students are allowed.")
        return

    roll_no = ask("Roll number: ")
    if get_student(roll_no):
        print("A student with this roll number already exists.")
        return
    name = ask("Name: ")
    email = ask("Email (optional): ", required=False) or None
    phone = ask("Phone (optional): ", required=False) or None
    semester = ask_int("Semester (1-6): ", 1, 6)

    run_query(
        "INSERT INTO students (roll_no, name, email, phone, semester) "
        "VALUES (%s, %s, %s, %s, %s)",
        (roll_no, name, email, phone, semester),
    )
    print(f"\nStudent added. ({count + 1}/{MAX_STUDENTS} seats used)")


def view_students():
    rows = run_query("SELECT * FROM students ORDER BY roll_no", fetch=True)
    print_students(rows)


def search_student():
    keyword = ask("Enter roll number or part of the name: ")
    rows = run_query(
        "SELECT * FROM students WHERE roll_no = %s OR name LIKE %s ORDER BY name",
        (keyword, f"%{keyword}%"),
        fetch=True,
    )
    print_students(rows)


def update_student():
    student = get_student(ask("Roll number of the student to update: "))
    if not student:
        print("Student not found.")
        return
    print("Press Enter to keep the current value.")
    name = ask(f"Name [{student['name']}]: ", required=False) or student["name"]
    email = ask(f"Email [{student['email'] or '-'}]: ", required=False) or student["email"]
    phone = ask(f"Phone [{student['phone'] or '-'}]: ", required=False) or student["phone"]
    sem_text = ask(f"Semester [{student['semester']}]: ", required=False)
    semester = student["semester"]
    if sem_text:
        if sem_text.isdigit() and 1 <= int(sem_text) <= 6:
            semester = int(sem_text)
        else:
            print("Invalid semester, keeping the old one.")

    run_query(
        "UPDATE students SET name=%s, email=%s, phone=%s, semester=%s WHERE id=%s",
        (name, email, phone, semester, student["id"]),
    )
    print("\nStudent updated.")


def delete_student():
    student = get_student(ask("Roll number of the student to delete: "))
    if not student:
        print("Student not found.")
        return
    sure = ask(f"Delete {student['name']} and all their marks? (yes/no): ").lower()
    if sure == "yes":
        run_query("DELETE FROM students WHERE id = %s", (student["id"],))
        print("\nStudent deleted.")
    else:
        print("Cancelled.")


def add_marks():
    student = get_student(ask("Roll number: "))
    if not student:
        print("Student not found.")
        return
    subject = ask("Subject: ")
    marks = ask_float("Marks (0-100): ", 0, 100)
    # If marks for this subject already exist, they are updated.
    run_query(
        "INSERT INTO marks (student_id, subject, marks) VALUES (%s, %s, %s) "
        "ON DUPLICATE KEY UPDATE marks = %s",
        (student["id"], subject, marks, marks),
    )
    print("\nMarks saved.")


def view_result():
    student = get_student(ask("Roll number: "))
    if not student:
        print("Student not found.")
        return
    rows = run_query(
        "SELECT subject, marks FROM marks WHERE student_id = %s ORDER BY subject",
        (student["id"],),
        fetch=True,
    )
    if not rows:
        print("No marks entered for this student yet.")
        return

    print(f"\nResult card: {student['name']} ({student['roll_no']}), Semester {student['semester']}")
    print("-" * 35)
    total = 0
    for r in rows:
        print(f"{r['subject']:<22}{float(r['marks']):>8.2f}")
        total += float(r["marks"])
    percentage = total / len(rows)
    print("-" * 35)
    print(f"{'Total':<22}{total:>8.2f}")
    print(f"{'Percentage':<22}{percentage:>7.2f}%")
    print(f"{'Grade':<22}{grade_for(percentage):>8}")


# ---------- STUDENT ANALYTICS DASHBOARD ----------

def draw_kpi_cards(fig, cards):
    n = len(cards)
    width = 0.94 / n - 0.012
    for i, (label, value, color) in enumerate(cards):
        x = 0.03 + i * (0.94 / n)
        fig.add_artist(Rectangle((x, 0.865), width, 0.085,
                                 transform=fig.transFigure,
                                 facecolor=color, edgecolor="none"))
        fig.text(x + width / 2, 0.92, value, ha="center", va="center",
                 fontsize=15, fontweight="bold", color="white")
        fig.text(x + width / 2, 0.883, label, ha="center", va="center",
                 fontsize=9, color="white")

def student_analytics():

    # 1. Get student count semester-wise
    semester_data = run_query(
        """
        SELECT semester, COUNT(*) AS total
        FROM students
        GROUP BY semester
        ORDER BY semester
        """,
        fetch=True
    )

    # 2. Get average marks of every student
    student_data = run_query(
        """
        SELECT s.name, s.roll_no, AVG(m.marks) AS percentage
        FROM students s
        JOIN marks m ON s.id = m.student_id
        GROUP BY s.id, s.name, s.roll_no
        ORDER BY percentage DESC
        """,
        fetch=True
    )

    # 3. Get subject-wise average marks
    subject_data = run_query(
        """
        SELECT subject, AVG(marks) AS average
        FROM marks
        GROUP BY subject
        ORDER BY average DESC
        """,
        fetch=True
    )

    if not semester_data and not student_data:
        print("Not enough data to display analytics.")
        return

    # Prepare grade distribution
    grades = {"A": 0, "B": 0, "C": 0, "Fail": 0}

    for student in student_data:
        grade = grade_for(float(student["percentage"]))
        grades[grade] += 1
        total_students = sum(r["total"] for r in semester_data)
    evaluated = len(student_data)
    overall_avg = (sum(float(r["percentage"]) for r in student_data) / evaluated
                   if evaluated else 0)
    pass_rate = (evaluated - grades["Fail"]) / evaluated * 100 if evaluated else 0
    topper = student_data[0]["name"] if student_data else "-"

    # Create professional dashboard
       
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    fig.suptitle(
        f"STUDENT MANAGEMENT SYSTEM | ANALYTICS   (Admin: {CURRENT_USER['full_name']})",
        fontsize=18, fontweight="bold", y=0.985
    )

    draw_kpi_cards(fig, [
        ("Total Students", str(total_students), "#2878B5"),
        ("Results Entered", str(evaluated), "#35A7A0"),
        ("Overall Average", f"{overall_avg:.1f}%", "#F4B942"),
        ("Pass Rate", f"{pass_rate:.1f}%", "#2A9D8F"),
        ("Topper", topper, "#E76F51"),
    ])

    # CHART 1: Semester-wise student distribution
    ax = axes[0, 0]

    semesters = [f"Semester {r['semester']}"
                 for r in semester_data]
    counts = [r["total"] for r in semester_data]

    bars = ax.bar(semesters, counts, color="#2878B5")

    ax.set_title("Students by Semester", fontweight="bold")
    ax.set_ylabel("Number of Students")
    ax.tick_params(axis="x", rotation=15)

    for bar in bars:
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            int(bar.get_height()),
            ha="center",
            va="bottom"
        )

    # CHART 2: Grade distribution
    ax = axes[0, 1]

    grade_labels = [
        grade for grade, count in grades.items() if count > 0
    ]
    grade_values = [
        count for count in grades.values() if count > 0
    ]

    if grade_values:
        ax.pie(
            grade_values,
            labels=grade_labels,
            autopct="%1.1f%%",
            startangle=90,
            wedgeprops={"width": 0.45},
            colors=["#2878B5", "#35A7A0", "#F4B942", "#E76F51"]
        )
        ax.set_title("Grade Distribution", fontweight="bold")
    else:
        ax.text(0.5, 0.5, "No result data",
                ha="center", va="center")

    # CHART 3: Subject-wise average marks
    ax = axes[1, 0]

    if subject_data:
        subjects = [r["subject"] for r in subject_data]
        averages = [float(r["average"]) for r in subject_data]

        bars = ax.barh(
            subjects,
            averages,
            color="#35A7A0"
        )

        ax.set_xlim(0, 110)
        ax.set_xlabel("Average Marks")
        ax.set_title("Subject-wise Performance",
                     fontweight="bold")
        ax.invert_yaxis()

        for bar in bars:
            ax.text(
                bar.get_width() + 1,
                bar.get_y() + bar.get_height() / 2,
                f"{bar.get_width():.1f}",
                va="center"
            )
    else:
        ax.text(0.5, 0.5, "No subject data",
                ha="center", va="center")

    # CHART 4: Top 10 students
    ax = axes[1, 1]

    if student_data:
        top_students = student_data[:10]

        names = [
            f"{r['name']} ({r['roll_no']})"
            for r in top_students
        ]

        percentages = [
            float(r["percentage"])
            for r in top_students
        ]

        bars = ax.barh(
            names[::-1],
            percentages[::-1],
            color="#F4B942"
        )

        ax.set_xlim(0, 110)
        ax.set_xlabel("Average Marks (%)")
        ax.set_title("Top 10 Students",
                     fontweight="bold")

        for bar in bars:
            ax.text(
                bar.get_width() + 1,
                bar.get_y() + bar.get_height() / 2,
                f"{bar.get_width():.1f}%",
                va="center"
            )
    else:
        ax.text(0.5, 0.5, "No student results",
                ha="center", va="center")

    # Professional layout
       
    plt.tight_layout(rect=[0, 0, 1, 0.84])

    # Display dashboard
    plt.show()


# ---------- menu ----------

MENU = """
===== STUDENT MANAGEMENT SYSTEM =====
1.  Add student
2.  View all students
3.  Search student
4.  Update student
5.  Delete student          [admin]
6.  Enter marks
7.  View result card
8.  Analytics Dashboard     [admin]
9.  Manage users            [admin]
10. Change my password
0.  Exit
"""

ACTIONS = {
    "1": add_student,
    "2": view_students,
    "3": search_student,
    "4": update_student,
    "5": delete_student,
    "6": add_marks,
    "7": view_result,
    "8": student_analytics,
    "9": manage_users,
    "10": change_password,
}

ADMIN_ONLY = {"5", "8", "9"}


def main():
    try:
        setup_admin_table()
        if not login():
            return
        if CURRENT_USER["role"] == "admin":
            print_overview()
    except Error as err:
        print(f"\nDatabase error: {err}")
        return

    while True:
        print(MENU)
        print(f"Logged in as: {CURRENT_USER['full_name']} ({CURRENT_USER['role']})")
        choice = input("Choose an option: ").strip()
        if choice == "0":
            print("Goodbye!")
            break
        action = ACTIONS.get(choice)
        if not action:
            print("Invalid option, try again.")
            continue
        if choice in ADMIN_ONLY and CURRENT_USER["role"] != "admin":
            print("Access denied: this option is for admins only.")
            continue
        try:
            action()
        except Error as err:
            print(f"\nDatabase error: {err}")


if __name__ == "__main__":
    main()
