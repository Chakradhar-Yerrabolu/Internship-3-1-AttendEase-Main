import os
import shutil
from pathlib import Path

from sqlalchemy import inspect

from flask import Flask

from .extensions import db, login_manager
from .models import User


def create_app():
    base_dir = Path(__file__).resolve().parent.parent

    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=str(base_dir / 'templates'),
        static_folder=str(base_dir / 'static')
    )

    app.config.update(
        SECRET_KEY=os.environ.get(
            'SECRET_KEY',
            'attendease-local-dev-secret-change-for-production'
        ),
        SQLALCHEMY_DATABASE_URI='sqlite:///attendease.db',
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        UPLOAD_FOLDER=os.path.join(app.root_path, 'uploads'),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024
    )

    Path(app.config['UPLOAD_FOLDER']).mkdir(
        parents=True,
        exist_ok=True
    )

    Path(app.instance_path).mkdir(
        parents=True,
        exist_ok=True
    )

    db.init_app(app)

    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(uid):
        return db.session.get(User, int(uid))

    from .routes.auth import bp as auth_bp
    from .routes.dashboard import bp as dashboard_bp
    from .routes.timetable import bp as timetable_bp
    from .routes.attendance import bp as attendance_bp
    from .routes.misc import bp as misc_bp
    from .routes.classroom import bp as classroom_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(timetable_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(misc_bp)
    app.register_blueprint(classroom_bp)

    with app.app_context():
        inspector = inspect(db.engine)
        existing_tables = set(inspector.get_table_names())
        required_tables = {'classroom', 'class_membership'}
        required_user_columns = {'role', 'gender', 'roll_number'}
        user_columns = {column['name'] for column in inspector.get_columns('user')} if 'user' in existing_tables else set()

        needs_reset = bool(existing_tables) and (
            not required_tables.issubset(existing_tables)
            or not required_user_columns.issubset(user_columns)
        )

        if needs_reset:
            database_file = Path(app.instance_path) / 'attendease.db'
            if database_file.exists():
                backup_file = database_file.with_name('attendease_pre_classroom_backup.sqlite')
                shutil.copy2(database_file, backup_file)
                print(f'Old database schema detected. Backup saved to: {backup_file}')
            db.drop_all()

        db.create_all()

    return app
