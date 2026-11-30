from datetime import datetime, timedelta
from flask_login import current_user
from ..models import Attendance, Holiday, ClassMembership
from ..extensions import db
from .classroom import current_classroom


def now_local():
    return datetime.now()


def is_holiday(day, classroom_id=None, user_id=None):
    if day.weekday() == 6:
        return True
    if classroom_id is None:
        classroom = current_classroom()
        classroom_id = classroom.id if classroom else None
    if classroom_id is None:
        return False
    return Holiday.query.filter_by(classroom_id=classroom_id, holiday_date=day).first() is not None


def holiday_note(day, classroom_id=None):
    if day.weekday() == 6:
        return 'Sunday — weekly holiday'
    if classroom_id is None:
        classroom = current_classroom()
        classroom_id = classroom.id if classroom else None
    holiday = Holiday.query.filter_by(classroom_id=classroom_id, holiday_date=day).first() if classroom_id else None
    return holiday.note if holiday else None


def attendance_window(entry, day):
    start = datetime.combine(day, entry.start_time)
    deadline = start + timedelta(minutes=30)
    now = now_local()
    if now < start:
        return 'upcoming', start
    if now <= deadline:
        return 'open', deadline
    return 'closed', deadline


def get_record(entry, day, student_id=None):
    student_id = student_id or current_user.id
    return Attendance.query.filter_by(student_id=student_id, entry_id=entry.id, class_date=day).first()


def auto_finalize(entries, day, classroom_id=None):
    if is_holiday(day, classroom_id):
        return
    for entry in entries:
        state, _ = attendance_window(entry, day)
        if state == 'closed':
            roster = ClassMembership.query.filter_by(classroom_id=classroom_id, status='approved', role='student').all()
            for member in roster:
                record = get_record(entry, day, member.user_id)
                if not record:
                    db.session.add(Attendance(classroom_id=classroom_id, student_id=member.user_id, entry_id=entry.id, class_date=day, status='ABSENT'))
    db.session.commit()


def stats(student_id=None, classroom_id=None):
    student_id = student_id or current_user.id
    classroom_id = classroom_id or (current_classroom().id if current_classroom() else None)
    if classroom_id:
        records = Attendance.query.filter_by(student_id=student_id, classroom_id=classroom_id).all()
    else:
        records = Attendance.query.filter_by(student_id=student_id).all()
    holiday_dates = {row.holiday_date for row in Holiday.query.filter_by(classroom_id=classroom_id).all()} if classroom_id else set()
    counted = [r for r in records if r.status in ('PRESENT', 'ABSENT') and r.class_date.weekday() != 6 and r.class_date not in holiday_dates]
    present = sum(r.status == 'PRESENT' for r in counted)
    total = len(counted)
    return {'present': present, 'total': total, 'absent': total - present, 'percent': round(present / total * 100, 1) if total else 0}
