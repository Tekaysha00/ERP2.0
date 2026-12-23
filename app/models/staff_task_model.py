
from datetime import datetime, date
from app.extensions import db


class StaffTask(db.Model):
    __tablename__ = "staff_tasks"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    classname = db.Column(
        db.String(100),
        nullable=False
    )

    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("teachers.id"),
        nullable=False
    )

    header = db.Column(
        db.String(200),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    task_date = db.Column(
        db.Date,
        nullable=False,
        default=date.today
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    def to_dict(self):
        return {
            "id": self.id,
            "classname": self.classname,
            "teacher_id": self.teacher_id,
            "header": self.header,
            "description": self.description,

            "task_date": (
                self.task_date.isoformat()
                if self.task_date else None
            ),

            "created_at": (
                self.created_at.isoformat()
                if self.created_at else None
            )
        }
