Python 3.14.5 (tags/v3.14.5:5607950, May 10 2026, 10:43:50) [MSC v.1944 64 bit (AMD64)] on win32
Enter "help" below or click "Help" above for more information.

===== RESTART: C:/Users/timot/OneDrive/Documents/griphliberia/create_db.py =====
(1, 'GRIP Skills for Life')
(2, 'GRIP Clean Communities')
(3, 'GRIP Safe Futures')
(4, 'GRIP Creative Minds')
(5, 'GRIP Future Leaders')
(6, 'GRIP Digital Generation')
(7, 'GRIP Enterprise and Innovation')
(8, 'GRIP Community Champions')

=============================================== RESTART: C:\Users\timot\OneDrive\Documents\griphliberia\test_data.py ==============================================
TEST: trying to create an activity with no risk assessment...
  Good, the database refused it: CHECK constraint failed: risk_assessment_done = 1 AND funded_and_approved = 1

--- Unique reach by year (should say 5 before cleaning duplicates) ---
  ('2027', 5)

--- Possible duplicates (should show 1 pair) ---
  ('542cdf727b20773a08cdddac2d082c8331b5f937111b1cdd18eff33dd8b4f53b', 2, 'GRIP-2027-000001,GRIP-2027-000005')

--- Unique reach by year AFTER merge (should say 4) ---
  ('2027', 4)

--- Participation by pillar ---
  ('GRIP Skills for Life', 4, 2)

--- Attendance rate (should be 75.0) ---
  (1, 75.0)

--- Audit log ---
  ('participants', 'GRIP-2027-000005', 'merge', 'Duplicate of GRIP-2027-000001')

============================================= RESTART: C:\Users\timot\OneDrive\Documents\griphliberia\registry_app.py =============================================

==============================
 GRIPLIBERIA PARTICIPANT REGISTRY
==============================
 1. Register a participant
 2. Search participants
 3. Show reports
 4. Quit
Choose 1-4: 
    1. Register a participant 2012-05-10
  Please type something.
Choose 1-4:   Choose one of: 1, 2, 3, 4
Choose 1-4: 1

=== Register a new participant ===
Full name: 
============================================= RESTART: C:\Users\timot\OneDrive\Documents\griphliberia\registry_app.py =============================================

==============================
 GRIPLIBERIA PARTICIPANT REGISTRY
==============================
 1. Register a participant
 2. Search participants
 3. Show reports
 4. Quit
Choose 1-4: 1

=== Register a new participant ===
Full name: Mary Kollie
Sex (F / M / other / not_stated): F
Date of birth (YYYY-MM-DD): 2008-03-12
Communities:
  1. West Point
Community number (or N to add a new one): 1
Participant phone (press Enter to skip): 
Does the participant agree to take part? (y/n): y
Do they agree to their data being stored for the program? (y/n): y

  WARNING: this looks like someone already registered:
    GRIP-2027-000001  Mary Kollie
    GRIP-2027-000005  mary  KOLLIE
  Register anyway? (y/n): 2
  Choose one of: y, n
  Register anyway? (y/n): y

  Saved. Participant code: GRIP-2026-000001

==============================
 GRIPLIBERIA PARTICIPANT REGISTRY
==============================
 1. Register a participant
 2. Search participants
 3. Show reports
 4. Quit
Choose 1-4: 2

=== Search participants ===
Part of the name: mary
   ('GRIP-2027-000001', 'Mary Kollie', 'F', '2008-03-12', 'West Point', 'active')
   ('GRIP-2026-000001', 'Mary Kollie', 'F', '2008-03-12', 'West Point', 'active')
   ('GRIP-2027-000005', 'mary  KOLLIE', 'F', '2008-03-12', 'West Point', 'merged_duplicate')

==============================
 GRIPLIBERIA PARTICIPANT REGISTRY
==============================
 1. Register a participant
 2. Search participants
 3. Show reports
 4. Quit
Choose 1-4: 3

--- Unique young people reached, by year ---
  ('2026', 1)
  ('2027', 4)

--- Participation by pillar ---
  ('GRIP Skills for Life', 4, 2)

--- Possible duplicates to review ---
  ('542cdf727b20773a08cdddac2d082c8331b5f937111b1cdd18eff33dd8b4f53b', 3, 'GRIP-2027-000001,GRIP-2027-000005,GRIP-2026-000001')

==============================
 GRIPLIBERIA PARTICIPANT REGISTRY
==============================
 1. Register a participant
 2. Search participants
 3. Show reports
 4. Quit
