
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt

from app.extensions import db
from app.models.staff_task_model import StaffTask
from app.models.student_model import Student
from app.models.student_behavior_model import StudentBehaviorMark
from app.models.student_task_model import StudentTaskCompletion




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



# == marking == 


@staff_task_bp.route("/behavior-mark", methods=["POST"])
@jwt_required()
def submit_behavior_mark():
    try:
        claims = get_jwt()

        if claims.get("role") not in ["teacher", "staff"]:
            return jsonify({
                "success": False,
                "message": "Access denied"
            }), 403

        # Teacher ID: string or integer
        try:
            teacher_id = int(str(claims.get("teacher_id")).strip())
        except (ValueError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid teacher ID"
            }), 400

        data = request.get_json(silent=True) or {}

        # Student ID: string or integer
        try:
            student_id = int(str(data.get("student_id")).strip())
        except (ValueError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid student ID"
            }), 400

        classname = str(data.get("classname") or "").strip()

        try:
            mark = float(data.get("mark"))
        except (ValueError, TypeError):
            return jsonify({
                "success": False,
                "message": "Invalid mark"
            }), 400

        remarks = str(data.get("remarks") or "").strip()

        if not classname:
            return jsonify({
                "success": False,
                "message": "Classname required"
            }), 400

        if not 0 <= mark <= 100:
            return jsonify({
                "success": False,
                "message": "Mark must be between 0 and 100"
            }), 400

        # ==================================
        # FETCH STUDENT LIKE GET_CLASSES
        # ==================================

        students = Student.query.filter(
            db.func.trim(Student.classname) == classname
        ).all()

        student = next(
            (
                s for s in students
                if str(s.id).strip() == str(student_id)
            ),
            None
        )

        if not student:
            return jsonify({
                "success": False,
                "message": "Student not found in this class",
                "requested_student_id": student_id,
                "requested_class": classname,
                "students_found": [
                    {
                        "id": str(s.id),
                        "name": s.FullName,
                        "classname": s.classname
                    }
                    for s in students
                ]
            }), 404

        # ==================================
        # CHECK TEACHER TASK FOR CLASS
        # ==================================

        teacher_tasks = StaffTask.query.filter_by(
            teacher_id=teacher_id
        ).all()

        task_exists = any(
            str(task.classname or "").strip().lower() == classname.lower()
            for task in teacher_tasks
        )

        if not task_exists:
            return jsonify({
                "success": False,
                "message": "No task found for this class"
            }), 403

        # ==================================
        # SAVE BEHAVIOR MARK
        # ==================================

        behavior = StudentBehaviorMark(
            student_id=student.id,
            teacher_id=teacher_id,
            classname=student.classname,
            remarks=remarks
        )

        db.session.add(behavior)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Behavioral mark submitted successfully",
            "data": behavior.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()

        print("BEHAVIOR MARK ERROR:", str(e))

        return jsonify({
            "success": False,
            "message": "Server error",
            "error": str(e)
        }), 500




@staff_task_bp.route("/progress", methods=["GET"])
@jwt_required()
def get_student_progress():
    try:
        claims = get_jwt()

        if claims.get("role") not in ["teacher", "staff"]:
            return jsonify({"success": False, "message": "Unauthorized"}), 403

        teacher_id = int(claims.get("teacher_id"))

        classname = (request.args.get("classname") or "").strip()
        student_id = int(request.args.get("student_id"))

        if not classname:
            return jsonify({"success": False, "message": "Classname required"}), 400

        student = Student.query.filter_by(id=student_id).first()

        if not student or (student.classname or "").strip() != classname:
            return jsonify({"success": False, "message": "Student not found"}), 404

        # Tasks created by this teacher for selected class
        tasks = StaffTask.query.filter_by(
            teacher_id=teacher_id,
            classname=classname
        ).order_by(StaffTask.created_at.desc()).all()

        task_ids = [task.id for task in tasks]

        completed_ids = set()

        if task_ids:
            completions = StudentTaskCompletion.query.filter(
                StudentTaskCompletion.student_id == student_id,
                StudentTaskCompletion.task_id.in_(task_ids),
                StudentTaskCompletion.is_completed == True
            ).all()

            completed_ids = {c.task_id for c in completions}

        total_tasks = len(tasks)
        completed_tasks = len(completed_ids)
        pending_tasks = total_tasks - completed_tasks

        percentage = (
            round((completed_tasks / total_tasks) * 100, 2)
            if total_tasks else 0
        )

        # Latest behavioral mark
        behavior = StudentBehaviorMark.query.filter_by(
            student_id=student_id,
            teacher_id=teacher_id,
            classname=classname
        ).order_by(
            StudentBehaviorMark.created_at.desc(),
            StudentBehaviorMark.id.desc()
        ).first()

        return jsonify({
            "success": True,
            "student": {
                "id": student.id,
                "name": student.FullName,
                "classname": student.classname
            },
            "progress": {
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "pending_tasks": pending_tasks,
                "percentage": percentage
            },
            "behavioral_mark": behavior.to_dict() if behavior else None,
            "tasks": [
                {
                    "id": task.id,
                    "header": task.header,
                    "description": task.description,
                    "completed": task.id in completed_ids,
                    "created_at": task.created_at.isoformat() if task.created_at else None
                }
                for task in tasks
            ]
        }), 200

    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Invalid student_id"}), 400

    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500