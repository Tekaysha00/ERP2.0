
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt
from datetime import datetime, date

from app.extensions import db
from app.models.student_model import Student
from app.models.staff_task_model import StaffTask
from app.models.student_task_model import StudentTaskCompletion


admin_daily_bp = Blueprint(
    "admin_daily_bp",
    __name__,
    url_prefix="/api/admin/daily-task"
)


# =====================================
# ADMIN AUTH
# =====================================

def check_admin():
    claims = get_jwt()
    return claims.get("role") == "admin"


# =====================================
# HELPERS
# =====================================

def student_name(student):
    return (
        getattr(student, "FullName", None)
        or getattr(student, "full_name", None)
        or getattr(student, "name", None)
        or "Unknown"
    )


def get_selected_date():
    raw_date = request.args.get("date")

    if not raw_date:
        return date.today()

    try:
        return datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        return None


def task_to_dict(task):
    return {
        "id": task.id,
        "classname": task.classname,
        "header": task.header,
        "description": task.description,
        "task_date": (
            task.task_date.isoformat()
            if task.task_date else None
        ),
        "created_at": (
            task.created_at.isoformat()
            if task.created_at else None
        )
    }


# =====================================
# 1. GET TASKS + CLASSES API
# =====================================

@admin_daily_bp.route("/tasks", methods=["GET"])
@jwt_required()
def get_admin_tasks():

    if not check_admin():
        return jsonify({
            "success": False,
            "message": "Admin access required"
        }), 403

    try:

        classname = request.args.get(
            "classname", ""
        ).strip()

        raw_date = request.args.get("date")

        # FETCH ALL CLASSES
        classes = (
            db.session.query(Student.classname)
            .filter(
                Student.classname.isnot(None),
                Student.classname != ""
            )
            .distinct()
            .order_by(Student.classname.asc())
            .all()
        )

        class_list = [row[0] for row in classes]

        # FETCH SAVED TASKS
        query = StaffTask.query

        if classname:
            query = query.filter(
                StaffTask.classname == classname
            )

        if raw_date:
            try:
                selected_date = datetime.strptime(
                    raw_date, "%Y-%m-%d"
                ).date()
            except ValueError:
                return jsonify({
                    "success": False,
                    "message": "Invalid date. Use YYYY-MM-DD"
                }), 400

            query = query.filter(
                StaffTask.task_date == selected_date
            )

        tasks = query.order_by(
            StaffTask.created_at.desc()
        ).all()

        task_list = [
            task_to_dict(task)
            for task in tasks
        ]

        return jsonify({
            "success": True,
            "classes": class_list,
            "total_classes": len(class_list),
            "total_tasks": len(task_list),
            "selected_class": classname or None,
            "tasks": task_list
        }), 200

    except Exception as e:

        print("ADMIN GET TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to fetch tasks"
        }), 500


# =====================================
# 2. DELETE TASK API
# =====================================

@admin_daily_bp.route(
    "/task/<int:task_id>",
    methods=["DELETE"]
)
@jwt_required()
def delete_admin_task(task_id):

    if not check_admin():
        return jsonify({
            "success": False,
            "message": "Admin access required"
        }), 403

    try:

        task = StaffTask.query.get(task_id)

        if not task:
            return jsonify({
                "success": False,
                "message": "Task not found"
            }), 404

        # DELETE RELATED COMPLETION RECORDS
        StudentTaskCompletion.query.filter_by(
            task_id=task.id
        ).delete(
            synchronize_session=False
        )

        # DELETE TASK
        db.session.delete(task)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Task deleted successfully",
            "deleted_task_id": task_id
        }), 200

    except Exception as e:

        db.session.rollback()

        print("ADMIN DELETE TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to delete task"
        }), 500


# =====================================
# 3. GET STUDENT PROGRESS API
# =====================================

@admin_daily_bp.route(
    "/progress",
    methods=["GET"]
)
@jwt_required()
def get_admin_student_progress():

    if not check_admin():
        return jsonify({
            "success": False,
            "message": "Admin access required"
        }), 403

    try:

        classname = request.args.get(
            "classname", ""
        ).strip()

        student_id = request.args.get("student_id")

        selected_date = get_selected_date()

        if not classname:
            return jsonify({
                "success": False,
                "message": "Classname is required"
            }), 400

        if selected_date is None:
            return jsonify({
                "success": False,
                "message": "Invalid date. Use YYYY-MM-DD"
            }), 400

        # --------------------------------
        # FETCH STUDENTS OF SELECTED CLASS
        # --------------------------------

        students = Student.query.filter_by(
            classname=classname
        ).order_by(
            Student.id.asc()
        ).all()

        student_list = []

        for student in students:
            student_list.append({
                "id": student.id,
                "name": student_name(student),
                "classname": student.classname
            })

        response = {
            "success": True,
            "classname": classname,
            "date": selected_date.isoformat(),
            "total_students": len(student_list),
            "students": student_list,
            "progress": None
        }

        # ONLY RETURN STUDENTS
        # WHEN STUDENT IS NOT SELECTED

        if not student_id:
            return jsonify(response), 200

        # --------------------------------
        # VALIDATE STUDENT ID
        # --------------------------------

        try:
            student_id = int(student_id)
        except (ValueError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid student ID"
            }), 400

        # --------------------------------
        # FETCH SELECTED STUDENT
        # --------------------------------

        student = Student.query.filter_by(
            id=student_id,
            classname=classname
        ).first()

        if not student:
            return jsonify({
                "success": False,
                "message": "Student not found in selected class"
            }), 404

        # --------------------------------
        # FETCH CLASS TASKS
        # --------------------------------

        tasks = StaffTask.query.filter(
            StaffTask.classname == classname,
            StaffTask.task_date == selected_date
        ).order_by(
            StaffTask.id.asc()
        ).all()

        task_ids = [task.id for task in tasks]

        # --------------------------------
        # FETCH COMPLETED TASKS
        # --------------------------------

        completed_ids = set()

        if task_ids:

            completions = StudentTaskCompletion.query.filter(
                StudentTaskCompletion.student_id == student.id,
                StudentTaskCompletion.task_date == selected_date,
                StudentTaskCompletion.task_id.in_(task_ids),
                StudentTaskCompletion.is_completed.is_(True)
            ).all()

            completed_ids = {
                item.task_id for item in completions
            }

        # --------------------------------
        # TASK DETAILS
        # --------------------------------

        task_list = []

        for task in tasks:

            task_list.append({
                "id": task.id,
                "header": task.header,
                "description": task.description,
                "is_completed": task.id in completed_ids
            })

        # --------------------------------
        # CALCULATE PROGRESS
        # --------------------------------

        total_tasks = len(tasks)
        completed_tasks = len(completed_ids)

        pending_tasks = total_tasks - completed_tasks

        percentage = (
            round(
                (completed_tasks / total_tasks) * 100,
                2
            )
            if total_tasks > 0 else 0
        )

        # --------------------------------
        # FINAL RESPONSE
        # --------------------------------

        response["progress"] = {

            "student": {
                "id": student.id,
                "name": student_name(student),
                "classname": student.classname
            },

            "mark": percentage,
            "percentage": percentage,

            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": pending_tasks,

            "tasks": task_list
        }

        return jsonify(response), 200

    except Exception as e:

        print("ADMIN PROGRESS ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to fetch student progress"
        }), 500
