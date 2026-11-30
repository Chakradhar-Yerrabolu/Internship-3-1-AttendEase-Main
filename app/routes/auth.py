from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, current_user
from ..extensions import db
from ..models import User

bp = Blueprint('auth', __name__)


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        gender = request.form.get('gender', 'Prefer not to say')
        roll_number = request.form.get('roll_number', '').strip()
        role = request.form.get('role', 'student').lower()

        if not email.endswith('@au.edu.in'):
            flash('Registration is restricted to @au.edu.in email addresses.', 'error')
        elif role not in ('student', 'cr'):
            flash('Choose Student or CR.', 'error')
        elif not name or not roll_number or len(password) < 8:
            flash('Enter name, roll number, and a password of at least 8 characters.', 'error')
        elif User.query.filter_by(email=email).first():
            flash('An account with that email already exists.', 'error')
        elif User.query.filter_by(roll_number=roll_number).first():
            flash('That roll number is already registered.', 'error')
        else:
            user = User(name=name, email=email, gender=gender, roll_number=roll_number, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash('Account created. Create or join a classroom to continue.', 'success')
            return redirect(url_for('classroom.index'))

    return render_template('auth.html', mode='register')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(request.form.get('password', '')):
            login_user(user)
            return redirect(url_for('dashboard.dashboard'))
        flash('Email or password is incorrect.', 'error')
    return render_template('auth.html', mode='login')


@bp.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('dashboard.home'))
