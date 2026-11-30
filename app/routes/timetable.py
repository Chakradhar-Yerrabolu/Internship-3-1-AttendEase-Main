import csv
import io
from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, request, flash, session, Response
from flask_login import login_required, current_user

from ..extensions import db
from ..models import Subject, ScheduleEntry
from ..services.classroom import current_classroom, is_cr

bp = Blueprint('timetable', __name__)

DAY_NAMES = {'Monday': 0, 'Tuesday': 1, 'Wednesday': 2, 'Thursday': 3, 'Friday': 4, 'Saturday': 5, 'Sunday': 6}
DAY_LOOKUP = {name.lower(): name for name in DAY_NAMES}
DAY_LOOKUP.update({'mon': 'Monday', 'tue': 'Tuesday', 'tues': 'Tuesday', 'wed': 'Wednesday', 'thu': 'Thursday', 'thur': 'Thursday', 'thurs': 'Thursday', 'fri': 'Friday', 'sat': 'Saturday', 'sun': 'Sunday'})


def cr_room():
    classroom = current_classroom()
    if not classroom or not is_cr(classroom):
        flash('Only the CR can manage the timetable.', 'error')
        return None
    return classroom


def parse_csv_timetable(file_storage):
    content = file_storage.read().decode('utf-8-sig')
    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        raise ValueError('CSV is empty or has no header.')
    headers = {h.strip().lower().replace(' ', '_'): h for h in reader.fieldnames if h}
    required = ['day', 'subject', 'start_time', 'end_time']
    missing = [h for h in required if h not in headers]
    if missing:
        raise ValueError('Missing required CSV columns: ' + ', '.join(missing))
    rows = []
    for line_number, row in enumerate(reader, start=2):
        normalized = {key: (row.get(original) or '').strip() for key, original in headers.items()}
        day = DAY_LOOKUP.get(normalized.get('day', '').lower())
        subject = normalized.get('subject', '')
        start = normalized.get('start_time', '')
        end = normalized.get('end_time', '')
        room = normalized.get('room', '')
        if not any((day, subject, start, end, room)):
            continue
        if not day or not subject:
            raise ValueError(f'Invalid day or subject on CSV row {line_number}.')
        try:
            st = datetime.strptime(start, '%H:%M').time()
            en = datetime.strptime(end, '%H:%M').time()
        except ValueError as exc:
            raise ValueError(f'Invalid time on row {line_number}; use HH:MM.') from exc
        if en <= st:
            raise ValueError(f'End time must be later than start time on row {line_number}.')
        rows.append({'day': day, 'subject': subject, 'start': start, 'end': end, 'room': room})
    if not rows:
        raise ValueError('No valid timetable rows were found.')
    return rows


@bp.route('/timetable')
@login_required
def timetable():
    classroom = current_classroom()
    entries = ScheduleEntry.query.filter_by(classroom_id=classroom.id, active=True, kind='regular').order_by(ScheduleEntry.weekday, ScheduleEntry.start_time).all() if classroom else []
    subjects = Subject.query.filter_by(classroom_id=classroom.id).all() if classroom else []
    return render_template('timetable.html', entries=entries, subjects=subjects, classroom=classroom, cr=is_cr(classroom))


@bp.route('/timetable/upload', methods=['POST'])
@login_required
def upload():
    classroom = cr_room()
    if not classroom:
        return redirect(url_for('timetable.timetable'))
    file = request.files.get('csv_file')
    raw_text = request.form.get('csv_text', '').strip()
    try:
        if file and file.filename:
            if not file.filename.lower().endswith('.csv'):
                raise ValueError('Upload a .csv file.')
            rows = parse_csv_timetable(file)
        elif raw_text:
            rows = parse_csv_timetable(io.BytesIO(raw_text.encode('utf-8')))
        else:
            raise ValueError('Upload a CSV or paste CSV text.')
        session['csv_draft'] = {'rows': rows, 'classroom_id': classroom.id}
        flash(f'{len(rows)} timetable rows are ready for review.', 'success')
        return redirect(url_for('timetable.review'))
    except (UnicodeDecodeError, ValueError) as exc:
        flash(str(exc), 'error')
        return redirect(url_for('timetable.timetable'))


