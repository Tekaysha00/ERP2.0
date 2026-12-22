
from datetime import datetime
from app.extensions import db


class StudentBehaviorMark(db.Model):
    __tablename__ = "student_behavior_marks"

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id"),
        nullable=False,
        index=True
    )

    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("teachers.id"),
        nullable=False
    )

    classname = db.Column(
        db.String(100),
        nullable=False
    )

    remarks = db.Column(
        db.Text,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    def to_dict(self):
        return {
            "id": self.id,
            "student_id": self.student_id,
            "teacher_id": self.teacher_id,
            "classname": self.classname,
            "remarks": self.remarks,
            "created_at": (
                self.created_at.isoformat()
                if self.created_at else None
            )
        }
