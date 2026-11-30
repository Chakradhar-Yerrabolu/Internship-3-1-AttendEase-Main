from flask_login import current_user
from ..models import ClassMembership, Classroom


def current_classroom():
    membership = ClassMembership.query.filter_by(user_id=current_user.id, status='approved').first()
    return membership.classroom if membership else None


def membership_for(user_id, classroom_id):
    return ClassMembership.query.filter_by(user_id=user_id, classroom_id=classroom_id, status='approved').first()


def is_cr(classroom=None):
    classroom = classroom or current_classroom()
    return bool(classroom and classroom.cr_user_id == current_user.id)


def require_cr(classroom=None):
    return is_cr(classroom)
