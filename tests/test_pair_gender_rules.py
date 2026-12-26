"""S-38, абз. 7–11: напарник того же пола; член семьи другого пола — только
в «Начинайте разговор» и «Объясняйте свои взгляды», но не в «Развивайте
интерес» и «Подготавливайте учеников»."""

from datetime import date

import pytest

from core.assignment_rules import pair_problem
from core.leader_dashboard import build_todos
from core.models import Setting, Week
from tests.test_assignment_rules import (  # noqa: F401 — фикстуры
    _create_assignment,
    p_service,
    s_service,
    test_db,
)

HUSBAND = {"id": 1, "gender": "male", "family_group_id": None}
WIFE = {"id": 2, "gender": "female", "family_group_id": 1}
STRANGER = {"id": 3, "gender": "male", "family_group_id": None}
SISTER = {"id": 4, "gender": "female", "family_group_id": None}


@pytest.mark.parametrize(
    "main, assistant, text, ok",
    [
        (WIFE, SISTER, "Развивайте интерес", True),
        (WIFE, HUSBAND, "Начинайте разговор", True),
        (WIFE, HUSBAND, "Объясняйте свои взгляды", True),
        (WIFE, HUSBAND, "Развивайте интерес", False),
        (HUSBAND, WIFE, "Подготавливайте учеников", False),
        (WIFE, STRANGER, "Начинайте разговор", False),
        (WIFE, None, "Развивайте интерес", True),
    ],
)
def test_pair_problem(main, assistant, text, ok):
    assert (pair_problem(main, assistant, text) is None) is ok


def _family_week(test_db, p_service, text, with_sister):
    with test_db.get_session() as session:
        session.add(Setting(key="min_assignment_gap", value="0"))
        session.commit()
    husband = p_service.add_participant("Муж", "male", "publisher", ["assistant"])
    wife = p_service.add_participant(
        "Жена", "female", "publisher", ["ministry_item"], family_id=husband
    )
    sister = (
        p_service.add_participant("Сестра", "female", "publisher", ["assistant"])
        if with_sister
        else None
    )
    with test_db.get_session() as session:
        w = Week(week_title="Неделя", start_date=date(2024, 3, 4))
        session.add(w)
        session.flush()
        _create_assignment(session, w.id, "5", text, "student", "ministry", "1")
        session.commit()
        return w.id, wife, husband, sister


@pytest.mark.parametrize("text", ["Развивайте интерес", "Подготавливайте учеников"])
def test_auto_assign_never_pairs_spouses_where_same_gender_only(
    s_service, p_service, test_db, text
):
    week_id, wife, husband, sister = _family_week(test_db, p_service, text, with_sister=True)
    assert s_service.auto_assign_week(week_id)["success"]
    a = s_service.get_week_data(week_id)["assignments"][0]
    assert a["participant_id"] == wife
    assert a["assistant_id"] == sister


def test_auto_assign_leaves_assistant_empty_rather_than_spouse(s_service, p_service, test_db):
    week_id, wife, husband, _ = _family_week(
        test_db, p_service, "Развивайте интерес", with_sister=False
    )
    s_service.auto_assign_week(week_id)
    a = s_service.get_week_data(week_id)["assignments"][0]
    assert a["assistant_id"] != husband


def test_unsuitable_pairs_finds_old_spouse_pairs(s_service, p_service, test_db):
    from core.models import Assignment

    husband = p_service.add_participant("Муж", "male", "publisher", ["assistant"])
    wife = p_service.add_participant(
        "Жена", "female", "publisher", ["ministry_item"], family_id=husband
    )
    with test_db.get_session() as session:
        old = Week(week_title="Прошлая", start_date=date(2027, 1, 4))
        new = Week(week_title="Будущая", start_date=date(2027, 1, 11))
        congress = Week(
            week_title="Конгресс", start_date=date(2027, 1, 18), special_event="circuit_assembly"
        )
        session.add_all([old, new, congress])
        session.flush()
        for week, text, status in (
            (old, "Развивайте интерес", "assigned"),
            (new, "Развивайте интерес", "assigned"),
            (new, "Начинайте разговор", "assigned"),
            (new, "Подготавливайте учеников", "disabled"),
            (congress, "Развивайте интерес", "assigned"),
        ):
            session.add(
                Assignment(
                    week_id=week.id,
                    assignment_text=text,
                    assignment_type="student",
                    section="ministry",
                    section_position="1",
                    participant_id=wife,
                    assistant_id=husband,
                    status=status,
                )
            )
        session.commit()
        new_id = new.id

    found = s_service.unsuitable_pairs(date(2027, 1, 11))
    assert [(p["week_id"], p["text"], p["main"], p["assistant"]) for p in found] == [
        (new_id, "Развивайте интерес", "Жена", "Муж")
    ]


def test_dashboard_lists_bad_pairs_first():
    bad = [
        {"week_id": 7, "start_date": date(2027, 1, 11)},
        {"week_id": 8, "start_date": date(2027, 1, 18)},
    ]
    board = {"columns": [], "cells": []}
    todos = build_todos(board, date(2026, 12, 10), None, bad_pairs=bad)
    assert todos[0]["kind"] == "bad_pair"
    assert todos[0]["week_ids"] == [7, 8]
    assert "11.01, 18.01" in todos[0]["text"]
    assert build_todos(board, date(2026, 12, 10), None) == []
