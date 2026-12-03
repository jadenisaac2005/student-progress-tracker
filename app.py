"""
app.py - the website.

Each function below is a "route": a web address and what the site shows there.
All the marks logic is in tracker.py.

Run locally:   python app.py   then open http://127.0.0.1:5000
"""

import os
import re
import secrets
from functools import wraps

from flask import (Flask, Response, abort, flash, redirect, render_template,
                   request, send_file, session, url_for)

import tracker

app = Flask(__name__)

# Secret settings come from environment variables on the server.
# The fallbacks below are ONLY for testing on your own computer.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
TEACHER_PASSWORD = os.environ.get("TEACHER_PASSWORD", "teacher123")

tracker.init_db()


# ------------------------------------------------------------ security ----

def login_required(view):
    """Put @login_required above a route to make it teachers-only."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


@app.context_processor
def add_csrf_token():
    """Every form gets a hidden random token, so other websites
    can't trick a logged-in teacher's browser into submitting forms."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return {"csrf_token": session["csrf_token"]}


@app.before_request
def check_csrf_token():
    if request.method == "POST":
        if request.form.get("csrf_token") != session.get("csrf_token"):
            abort(400, "Form expired - please go back and try again.")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if secrets.compare_digest(request.form.get("password", ""), TEACHER_PASSWORD):
            session["logged_in"] = True
            next_page = request.args.get("next", "")
            # only follow links inside this site
            return redirect(next_page if next_page.startswith("/") and not next_page.startswith("//")
                            else url_for("home"))
        flash("Wrong password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# -------------------------------------------------------------- pages ----

@app.route("/")
@login_required
def home():
    data = tracker.load_marks()
    return render_template("home.html", ranking=tracker.class_ranking(data))


@app.route("/student/<name>")
@login_required
def student(name):
    data = tracker.load_marks()
    if name not in data:
        abort(404)
    return render_template("student.html", name=name, subjects=tracker.SUBJECTS,
                           summary=tracker.student_summary(data[name]),
                           pass_mark=tracker.PASS_MARK)


@app.route("/add", methods=["GET", "POST"])
@login_required
def add_marks():
    form = request.form if request.method == "POST" else {"student": request.args.get("student", "")}

    if request.method == "POST":
        errors = []
        name = " ".join(form.get("student", "").split()).title()
        if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{0,39}", name):
            errors.append("Name must be 1-40 letters (spaces, dots, hyphens allowed).")

        term = form.get("term")
        if term not in tracker.TERMS:
            errors.append("Choose an exam.")

        subject_marks = {}
        for subject in tracker.SUBJECTS:
            value = form.get(subject, "").strip()
            if value.isdigit() and 0 <= int(value) <= 100:
                subject_marks[subject] = int(value)
            else:
                errors.append(f"{subject}: enter a whole number from 0 to 100.")

        if errors:
            for e in errors:
                flash(e, "error")
        else:
            tracker.save_exam(name, term, subject_marks)
            flash(f"Saved {name}'s {term} marks.", "success")
            return redirect(url_for("student", name=name))

    return render_template("add.html", terms=tracker.TERMS, subjects=tracker.SUBJECTS,
                           students=sorted(tracker.load_marks()), form=form)


@app.route("/student/<name>/delete", methods=["POST"])
@login_required
def delete(name):
    tracker.delete_student(name)
    flash(f"Deleted {name}.", "success")
    return redirect(url_for("home"))


@app.route("/export.csv")
@login_required
def export():
    return Response(tracker.export_csv(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=marks.csv"})


# -------------------------------------------------------------- charts ----
# These addresses return PNG images that the pages show with <img> tags.

@app.route("/chart/class.png")
@login_required
def class_chart():
    data = tracker.load_marks()
    if not data:
        abort(404)
    return send_file(tracker.class_chart(data), mimetype="image/png")


@app.route("/chart/student/<name>.png")
@login_required
def student_chart(name):
    data = tracker.load_marks()
    if name not in data:
        abort(404)
    return send_file(tracker.student_chart(data[name]), mimetype="image/png")


if __name__ == "__main__":
    app.run(debug=True)
