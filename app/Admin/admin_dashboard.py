from flask import Blueprint, jsonify, request
from datetime import datetime
from app.extensions import db
from app.models import Student, Teacher
from app.models.salary_model import Salary
from sqlalchemy import func, case
from app.models.student_model import StudentAttendance
from app.models.Tattendance import TeacherAttendance
from app.models.live_class import LiveClass
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from app.models.payment_model import Payment
from app.models.student_model import Student
from app.models.raise_issue import Issue
from app.models.fees_model import FeeRecord
import os
from app.models.exam_link import ExamLink
from flask import jsonify
from flask_jwt_extended import jwt_required, get_jwt
from sqlalchemy import func, case, and_, or_
from datetime import datetime, timedelta
from app.models.homework_model import Homework
from app.models.assignment_model import Assignment



dashboard_bp = Blueprint('admin_main', __name__, url_prefix='/api/admin/dashboard')



# =========================================================
# TOTAL ENROLLED (OPTIMIZED)
# =========================================================

@dashboard_bp.route('/total-enrolled', methods=['GET'])
@jwt_required()
def total_enrolled():

    claims = get_jwt()

    if claims.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403

    current_year = datetime.now().year
    current_month = datetime.now().month

    months = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
    ]

    # ================= TOTAL COUNTS =================

    total_students = db.session.query(
        func.count(Student.id)
    ).scalar() or 0

    total_teachers = db.session.query(
        func.count(Teacher.id)
    ).scalar() or 0

    # ================= CURRENT MONTH =================

    new_students = db.session.query(
        func.count(Student.id)
    ).filter(
        func.extract('month', Student.registration_date) == current_month,
        func.extract('year', Student.registration_date) == current_year
    ).scalar() or 0

    new_teachers = db.session.query(
        func.count(Teacher.id)
    ).filter(
        func.extract('month', Teacher.created_at) == current_month,
        func.extract('year', Teacher.created_at) == current_year
    ).scalar() or 0

    # ================= STUDENT MONTHLY =================

    student_data = db.session.query(
        func.extract('month', Student.registration_date).label('month'),
        func.count(Student.id).label('count')
    ).filter(
        func.extract('year', Student.registration_date) == current_year
    ).group_by(
        func.extract('month', Student.registration_date)
    ).all()

    # ================= TEACHER MONTHLY =================

    teacher_data = db.session.query(
        func.extract('month', Teacher.created_at).label('month'),
        func.count(Teacher.id).label('count')
    ).filter(
        func.extract('year', Teacher.created_at) == current_year
    ).group_by(
        func.extract('month', Teacher.created_at)
    ).all()

    # ================= MAP =================

    student_map = {
        int(row.month): row.count
        for row in student_data
    }

    teacher_map = {
        int(row.month): row.count
        for row in teacher_data
    }

    student_monthly = [
        student_map.get(i, 0)
        for i in range(1, 13)
    ]

    teacher_monthly = [
        teacher_map.get(i, 0)
        for i in range(1, 13)
    ]

    return jsonify({
        "total_students": total_students,
        "total_teachers": total_teachers,
        "new_students_this_month": new_students,
        "new_teachers_this_month": new_teachers,
        "analytics": {
            "months": months,
            "students": student_monthly,
            "teachers": teacher_monthly
        }
    })


# =========================================================
# ATTENDANCE OVERVIEW (FULLY OPTIMIZED)
# =========================================================


