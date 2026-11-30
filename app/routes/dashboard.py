from datetime import date

from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user

from ..models import ScheduleEntry, ClassMembership
from ..services.attendance import attendance_window, stats, is_holiday, holiday_note
from ..services.classroom import current_classroom, is_cr

bp = Blueprint('dashboard', __name__)


@bp.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.dashboard'))
    return render_template('landing.html')


@bp.route('/dashboard')
@login_required
def dashboard():
    classroom = current_classroom()
    day = date.today()
    holiday = is_holiday(day, classroom.id if classroom else None)
    entries = []
    if classroom and not holiday:
        entries = [entry for entry in ScheduleEntry.query.filter_by(classroom_id=classroom.id, active=True).all() if entry.occurs_on(day)]
        entries.sort(key=lambda entry: entry.start_time)
    data = []
    for entry in entries:
        state, deadline = attendance_window(entry, day)
        data.append({'entry': entry, 'state': state, 'deadline': deadline})
    pending_count = ClassMembership.query.filter_by(classroom_id=classroom.id, status='pending').count() if classroom and is_cr(classroom) else 0
    return render_template('dashboard.html', classes=data, stats=stats(), holiday=holiday, holiday_message=holiday_note(day, classroom.id if classroom else None), classroom=classroom, cr=is_cr(classroom), pending_count=pending_count)
