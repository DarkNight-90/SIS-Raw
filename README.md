# SIS Raw — Student Information System
Introduction to Computer Programming | Version 1.0.0

A local, educational web application written in Python with HTML/CSS and persistent JSON storage. No database, external packages, or internet connection required. All demo identities are fictional.

## Run (Linux, Windows or macOS)
Install Python 3.10 or later. Open a terminal in this directory and run:

```bash
python3 app.py
```
On Windows use `py app.py` or `python app.py`. Open http://127.0.0.1:8080 in a browser. Stop with Ctrl+C. To change the port on Linux/macOS: `PORT=8081 python3 app.py`.

## Demo accounts
All accounts use password `Demo1234!`.

| Role | Login ID |
|---|---|
| Admin | ADM-001 |
| Doctor | DOC-001 |
| Second doctor | DOC-002 |
| Assistant | TA-001 |
| Student | 230105001 |
| Student outside first doctor's courses | 230105031 |

## Demonstration
1. Doctor: search Students by 230105001; search Assistants by TA-001. Assign a task for CET111 to TA-001.
2. Assistant: open Tasks, move the task to In progress and then Submitted. In Attendance record CET111 / 230105001 for a selected date. In Gradebook enter a new assessment (e.g. Lab 2, 18/20), then submit for review.
3. Doctor: approve the submitted task and publish the submitted grade. View the assistant profile for the calculated completion percentage. Publish an announcement.
4. Student: check My grades, Attendance and Announcements. Draft grades remain hidden.
5. Admin: open System health and Activity logs. Academic pages are denied. Metrics reflect this server process; logs contain generic events without user names or IDs.
6. Stop and restart the application; academic changes persist in `data/sis.json`.

## Structure
- `app.py`: HTTP routing, authentication, authorization, Python business functions, HTML rendering, JSON read/write.
- `seed_data.py`: generates 67 fictional accounts, five courses, schedules, sample grades and attendance.
- `static/style.css`: responsive navy/blue interface.
- `data/sis.json`: single JSON document with separate lists of related records, simplified from the initial multi-file design to make atomic updates easy.
- `tests/test_system.py`: automated HTTP integration tests and calculation tests.
- `DESIGN.md`: scope, permissions, data model and limitations.

## Test
From the project folder:
```bash
python3 -m unittest discover -s tests -v
```
Tests use a temporary copy of the dataset and do not change demo data. To reset the demo after testing, stop the server, back up `data/sis.json`, and run `python3 seed_data.py --reset`. This replaces all changes.

## Important limitations
Local classroom prototype, not production software. The standard-library web server binds to loopback only. Demo passwords are public and should never be used with real student records. Roles are enforced in the web application, not against operating-system file access. Courses are treated as single teaching groups; attendance is one record per course/student/date. Schedules and enrollments are seeded rather than edited in the UI. No password change UI, bulk attendance, separate assessment catalog, report exports, or per-assistant section subdivision. System counters reset on restart. The UI was not visually tested in a browser; HTTP integration tests passed. No performance load test was performed.