@dashboard_bp.route('/attendance-overview', methods=['GET'])
@jwt_required()
def attendance_overview():

    claims = get_jwt()

    if claims.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403

    today = datetime.today()

    # Sunday start
    start_of_week = today - timedelta(
        days=today.weekday() + 1 if today.weekday() != 6 else 0
    )

    days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]

    # =====================================================
    # STUDENT ATTENDANCE
    # =====================================================

    student_rows = db.session.query(
        func.date(StudentAttendance.attendance_date).label("day"),
        func.count(StudentAttendance.id).label("total"),
        func.sum(
            case(
                (
                    func.lower(func.trim(StudentAttendance.status)) == 'present',
                    1
                ),
                else_=0
            )
        ).label("present")
    ).filter(
        StudentAttendance.attendance_date >= start_of_week.date()
    ).group_by(
        func.date(StudentAttendance.attendance_date)
    ).all()

    student_map = {
        str(row.day): {
            "total": row.total,
            "present": int(row.present or 0)
        }
        for row in student_rows
    }

    # =====================================================
    # TEACHER ATTENDANCE
    # =====================================================

    teacher_rows = db.session.query(
        func.date(TeacherAttendance.attendance_date).label("day"),
        func.count(TeacherAttendance.id).label("total"),
        func.sum(
            case(
                (
                    func.lower(func.trim(TeacherAttendance.status)) == 'present',
                    1
                ),
                else_=0
            )
        ).label("present")
    ).filter(
        TeacherAttendance.attendance_date >= start_of_week.date()
    ).group_by(
        func.date(TeacherAttendance.attendance_date)
    ).all()

    teacher_map = {
        str(row.day): {
            "total": row.total,
            "present": int(row.present or 0)
        }
        for row in teacher_rows
    }

    # =====================================================
    # CALCULATE WEEKLY %
    # =====================================================

    s_weekly = []
    t_weekly = []

    s_total_present = 0
    s_total_records = 0

    t_total_present = 0
    t_total_records = 0

    for i in range(7):

        current_day = (
            start_of_week + timedelta(days=i)
        ).date()

        # ================= STUDENT =================

        s_data = student_map.get(str(current_day), {
            "total": 0,
            "present": 0
        })

        s_total = s_data["total"]
        s_present = s_data["present"]

        s_percent = round(
            (s_present / s_total * 100), 1
        ) if s_total > 0 else 0

        s_weekly.append({
            "day": days[i],
            "present_percent": s_percent,
            "absent_percent": round(100 - s_percent, 1)
        })

        s_total_present += s_present
        s_total_records += s_total

        # ================= TEACHER =================

        t_data = teacher_map.get(str(current_day), {
            "total": 0,
            "present": 0
        })

        t_total = t_data["total"]
        t_present = t_data["present"]

        t_percent = round(
            (t_present / t_total * 100), 1
        ) if t_total > 0 else 0

        t_weekly.append({
            "day": days[i],
            "present_percent": t_percent,
            "absent_percent": round(100 - t_percent, 1)
        })

        t_total_present += t_present
        t_total_records += t_total

    # =====================================================
    # OVERALL %
    # =====================================================

    s_overall_present = round(
        (s_total_present / s_total_records * 100), 1
    ) if s_total_records > 0 else 0

    s_overall_absent = round(
        100 - s_overall_present, 1
    )

    t_overall_present = round(
        (t_total_present / t_total_records * 100), 1
    ) if t_total_records > 0 else 0

    t_overall_absent = round(
        100 - t_overall_present, 1
    )

    return jsonify({
        "days": days,
        "students": {
            "present_percent": s_overall_present,
            "absent_percent": s_overall_absent,
            "weekly": s_weekly
        },
        "teachers": {
            "present_percent": t_overall_present,
            "absent_percent": t_overall_absent,
            "weekly": t_weekly
        }
    })




# ========== Salary Overview ===========

@dashboard_bp.route('/salary-overview', methods=['GET'])
@jwt_required()
def salary_overview():

    claims = get_jwt()

    if claims.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403

    try:

        now = datetime.now()

        current_month = now.strftime("%B").lower()
        current_year = now.year

        # =====================================
        # FETCH ALL TEACHERS
        # =====================================

        all_teachers = Teacher.query.all()

        total_teachers = len(all_teachers)

        # =====================================
        # FETCH CURRENT MONTH SALARIES
        # =====================================

        all_salary = Salary.query.order_by(
            Salary.id.desc()
        ).all()

        salary_by_teacher = {}

        for salary in all_salary:

            db_month = str(
                salary.month or ""
            ).strip().lower()

            db_year = salary.year

            if (
                db_month == current_month
                and (
                    db_year is None
                    or int(db_year) == current_year
                )
            ):

                # Latest salary record for each teacher
                if salary.teacher_id not in salary_by_teacher:
                    salary_by_teacher[salary.teacher_id] = salary

        # =====================================
        # PAID / DUE TEACHERS
        # =====================================

        paid_teachers = []
        unpaid_teachers = []

        total_paid_amount = 0
        total_unpaid_amount = 0

        for teacher in all_teachers:

            salary = salary_by_teacher.get(teacher.id)

            # No current month salary record = Due
            if salary:

                status = str(
                    salary.status or ""
                ).strip().lower()

                amount = float(salary.amount or 0)

            else:

                status = "due"
                amount = 0

            teacher_data = {
                "id": teacher.id,
                "name": teacher.fullName,
                "amount": amount,
                "month": current_month,
                "year": current_year,
                "status": "Paid" if status == "paid" else "Due"
            }

            if status == "paid":

                paid_teachers.append(teacher_data)

                total_paid_amount += amount

            else:

                unpaid_teachers.append(teacher_data)

                total_unpaid_amount += amount

        # =====================================
        # COUNTS
        # =====================================

        paid_count = len(paid_teachers)

        unpaid_count = len(unpaid_teachers)

        total_salary_records = total_teachers

        # =====================================
        # PERCENTAGES
        # =====================================

        paid_percent = round(
            (paid_count / total_teachers) * 100, 1
        ) if total_teachers else 0

        unpaid_percent = round(
            (unpaid_count / total_teachers) * 100, 1
        ) if total_teachers else 0

        # =====================================
        # RESPONSE
        # =====================================

        return jsonify({

            "success": True,

            "current_month": current_month,

            "current_year": current_year,

            "total_teachers": total_teachers,

            "total_salary_records": total_salary_records,

            "paid_count": paid_count,

            "unpaid_count": unpaid_count,

            "paid_percent": paid_percent,

            "unpaid_percent": unpaid_percent,

            "total_paid_amount": total_paid_amount,

            "total_unpaid_amount": total_unpaid_amount,

            "paid_teachers": paid_teachers,

            "unpaid_teachers": unpaid_teachers

        }), 200

    except Exception as e:

        db.session.rollback()

        print("SALARY OVERVIEW ERROR:", str(e))

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500





