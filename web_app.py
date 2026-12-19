"""GRIPLIBERIA participant registry: phone-friendly web app (v0.2).

v0.2 adds: activities, enrollment, sessions and attendance.

Run:  python web_app.py     (from the folder that contains registry.db)
Then open  http://YOUR-PC-IP:5000  on a phone connected to the same Wi-Fi.

SAFETY NOTES
 - Use FAKE data only until the organization approves its consent and
   data protection policies.
 - Set REGISTRY_PIN and REGISTRY_SECRET as environment variables before
   using it on any shared network (the defaults below are for testing only).
 - Do not put this on the public internet. That needs HTTPS, individual
   staff logins and CSRF protection first.
"""
import sqlite3, os, hashlib, unicodedata, hmac
from datetime import date, datetime
from flask import (Flask, request, redirect, url_for, session,
                   render_template_string, abort)

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "registry.db")

ACCESS_PIN = os.environ.get("REGISTRY_PIN", "1234")
SECRET = os.environ.get("REGISTRY_SECRET", "dev-only-change-me")

app = Flask(__name__)
app.secret_key = SECRET


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def make_match_key(name, dob, community_id):
    clean = unicodedata.normalize("NFKD", name.lower())
    clean = "".join(clean.split())
    return hashlib.sha256(f"{clean}|{dob}|{community_id}".encode()).hexdigest()


def age_on(dob_text):
    d = datetime.strptime(dob_text, "%Y-%m-%d").date()
    t = date.today()
    return t.year - d.year - ((t.month, t.day) < (d.month, d.day))


def valid_date(text):
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def next_code(conn):
    year = date.today().year
    n = conn.execute("SELECT COUNT(*) FROM participants WHERE participant_code LIKE ?",
                     (f"GRIP-{year}-%",)).fetchone()[0] + 1
    while conn.execute("SELECT 1 FROM participants WHERE participant_code = ?",
                       (f"GRIP-{year}-{n:06d}",)).fetchone():
        n += 1
    return f"GRIP-{year}-{n:06d}"


# ------------------------------------------------------------------
# Page layout and templates
# ------------------------------------------------------------------
LAYOUT = """<!doctype html>
<html><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }}</title>
<style>
  body{font-family:system-ui,Arial,sans-serif;margin:0;background:#f4f6f8;color:#1b2430}
  header{background:#0b5d3b;padding:14px 16px}
  header a{color:#fff;text-decoration:none;font-weight:700;font-size:18px}
  main{max-width:520px;margin:0 auto;padding:16px}
  label{display:block;margin:14px 0 4px;font-weight:600}
  input,select{width:100%;box-sizing:border-box;padding:12px;font-size:16px;
               border:1px solid #b8c2cc;border-radius:8px;background:#fff}
  input[type=checkbox]{width:auto;margin-right:8px;transform:scale(1.3)}
  label.chk{font-weight:400;display:flex;align-items:center}
  button,.btn{display:block;width:100%;box-sizing:border-box;margin-top:18px;padding:14px;
              font-size:17px;font-weight:700;color:#fff;background:#0b5d3b;border:0;
              border-radius:10px;text-align:center;text-decoration:none}
  .btn.alt{background:#35516b}
  button.small{width:auto;margin:0;padding:8px 12px;font-size:14px}
  .card{background:#fff;border-radius:10px;padding:14px;margin-top:14px;
        box-shadow:0 1px 3px rgba(0,0,0,.1)}
  a.card{display:block;text-decoration:none;color:inherit}
  .row{display:flex;justify-content:space-between;align-items:center;gap:10px;
       padding:8px 0;border-bottom:1px solid #eef1f4}
  .err{background:#fde8e8;border-left:5px solid #c0392b;padding:10px;margin-top:12px}
  .warn{background:#fff4d6;border-left:5px solid #e0a800;padding:10px;margin-top:12px}
  .ok{background:#e3f6ea;border-left:5px solid #1e8e4e;padding:10px;margin-top:12px}
  .scroll{overflow-x:auto}
  table{border-collapse:collapse;width:100%;font-size:14px}
  th,td{border-bottom:1px solid #dde3e9;padding:8px;text-align:left;white-space:nowrap}
  h2{margin:8px 0}
  small{color:#5b6b7a}
</style></head>
<body>
<header><a href="/">GRIPLIBERIA Registry</a></header>
<main>{{ body|safe }}</main>
</body></html>"""


