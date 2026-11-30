import csv
import io
import secrets
from datetime import date, datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, Response
from flask_login import login_required, current_user

from ..extensions import db
from ..models import Classroom, ClassMembership, User, Attendance, ScheduleEntry, Holiday
from ..services.classroom import current_classroom, is_cr
from ..services.attendance import stats, is_holiday

bp = Blueprint('classroom', __name__)


def ensure_cr(classroom=None):
    classroom = classroom or current_classroom()
    if not classroom or classroom.cr_user_id != current_user.id:
        flash('Only the classroom CR can perform this action.', 'error')
        return None
    return classroom


@bp.route('/classroom', methods=['GET', 'POST'])
@login_required
def index():
    classroom = current_classroom()
    if request.method == 'POST' and current_user.role == 'cr':
        name = request.form.get('class_name', '').strip()
        section = request.form.get('section', '').strip()
        if not name or not section:
            flash('Enter class name and section.', 'error')
        elif classroom:
            flash('You already manage a classroom.', 'info')
        else:
            code = secrets.token_urlsafe(5).upper().replace('-', '')[:8]
            room = Classroom(name=name, section=section, invite_code=code, cr_user_id=current_user.id)
            db.session.add(room)
            db.session.flush()
            db.session.add(ClassMembership(classroom_id=room.id, user_id=current_user.id, role='cr', status='approved'))
            db.session.commit()
            flash('Classroom created. Share its invitation code with students.', 'success')
            return redirect(url_for('classroom.index'))

    pending = ClassMembership.query.filter_by(classroom_id=classroom.id, status='pending').all() if classroom and is_cr(classroom) else []
    my_pending = ClassMembership.query.filter_by(user_id=current_user.id, status='pending').first()
    members = ClassMembership.query.filter_by(classroom_id=classroom.id, status='approved').all() if classroom else []
    return render_template('classroom.html', classroom=classroom, pending=pending, members=members, my_pending=my_pending)


@bp.route('/classroom/join', methods=['POST'])
@login_required
def join():
    if current_user.role == 'cr':
        flash('CR accounts manage classrooms and cannot join as students.', 'error')
        return redirect(url_for('classroom.index'))
    code = request.form.get('invite_code', '').strip().upper()
    classroom = Classroom.query.filter_by(invite_code=code).first()
    if not classroom:
        flash('Invitation code not found.', 'error')
    elif ClassMembership.query.filter_by(classroom_id=classroom.id, user_id=current_user.id).first():
        flash('You already requested or joined this classroom.', 'info')
    else:
        db.session.add(ClassMembership(classroom_id=classroom.id, user_id=current_user.id, role='student', status='pending'))
        db.session.commit()
        flash('Join request sent. The CR must accept it.', 'success')
    return redirect(url_for('classroom.index'))


@bp.route('/classroom/member/<int:member_id>/approve', methods=['POST'])
@login_required
def approve(member_id):
    classroom = ensure_cr()
    if classroom:
        member = ClassMembership.query.filter_by(id=member_id, classroom_id=classroom.id, status='pending').first_or_404()
        member.status = 'approved'
        db.session.commit()
        flash(f'{member.user.name} joined the class.', 'success')
    return redirect(url_for('classroom.index'))


@bp.route('/classroom/member/<int:member_id>/reject', methods=['POST'])
@login_required
def reject(member_id):
    classroom = ensure_cr()
    if classroom:
        member = ClassMembership.query.filter_by(id=member_id, classroom_id=classroom.id, status='pending').first_or_404()
        db.session.delete(member)
        db.session.commit()
        flash('Join request declined.', 'info')
    return redirect(url_for('classroom.index'))


