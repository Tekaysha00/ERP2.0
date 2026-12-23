
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt
from datetime import datetime, date

from app.extensions import db
from app.models.student_model import Student
from app.models.staff_task_model import StaffTask
from app.models.student_task_model import StudentTaskCompletion


student_daily_bp = Blueprint(
    "student_daily_bp",
    __name__,
    url_prefix="/api/student"
)


# =====================================
# GET DAILY PERFORMANCE
# =====================================

@student_daily_bp.route(
    "/daily-performance",
    methods=["GET"]
)
@jwt_required()
def get_daily_performance():

    try:
        claims = get_jwt()

        if claims.get("role") != "student":
            return jsonify({
                "success": False,
                "message": "Only students allowed"
            }), 403

        student_id = claims.get("student_id")

        if student_id is None:
            return jsonify({
                "success": False,
                "message": "Student ID not found"
            }), 400

        student = Student.query.get(int(student_id))

        if not student:
            return jsonify({
                "success": False,
                "message": "Student not found"
            }), 404

        selected_date = request.args.get("date")

        if selected_date:
            try:
                selected_date = datetime.strptime(
                    selected_date, "%Y-%m-%d"
                ).date()
            except ValueError:
                return jsonify({
                    "success": False,
                    "message": "Invalid date format. Use YYYY-MM-DD"
                }), 400
        else:
            selected_date = date.today()

        # Student's class
        classname = student.classname

        start_datetime = datetime.combine(
            selected_date,
            datetime.min.time()
        )

        end_datetime = datetime.combine(
            selected_date,
            datetime.max.time()
        )


        # Fetch tasks for selected date and class
        tasks = StaffTask.query.filter(
            StaffTask.classname == classname,
            StaffTask.created_at >= start_datetime,
            StaffTask.created_at <= end_datetime
        ).order_by(
        StaffTask.id.asc()
        ).all()

        task_ids = [task.id for task in tasks]

        # Fetch student's completed tasks
        completions = StudentTaskCompletion.query.filter(
            StudentTaskCompletion.student_id == student.id,
            StudentTaskCompletion.task_date == selected_date,
            StudentTaskCompletion.task_id.in_(task_ids)
        ).all() if task_ids else []

        completed_ids = {
            item.task_id
            for item in completions
            if item.is_completed
        }

        task_list = []

        for task in tasks:
            completed = task.id in completed_ids

            task_list.append({
                "id": task.id,
                "header": task.header,
                "description": task.description,
                "is_completed": completed
            })

        total_tasks = len(task_list)
        completed_tasks = len(completed_ids)

        percentage = (
            round((completed_tasks / total_tasks) * 100, 2)
            if total_tasks else 0
        )

        return jsonify({
            "success": True,
            "date": selected_date.isoformat(),
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": total_tasks - completed_tasks,
            "percentage": percentage,
            "tasks": task_list
        }), 200

    except Exception as e:
        print("DAILY PERFORMANCE ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to fetch daily performance"
        }), 500


# =====================================
# COMPLETE TASK
# =====================================
@student_daily_bp.route(
    "/daily-performance/<int:task_id>/complete",
    methods=["POST"]
)
@jwt_required()
def complete_daily_task(task_id):

    try:
        claims = get_jwt()

        if claims.get("role") != "student":
            return jsonify({
                "success": False,
                "message": "Only students allowed"
            }), 403

        student_id = claims.get("student_id")

        if not student_id:
            return jsonify({
                "success": False,
                "message": "Student ID not found"
            }), 400

        student = Student.query.get(int(student_id))

        if not student:
            return jsonify({
                "success": False,
                "message": "Student not found"
            }), 404

        data = request.get_json(silent=True) or {}

        task_date = data.get("date")

        if task_date:
            try:
                task_date = datetime.strptime(
                    task_date, "%Y-%m-%d"
                ).date()
            except ValueError:
                return jsonify({
                    "success": False,
                    "message": "Invalid date format"
                }), 400
        else:
            task_date = date.today()

        # Check task belongs to student's class and date
        task = StaffTask.query.filter_by(
            id=task_id,
            classname=student.classname,
            task_date=task_date
        ).first()

        if not task:
            return jsonify({
                "success": False,
                "message": "Task not found"
            }), 404

        # Find existing completion
        completion = StudentTaskCompletion.query.filter_by(
            student_id=student.id,
            task_id=task.id,
            task_date=task_date
        ).first()

        # TOGGLE STATUS
        if completion:

            completion.is_completed = not completion.is_completed

            if completion.is_completed:
                completion.completed_at = datetime.utcnow()
            else:
                completion.completed_at = None

        else:

            completion = StudentTaskCompletion(
                student_id=student.id,
                task_id=task.id,
                task_date=task_date,
                is_completed=True,
                completed_at=datetime.utcnow()
            )

            db.session.add(completion)

        db.session.flush()

        # Calculate updated performance
        tasks = StaffTask.query.filter_by(
            classname=student.classname,
            task_date=task_date
        ).all()

        completions = StudentTaskCompletion.query.filter_by(
            student_id=student.id,
            task_date=task_date,
            is_completed=True
        ).all()

        completed_ids = {
            item.task_id for item in completions
        }

        total_tasks = len(tasks)
        completed_tasks = len(completed_ids)

        pending_tasks = total_tasks - completed_tasks

        percentage = (
            round((completed_tasks / total_tasks) * 100, 2)
            if total_tasks else 0
        )

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Task status updated successfully",
            "task_id": task.id,
            "is_completed": completion.is_completed,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": pending_tasks,
            "percentage": percentage
        }), 200

    except Exception as e:

        db.session.rollback()

        print("TOGGLE TASK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Unable to update task"
        }), 500