# ======= LIVE- CLASSES ====

@dashboard_bp.route('/live-classes', methods=['GET'])
@jwt_required()
def get_all_live_classes():

    claims = get_jwt()

    # 🔐 Admin only
    if claims.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403

    # 📚 Fetch all live classes
    live_classes = LiveClass.query.order_by(
        LiveClass.start_time.desc()
    ).all()

    result = []

    for live in live_classes:

        # 👨‍🏫 Teacher info
        teacher = Teacher.query.get(live.teacher_id)

        result.append({
            "id": live.id,
            "title": f"{live.subject} - Class {live.class_id}",

            "link": live.meeting_link,
            "message": (
                f"{teacher.fullName if teacher else 'Unknown'} | "
                f"{live.start_time.strftime('%d %b %Y %I:%M %p')}"
            )
        })
    
    return jsonify({
        "success": True,
        "data": result
    }), 200
           


# =========== VIEW ALL EXAM LINK =======

@dashboard_bp.route('/exam-links', methods=['GET'])
@jwt_required()
def get_all_exams():

    claims = get_jwt()

    # 🔐 Only Admin
    if claims.get("role") != "admin":
        return jsonify({
            "error": "Admin only"
        }), 403

    # 📥 Fetch All Exams
    exams = ExamLink.query.order_by(
        ExamLink.exam_time.desc()
    ).all()

    result = []

    for e in exams:

        result.append({

            # unique id
            "id": e.id,

            # title shown on dashboard
            "title": f"{e.subject} - Class {e.class_id}",

            # exam link
            "link": e.exam_link,

            # extra info
            "message": (
                f"Exam Time: "
                f"{e.exam_time.strftime('%d %b %Y %I:%M %p')}"
            )
        })

    return jsonify({
        "success": True,
        "data": result
    }), 200

# ======== VIEW - NOTICE JST FOR CHECK WITH DUMMY ===== =

'''@dashboard_bp.route('/notices', methods=['GET'])
@jwt_required()
def admin_get_notices():

    claims = get_jwt()
    if claims.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403
    
    # 🔥 Dummy Data (Later replace with DB query)
    notices = [
        {
            "id": 1,
            "title": "Holiday Announcement",
            "message": "School will remain closed tomorrow due to heavy rain.",
            "teacher_id": 101,
            "teacher_name": "Rahul Sharma",
            "created_at": datetime(2026, 4, 20, 10, 30).strftime("%Y-%m-%d %H:%M:%S"),
            "priority": "High"
        },
        {
            "id": 2,
            "title": "Exam Notice",
            "message": "Unit test will start from next Monday.",
            "teacher_id": 102,
            "teacher_name": "Anita Verma",
            "created_at": datetime(2026, 4, 19, 14, 15).strftime("%Y-%m-%d %H:%M:%S"),
            "priority": "Medium"
        },
        {
            "id": 3,
            "title": "PTM Meeting",
            "message": "Parent-teacher meeting scheduled on Saturday.",
            "teacher_id": 103,
            "teacher_name": "Suresh Kumar",
            "created_at": datetime(2026, 4, 18, 9, 0).strftime("%Y-%m-%d %H:%M:%S"),
            "priority": "Low"
        }
    ]

    return jsonify({
        "status": "success",
        "total_notices": len(notices),
        "data": notices
    }), 200
'''


