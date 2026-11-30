"""Rebuild and seed AttendEase with a CR, 100 AU students, class timetable,
and 90 days of historical attendance.

Run from the project root: python seed_data.py
WARNING: This script intentionally drops and recreates the database tables.
"""

import random
from pathlib import Path
from datetime import date, datetime, timedelta

from app import create_app
from app.extensions import db
from app.models import User, Classroom, ClassMembership, Subject, ScheduleEntry, Attendance, Holiday


SEED_PASSWORD = 'student123'
CR_PASSWORD = 'cr123456'
STUDENT_START = 32410661000
STUDENT_COUNT = 100

SUBJECTS = [
    ('DCCN', 'DCCN', '#6366f1'),
    ('CD', 'CD', '#10b981'),
    ('DCCN LAB-2 / PP LAB-1', 'LAB-1', '#f59e0b'),
    ('AI', 'AI', '#ec4899'),
    ('DCCN LAB-3 / PP LAB-2', 'LAB-2', '#06b6d4'),
    ('PP', 'PP', '#8b5cf6'),
    ('DWDM', 'DWDM', '#14b8a6'),
    ('SS', 'SS', '#f97316'),
    ('DCCN LAB-1 / PP LAB-3', 'LAB-3', '#0ea5e9'),
]

TIMETABLE = [
    (0, 'DCCN', '09:00', '10:40', 'A03'),
    (0, 'CD', '10:40', '12:20', 'A03'),
    (0, 'DCCN LAB-2 / PP LAB-1', '13:30', '14:20', 'A03'),
    (1, 'DCCN', '09:00', '10:40', 'A03'),
    (1, 'AI', '10:40', '12:20', 'A03'),
    (2, 'DCCN LAB-3 / PP LAB-2', '09:00', '10:40', 'A03'),
    (2, 'CD', '10:40', '12:20', 'A03'),
    (3, 'PP', '09:00', '10:40', 'A03'),
    (3, 'DWDM', '10:40', '12:20', 'A03'),
    (3, 'SS', '13:30', '14:20', 'A03'),
    (4, 'AI', '09:00', '10:40', 'A03'),
    (4, 'PP', '10:40', '12:20', 'A03'),
    (5, 'DCCN LAB-1 / PP LAB-3', '09:00', '10:40', 'A03'),
    (5, 'DWDM', '10:40', '12:20', 'A03'),
]

HOLIDAY_OFFSETS = {14, 35, 62}  # sample non-Sunday holidays in the seeded history

# Remove the old local SQLite file so this seed can rebuild the expanded schema cleanly.
database_file = Path(__file__).resolve().parent / 'instance' / 'attendease.db'
if database_file.exists():
    database_file.unlink()

app = create_app()

with app.app_context():
    db.drop_all()
    db.create_all()

    cr = User(
        name='Class Representative',
        email='cr@au.edu.in',
        gender='Prefer not to say',
        roll_number='CR-CSE-01',
        role='cr',
    )
    cr.set_password(CR_PASSWORD)
    db.session.add(cr)
    db.session.flush()

    classroom = Classroom(
        name='3/4 B.Tech CSE',
        section='A',
        invite_code='CSE4A26',
        cr_user_id=cr.id,
    )
    db.session.add(classroom)
    db.session.flush()

    db.session.add(ClassMembership(
        classroom_id=classroom.id,
        user_id=cr.id,
        role='cr',
        status='approved',
    ))

    students = []
    for index in range(STUDENT_COUNT):
        roll = str(STUDENT_START + index)
        student = User(
            name=f'Student {index + 1:03d}',
            email=f'{roll}@au.edu.in',
            gender='Prefer not to say',
            roll_number=roll,
            role='student',
        )
        student.set_password(SEED_PASSWORD)
        db.session.add(student)
        db.session.flush()
        db.session.add(ClassMembership(
            classroom_id=classroom.id,
            user_id=student.id,
            role='student',
            status='approved',
        ))
        students.append(student)

    subject_map = {}
    for name, code, color in SUBJECTS:
        subject = Subject(classroom_id=classroom.id, name=name, code=code, color=color)
        db.session.add(subject)
        db.session.flush()
        subject_map[name] = subject

    schedule_entries = []
    for weekday, subject_name, start_text, end_text, room in TIMETABLE:
        entry = ScheduleEntry(
            classroom_id=classroom.id,
            subject_id=subject_map[subject_name].id,
            weekday=weekday,
            start_time=datetime.strptime(start_text, '%H:%M').time(),
            end_time=datetime.strptime(end_text, '%H:%M').time(),
            room=room,
            kind='regular',
            active=True,
        )
        db.session.add(entry)
        db.session.flush()
        schedule_entries.append(entry)

    today = date.today()
    holiday_dates = set()
    for offset in HOLIDAY_OFFSETS:
        holiday_day = today - timedelta(days=offset)
        if holiday_day.weekday() != 6:
            holiday_dates.add(holiday_day)
            db.session.add(Holiday(classroom_id=classroom.id, holiday_date=holiday_day, note='Seeded sample holiday'))

    rng = random.Random(42)
    for days_ago in range(90, 0, -1):
        class_day = today - timedelta(days=days_ago)
        if class_day.weekday() == 6 or class_day in holiday_dates:
            continue
        daily_entries = [entry for entry in schedule_entries if entry.weekday == class_day.weekday()]
        for entry in daily_entries:
            for student in students:
                # Stable deterministic attendance distribution, approximately 82% present.
                present = rng.random() < 0.82
                db.session.add(Attendance(
                    classroom_id=classroom.id,
                    student_id=student.id,
                    entry_id=entry.id,
                    class_date=class_day,
                    status='PRESENT' if present else 'ABSENT',
                    marked_at=datetime.combine(class_day, entry.start_time) + timedelta(minutes=8) if present else None,
                ))

    db.session.commit()

    print('AttendEase seed completed.')
    print(f'CR: {cr.email} / {CR_PASSWORD}')
    print(f'Classroom invite code: {classroom.invite_code}')
    print(f'Seeded students: {STUDENT_COUNT}')
    print(f'Email range: {STUDENT_START}@au.edu.in through {STUDENT_START + STUDENT_COUNT - 1}@au.edu.in')
    print(f'Shared password: {SEED_PASSWORD}')
    print('History: 90 days, Sundays excluded, sample holidays excluded.')
