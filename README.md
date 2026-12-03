# Student Progress Tracker

A Flask web app that tracks students' marks across term exams
(Unit Test 1 → Half Yearly → Unit Test 2 → Pre-Board) and draws progress charts with matplotlib.

## Features
- Teacher login (password protected)
- **Class overview**: class average per exam, each student's change since their last exam, ranking table
- **Student report**: marks in every subject across exams, change since the previous exam,
  most improved subject, subject that needs attention, subjects below the pass mark (33), report card with grades
- **Add / update marks** form with input checks (0–100, valid exam, valid name)
- Delete a student, download all marks as CSV

## How it works
| File | Job |
|---|---|
| `app.py` | Web routes (pages), login, form handling |
| `tracker.py` | Database (SQLite), percentage/grade calculations, matplotlib charts |
| `templates/` | HTML pages (Jinja2) |
| `static/style.css` | Styling |
| `marks.csv` | Sample data, loaded into `marks.db` the first time the app runs |

Charts are drawn in memory (`matplotlib.use("Agg")` + `BytesIO`) and sent to the browser as PNG images.

## Run on your computer
```bash
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 and log in with the test password `teacher123` (local testing only).

## Host it free on PythonAnywhere
1. Sign up at pythonanywhere.com (free "Beginner" account). Your username becomes your web address.
2. **Consoles** tab → **Bash**, then run:
   ```bash
   git clone https://github.com/jadenisaac2005/student-progress-tracker.git
   python3.13 -m pip install --user -r student-progress-tracker/requirements.txt
   python3.13 -c "import secrets; print(secrets.token_hex(32))"
   ```
   Copy the long random string the last line prints, because you need it in step 5.
3. **Web** tab → **Add a new web app** → Next → **Manual configuration** (not "Flask") → **Python 3.13**.
4. On the Web tab, set **Source code** to `/home/<your-username>/student-progress-tracker`.
5. Click the **WSGI configuration file** link, delete everything in it, paste this, then **Save**:
   ```python
   import os, sys
   path = "/home/<your-username>/student-progress-tracker"
   if path not in sys.path:
       sys.path.insert(0, path)

   os.environ["TEACHER_PASSWORD"] = "choose-a-strong-password"
   os.environ["SECRET_KEY"] = "paste-the-random-string-from-step-2"

   from app import app as application
   ```
6. *(Optional, faster CSS)* Web tab → **Static files**: URL `/static/` → Directory `/home/<your-username>/student-progress-tracker/static`.
7. Click the green **Reload** button. Your site is live at `https://<your-username>.pythonanywhere.com`.

**Update the site later:** Bash console → `cd student-progress-tracker && git pull` → Web tab → **Reload**.

**Something wrong?** Web tab → **Error log** (bottom of the log list) shows the Python error.

> Free apps must be kept alive once every 3 months: Web tab → **Run until 3 months from today**.
> The Python version in step 2 and step 3 must match.

## Privacy note
Use made-up students for the demo. Never put real classmates' marks on a public website.
