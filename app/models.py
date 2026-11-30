from datetime import datetime

from flask_login import UserMixin
from .extensions import db


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    gender = db.Column(db.String(30), default='Prefer not to say')
    roll_number = db.Column(db.String(40), unique=True, nullable=True)
    role = db.Column(db.String(20), default='student', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    timetable_image = db.Column(db.String(255))

    def set_password(self, password):
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash, password)


class Classroom(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    section = db.Column(db.String(40), nullable=False)
    invite_code = db.Column(db.String(16), unique=True, nullable=False)
    cr_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    cr = db.relationship('User', foreign_keys=[cr_user_id])
    memberships = db.relationship('ClassMembership', backref='classroom', cascade='all, delete-orphan')
    subjects = db.relationship('Subject', backref='classroom', cascade='all, delete-orphan')
    entries = db.relationship('ScheduleEntry', backref='classroom', cascade='all, delete-orphan')
    holidays = db.relationship('Holiday', backref='classroom', cascade='all, delete-orphan')


class ClassMembership(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classroom.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    role = db.Column(db.String(20), default='student', nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User')

    __table_args__ = (db.UniqueConstraint('classroom_id', 'user_id', name='uq_class_membership'),)


class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classroom.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(30), default='')
    faculty = db.Column(db.String(120), default='')
    color = db.Column(db.String(20), default='#10b981')


class ScheduleEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classroom.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    weekday = db.Column(db.Integer, nullable=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    room = db.Column(db.String(80), default='')
    kind = db.Column(db.String(20), default='regular')
    class_date = db.Column(db.Date, nullable=True)
    note = db.Column(db.String(255), default='')
    active = db.Column(db.Boolean, default=True)
    subject = db.relationship('Subject')

    @property
    def day_name(self):
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        if self.weekday is not None:
            return days[self.weekday]
        return self.class_date.strftime('%A') if self.class_date else 'Extra'

    def occurs_on(self, day):
        return self.active and ((self.kind == 'extra' and self.class_date == day) or (self.kind == 'regular' and self.weekday == day.weekday()))


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classroom.id'), nullable=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # legacy owner
    entry_id = db.Column(db.Integer, db.ForeignKey('schedule_entry.id'), nullable=False)
    class_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)
    marked_at = db.Column(db.DateTime, nullable=True)
    entry = db.relationship('ScheduleEntry')
    student = db.relationship('User', foreign_keys=[student_id])

    __table_args__ = (db.UniqueConstraint('student_id', 'entry_id', 'class_date', name='uq_student_attendance_class'),)


class Holiday(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classroom.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # legacy owner
    holiday_date = db.Column(db.Date, nullable=False)
    note = db.Column(db.String(200), default='Holiday')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('classroom_id', 'holiday_date', name='uq_classroom_holiday_date'),)