def page(title, template, **ctx):
    body = render_template_string(template, **ctx)
    return render_template_string(LAYOUT, title=title, body=body)


LOGIN = """
<h2>Staff login</h2>
{% if error %}<div class="err">{{ error }}</div>{% endif %}
<form method="post">
  <label>Access PIN</label>
  <input type="password" name="pin" inputmode="numeric" autofocus>
  <button type="submit">Log in</button>
</form>"""

HOME = """
<h2>Menu</h2>
<a class="btn" href="/register">Register a participant</a>
<a class="btn" href="/activities">Activities and attendance</a>
<a class="btn alt" href="/search">Search participants</a>
<a class="btn alt" href="/reports">Reports</a>
<a class="btn alt" href="/logout">Log out</a>
<p><small>Test data only until policies are approved.</small></p>"""

REGISTER = """
<h2>Register a participant</h2>
{% if errors %}<div class="err"><ul>{% for e in errors %}<li>{{ e }}</li>{% endfor %}</ul></div>{% endif %}
<form method="post">
  {% if dups %}
  <div class="warn"><b>Possible duplicate. Already registered:</b>
    <ul>{% for d in dups %}<li>{{ d['participant_code'] }} - {{ d['full_name'] }}</li>{% endfor %}</ul>
    <label class="chk"><input type="checkbox" name="confirm_dup" value="1">
      This is a different person. Register anyway.</label>
  </div>
  {% endif %}

  <label>Full name</label>
  <input name="name" value="{{ f.get('name','') }}" required>

  <label>Sex</label>
  <select name="sex">
    {% for v in ['F','M','other','not_stated'] %}
    <option value="{{ v }}" {% if f.get('sex')==v %}selected{% endif %}>{{ v }}</option>
    {% endfor %}
  </select>

  <label>Date of birth</label>
  <input type="date" name="dob" max="{{ today }}" value="{{ f.get('dob','') }}" required>

  <label>Community</label>
  <select name="community_id">
    {% for c in communities %}
    <option value="{{ c['community_id'] }}"
      {% if f.get('community_id')|string==c['community_id']|string %}selected{% endif %}>{{ c['name'] }}</option>
    {% endfor %}
  </select>
  <label>...or add a new community</label>
  <input name="new_community" value="{{ f.get('new_community','') }}">

  <label>Participant phone (optional)</label>
  <input name="phone" type="tel" value="{{ f.get('phone','') }}">

  <div class="card">
    <b>If under 18 (child safeguarding)</b>
    <label>Guardian full name</label>
    <input name="guardian_name" value="{{ f.get('guardian_name','') }}">
    <label>Guardian phone</label>
    <input name="guardian_phone" type="tel" value="{{ f.get('guardian_phone','') }}">
    <label class="chk"><input type="checkbox" name="guardian_consent" value="1"
      {% if f.get('guardian_consent') %}checked{% endif %}> Guardian gives permission</label>
    <label class="chk"><input type="checkbox" name="child_assent" value="1"
      {% if f.get('child_assent') %}checked{% endif %}> Child agrees (assent)</label>
  </div>

  <div class="card">
    <b>Consent</b>
    <label class="chk"><input type="checkbox" name="consent_participation" value="1"
      {% if f.get('consent_participation') %}checked{% endif %}> Adult participant agrees to take part (18+)</label>
    <label class="chk"><input type="checkbox" name="consent_data" value="1"
      {% if f.get('consent_data') %}checked{% endif %}> Agrees to data being stored for the program</label>
  </div>

  <button type="submit">Save participant</button>
</form>"""

SAVED = """
<div class="ok"><b>Saved.</b><br>Participant code: <b>{{ code }}</b></div>
<a class="btn" href="/register">Register another</a>
<a class="btn alt" href="/">Back to menu</a>"""

SEARCH = """
<h2>Search participants</h2>
<form method="get">
  <label>Filter by name (optional)</label>
  <input name="q" value="{{ q }}" autofocus>
  <button type="submit">Search</button>
</form>
<small>{{ rows|length }} participant(s) listed</small>
  {% if rows %}
  <div class="scroll card"><table>
    <tr><th>Code</th><th>Name</th><th>Sex</th><th>Born</th><th>Community</th><th>Status</th></tr>
    {% for r in rows %}<tr>{% for v in r %}<td>{{ v if v is not none else '' }}</td>{% endfor %}</tr>{% endfor %}
  </table></div>
  {% else %}<div class="warn">No participants found.</div>{% endif %}
<a class="btn alt" href="/">Back to menu</a>"""

