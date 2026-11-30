from datetime import datetime, date

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from ..extensions import db
from ..models import Subject, ScheduleEntry, Holiday, Attendance
from ..services.classroom import current_classroom, is_cr

bp = Blueprint('misc', __name__)


def require_cr():
    classroom = current_classroom()
    if not classroom or not is_cr(classroom):
        flash('Only the CR can manage extra classes or holidays.', 'error')
        return None
    return classroom


@bp.route('/extra-class', methods=['GET', 'POST'])
@login_required
def extra_class():
    classroom = current_classroom()
    cr = is_cr(classroom)
    if request.method == 'POST':
        classroom = require_cr()
        if not classroom:
            return redirect(url_for('misc.extra_class'))
        try:
            subject = Subject.query.filter_by(id=int(request.form['subject_id']), classroom_id=classroom.id).first_or_404()
            day = datetime.strptime(request.form['class_date'], '%Y-%m-%d').date()
            st = datetime.strptime(request.form['start_time'], '%H:%M').time()
            en = datetime.strptime(request.form['end_time'], '%H:%M').time()
            if day < date.today():
                raise ValueError('Extra class date cannot be in the past.')
            if en <= st:
                raise ValueError('End time must be after start time.')
            db.session.add(ScheduleEntry(classroom_id=classroom.id, subject_id=subject.id, class_date=day, start_time=st, end_time=en, room=request.form.get('room', '').strip(), kind='extra', note=request.form.get('note', '').strip()))
            db.session.commit()
            flash('Extra class scheduled.', 'success')
            return redirect(url_for('misc.extra_class'))
        except ValueError as exc:
            flash(str(exc), 'error')
    extras = ScheduleEntry.query.filter_by(classroom_id=classroom.id, kind='extra', active=True).order_by(ScheduleEntry.class_date).all() if classroom else []
    subjects = Subject.query.filter_by(classroom_id=classroom.id).all() if classroom else []
    return render_template('extra_class.html', extras=extras, subjects=subjects, cr=cr)


@bp.route('/extra-class/<int:id>/delete', methods=['POST'])
@login_required
def delete_extra(id):
    classroom = require_cr()
    if classroom:
        entry = ScheduleEntry.query.filter_by(id=id, classroom_id=classroom.id, kind='extra').first_or_404()
        entry.active = False
        db.session.commit()
        flash('Extra class removed.', 'success')
    return redirect(url_for('misc.extra_class'))


@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.name = request.form.get('name', '').strip()
        current_user.gender = request.form.get('gender', current_user.gender)
        password = request.form.get('password', '')
        if password:
            if len(password) < 8:
                flash('New password must contain at least 8 characters.', 'error')
            else:
                current_user.set_password(password)
        db.session.commit()
        flash('Profile updated.', 'success')
    return render_template('profile.html')


@bp.route('/holidays', methods=['GET', 'POST'])
@login_required
def holidays():
    classroom = current_classroom()
    cr = is_cr(classroom)
    if request.method == 'POST':
        classroom = require_cr()
        if not classroom:
            return redirect(url_for('misc.holidays'))
        try:
            day = datetime.strptime(request.form.get('holiday_date', ''), '%Y-%m-%d').date()
            note = request.form.get('note', '').strip() or 'Holiday'
            if day.weekday() == 6:
                flash('Sunday is already a weekly holiday.', 'info')
                return redirect(url_for('misc.holidays'))
            holiday = Holiday.query.filter_by(classroom_id=classroom.id, holiday_date=day).first()
            if holiday:
                holiday.note = note
            else:
                db.session.add(Holiday(classroom_id=classroom.id, holiday_date=day, note=note))
            Attendance.query.filter_by(classroom_id=classroom.id, class_date=day).delete(synchronize_session=False)
            db.session.commit()
            flash(f'{day.strftime("%d %b %Y")} marked as holiday. Attendance will not be counted.', 'success')
            return redirect(url_for('misc.holidays'))
        except ValueError:
            flash('Select a valid date.', 'error')
    holiday_rows = Holiday.query.filter_by(classroom_id=classroom.id).order_by(Holiday.holiday_date.desc()).all() if classroom else []
    return render_template('holidays.html', holidays=holiday_rows, cr=cr)


@bp.route('/holidays/<int:holiday_id>/delete', methods=['POST'])
@login_required
def delete_holiday(holiday_id):
    classroom = require_cr()
    if classroom:
        holiday = Holiday.query.filter_by(id=holiday_id, classroom_id=classroom.id).first_or_404()
        db.session.delete(holiday)
        db.session.commit()
        flash('Holiday removed.', 'success')
    return redirect(url_for('misc.holidays'))


@bp.app_errorhandler(413)
def too_large(error):
    flash('Upload is too large.', 'error')
    return redirect(url_for('timetable.timetable'))
