"""
tracker.py - the "brain" of the app.

Everything about marks lives here: saving/loading from the database,
working out percentages and grades, and drawing the charts.
app.py (the website) only calls these functions.
"""

import csv
import io
import os
import sqlite3

import matplotlib
matplotlib.use("Agg")          # draw charts in memory - a web server has no screen
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "marks.db")
SAMPLE_CSV = os.path.join(BASE_DIR, "marks.csv")

# Exams in the order they happen during the year
TERMS = ["Unit Test 1", "Half Yearly", "Unit Test 2", "Pre-Board"]
SUBJECTS = ["English", "Physics", "Chemistry", "Maths", "Computer Sci"]
PASS_MARK = 33

# One fixed colour per subject (same subject = same colour in every chart)
SUBJECT_COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#6a4ce2"]
UP_COLOUR = "#257de0"      # improved
DOWN_COLOUR = "#ec4647"    # dropped
TEXT_GREY = "#666666"
GRID_GREY = "#e7e7e7"


# ------------------------------------------------------------ database ----

def get_connection():
    return sqlite3.connect(DB_FILE)


def init_db():
    """Create the table the first time. If it is empty, load the sample CSV."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS marks (
                student TEXT    NOT NULL,
                term    TEXT    NOT NULL,
                subject TEXT    NOT NULL,
                marks   INTEGER NOT NULL CHECK (marks BETWEEN 0 AND 100),
                PRIMARY KEY (student, term, subject)
            )
        """)
        count = conn.execute("SELECT COUNT(*) FROM marks").fetchone()[0]
        if count == 0 and os.path.exists(SAMPLE_CSV):
            with open(SAMPLE_CSV, newline="") as f:
                rows = [(r["student"], r["term"], r["subject"], int(r["marks"]))
                        for r in csv.DictReader(f)]
            conn.executemany("INSERT INTO marks VALUES (?, ?, ?, ?)", rows)


def load_marks():
    """Return a nested dictionary: data[student][term][subject] = marks"""
    data = {}
    with get_connection() as conn:
        rows = conn.execute("SELECT student, term, subject, marks FROM marks ORDER BY student")
        for student, term, subject, marks in rows:
            data.setdefault(student, {}).setdefault(term, {})[subject] = marks
    return data


def save_exam(student, term, subject_marks):
    """Save (or overwrite) one student's marks for one exam.
    'INSERT OR REPLACE' means entering the same exam again updates it."""
    with get_connection() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO marks VALUES (?, ?, ?, ?)",
            [(student, term, subject, m) for subject, m in subject_marks.items()],
        )


def delete_student(student):
    with get_connection() as conn:
        conn.execute("DELETE FROM marks WHERE student = ?", (student,))