# ============= FEE ANALYTICS ================ 


@dashboard_bp.route('/analytics', methods=['GET'])
@jwt_required()
def fee_analytics():

    claims = get_jwt()

    # ADMIN ONLY
    if claims.get("role") != "admin":
        return jsonify({"error": "Admin only"}), 403

    status = request.args.get('status', '').strip().lower()
    month = request.args.get('month', '').strip()

    if status not in ['', 'paid', 'unpaid']:
        return jsonify({"error": "Invalid status"}), 400

    try:

        # =========================================
        # 1. ALL FEE RECORDS
        # =========================================

        query = db.session.query(
            FeeRecord,
            Student.FullName,
            Student.classname
        ).join(
            Student,
            Student.id == FeeRecord.student_id
        )

        if month:
            query = query.filter(
                func.lower(FeeRecord.month) == month.lower()
            )

        if status == 'paid':
            query = query.filter(
                func.lower(FeeRecord.payment_status) == 'paid'
            )

        elif status == 'unpaid':
            query = query.filter(
                func.lower(FeeRecord.payment_status).in_(
                    ['pending', 'due']
                )
            )

        records = query.order_by(
            FeeRecord.created_at.desc()
        ).all()

        table_data = []
        total_amount = 0

        for fee, student_name, classname in records:

            amount = float(
                fee.total_amount or 0
            )

            total_amount += amount

            table_data.append({

                "id": fee.id,
                "student_id": fee.student_id,
                "student_name": student_name,
                "class": classname,
                "month": fee.month,
                "amount": amount,
                "status": fee.payment_status,
                "payment_date": (
                    fee.payment_date.strftime("%d-%m-%Y")
                    if fee.payment_date else "-"
                ),
                "approval_status": fee.approval_status

            })

        # =========================================
        # 2. MONTHLY SUMMARY
        # =========================================

        summary_query = db.session.query(

            FeeRecord.month,

            func.sum(
                FeeRecord.total_amount
            ).label('total_amount'),

            func.sum(
                case(
                    (
                        func.lower(FeeRecord.payment_status) == 'paid',
                        FeeRecord.total_amount
                    ),
                    else_=0
                )
            ).label('paid_amount'),

            func.sum(
                case(
                    (
                        func.lower(FeeRecord.payment_status).in_(
                            ['pending', 'due']
                        ),
                        FeeRecord.total_amount
                    ),
                    else_=0
                )
            ).label('unpaid_amount'),

            func.count(FeeRecord.id).label('total_students'),

            func.sum(
                case(
                    (
                        func.lower(FeeRecord.payment_status) == 'paid',
                        1
                    ),
                    else_=0
                )
            ).label('paid_count'),

            func.sum(
                case(
                    (
                        func.lower(FeeRecord.payment_status).in_(
                            ['pending', 'due']
                        ),
                        1
                    ),
                    else_=0
                )
            ).label('unpaid_count')

        ).group_by(
            FeeRecord.month
        )

        summary_records = summary_query.all()

        monthly_summary = []

        for row in summary_records:

            monthly_summary.append({

                "month": row.month,

                "total_amount": float(
                    row.total_amount or 0
                ),

                "paid_amount": float(
                    row.paid_amount or 0
                ),

                "unpaid_amount": float(
                    row.unpaid_amount or 0
                ),

                "total_students": int(
                    row.total_students or 0
                ),

                "paid_count": int(
                    row.paid_count or 0
                ),

                "unpaid_count": int(
                    row.unpaid_count or 0
                )

            })

        # =========================================
        # 3. MONTH DETAILS
        # =========================================

        paid_students = []
        unpaid_students = []

        if month:

            # All students with their selected month fee record
            month_records = db.session.query(
                Student,
                FeeRecord
            ).outerjoin(
                FeeRecord,
                and_(
                    FeeRecord.student_id == Student.id,
                    func.lower(FeeRecord.month) == month.lower()
                )
            ).all()

            for student, fee in month_records:

                # Fee amount
                if fee:

                    amount = float(
                        fee.total_amount
                        or (
                            (fee.school_fee or 0)
                            + (fee.sports_fee or 0)
                            + (fee.other_fee or 0)
                        )
                        or 1700
                    )

                    payment_status = (
                        fee.payment_status or 'Pending'
                    ).lower()

                else:

                    # No payment record = unpaid
                    amount = 1700
                    payment_status = 'pending'

                student_data = {

                    "student_id": student.id,
                    "student_name": student.FullName,
                    "class": student.classname,
                    "amount": amount,
                    "month": month

                }

                # PAID
                if payment_status == 'paid':

                    student_data["status"] = "Paid"

                    student_data["payment_date"] = (
                        fee.payment_date.strftime("%d-%m-%Y")
                        if fee and fee.payment_date else "-"
                    )

                    paid_students.append(student_data)

                # UNPAID
                else:

                    student_data["status"] = "Unpaid"

                    unpaid_students.append(student_data)

        # =========================================
        # 4. FINAL RESPONSE
        # =========================================

        return jsonify({

            "success": True,

            "selected_month": month,
            "selected_status": status,

            "table_data": table_data,

            "total_amount": total_amount,

            "monthly_summary": monthly_summary,

            "month_detail": {

                "paid_students": paid_students,

                "unpaid_students": unpaid_students,

                "paid_count": len(paid_students),

                "unpaid_count": len(unpaid_students),

                "total_students": (
                    len(paid_students) + len(unpaid_students)
                )

            }

        }), 200

    except Exception as e:

        db.session.rollback()

        print("FEE ANALYTICS ERROR:", str(e))

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500



