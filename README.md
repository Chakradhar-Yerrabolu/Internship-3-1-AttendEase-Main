# AttendEase — Class / Section Attendance

AttendEase is a Flask-based attendance and timetable platform for university classes. The classroom CR manages the shared timetable and attendance; students join a section and view only their own attendance.

## Roles

### Class Representative (CR)
- Register with an `@au.edu.in` address and select the CR role.
- Create a class/section and share its invite code.
- Approve or decline student join requests.
- Upload a timetable CSV or paste CSV text; review before importing.
- Add/edit/remove timetable entries, subjects and extra classes.
- Declare a holiday on the day or beforehand. Sundays are automatically holidays.
- Mark attendance for a class/date by uploading a CSV or pasting a list of present roll numbers. Students not included in the list are marked absent.
- View student-wise and subject-wise attendance percentages.
- Export the student attendance report to CSV.

### Student
- Register only with an `@au.edu.in` email.
- Add name, roll number and gender.
- Request to join using the classroom invitation code; access is granted only after CR approval.
- View the shared timetable, their own attendance history and subject-wise analytics.
- Students cannot edit schedules, declare holidays, add extra classes or mark attendance.

## Themes
The top navigation theme selector supports:
- **System / Current** — follows the computer's current light/dark preference.
- **Light**
- **Dark**

The preference is saved in the browser.

## CSV formats

### Timetable CSV
Required columns: `day,subject,start_time,end_time`; `room` is optional. Times use 24-hour `HH:MM`.

Example:
```csv
day,subject,start_time,end_time,room
Monday,DCCN,09:00,10:40,A03
Monday,CD,10:40,12:20,A03
Tuesday,AI,10:40,12:20,A03
```

### Attendance present-roll CSV
One roll number per row, or a one-line comma-separated list. The CR may upload the CSV or paste the values. A header such as `roll_number` is accepted. Only roll numbers from the approved class roster are accepted. Every approved student not listed is marked absent. Re-submitting for the same class/date updates the attendance sheet.

## Install and run

```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Seed data

Run:
```bash
python seed_data.py
```

**Important:** `seed_data.py` intentionally deletes and rebuilds the local SQLite database, then seeds the demo classroom, 100 students, the timetable, and 90 days of historical attendance. Do not run it if you need to preserve existing local data.

### Seed logins
- CR: `cr@au.edu.in` / `cr123456`
- Students: `32410661000@au.edu.in` through `32410661099@au.edu.in` / `student123`
- Class invitation code: `CSE4A26`

The requested range `32410661000` through `32410661100` contains 101 numbers inclusive. This seed creates exactly 100 students, using the starting roll number through `32410661099`.

Seed attendance spans the preceding 90 calendar days. Sundays and seeded holidays are excluded. Dates are stored with each attendance record.

## Project layout

```text
AttendEase/
├── app.py
├── seed_data.py
├── app/
│   ├── __init__.py
│   ├── extensions.py
│   ├── models.py
│   ├── routes/
│   │   ├── auth.py
│   │   ├── dashboard.py
│   │   ├── timetable.py
│   │   ├── attendance.py
│   │   ├── misc.py
│   │   └── classroom.py
│   └── services/
│       ├── attendance.py
│       └── classroom.py
├── templates/
├── static/
└── requirements.txt
```

## Local database note
The database schema was expanded for classrooms, membership approvals, and student-specific attendance. The included seed script resets the local database before seeding. If you do not want seeded demo data, back up your database before updating and use a migration process rather than deleting it.

## Security / deployment note
This is a local educational project. Before production use, set a strong `SECRET_KEY`, add CSRF protection to all forms, use a production WSGI server, HTTPS, backups, and stronger administrative controls. Demo seed passwords are intentionally simple and must not be used for real accounts.
