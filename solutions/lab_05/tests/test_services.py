import pytest

from course_tracker.exceptions import NotFoundError, ValidationError
from course_tracker.services import CourseService


def _prepare_sample_service() -> CourseService:
    service = CourseService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_student("s002", "Борис Волков", "P3120")
    service.add_lab("lab_01", "Базовые типы", max_score=100, tags=["python", "types"])
    service.add_lab("lab_02", "Память и объекты", max_score=100, tags=["memory", "python"])
    return service


def test_multiple_attempts_and_best_score():
    service = _prepare_sample_service()
    first = service.submit("s001", "lab_01", 72.0, "первая попытка")
    second = service.submit("s001", "lab_01", 91.5, "исправлено")

    assert first.attempt == 1
    assert second.attempt == 2
    assert service.course.best_score("s001", "lab_01") == pytest.approx(91.5)


def test_student_average_score():
    service = _prepare_sample_service()
    service.submit("s001", "lab_01", 70.0)
    service.submit("s001", "lab_01", 85.0)
    service.submit("s001", "lab_02", 95.0)

    assert service.course.student_average_score("s001") == pytest.approx((70.0 + 85.0 + 95.0) / 3)


def test_missing_labs_list():
    service = _prepare_sample_service()
    service.submit("s001", "lab_01", 88.0)

    missing = service.course.missing_labs("s001")
    assert [lab.laboratory_id for lab in missing] == ["lab_02"]


def test_top_students_and_tied_leaders():
    service = _prepare_sample_service()
    service.add_student("s003", "Дарья Орлова", "P3121")

    service.submit("s001", "lab_01", 90.0)
    service.submit("s003", "lab_01", 90.0)
    service.submit("s002", "lab_01", 75.0)

    top = service.top_students(limit=3)
    leaders = service.leaders()

    assert [st.student_id for st, _ in top] == ["s001", "s003", "s002"]
    assert [st.student_id for st, _ in leaders] == ["s001", "s003"]


def test_history_view_supports_repeated_and_independent_iteration():
    service = _prepare_sample_service()
    service.submit("s001", "lab_01", 70.0)
    service.submit("s001", "lab_02", 90.0)

    view = service.history("s001")
    it1 = iter(view)
    it2 = iter(view)

    assert next(it1).score == pytest.approx(70.0)
    assert next(it2).score == pytest.approx(70.0)
    assert next(it1).score == pytest.approx(90.0)
    assert [s.laboratory_id for s in view] == ["lab_01", "lab_02"]
    assert [s.laboratory_id for s in view] == ["lab_01", "lab_02"]


def test_transaction_rolls_back_on_error_and_snapshot_is_independent():
    service = _prepare_sample_service()
    service.create_snapshot()

    with pytest.raises(ValidationError):
        with service.transaction():
            service.add_student("s099", "Временный Студент", "P3120")
            service.submit("s099", "lab_01", 250.0)

    assert "s099" not in service.course

    service.add_student("s004", "Илья Соколов", "P3121")
    assert "s004" in service.course

    service.undo()
    assert "s004" not in service.course

    service.add_student("s005", "Мария Ким", "P3121")
    service.restore_snapshot()
    assert "s005" not in service.course


def test_search_and_deactivation():
    service = _prepare_sample_service()
    service.submit("s001", "lab_01", 80.0)
    service.deactivate_student("s001")

    assert service.get_student("s001").is_active is False
    assert len(service.course.student_submissions("s001")) == 1
    assert [s.student_id for s in service.search_students("СМИР")] == ["s001"]
    assert [lab.laboratory_id for lab in service.search_labs("MEMORY")] == ["lab_02"]

    with pytest.raises(NotFoundError):
        service.get_student("unknown")
