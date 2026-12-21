
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt

from app.extensions import db
from app.models.staff_task_model import StaffTask
from app.models.student_model import Student


staff_task_bp = Blueprint(
    "staff_task_bp",
    __name__,
    url_prefix="/api/teacher"
)


# ==========================================
# POST: GET CLASSES + ADD DAILY TASK
# ==========================================

@staff_task_bp.route("/tasks", methods=["POST"])
@jwt_required()
def manage_tasks():

    try:
        claims = get_jwt()

        # Only teacher and staff allowed
        if claims.get("role") not in ["teacher", "staff"]:
            return jsonify({
                "success": False,
                "message": "Access denied"
            }), 403

        teacher_id = claims.get("teacher_id")

        if teacher_id is None:
            return jsonify({
                "success": False,
                "message": "Teacher ID not found in token"
            }), 400

        try:
            teacher_id = int(teacher_id)
        except (ValueError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid teacher ID"
            }), 400

        data = request.get_json(silent=True) or {}
        action = data.get("action", "add")

        # ==================================
        # ACTION 1: GET STUDENT CLASSES
        # ==================================

        if action == "get_classes":

            classes = (
                db.session.query(Student.classname)
                .filter(Student.classname.isnot(None))
                .distinct()
                .order_by(Student.classname.asc())
                .all()
            )

            class_list = [
                c[0].strip()
                for c in classes
                if c[0] and c[0].strip()
            ]

            return jsonify({
                "success": True,
                "classes": class_list
            }), 200

        # ==================================
        # ACTION 2: ADD DAILY TASK
        # ==================================

        elif action == "add":

            classname = (
                data.get("classname") or ""
            ).strip()

            header = (
                data.get("header") or ""
            ).strip()

            description = (
                data.get("description") or ""
            ).strip()

            if not classname or not header or not description:
                return jsonify({
                    "success": False,
                    "message": "Class, header and description are required"
                }), 400

            # Check if students exist in selected class
            class_exists = Student.query.filter(
                db.func.trim(Student.classname) == classname
            ).first()

            if not class_exists:
                return jsonify({
                    "success": False,
                    "message": "Class not found or no students registered"
                }), 404

            task = StaffTask(
                classname=classname,
                teacher_id=teacher_id,
                header=header,
                description=description
            )

            db.session.add(task)
            db.session.commit()

            return jsonify({
                "success": True,
                "message": "Daily task added successfully",
                "task": task.to_dict()
            }), 201

        else:

            return jsonify({
                "success": False,
                "message": "Invalid action"
            }), 400

    except Exception as e:

        db.session.rollback()

        print("MANAGE DAILY TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Server error",
            "error": str(e)
        }), 500


# ==========================================
# GET: SHOW TEACHER'S DAILY TASKS
# ==========================================

@staff_task_bp.route("/showtask", methods=["GET"])
@jwt_required()
def get_tasks():

    try:
        claims = get_jwt()

        if claims.get("role") not in ["teacher", "staff"]:
            return jsonify({
                "success": False,
                "message": "Access denied"
            }), 403

        teacher_id = claims.get("teacher_id")

        if teacher_id is None:
            return jsonify({
                "success": False,
                "message": "Teacher ID not found"
            }), 400

        try:
            teacher_id = int(teacher_id)
        except (ValueError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid teacher ID"
            }), 400

        tasks = (
            StaffTask.query
            .filter_by(teacher_id=teacher_id)
            .order_by(StaffTask.created_at.desc())
            .all()
        )

        return jsonify({
            "success": True,
            "total": len(tasks),
            "tasks": [
                task.to_dict() for task in tasks
            ]
        }), 200

    except Exception as e:

        print("GET DAILY TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to fetch tasks",
            "error": str(e)
        }), 500


# ==========================================
# DELETE: DELETE TEACHER'S OWN TASK
# ==========================================

@staff_task_bp.route(
    "/deletetasks/<int:task_id>",
    methods=["DELETE"]
)
@jwt_required()
def delete_task(task_id):

    try:
        claims = get_jwt()

        if claims.get("role") not in ["teacher", "staff"]:
            return jsonify({
                "success": False,
                "message": "Access denied"
            }), 403

        teacher_id = claims.get("teacher_id")

        if teacher_id is None:
            return jsonify({
                "success": False,
                "message": "Teacher ID not found"
            }), 400

        try:
            teacher_id = int(teacher_id)
        except (ValueError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid teacher ID"
            }), 400

        task = StaffTask.query.filter_by(
            id=task_id,
            teacher_id=teacher_id
        ).first()

        if not task:
            return jsonify({
                "success": False,
                "message": "Task not found or unauthorized"
            }), 404

        db.session.delete(task)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Task deleted successfully"
        }), 200

    except Exception as e:

        db.session.rollback()

        print("DELETE DAILY TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to delete task",
            "error": str(e)
        }), 500
