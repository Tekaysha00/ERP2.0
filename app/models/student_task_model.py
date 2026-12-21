
from app.extensions import db
from datetime import datetime


class StudentTaskCompletion(db.Model):
    __tablename__ = "student_task_completions"

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id"),
        nullable=False
    )

    task_id = db.Column(
        db.Integer,
        db.ForeignKey("staff_tasks.id"),
        nullable=False
    )

    task_date = db.Column(
        db.Date,
        nullable=False
    )

    is_completed = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    completed_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.UniqueConstraint(
            "student_id",
            "task_id",
            "task_date",
            name="unique_student_task_date"
        ),
    )
