from datetime import date

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user

from ..models import Attendance, ScheduleEntry, Subject
from ..services.attendance import stats, is_holiday
from ..services.classroom import current_classroom, is_cr

bp = Blueprint('attendance', __name__)


@bp.route('/attendance/mark/<int:entry_id>/<status>', methods=['POST'])
@login_required
def mark(entry_id, status):
    flash('Attendance is recorded only by the CR through the class attendance sheet.', 'info')
    return redirect(url_for('dashboard.dashboard'))


@bp.route('/history')
@login_required
def history():
    classroom = current_classroom()
    records = Attendance.query.filter_by(student_id=current_user.id, classroom_id=classroom.id).order_by(Attendance.class_date.desc(), Attendance.id.desc()).all() if classroom else []
    return render_template('history.html', records=records, stats=stats())


@bp.route('/analytics')
@login_required
def analytics():
    classroom = current_classroom()
    rows = []
    if classroom:
        for subject in Subject.query.filter_by(classroom_id=classroom.id).all():
            records = Attendance.query.join(ScheduleEntry).filter(Attendance.student_id == current_user.id, Attendance.classroom_id == classroom.id, ScheduleEntry.subject_id == subject.id).all()
            records = [record for record in records if not is_holiday(record.class_date, classroom.id)]
            present = sum(record.status == 'PRESENT' for record in records)
            total = len(records)
            rows.append({'subject': subject, 'present': present, 'total': total, 'percent': round(present / total * 100, 1) if total else 0})
    return render_template('analytics.html', stats=stats(), rows=rows)