REPORTS = """
<h2>Reports</h2>
{% for title, cols, rows in tables %}
  <div class="card"><b>{{ title }}</b>
  {% if rows %}
  <div class="scroll"><table>
    <tr>{% for c in cols %}<th>{{ c }}</th>{% endfor %}</tr>
    {% for r in rows %}<tr>{% for v in r %}<td>{{ v if v is not none else '' }}</td>{% endfor %}</tr>{% endfor %}
  </table></div>
  {% else %}<p><small>Nothing yet.</small></p>{% endif %}
  </div>
{% endfor %}
<a class="btn alt" href="/">Back to menu</a>"""

ACTIVITIES = """
<h2>Activities</h2>
<a class="btn" href="/activities/new">Create an activity</a>
{% for a in rows %}
<a class="card" href="/activity/{{ a['activity_id'] }}">
  <b>{{ a['title'] }}</b><br>
  <small>{{ a['pillar'] }} &middot; starts {{ a['start_date'] }}</small><br>
  <small>{{ a['enrolled'] }} enrolled</small>
</a>
{% else %}
<div class="warn">No activities yet.</div>
{% endfor %}
<a class="btn alt" href="/">Back to menu</a>"""

NEW_ACTIVITY = """
<h2>Create an activity</h2>
{% if errors %}<div class="err"><ul>{% for e in errors %}<li>{{ e }}</li>{% endfor %}</ul></div>{% endif %}
<form method="post">
  <label>Pillar</label>
  <select name="pillar_id">
    {% for p in pillars %}
    <option value="{{ p['pillar_id'] }}"
      {% if f.get('pillar_id')|string==p['pillar_id']|string %}selected{% endif %}>{{ p['name'] }}</option>
    {% endfor %}
  </select>

  <label>Activity title</label>
  <input name="title" value="{{ f.get('title','') }}" required>

  <label>Type (training, club, campaign...)</label>
  <input name="activity_type" value="{{ f.get('activity_type','') }}">

  <label>Community</label>
  <select name="community_id">
    <option value="">(none)</option>
    {% for c in communities %}
    <option value="{{ c['community_id'] }}"
      {% if f.get('community_id')|string==c['community_id']|string %}selected{% endif %}>{{ c['name'] }}</option>
    {% endfor %}
  </select>

  <label>Start date</label>
  <input type="date" name="start_date" value="{{ f.get('start_date','') }}" required>
  <label>End date (optional)</label>
  <input type="date" name="end_date" value="{{ f.get('end_date','') }}">

  <div class="card">
    <b>Required before an activity can run</b>
    <label class="chk"><input type="checkbox" name="risk_assessment_done" value="1"
      {% if f.get('risk_assessment_done') %}checked{% endif %}> Risk assessment completed</label>
    <label class="chk"><input type="checkbox" name="funded_and_approved" value="1"
      {% if f.get('funded_and_approved') %}checked{% endif %}> Funded and approved</label>
  </div>

  <button type="submit">Save activity</button>
</form>
<a class="btn alt" href="/activities">Cancel</a>"""

ACTIVITY = """
<h2>{{ a['title'] }}</h2>
<small>{{ a['pillar'] }} &middot; {{ a['start_date'] }}{% if a['end_date'] %} to {{ a['end_date'] }}{% endif %}</small>

<div class="card">
  <b>Sessions</b>
  {% for s in sessions %}
  <a class="row" href="/session/{{ s['session_id'] }}" style="text-decoration:none;color:inherit">
    <span>{{ s['session_date'] }} {{ s['topic'] or '' }}</span>
    <small>{{ s['present'] }}/{{ enrolled|length }} present</small>
  </a>
  {% else %}
  <p><small>No sessions yet.</small></p>
  {% endfor %}
  <form method="post" action="/activity/{{ a['activity_id'] }}/sessions/new">
    <label>New session date</label>
    <input type="date" name="session_date" value="{{ today }}" required>
    <label>Topic (optional)</label>
    <input name="topic">
    <button type="submit">Add session and take attendance</button>
  </form>
</div>

<div class="card">
  <b>Enrolled ({{ enrolled|length }})</b>
  {% for p in enrolled %}
  <div class="row">
    <span>{{ p['full_name'] }}<br><small>{{ p['participant_code'] }}</small></span>
    {% if p['completed'] %}
      <small>Completed</small>
    {% else %}
      <form method="post" action="/enrollment/{{ p['enrollment_id'] }}/complete">
        <button class="small" type="submit">Mark completed</button>
      </form>
    {% endif %}
  </div>
  {% else %}
  <p><small>No one enrolled yet.</small></p>
  {% endfor %}
  <a class="btn" href="/activity/{{ a['activity_id'] }}/enroll">Enroll participants</a>
</div>
<a class="btn alt" href="/activities">Back to activities</a>"""