@bp.route('/timetable/sample-csv')
@login_required
def sample_csv():
    content = 'day,subject,start_time,end_time,room\nMonday,DCCN,09:00,10:40,A03\nMonday,CD,10:40,12:20,A03\nTuesday,AI,10:40,12:20,A03\n'
    return Response(content, mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=attendease_sample_timetable.csv'})


@bp.route('/timetable/review', methods=['GET', 'POST'])
@login_required
def review():
    classroom = cr_room()
    draft = session.get('csv_draft')
    if not classroom or not draft or draft.get('classroom_id') != classroom.id:
        flash('No timetable import draft found.', 'info')
        return redirect(url_for('timetable.timetable'))
    if request.method == 'POST':
        imported = 0
        for index, draft_row in enumerate(draft['rows']):
            day = request.form.get(f'day_{index}')
            name = request.form.get(f'subject_{index}', '').strip()
            start = request.form.get(f'start_{index}', '').strip()
            end = request.form.get(f'end_{index}', '').strip()
            room = request.form.get(f'room_{index}', '').strip()
            if not name or day not in DAY_NAMES:
                continue
            try:
                st = datetime.strptime(start, '%H:%M').time()
                en = datetime.strptime(end, '%H:%M').time()
            except ValueError:
                continue
            if en <= st:
                continue
            subject = Subject.query.filter_by(classroom_id=classroom.id, name=name).first()
            if not subject:
                subject = Subject(classroom_id=classroom.id, name=name, code=name.upper()[:20])
                db.session.add(subject)
                db.session.flush()
            db.session.add(ScheduleEntry(classroom_id=classroom.id, subject_id=subject.id, weekday=DAY_NAMES[day], start_time=st, end_time=en, room=room, kind='regular'))
            imported += 1
        db.session.commit()
        session.pop('csv_draft', None)
        flash(f'Imported {imported} timetable slots.', 'success')
        return redirect(url_for('timetable.timetable'))
    return render_template('csv_review.html', draft=draft)


@bp.route('/timetable/subject/add', methods=['POST'])
@login_required
def add_subject():
    classroom = cr_room()
    name = request.form.get('name', '').strip()
    if classroom and name:
        db.session.add(Subject(classroom_id=classroom.id, name=name, code=request.form.get('code', '').strip(), faculty=request.form.get('faculty', '').strip(), color=request.form.get('color', '#10b981')))
        db.session.commit()
        flash('Subject added.', 'success')
    elif classroom:
        flash('Subject name is required.', 'error')
    return redirect(url_for('timetable.timetable'))


@bp.route('/timetable/entry/add', methods=['POST'])
@login_required
def add_entry():
    classroom = cr_room()
    if not classroom:
        return redirect(url_for('timetable.timetable'))
    try:
        subject = Subject.query.filter_by(id=int(request.form['subject_id']), classroom_id=classroom.id).first_or_404()
        weekday = int(request.form['weekday'])
        st = datetime.strptime(request.form['start_time'], '%H:%M').time()
        en = datetime.strptime(request.form['end_time'], '%H:%M').time()
        if en <= st:
            raise ValueError('End time must be after start time.')
        db.session.add(ScheduleEntry(classroom_id=classroom.id, subject_id=subject.id, weekday=weekday, start_time=st, end_time=en, room=request.form.get('room', '').strip(), kind='regular'))
        db.session.commit()
        flash('Class added to timetable.', 'success')
    except ValueError as exc:
        flash(str(exc), 'error')
    return redirect(url_for('timetable.timetable'))


@bp.route('/timetable/entry/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_entry(id):
    classroom = cr_room()
    if not classroom:
        return redirect(url_for('timetable.timetable'))
    entry = ScheduleEntry.query.filter_by(id=id, classroom_id=classroom.id, kind='regular').first_or_404()
    subjects = Subject.query.filter_by(classroom_id=classroom.id).all()
    if request.method == 'POST':
        try:
            entry.subject_id = int(request.form['subject_id'])
            if not Subject.query.filter_by(id=entry.subject_id, classroom_id=classroom.id).first():
                raise ValueError('Invalid subject.')
            entry.weekday = int(request.form['weekday'])
            entry.start_time = datetime.strptime(request.form['start_time'], '%H:%M').time()
            entry.end_time = datetime.strptime(request.form['end_time'], '%H:%M').time()
            if entry.end_time <= entry.start_time:
                raise ValueError('End time must be after start time.')
            entry.room = request.form.get('room', '').strip()
            db.session.commit()
            flash('Timetable entry updated.', 'success')
            return redirect(url_for('timetable.timetable'))
        except ValueError as exc:
            flash(str(exc), 'error')
    return render_template('edit_entry.html', entry=entry, subjects=subjects)


@bp.route('/timetable/entry/<int:id>/delete', methods=['POST'])
@login_required
def delete_entry(id):
    classroom = cr_room()
    if classroom:
        entry = ScheduleEntry.query.filter_by(id=id, classroom_id=classroom.id).first_or_404()
        entry.active = False
        db.session.commit()
        flash('Timetable entry removed.', 'success')
    return redirect(url_for('timetable.timetable'))
