import sqlite3, os, hashlib, unicodedata

here = os.path.dirname(os.path.abspath(__file__))
conn = sqlite3.connect(os.path.join(here, "registry.db"))
conn.execute("PRAGMA foreign_keys = ON;")


def make_match_key(name, dob, community_id):
    """Same person -> same key, even with different spacing, case or accents."""
    clean = unicodedata.normalize("NFKD", name.lower())
    clean = "".join(clean.split())
    return hashlib.sha256(f"{clean}|{dob}|{community_id}".encode()).hexdigest()


def show(title, query):
    print(f"\n--- {title} ---")
    for row in conn.execute(query):
        print(" ", row)


# 0. Clear old test data so you can run this script many times
for table in ["attendance", "sessions", "assessments", "enrollments",
              "follow_ups", "referrals", "consents", "participant_identity",
              "participants", "activities", "personnel", "partners",
              "communities", "audit_log"]:
    conn.execute(f"DELETE FROM {table}")

# 1. Basic setup data
conn.execute("INSERT INTO communities (community_id, name, district) "
             "VALUES (1, 'West Point', 'District 7')")
conn.execute("INSERT INTO personnel (personnel_id, full_name, role, pillar_id, "
             "safeguarding_trained, code_of_conduct_signed) "
             "VALUES (1, 'Test Facilitator', 'facilitator', 1, 1, 1)")

# 2. Fake participants (the 5th is the SAME person as the 1st, typed differently)
people = [
    ("GRIP-2027-000001", "Mary Kollie",   "F", "2008-03-12"),
    ("GRIP-2027-000002", "James Toe",     "M", "2006-07-01"),
    ("GRIP-2027-000003", "Esther Wilson", "F", "2009-11-23"),
    ("GRIP-2027-000004", "Moses Dolo",    "M", "2005-05-30"),
    ("GRIP-2027-000005", "mary  KOLLIE",  "F", "2008-03-12"),
]
for code, name, sex, dob in people:
    conn.execute(
        "INSERT INTO participants (participant_code, sex, date_of_birth, "
        "community_id, registered_on, registered_by) "
        "VALUES (?, ?, ?, 1, '2027-01-15', 1)", (code, sex, dob))
    conn.execute(
        "INSERT INTO participant_identity (participant_code, full_name, match_key) "
        "VALUES (?, ?, ?)", (code, name, make_match_key(name, dob, 1)))

# 3. One approved activity in pillar 1 (Skills for Life)
conn.execute(
    "INSERT INTO activities (activity_id, pillar_id, title, community_id, start_date, "
    "lead_personnel_id, risk_assessment_done, funded_and_approved) "
    "VALUES (1, 1, 'Tailoring Cohort 1', 1, '2027-02-01', 1, 1, 1)")

# 4. Enroll participants 1-4 (two complete the course)
for i, code in enumerate(["GRIP-2027-000001", "GRIP-2027-000002",
                          "GRIP-2027-000003", "GRIP-2027-000004"]):
    done = 1 if i < 2 else 0
    conn.execute(
        "INSERT INTO enrollments (participant_code, activity_id, enrolled_on, completed) "
        "VALUES (?, 1, '2027-02-01', ?)", (code, done))

# 5. Two sessions with attendance
conn.execute("INSERT INTO sessions (session_id, activity_id, session_date, facilitator_id) "
             "VALUES (1, 1, '2027-02-02', 1)")
conn.execute("INSERT INTO sessions (session_id, activity_id, session_date, facilitator_id) "
             "VALUES (2, 1, '2027-02-09', 1)")
attendance = [
    (1, "GRIP-2027-000001", 1), (1, "GRIP-2027-000002", 1),
    (1, "GRIP-2027-000003", 0), (1, "GRIP-2027-000004", 1),
    (2, "GRIP-2027-000001", 1), (2, "GRIP-2027-000002", 0),
    (2, "GRIP-2027-000003", 1), (2, "GRIP-2027-000004", 1),
]
conn.executemany("INSERT INTO attendance (session_id, participant_code, present) "
                 "VALUES (?, ?, ?)", attendance)
conn.commit()

# 6. Does the safety rule work? This activity has NO risk assessment.
print("TEST: trying to create an activity with no risk assessment...")
try:
    conn.execute(
        "INSERT INTO activities (pillar_id, title, start_date, "
        "risk_assessment_done, funded_and_approved) "
        "VALUES (2, 'Unsafe clean-up', '2027-03-01', 0, 1)")
    print("  PROBLEM: it was accepted!")
except sqlite3.IntegrityError as e:
    print("  Good, the database refused it:", e)

# 7. Reports
show("Unique reach by year (should say 5 before cleaning duplicates)",
     "SELECT * FROM v_unique_reach_by_year")
show("Possible duplicates (should show 1 pair)",
     "SELECT * FROM v_possible_duplicates")

# 8. Merge the duplicate and keep a record of why
conn.execute("UPDATE participants SET status = 'merged_duplicate' "
             "WHERE participant_code = 'GRIP-2027-000005'")
conn.execute("INSERT INTO audit_log (table_name, record_key, action, reason, changed_by) "
             "VALUES ('participants', 'GRIP-2027-000005', 'merge', "
             "'Duplicate of GRIP-2027-000001', 1)")
conn.commit()

show("Unique reach by year AFTER merge (should say 4)",
     "SELECT * FROM v_unique_reach_by_year")
show("Participation by pillar", "SELECT * FROM v_participation_by_pillar")
show("Attendance rate (should be 75.0)", "SELECT * FROM v_attendance_rate")
show("Audit log", "SELECT table_name, record_key, action, reason FROM audit_log")

conn.close()
