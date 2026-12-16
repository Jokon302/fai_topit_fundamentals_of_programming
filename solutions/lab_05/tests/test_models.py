import pytest

from course_tracker.exceptions import DuplicateError, ValidationError
from course_tracker.models import Course, LaboratoryWork, Student, Submission


def test_student_is_created():
    student = Student("s001", "Анна Смирнова", "P3120")

    assert student.student_id == "s001"
    assert student.full_name == "Анна Смирнова"
    assert student.group == "P3120"
    assert student.is_active is True


@pytest.mark.parametrize(
    "student_id, full_name, group",
    [
        ("", "Анна Смирнова", "P3120"),
        ("s 001", "Анна Смирнова", "P3120"),
        ("s001", "   ", "P3120"),
        ("s001", "Анна Смирнова", ""),
    ],
)
def test_student_rejects_invalid_fields(student_id, full_name, group):
    with pytest.raises(ValidationError):
        Student(student_id, full_name, group)


def test_course_rejects_duplicate_student_id():
    course = Course()
    course.add_student(Student("s001", "Анна Смирнова", "P3120"))

    with pytest.raises(DuplicateError):
        course.add_student(Student("s001", "Другой Студент", "P3121"))


def test_laboratory_work_is_created_with_normalized_tags():
    lab = LaboratoryWork(
        laboratory_id="lab_01",
        title="Базовые типы",
        description="Типы и операции",
        max_score=100,
        tags={"Python", " types ", "python", ""},
    )

    assert lab.laboratory_id == "lab_01"
    assert lab.title == "Базовые типы"
    assert lab.max_score == 100.0
    assert lab.tags == frozenset({"python", "types"})


def test_submission_rejects_too_large_score():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=101,
        )


def test_submission_rejects_negative_score():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=-0.5,
        )


def test_course_special_methods():
    course = Course("Основы программирования")
    course.add_student(Student("s001", "Анна Смирнова", "P3120"))
    course.add_student(Student("s002", "Борис Волков", "P3120"))

    assert len(course) == 2
    assert "s001" in course
    assert "s999" not in course
    assert [st.student_id for st in course] == ["s001", "s002"]
