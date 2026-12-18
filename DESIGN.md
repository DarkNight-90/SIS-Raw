# SIS Raw — Technical design

## Architecture
Browser → Python HTTP server → role/record authorization → academic functions → JSON file.
Python renders HTML and handles forms; CSS provides the interface. No framework or JavaScript required. The data file is never served through HTTP. A process-wide lock serializes read/modify/write operations; temporary-file replacement prevents partial JSON updates. Run only one server instance per data file.

## Permissions
Admin: aggregate runtime metrics, JSON size/validity, sanitized logs. No academic pages or mutations.
Doctor: assigned courses, enrolled students, assigned assistants, schedules, attendance, grades, task assignment/review and announcements.
Assistant: assigned courses and enrolled students; attendance and draft grades; submit grades; update own assigned tasks; view own completion metrics. Cannot publish grades.
Student: own published grades, attendance, course timetable, announcements and profile. No academic mutations.

## Data model
`users`: string ID, name, role, department, salt and password hash.
`courses`: course ID, name, credit hours, doctor ID, assistant IDs and student IDs.
`schedule`: course ID, owner ID, day/time, type and room.
`attendance`: course ID, student ID, date, status (Present/Absent/Late).
`grades`: record ID, course ID, student ID, assessment label, score, maximum, status (Draft/Submitted/Published).
`tasks`: record ID, course ID, assistant ID, title, due date, status (Pending/In progress/Submitted/Completed).
`announcements`: course ID, title, message.
`logs`: timestamp and generic event description.

## Calculations
Attendance = (present + late) / recorded sessions × 100.
Published grade percentage = total score / total maximum × 100.
Assistant completion = approved tasks / assigned tasks × 100.
Zero denominators display No data.

## Programming concepts
Lists/dictionaries model records; loops and comprehensions search and aggregate; conditions enforce permissions and validate transitions; functions organize reusable logic; JSON file operations persist changes; exceptions handle invalid input. The HTTP handler is the only main class required by the Python web-server library.

## Implementation decisions
The planned Flask dependency could not be installed in the build environment. Python's standard library was chosen to make the project immediately runnable offline. One JSON document replaces the initially proposed 15 files. A server-rendered interface avoids frontend framework complexity. Initial records are provisioned by the seed script, not the technical admin.
