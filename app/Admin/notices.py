
import os
import uuid

from datetime import datetime

from flask import (
    Blueprint,
    jsonify,
    request,
    current_app,
    url_for
)

from flask_jwt_extended import jwt_required, get_jwt

from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Teacher
from app.models.student_model import Student
from app.models.notice_model import Notice
from app.models.raise_issue import Issue


# =====================================================
# BLUEPRINT
# =====================================================

notices_bp = Blueprint(
    'notices',
    __name__,
    url_prefix='/api/admin/notices'
)


# =====================================================
# FILE CONFIGURATION
# =====================================================

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "pdf"}


def get_notice_upload_folder():

    upload_folder = os.path.join(
        current_app.static_folder,
        "uploads",
        "notices"
    )

    os.makedirs(upload_folder, exist_ok=True)

    return upload_folder


def allowed_file(filename):

    return (
        "." in filename and
        filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def get_static_file_url(file_path):

    if not file_path:
        return None

    filename = file_path.replace("\\", "/")

    if filename.startswith("/static/"):
        filename = filename[len("/static/"):]

    elif filename.startswith("static/"):
        filename = filename[len("static/"):]

    return url_for(
        'static',
        filename=filename,
        _external=True
    )


# =====================================================
# CREATE NOTICE
# =====================================================

@notices_bp.route('/create-notice', methods=['POST'])
def create_notice():

    try:

        title = request.form.get("title")
        message = request.form.get("message")
        target = request.form.get("target")

        classname = request.form.get("classname")
        teacher_id = request.form.get("teacher_id")

        file = request.files.get("attachment")

        # VALIDATION

        if not title:

            return jsonify({
                "error": "Subject required"
            }), 400

        if target not in ["student", "teacher"]:

            return jsonify({
                "error": "Invalid target"
            }), 400

        if target == "student" and not classname:

            return jsonify({
                "error": "Class required"
            }), 400

        if target == "teacher" and not teacher_id:

            return jsonify({
                "error": "Teacher required"
            }), 400

        if not message and (not file or not file.filename):

            return jsonify({
                "error": "Message or attachment required"
            }), 400

        # FILE UPLOAD

        attachment_path = None

        if file and file.filename:

            if not allowed_file(file.filename):

                return jsonify({
                    "error": "Only PNG, JPG, JPEG, PDF allowed"
                }), 400

            filename = secure_filename(file.filename)

            unique_filename = (
                f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_"
                f"{uuid.uuid4().hex[:8]}_{filename}"
            )

            upload_folder = get_notice_upload_folder()

            filepath = os.path.join(
                upload_folder,
                unique_filename
            )

            file.save(filepath)

            # VERIFY FILE

            if not os.path.isfile(filepath):

                return jsonify({
                    "error": "File upload failed"
                }), 500

            attachment_path = (
                f"uploads/notices/{unique_filename}"
            )

            current_app.logger.info(
                f"Notice file saved: {filepath}"
            )

        # SAVE NOTICE

        notice = Notice(
            title=title,
            message=message,
            target=target,
            classname=classname if target == "student" else None,
            teacher_id=teacher_id if target == "teacher" else None,
            attachment=attachment_path
        )

        db.session.add(notice)
        db.session.commit()

        return jsonify({

            "success": True,

            "message": "Notice sent successfully",

            "notice_id": notice.id,

            "attachment": get_static_file_url(
                notice.attachment
            )

        }), 201

    except Exception as e:

        db.session.rollback()

        current_app.logger.exception(
            "Notice creation failed"
        )

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# =====================================================
# GET ALL CLASSES
# =====================================================

@notices_bp.route('/classes', methods=['GET'])
def get_classes():

    try:

        classes = db.session.query(
            Student.classname
        ).distinct().all()

        class_list = [
            c[0] for c in classes if c[0]
        ]

        return jsonify(class_list), 200

    except Exception as e:

        return jsonify({
            "error": str(e)
        }), 500


# =====================================================
# GET ALL TEACHERS
# =====================================================

@notices_bp.route('/teachers', methods=['GET'])
def get_teachers():

    try:

        teachers = Teacher.query.all()

        data = []

        for t in teachers:

            data.append({

                "id": t.id,

                "name": t.fullName

            })

        return jsonify(data), 200

    except Exception as e:

        return jsonify({
            "error": str(e)
        }), 500


# =====================================================
# GET ALL TEACHER ISSUES FOR ADMIN
# =====================================================

@notices_bp.route('/view-teachers/issue', methods=['GET'])
def get_all_issues():

    try:

        issues = Issue.query.order_by(
            Issue.id.desc()
        ).all()

        issue_list = []

        for issue in issues:

            attachment_url = None

            if issue.attachment:

                filename = os.path.basename(
                    issue.attachment.replace("\\", "/")
                )

                attachment_url = url_for(
                    'static',
                    filename=f"uploads/issues/{filename}",
                    _external=True
                )

            issue_list.append({

                "id": issue.id,

                "sender_id": issue.sender_id,

                "sender_role": issue.sender_role,

                "receiver_id": issue.receiver_id,

                "receiver_role": issue.receiver_role,

                "message": issue.message,

                "attachment": attachment_url,

                "created_at": (
                    issue.created_at.strftime("%Y-%m-%d %H:%M")
                    if issue.created_at else None
                )

            })

        return jsonify({

            "success": True,

            "issues": issue_list

        }), 200

    except Exception as e:

        current_app.logger.exception(
            "Fetching teacher issues failed"
        )

        return jsonify({

            "success": False,

            "error": str(e)

        }), 500


# =====================================================
# GET STUDENT ISSUES FOR ADMIN
# =====================================================

@notices_bp.route('/view-student/issues', methods=['GET'])
@jwt_required()
def get_all_student_issues():

    try:

        claims = get_jwt()

        # ADMIN CHECK

        if claims.get("role") != "admin":

            return jsonify({
                "error": "Only admin allowed"
            }), 403

        issues = Issue.query.filter_by(
            sender_role="student"
        ).order_by(
            Issue.id.desc()
        ).all()

        issue_list = []

        for issue in issues:

            attachment_url = None

            if issue.attachment:

                filename = os.path.basename(
                    issue.attachment.replace("\\", "/")
                )

                attachment_url = url_for(
                    'static',
                    filename=f"uploads/issues/{filename}",
                    _external=True
                )

            issue_list.append({

                "id": issue.id,

                "sender_id": issue.sender_id,

                "sender_role": issue.sender_role,

                "receiver_id": issue.receiver_id,

                "receiver_role": issue.receiver_role,

                "subject": getattr(issue, "subject", None),

                "message": issue.message,

                "attachment": attachment_url,

                "created_at": (
                    issue.created_at.strftime("%Y-%m-%d %H:%M")
                    if issue.created_at else None
                )

            })

        return jsonify({

            "success": True,

            "issues": issue_list

        }), 200

    except Exception as e:

        current_app.logger.exception(
            "Fetching student issues failed"
        )

        return jsonify({

            "success": False,

            "error": str(e)

        }), 500


# =====================================================
# GET NOTICES
# =====================================================

@notices_bp.route('/get-notices', methods=['GET'])
def get_notices():

    try:

        target = request.args.get("target")

        classname = request.args.get("classname")

        teacher_id = request.args.get("teacher_id")

        query = Notice.query

        # STUDENT NOTICES

        if target == "student":

            query = query.filter_by(
                target="student"
            )

            if classname:

                query = query.filter_by(
                    classname=classname
                )

        # TEACHER NOTICES

        elif target == "teacher":

            query = query.filter_by(
                target="teacher"
            )

            if teacher_id:

                query = query.filter_by(
                    teacher_id=teacher_id
                )

        elif target:

            return jsonify({
                "error": "Invalid target"
            }), 400

        # FETCH NOTICES

        notices = query.order_by(
            Notice.id.desc()
        ).all()

        data = []

        for notice in notices:

            attachment_url = get_static_file_url(
                notice.attachment
            )

            data.append({

                "id": notice.id,

                "title": notice.title,

                "message": notice.message,

                "target": notice.target,

                "classname": notice.classname,

                "teacher_id": notice.teacher_id,

                "attachment": attachment_url,

                "created_at": (
                    notice.created_at.strftime("%Y-%m-%d %H:%M")
                    if notice.created_at else None
                )

            })

        return jsonify(data), 200

    except Exception as e:

        current_app.logger.exception(
            "Fetching notices failed"
        )

        return jsonify({
            "error": str(e)
        }), 500


# =====================================================
# DELETE NOTICE
# =====================================================

@notices_bp.route(
    '/delete-notice/<int:notice_id>',
    methods=['DELETE']
)
@jwt_required()
def delete_notice(notice_id):

    try:

        claims = get_jwt()

        # ADMIN CHECK

        if claims.get("role") != "admin":

            return jsonify({

                "success": False,

                "message": "Only admin can delete notices"

            }), 403

        notice = Notice.query.get(notice_id)

        if not notice:

            return jsonify({

                "success": False,

                "message": "Notice not found"

            }), 404

        # DELETE ATTACHMENT

        if notice.attachment:

            filename = os.path.basename(
                notice.attachment.replace("\\", "/")
            )

            file_path = os.path.join(
                current_app.static_folder,
                "uploads",
                "notices",
                filename
            )

            if os.path.isfile(file_path):

                os.remove(file_path)

        # DELETE DATABASE RECORD

        db.session.delete(notice)

        db.session.commit()

        return jsonify({

            "success": True,

            "message": "Notice deleted successfully"

        }), 200

    except Exception as e:

        db.session.rollback()

        current_app.logger.exception(
            "Notice deletion failed"
        )

        return jsonify({

            "success": False,

            "error": str(e)

        }), 500