@bp.route('/classroom/attendance', methods=['GET', 'POST'])
@login_required
def attendance_mark():
    classroom = ensure_cr()
    if not classroom:
        return redirect(url_for('classroom.index'))
    entries = ScheduleEntry.query.filter_by(classroom_id=classroom.id, active=True).order_by(ScheduleEntry.weekday, ScheduleEntry.start_time).all()
    roster = ClassMembership.query.filter_by(classroom_id=classroom.id, role='student', status='approved').all()

    if request.method == 'POST':
        try:
            entry_id = int(request.form.get('entry_id'))
            class_date = datetime.strptime(request.form.get('class_date', ''), '%Y-%m-%d').date()
            entry = ScheduleEntry.query.filter_by(id=entry_id, classroom_id=classroom.id, active=True).first_or_404()
            if class_date > date.today():
                raise ValueError('Attendance cannot be recorded for a future date.')
            if class_date.weekday() == 6 or is_holiday(class_date, classroom.id):
                raise ValueError('Attendance cannot be recorded on a holiday.')
            if entry.kind == 'regular' and entry.weekday != class_date.weekday():
                raise ValueError('Selected date does not match this class schedule day.')
            raw = request.form.get('present_rolls', '').strip()
            upload = request.files.get('present_csv')
            if upload and upload.filename:
                raw = upload.read().decode('utf-8-sig')
            roll_numbers = set()
            if raw:
                reader = csv.reader(io.StringIO(raw))
                for line in reader:
                    for value in line:
                        cleaned = value.strip()
                        if cleaned and cleaned.lower().replace(' ', '').replace('_', '') not in ('rollnumber', 'rollno', 'roll', 'presentrolls', 'presentrollnumbers'):
                            roll_numbers.add(cleaned)
            valid_rolls = {member.user.roll_number for member in roster}
            unknown = roll_numbers - valid_rolls
            if unknown:
                raise ValueError('Unknown roll number(s): ' + ', '.join(sorted(unknown)))
            for member in roster:
                existing = Attendance.query.filter_by(student_id=member.user_id, entry_id=entry.id, class_date=class_date).first()
                status = 'PRESENT' if member.user.roll_number in roll_numbers else 'ABSENT'
                if existing:
                    existing.status = status
                    existing.marked_at = datetime.now()
                else:
                    db.session.add(Attendance(classroom_id=classroom.id, student_id=member.user_id, entry_id=entry.id, class_date=class_date, status=status, marked_at=datetime.now()))
            db.session.commit()
            flash(f'Attendance saved for {len(roster)} students: {len(roll_numbers)} present and {len(roster) - len(roll_numbers)} absent.', 'success')
            return redirect(url_for('classroom.attendance_mark'))
        except (ValueError, TypeError) as exc:
            flash(str(exc) or 'Invalid attendance data.', 'error')

    return render_template('cr_attendance.html', classroom=classroom, entries=entries, roster=roster, today=date.today().isoformat())


@bp.route('/classroom/report')
@login_required
def report():
    classroom = ensure_cr()
    if not classroom:
        return redirect(url_for('classroom.index'))
    members = ClassMembership.query.filter_by(classroom_id=classroom.id, role='student', status='approved').all()
    rows = []
    holiday_dates = {row.holiday_date for row in Holiday.query.filter_by(classroom_id=classroom.id).all()}
    for member in members:
        student = member.user
        student_stats = stats(student.id, classroom.id)
        subject_rows = []
        for subject in classroom.subjects:
            records = Attendance.query.join(ScheduleEntry).filter(Attendance.classroom_id == classroom.id, Attendance.student_id == student.id, ScheduleEntry.subject_id == subject.id).all()
            records = [r for r in records if r.class_date.weekday() != 6 and r.class_date not in holiday_dates]
            present = sum(r.status == 'PRESENT' for r in records)
            total = len(records)
            subject_rows.append({'subject': subject.name, 'percent': round(100 * present / total, 1) if total else 0, 'present': present, 'total': total})
        rows.append({'student': student, 'stats': student_stats, 'subjects': subject_rows})
    rows.sort(key=lambda row: row['student'].roll_number or '')
    distribution = {'below_50': 0, '50_65': 0, '65_75': 0, '75_plus': 0}
    for row in rows:
        pct = row['stats']['percent']
        if pct < 50:
            distribution['below_50'] += 1
        elif pct < 65:
            distribution['50_65'] += 1
        elif pct < 75:
            distribution['65_75'] += 1
        else:
            distribution['75_plus'] += 1
    return render_template('cr_report.html', classroom=classroom, rows=rows, distribution=distribution)


@bp.route('/classroom/report.csv')
@login_required
def report_csv():
    classroom = ensure_cr()
    if not classroom:
        return redirect(url_for('classroom.index'))
    members = ClassMembership.query.filter_by(classroom_id=classroom.id, role='student', status='approved').all()
    holiday_dates = {row.holiday_date for row in Holiday.query.filter_by(classroom_id=classroom.id).all()}
    output = io.StringIO()
    writer = csv.writer(output)
    headers = ['Roll Number', 'Name', 'Email', 'Present', 'Absent', 'Total', 'Attendance %']
    for subject in classroom.subjects:
        headers += [f'{subject.name} Present', f'{subject.name} Total', f'{subject.name} %']
    writer.writerow(headers)
    for member in sorted(members, key=lambda m: m.user.roll_number or ''):
        student = member.user
        s = stats(student.id, classroom.id)
        line = [student.roll_number, student.name, student.email, s['present'], s['absent'], s['total'], s['percent']]
        for subject in classroom.subjects:
            records = Attendance.query.join(ScheduleEntry).filter(Attendance.classroom_id == classroom.id, Attendance.student_id == student.id, ScheduleEntry.subject_id == subject.id).all()
            records = [r for r in records if r.class_date.weekday() != 6 and r.class_date not in holiday_dates]
            present = sum(r.status == 'PRESENT' for r in records)
            total = len(records)
            line.extend([present, total, round(100 * present / total, 1) if total else 0])
        writer.writerow(line)
    return Response(output.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=class_attendance_report.csv'})