ENROLL = """
<h2>Enroll participants</h2>
<small>{{ a['title'] }}</small>
{% if done %}<div class="ok">Enrolled {{ done }}.</div>{% endif %}
<form method="get">
  <label>Filter by name (optional)</label>
  <input name="q" value="{{ q }}">
  <button type="submit">Filter</button>
</form>
  <div class="card">
  <b>{{ rows|length }} available to enroll</b>
  {% for r in rows %}
    <div class="row">
      <span>{{ r['full_name'] }}<br><small>{{ r['participant_code'] }} &middot; born {{ r['date_of_birth'] }}</small></span>
      <form method="post">
        <input type="hidden" name="participant_code" value="{{ r['participant_code'] }}">
        <input type="hidden" name="q" value="{{ q }}">
        <button class="small" type="submit">Enroll</button>
      </form>
    </div>
  {% else %}
    <p><small>No participants available to enroll.</small></p>
  {% endfor %}
  </div>
<a class="btn alt" href="/activity/{{ a['activity_id'] }}">Back to activity</a>"""

ATTENDANCE = """
<h2>Attendance</h2>
<small>{{ s['title'] }} &middot; {{ s['session_date'] }} {{ s['topic'] or '' }}</small>
{% if saved %}<div class="ok">Attendance saved.</div>{% endif %}
<form method="post">
  <div class="card">
    <b>Tick everyone who is present</b>
    {% for p in people %}
    <label class="chk">
      <input type="checkbox" name="present" value="{{ p['participant_code'] }}"
        {% if p['present'] %}checked{% endif %}>
      {{ p['full_name'] }}&nbsp;<small>{{ p['participant_code'] }}</small>
    </label>
    {% else %}
    <p><small>No one is enrolled in this activity yet.</small></p>
    {% endfor %}
  </div>
  {% if people %}<button type="submit">Save attendance</button>{% endif %}
</form>
<a class="btn alt" href="/activity/{{ s['activity_id'] }}">Back to activity</a>"""


