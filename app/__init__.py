import os

from pathlib import Path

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

    database_url = os.environ.get(
        'DATABASE_URL',
        'sqlite:///attendease.db'
    )

    if database_url.startswith('postgres://'):

        database_url = database_url.replace(
            'postgres://',
            'postgresql://',
            1
        )

    if database_url.startswith('postgresql://'):

        database_url = database_url.replace(
            'postgresql://',
            'postgresql+psycopg://',
            1
        )

    app.config.update(

        SECRET_KEY=os.environ.get(
            'SECRET_KEY',
            'attendease-local-dev-secret-change-for-production'
        ),

        SQLALCHEMY_DATABASE_URI=database_url,

        SQLALCHEMY_TRACK_MODIFICATIONS=False,

        UPLOAD_FOLDER=os.path.join(
            app.root_path,
            'uploads'
        ),

        MAX_CONTENT_LENGTH=5 * 1024 * 1024
    )

    Path(
        app.config['UPLOAD_FOLDER']
    ).mkdir(
        parents=True,
        exist_ok=True
    )

    Path(
        app.instance_path
    ).mkdir(
        parents=True,
        exist_ok=True
    )

    db.init_app(app)

    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(uid):

        return db.session.get(
            User,
            int(uid)
        )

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

        db.create_all()

    return app