def export_csv():
    """All marks as CSV text (for the Download button)."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["student", "term", "subject", "marks"])
    with get_connection() as conn:
        writer.writerows(conn.execute(
            "SELECT student, term, subject, marks FROM marks ORDER BY student, term, subject"))
    return out.getvalue()


# --------------------------------------------------------- calculations ----

def terms_written(student_data):
    """Exams this student has marks for, in exam order."""
    return [t for t in TERMS if t in student_data]


def percentage(term_marks):
    """Average of all subject marks in one exam."""
    return round(sum(term_marks.values()) / len(term_marks), 1)


def grade(pct):
    if pct >= 90: return "A1"
    if pct >= 80: return "A2"
    if pct >= 70: return "B1"
    if pct >= 60: return "B2"
    if pct >= 50: return "C1"
    if pct >= 40: return "C2"
    return "D"


def student_summary(student_data):
    """Everything the student page shows as text."""
    terms = terms_written(student_data)
    report = [{"term": t,
               "marks": student_data[t],
               "pct": percentage(student_data[t]),
               "grade": grade(percentage(student_data[t]))} for t in terms]

    summary = {"report": report, "best": None, "worst": None, "failed": []}
    if len(terms) >= 2:
        prev, last = student_data[terms[-2]], student_data[terms[-1]]
        changes = {s: last[s] - prev[s] for s in SUBJECTS if s in last and s in prev}
        if changes:
            best = max(changes, key=changes.get)
            worst = min(changes, key=changes.get)
            summary["best"] = (best, changes[best])
            summary["worst"] = (worst, changes[worst])
    if terms:
        latest = student_data[terms[-1]]
        summary["failed"] = [s for s, m in latest.items() if m < PASS_MARK]
    return summary


def class_ranking(data):
    """List of students sorted by latest %, with change since previous exam."""
    rows = []
    for name, s in data.items():
        t = terms_written(s)
        latest = percentage(s[t[-1]])
        change = round(latest - percentage(s[t[-2]]), 1) if len(t) >= 2 else None
        rows.append({"name": name, "latest_term": t[-1], "pct": latest,
                     "grade": grade(latest), "change": change})
    rows.sort(key=lambda r: r["pct"], reverse=True)
    return rows


# -------------------------------------------------------------- charts ----

def style_axes(ax):
    """Light, quiet axes so the data stands out."""
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(TEXT_GREY)
    ax.tick_params(colors=TEXT_GREY, length=0)
    ax.grid(axis="y", color=GRID_GREY, linewidth=0.8)
    ax.set_axisbelow(True)


def change_bars(ax, labels, changes, title, xlabel, fmt):
    """Horizontal bars: blue = went up, red = went down."""
    colours = [UP_COLOUR if c >= 0 else DOWN_COLOUR for c in changes]
    bars = ax.barh(labels, changes, color=colours, height=0.55)
    ax.axvline(0, color=TEXT_GREY, linewidth=1)
    for bar, c in zip(bars, changes):
        ax.text(c + (0.3 if c >= 0 else -0.3), bar.get_y() + bar.get_height() / 2,
                fmt.format(c), va="center", ha="left" if c >= 0 else "right", fontsize=10)
    limit = max(abs(c) for c in changes) + 3
    ax.set_xlim(-limit, limit)
    ax.invert_yaxis()
    ax.set_title(title, loc="left", color=TEXT_GREY)
    ax.set_xlabel(xlabel, color=TEXT_GREY)
    style_axes(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID_GREY)


def figure_to_png(fig):
    """Turn a matplotlib figure into PNG bytes the website can send."""
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)               # free memory - important on a server
    buffer.seek(0)
    return buffer


def student_chart(student_data):
    terms = terms_written(student_data)
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5.5),
                                      gridspec_kw={"width_ratios": [1.4, 1]})

    # ---- left: one line per subject ----
    x = list(range(len(terms)))
    for i, subject in enumerate(SUBJECTS):
        scores = [student_data[t].get(subject) for t in terms]
        left.plot(x, scores, color=SUBJECT_COLOURS[i], linewidth=2, marker="o",
                  markersize=7, label=subject)
    overall = [percentage(student_data[t]) for t in terms]
    left.plot(x, overall, color="#191919", linewidth=2.5, linestyle="--", marker="s",
              markersize=7, label="Overall %")
    for xi, pct in zip(x, overall):
        left.annotate(f"{pct}%", (xi, pct), textcoords="offset points", xytext=(0, -16),
                      ha="center", fontsize=9, fontweight="bold",
                      bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none"))
    left.set_xticks(x)
    left.set_xticklabels(terms)
    left.set_xlim(-0.3, max(len(terms) - 0.7, 0.3))
    left.set_ylim(0, 105)
    left.set_ylabel("Marks (out of 100)", color=TEXT_GREY)
    left.set_title("Marks in each exam", loc="left", color=TEXT_GREY)
    left.axhline(PASS_MARK, color=DOWN_COLOUR, linewidth=1, linestyle=":")
    left.text(left.get_xlim()[1], PASS_MARK + 2, "pass mark", color=DOWN_COLOUR,
              fontsize=8, ha="right")
    left.legend(frameon=False, loc="lower left", ncol=3, fontsize=9)
    style_axes(left)

    # ---- right: change from the previous exam to the latest one ----
    if len(terms) >= 2:
        prev, last = terms[-2], terms[-1]
        subjects = [s for s in SUBJECTS if s in student_data[last] and s in student_data[prev]]
        changes = [student_data[last][s] - student_data[prev][s] for s in subjects]
        change_bars(right, subjects, changes, f"Change: {prev} → {last}",
                    "Marks gained (+) or lost (-)", "{:+d}")
    else:
        right.axis("off")
        right.text(0.5, 0.5, "Need at least two exams\nto show change",
                   ha="center", va="center", color=TEXT_GREY, fontsize=12)

    fig.tight_layout()
    return figure_to_png(fig)


def class_chart(data):
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5.5))

    # ---- left: class average per exam ----
    used = []
    for t in TERMS:
        pcts = [percentage(s[t]) for s in data.values() if t in s]
        if pcts:
            used.append((t, round(sum(pcts) / len(pcts), 1)))
    bars = left.bar([t for t, _ in used], [a for _, a in used], color=UP_COLOUR, width=0.55)
    for bar, (_, a) in zip(bars, used):
        left.text(bar.get_x() + bar.get_width() / 2, a + 1.5, f"{a}%", ha="center", fontsize=10)
    left.set_ylim(0, 100)
    left.set_title("Class average in each exam", loc="left", color=TEXT_GREY)
    left.set_ylabel("Average %", color=TEXT_GREY)
    style_axes(left)

    # ---- right: each student's change since their previous exam ----
    rows = [r for r in class_ranking(data) if r["change"] is not None]
    rows.sort(key=lambda r: r["change"], reverse=True)
    if rows:
        change_bars(right, [r["name"] for r in rows], [r["change"] for r in rows],
                    "Change in overall % since previous exam", "Percentage points", "{:+}")
    else:
        right.axis("off")

    fig.tight_layout()
    return figure_to_png(fig)