# ------------------------------------------------------------------
# Login gate: every page needs the PIN
# ------------------------------------------------------------------
@app.before_request
def require_login():
    if request.endpoint != "login" and not session.get("ok"):
        return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        if hmac.compare_digest(request.form.get("pin", ""), ACCESS_PIN):
            session["ok"] = True
            return redirect("/")
        error = "Wrong PIN."
    return page("Login", LOGIN, error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def home():
    return page("Menu", HOME)


# ------------------------------------------------------------------
# Register
# ------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    conn = db()
    f = request.form
    errors, dups = [], []

    if request.method == "POST":
        name = f.get("name", "").strip()
        sex = f.get("sex", "not_stated")
        if sex not in ("F", "M", "other", "not_stated"):
            sex = "not_stated"
        phone = f.get("phone", "").strip() or None
        dob = f.get("dob", "").strip()
        new_c = f.get("new_community", "").strip()
        g_name = f.get("guardian_name", "").strip() or None
        g_phone = f.get("guardian_phone", "").strip() or None

        if not name:
            errors.append("Full name is required.")

        age = None
        try:
            d = datetime.strptime(dob, "%Y-%m-%d").date()
            if d > date.today():
                errors.append("Date of birth is in the future.")
            else:
                age = age_on(dob)
        except ValueError:
            errors.append("Enter a valid date of birth.")

        given_by, assent = "participant", 0
        if age is not None:
            if age < 18:
                given_by, assent = "guardian", 1
                if not g_name:
                    errors.append("Guardian name is required for under-18s.")
                if not f.get("guardian_consent"):
                    errors.append("Guardian permission is required for under-18s.")
                if not f.get("child_assent"):
                    errors.append("The child's agreement (assent) is required.")
            elif not f.get("consent_participation"):
                errors.append("Participant consent is required.")
        if not f.get("consent_data"):
            errors.append("Consent to store data is required.")

        community_id = None
        if not errors:
            if new_c:
                row = conn.execute(
                    "SELECT community_id FROM communities WHERE lower(name) = lower(?)",
                    (new_c,)).fetchone()
                if row:
                    community_id = row["community_id"]
                else:
                    with conn:
                        cur = conn.execute("INSERT INTO communities (name) VALUES (?)", (new_c,))
                    community_id = cur.lastrowid
            else:
                try:
                    cid = int(f.get("community_id", ""))
                    if conn.execute("SELECT 1 FROM communities WHERE community_id = ?",
                                    (cid,)).fetchone():
                        community_id = cid
                except ValueError:
                    pass
                if community_id is None:
                    errors.append("Choose a community.")

        if not errors:
            key = make_match_key(name, dob, community_id)
            dups = conn.execute(
                "SELECT participant_code, full_name FROM participant_identity "
                "WHERE match_key = ?", (key,)).fetchall()
            if not dups or f.get("confirm_dup"):
                code = next_code(conn)
                today = date.today().isoformat()
                with conn:   # all saved together, or none
                    conn.execute(
                        "INSERT INTO participants (participant_code, sex, date_of_birth, "
                        "community_id, registered_on) VALUES (?, ?, ?, ?, ?)",
                        (code, sex, dob, community_id, today))
                    conn.execute(
                        "INSERT INTO participant_identity (participant_code, full_name, "
                        "phone, guardian_name, guardian_phone, match_key) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (code, name, phone, g_name, g_phone, key))
                    for ctype in ("participation", "data_use"):
                        conn.execute(
                            "INSERT INTO consents (participant_code, consent_type, given_by, "
                            "assent_by_child, given_on) VALUES (?, ?, ?, ?, ?)",
                            (code, ctype, given_by, assent, today))
                return page("Saved", SAVED, code=code)

    communities = conn.execute(
        "SELECT community_id, name FROM communities ORDER BY name").fetchall()
    return page("Register", REGISTER, f=f, errors=errors, dups=dups,
                communities=communities, today=date.today().isoformat())


# ------------------------------------------------------------------
# Search and reports
# ------------------------------------------------------------------
@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    rows = db().execute(
        "SELECT p.participant_code, i.full_name, p.sex, p.date_of_birth, "
        "c.name, p.status FROM participants p "
        "JOIN participant_identity i ON i.participant_code = p.participant_code "
        "LEFT JOIN communities c ON c.community_id = p.community_id "
        "WHERE i.full_name LIKE ? ORDER BY i.full_name LIMIT 300",
        (f"%{q}%",)).fetchall()
    return page("Search", SEARCH, q=q, rows=rows)


@app.route("/reports")
def reports():
    conn = db()
    tables = [
        ("Unique young people reached, by year", ["Year", "New unique"],
         conn.execute("SELECT * FROM v_unique_reach_by_year").fetchall()),
        ("Participation by pillar", ["Pillar", "Participants", "Completers"],
         conn.execute("SELECT * FROM v_participation_by_pillar").fetchall()),
        ("Attendance rate by activity", ["Activity", "Attendance %"],
         conn.execute("SELECT a.title, r.attendance_pct FROM v_attendance_rate r "
                      "JOIN activities a ON a.activity_id = r.activity_id").fetchall()),
        ("Possible duplicates to review", ["Match key", "Count", "Codes"],
         conn.execute("SELECT substr(i.match_key,1,8), COUNT(*), "
                      "GROUP_CONCAT(i.participant_code) "
                      "FROM participant_identity i "
                      "JOIN participants p ON p.participant_code = i.participant_code "
                      "WHERE i.match_key IS NOT NULL AND p.status <> 'merged_duplicate' "
                      "GROUP BY i.match_key HAVING COUNT(*) > 1").fetchall()),
    ]
    return page("Reports", REPORTS, tables=tables)


# ------------------------------------------------------------------
# Activities
# ------------------------------------------------------------------
@app.route("/activities")
def activities():
    rows = db().execute(
        "SELECT a.activity_id, a.title, p.name AS pillar, a.start_date, "
        "(SELECT COUNT(*) FROM enrollments e WHERE e.activity_id = a.activity_id) AS enrolled "
        "FROM activities a JOIN pillars p ON p.pillar_id = a.pillar_id "
        "ORDER BY a.start_date DESC").fetchall()
    return page("Activities", ACTIVITIES, rows=rows)


@app.route("/activities/new", methods=["GET", "POST"])
def new_activity():
    conn = db()
    f = request.form
    errors = []

    if request.method == "POST":
        title = f.get("title", "").strip()
        atype = f.get("activity_type", "").strip() or None
        start = f.get("start_date", "").strip()
        end = f.get("end_date", "").strip() or None
        risk = 1 if f.get("risk_assessment_done") else 0
        funded = 1 if f.get("funded_and_approved") else 0

        try:
            pillar_id = int(f.get("pillar_id", ""))
        except ValueError:
            pillar_id = None
        try:
            community_id = int(f.get("community_id", ""))
        except ValueError:
            community_id = None

        if not title:
            errors.append("Activity title is required.")
        if pillar_id is None or not conn.execute(
                "SELECT 1 FROM pillars WHERE pillar_id = ?", (pillar_id,)).fetchone():
            errors.append("Choose a pillar.")
        if not valid_date(start):
            errors.append("Enter a valid start date.")
        if end and not valid_date(end):
            errors.append("The end date is not valid.")
        if not (risk and funded):
            errors.append("An activity cannot be created until its risk assessment "
                          "is completed and it is funded and approved.")

        if not errors:
            try:
                with conn:
                    cur = conn.execute(
                        "INSERT INTO activities (pillar_id, title, activity_type, "
                        "community_id, start_date, end_date, risk_assessment_done, "
                        "funded_and_approved) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (pillar_id, title, atype, community_id, start, end, risk, funded))
                return redirect(f"/activity/{cur.lastrowid}")
            except sqlite3.IntegrityError as e:
                errors.append(f"Could not save: {e}")

    pillars = conn.execute("SELECT pillar_id, name FROM pillars ORDER BY pillar_id").fetchall()
    communities = conn.execute(
        "SELECT community_id, name FROM communities ORDER BY name").fetchall()
    return page("New activity", NEW_ACTIVITY, f=f, errors=errors,
                pillars=pillars, communities=communities)


@app.route("/activity/<int:activity_id>")
def activity(activity_id):
    conn = db()
    a = conn.execute(
        "SELECT a.*, p.name AS pillar FROM activities a "
        "JOIN pillars p ON p.pillar_id = a.pillar_id WHERE a.activity_id = ?",
        (activity_id,)).fetchone()
    if not a:
        abort(404)
    enrolled = conn.execute(
        "SELECT e.enrollment_id, e.participant_code, i.full_name, e.completed "
        "FROM enrollments e "
        "JOIN participant_identity i ON i.participant_code = e.participant_code "
        "WHERE e.activity_id = ? ORDER BY i.full_name", (activity_id,)).fetchall()
    sessions = conn.execute(
        "SELECT s.session_id, s.session_date, s.topic, "
        "COALESCE(SUM(at.present), 0) AS present "
        "FROM sessions s LEFT JOIN attendance at ON at.session_id = s.session_id "
        "WHERE s.activity_id = ? GROUP BY s.session_id ORDER BY s.session_date",
        (activity_id,)).fetchall()
    return page("Activity", ACTIVITY, a=a, enrolled=enrolled, sessions=sessions,
                today=date.today().isoformat())


@app.route("/activity/<int:activity_id>/enroll", methods=["GET", "POST"])
def enroll(activity_id):
    conn = db()
    a = conn.execute("SELECT activity_id, title FROM activities WHERE activity_id = ?",
                     (activity_id,)).fetchone()
    if not a:
        abort(404)

    if request.method == "POST":
        code = request.form.get("participant_code", "")
        q = request.form.get("q", "")
        done = None
        ok = conn.execute(
            "SELECT 1 FROM participants WHERE participant_code = ? AND status = 'active'",
            (code,)).fetchone()
        if ok:
            try:
                with conn:
                    conn.execute(
                        "INSERT INTO enrollments (participant_code, activity_id, enrolled_on) "
                        "VALUES (?, ?, ?)", (code, activity_id, date.today().isoformat()))
                done = code
            except sqlite3.IntegrityError:
                pass   # already enrolled
        return redirect(url_for("enroll", activity_id=activity_id, q=q, done=done))

    q = request.args.get("q", "").strip()
    done = request.args.get("done")
    rows = conn.execute(
        "SELECT p.participant_code, i.full_name, p.date_of_birth "
        "FROM participants p "
        "JOIN participant_identity i ON i.participant_code = p.participant_code "
        "WHERE p.status = 'active' AND i.full_name LIKE ? "
        "AND p.participant_code NOT IN "
        "  (SELECT participant_code FROM enrollments WHERE activity_id = ?) "
        "ORDER BY i.full_name LIMIT 300", (f"%{q}%", activity_id)).fetchall()
    return page("Enroll", ENROLL, a=a, q=q, rows=rows, done=done)


@app.route("/enrollment/<int:enrollment_id>/complete", methods=["POST"])
def complete_enrollment(enrollment_id):
    conn = db()
    row = conn.execute("SELECT activity_id FROM enrollments WHERE enrollment_id = ?",
                       (enrollment_id,)).fetchone()
    if not row:
        abort(404)
    with conn:
        conn.execute("UPDATE enrollments SET completed = 1, completed_on = ? "
                     "WHERE enrollment_id = ?", (date.today().isoformat(), enrollment_id))
    return redirect(f"/activity/{row['activity_id']}")


@app.route("/activity/<int:activity_id>/sessions/new", methods=["POST"])
def new_session(activity_id):
    conn = db()
    if not conn.execute("SELECT 1 FROM activities WHERE activity_id = ?",
                        (activity_id,)).fetchone():
        abort(404)
    session_date = request.form.get("session_date", "").strip()
    topic = request.form.get("topic", "").strip() or None
    if not valid_date(session_date):
        return redirect(f"/activity/{activity_id}")
    with conn:
        cur = conn.execute(
            "INSERT INTO sessions (activity_id, session_date, topic) VALUES (?, ?, ?)",
            (activity_id, session_date, topic))
    return redirect(f"/session/{cur.lastrowid}")


@app.route("/session/<int:session_id>", methods=["GET", "POST"])
def attendance(session_id):
    conn = db()
    s = conn.execute(
        "SELECT s.session_id, s.activity_id, s.session_date, s.topic, a.title "
        "FROM sessions s JOIN activities a ON a.activity_id = s.activity_id "
        "WHERE s.session_id = ?", (session_id,)).fetchone()
    if not s:
        abort(404)

    enrolled_codes = [r["participant_code"] for r in conn.execute(
        "SELECT participant_code FROM enrollments WHERE activity_id = ?",
        (s["activity_id"],)).fetchall()]

    saved = False
    if request.method == "POST":
        present_codes = set(request.form.getlist("present"))
        with conn:
            for code in enrolled_codes:
                conn.execute(
                    "INSERT OR REPLACE INTO attendance (session_id, participant_code, present) "
                    "VALUES (?, ?, ?)", (session_id, code, 1 if code in present_codes else 0))
        saved = True

    people = conn.execute(
        "SELECT e.participant_code, i.full_name, COALESCE(at.present, 0) AS present "
        "FROM enrollments e "
        "JOIN participant_identity i ON i.participant_code = e.participant_code "
        "LEFT JOIN attendance at ON at.session_id = ? "
        "  AND at.participant_code = e.participant_code "
        "WHERE e.activity_id = ? ORDER BY i.full_name",
        (session_id, s["activity_id"])).fetchall()
    return page("Attendance", ATTENDANCE, s=s, people=people, saved=saved)


# ------------------------------------------------------------------
if __name__ == "__main__":
    if not os.path.exists(DB_PATH):
        print("registry.db not found next to this file. Run create_db.py first.")
        raise SystemExit
    print("\nOn this PC open:  http://localhost:5000")
    print("On a phone (same Wi-Fi) open:  http://YOUR-PC-IP:5000")
    print("Find YOUR-PC-IP by typing  ipconfig  in a terminal (IPv4 Address).\n")
    app.run(host="0.0.0.0", port=5000, debug=False)
