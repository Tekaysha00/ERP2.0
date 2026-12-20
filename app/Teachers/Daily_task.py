
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt

from app.extensions import db
from app.models.staff_task_model import StaffTask
from app.models.class_model import Class


staff_task_bp = Blueprint(
    "staff_task_bp",
    __name__,
    url_prefix="/api/teacher"
)



# =====================================
# ADD DAILY TASK API START HERE.
# =====================================

@staff_task_bp.route("/tasks", methods=["POST"])
@jwt_required()
def manage_tasks():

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

        # =================================
        # GET ALL CLASSES
        # =================================

        if action == "get_classes":

            classes = Class.query.order_by(
                Class.id.asc()
            ).all()

            return jsonify({
                "success": True,
                "classes": [
                    {
                        "id": c.id,
                        "name": c.name
                    }
                    for c in classes
                ]
            }), 200

        # =================================
        # ADD DAILY TASK
        # =================================

        elif action == "add":

            class_id = data.get("class_id")
            header = (data.get("header") or "").strip()
            description = (data.get("description") or "").strip()

            if not class_id or not header or not description:
                return jsonify({
                    "success": False,
                    "message": "Class, header and description are required"
                }), 400

            try:
                class_id = int(class_id)
            except (ValueError, TypeError):
                return jsonify({
                    "success": False,
                    "message": "Invalid class ID"
                }), 400

            class_obj = Class.query.get(class_id)

            if not class_obj:
                return jsonify({
                    "success": False,
                    "message": "Class not found"
                }), 404

            task = StaffTask(
                class_id=class_id,
                teacher_id=teacher_id,
                header=header,
                description=description
            )

            db.session.add(task)
            db.session.commit()

            return jsonify({
                "success": True,
                "message": "Task added successfully",
                "task": task.to_dict()
            }), 201

        else:
            return jsonify({
                "success": False,
                "message": "Invalid action"
            }), 400

    except Exception as e:
        db.session.rollback()
        print("MANAGE TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Server error"
        }), 500



# =====================================
# GET / REVIEW DAILY TASKS
# =====================================

@staff_task_bp.route("/task", methods=["GET"])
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

        teacher_id = int(teacher_id)

        tasks = StaffTask.query.filter_by(
            teacher_id=teacher_id
        ).order_by(
            StaffTask.created_at.desc()
        ).all()

        return jsonify({
            "success": True,
            "total": len(tasks),
            "tasks": [
                task.to_dict()
                for task in tasks
            ]
        }), 200

    except Exception as e:
        print("GET TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to fetch tasks"
        }), 500


# =====================================
# DELETE DAILY TASK gullu  
# =====================================

@staff_task_bp.route("/tasks/<int:task_id>", methods=["DELETE"])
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

        teacher_id = int(teacher_id)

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
        print("DELETE TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to delete task"
        }), 500
