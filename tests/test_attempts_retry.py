from streamlit.testing.v1 import AppTest


def test_failed_grading_can_show_attempts_without_a_duplicate_button():
    app = AppTest.from_string('''
from homework.results import grading_action
submission = {"_id": "abc", "grading_status": "failed"}
grading_action(submission, "student")
grading_action(submission, "student", key_prefix="dialog_grade")
''').run()
    assert not app.exception
    assert [button.label for button in app.button] == ["Retry grading", "Retry grading"]