# ========= APPROVAL API ======= 
@dashboard_bp.route('/approvals', methods=['GET'])
@jwt_required()
def get_uploaded_students():

    claims = get_jwt()

    if claims.get("role") != "admin":
        return jsonify({
            "error": "Admin only"
        }), 403

    # =====================================================
    # FETCH PENDING APPROVALS
    # =====================================================

    records = db.session.query(
        FeeRecord,
        Student
    ).join(
        Student,
        Student.id == FeeRecord.student_id
    ).filter(
        FeeRecord.payment_screenshot != None,
        FeeRecord.approval_status == "Pending"
    ).order_by(
        FeeRecord.created_at.desc()
    ).all()

    data = []

    for fee, student in records:

        data.append({

            "id": fee.id,

            "student_name": student.FullName,

            "month": fee.month,

            "amount": fee.total_amount,

            "status": fee.payment_status,

            "approval_status": fee.approval_status,

            "file_url": fee.payment_screenshot
        })

    return jsonify({        
        "success": True,
        "total": len(data),
        "data": data
    }), 200

# ========= approvals ========
@dashboard_bp.route(
    '/approvals/<int:fee_id>',
    methods=['POST']
)
@jwt_required()
def handle_approval(fee_id):

    claims = get_jwt()

    if claims.get("role") != "admin":
        return jsonify({
            "error": "Admin only"
        }), 403

    data = request.get_json()

    action = data.get("action")

    fee_record = FeeRecord.query.get(fee_id)

    if not fee_record:
        return jsonify({
            "error": "Fee record not found"
        }), 404

    # =====================================================
    # ACCEPT
    # =====================================================

    if action == "accept":

        fee_record.approval_status = "Accepted"

        fee_record.payment_status = "Paid"

        fee_record.payment_date = datetime.utcnow()

    # =====================================================
    # DECLINE
    # =====================================================

    elif action == "decline":

        fee_record.approval_status = "Declined"

        fee_record.payment_status = "Unpaid"

    else:

        return jsonify({
            "error": "Invalid action"
        }), 400

    db.session.commit()

    return jsonify({

        "success": True,

        "message": f"Payment {action}ed successfully",

        "payment_status": fee_record.payment_status,

        "approval_status": fee_record.approval_status

    }), 200


# ====== view student issue ==== 

@dashboard_bp.route('/student-issues', methods=['GET'])
@jwt_required()
def get_all_issues():
    try:
        claims = get_jwt()

        if claims.get("role") != "admin":
            return jsonify({"error": "Only admin allowed"}), 403

        issues = Issue.query.order_by(Issue.created_at.desc()).all()

        data = []
        for issue in issues:
            data.append({
                "id": issue.id,
                "sender_id": issue.sender_id,
                "sender_role": issue.sender_role,
                "receiver_id": issue.receiver_id,
                "receiver_role": issue.receiver_role,
                "subject": issue.subject,
                "message": issue.message,
                "status": issue.status,
                "attachment": issue.attachment,
                "created_at": issue.created_at
            })

        return jsonify(data)

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

