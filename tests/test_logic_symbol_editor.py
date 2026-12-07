import json
import unittest
from unittest.mock import patch

from bson import ObjectId
from streamlit.testing.v1 import AppTest
from problem_dialog import open_problems

from components.logic_symbol_editor import (
    LOGIC_SYMBOL_CATEGORIES,
    PROOF_FORMATS,
    append_logic_symbol,
    insert_logic_symbol,
    proof_table_frame,
    normalize_proof_lines,
    apply_proof_edits,
    insert_symbol_in_cell,
    proof_table_markdown,
)


class LogicSymbolEditorTest(unittest.TestCase):
    def test_append_preserves_existing_content(self):
        self.assertEqual(append_logic_symbol("P → Q", "∧"), "P → Q∧")

    def test_insert_uses_cursor_or_replaces_selection(self):
        self.assertEqual(insert_logic_symbol("P Q", "→", 2), "P →Q")
        self.assertEqual(insert_logic_symbol("P and Q", "&", 2, 5), "P & Q")

    def test_categories_match_course_symbol_list(self):
        self.assertEqual(LOGIC_SYMBOL_CATEGORIES, (
            ("Propositional Logic", (
                ("~", "Not"), ("&", "And"), ("→", "Implies"),
                ("↔", "Biconditional"), ("∨", "Or"),
            )),
            ("Predicate Logic", (
                ("∀", "Universal quantifier"), ("∃", "Existential quantifier"),
            )),
            ("Modal Logic", (
                ("◇", "Possibly (Diamond)"), ("□", "Necessarily (Box)"),
            )),
            ("Other", (
                ("⊢", "Therefore"), ("Φ", "Greek Phi"), ("Ψ", "Greek Psi"), ("⥽", "Strict Conditional (Fish Hook)"),
            )),
        ))

    def test_workspace_renders_one_panel_for_multiple_text_fields(self):
        app = AppTest.from_string('''
import streamlit as st
from components.logic_symbol_editor import logic_symbol_editor, logic_symbol_workspace

with st.form("logic_editor_test"):
    with logic_symbol_workspace("logic_editor_test"):
        logic_symbol_editor("Problem", "logic_problem", "P")
        logic_symbol_editor("Reference answer", "logic_reference", "Q")
        st.form_submit_button("Save")
''')

        app.run()
        self.assertFalse(app.exception)
        panels = app.get("bidi_component")
        self.assertEqual(len(panels), 1)
        panel_data = json.loads(panels[0].proto.json)
        self.assertEqual(panel_data["targets"], [
            {"key": "logic_problem", "label": "Problem"},
            {"key": "logic_reference", "label": "Reference answer"},
        ])
        self.assertIn("selectionStart", panels[0].proto.js_content)
        self.assertIn("setSelectionRange", panels[0].proto.js_content)

    def test_professor_fields_and_problems_remain_independent(self):
        app = AppTest.from_string('''
import streamlit as st
from components.problem_editor import grading_fields, problem_editor
from components.logic_symbol_editor import logic_symbol_workspace

with st.form("problem_one"):
    with logic_symbol_workspace("problem_one"):
        first = problem_editor("Problem 1", "problem_one_content", "First")
        grading_fields(first, key_prefix="problem_one")
        st.form_submit_button("Save first")

with st.form("problem_two"):
    with logic_symbol_workspace("problem_two"):
        second = problem_editor("Problem 2", "problem_two_content", "Second")
        grading_fields(second, key_prefix="problem_two")
        st.form_submit_button("Save second")
''')

        app.run()
        self.assertFalse(app.exception)
        app.text_area(key="problem_one_reference_answer").set_value("Reference one")
        next(
            button for button in app.button if button.label == "Save first"
        ).click().run()

        app.text_area(key="problem_two_reference_answer").set_value("Reference two")
        next(
            button for button in app.button if button.label == "Save second"
        ).click().run()

        self.assertFalse(app.exception)
        self.assertEqual(
            app.text_area(key="problem_one_reference_answer").value,
            "Reference one",
        )
        self.assertEqual(
            app.text_area(key="problem_two_reference_answer").value,
            "Reference two",
        )
        self.assertEqual(app.text_area(key="problem_one_content").value, "First")
        self.assertEqual(app.text_area(key="problem_two_content").value, "Second")
        self.assertEqual(len(app.get("bidi_component")), 2)

    def test_student_answer_uses_logic_symbol_editor(self):
        user_id, assignment_id, class_id = map(str, (ObjectId(), ObjectId(), ObjectId()))
        answer_key = f"homework_answer_{user_id}_{assignment_id}_first_0"
        assignment = {
            "_id": ObjectId(assignment_id),
            "class_id": ObjectId(class_id),
            "title": "Logic homework",
            "description": "",
            "posted": None,
            "due_date": None,
            "problems": [{
                "problem_id": "first",
                "content": "Translate the statement.",
                "points": 1,
                "topic": "Logic",
            }],
        }
        app = AppTest.from_string('''
from homework.views import show_homework_assignment
show_homework_assignment()
''')
        app.session_state.user = {"id": user_id, "permissions": "student"}
        app.session_state.homework_assignment_id = assignment_id

        with patch(
            "homework.views.get_homework_for_student", return_value=assignment,
        ), patch(
            "homework.views.db.read_one", return_value={"name": "Logic"},
        ), patch(
            "homework.views.list_submissions_for_student", return_value=[],
        ), patch("homework.views.record_visit"):
            app.run()
            self.assertFalse(app.exception)
            panels = [
                component for component in app.get("bidi_component")
                if component.proto.component_name == "swe_logic_symbol_panel"
            ]

        self.assertFalse(app.exception)
        self.assertEqual(len(panels), 1)
        panel_data = json.loads(panels[0].proto.json)
        self.assertEqual(panel_data["targets"][0]["key"], answer_key)

    def test_new_problem_registers_all_fields_with_one_panel(self):
        professor_id, assignment_id = str(ObjectId()), str(ObjectId())
        content_key = f"new_content_{assignment_id}"
        assignment = {
            "_id": ObjectId(assignment_id),
            "professor_id": professor_id,
            "title": "Logic homework",
            "status": "draft",
            "problems": [{"problem_id": "first", "content": "Existing problem"}],
        }
        app = AppTest.from_string(f'''
from pages.assignment_editor import show_assignment_editor
show_assignment_editor("{assignment_id}", "{professor_id}")
''')

        with patch(
            "pages.assignment_editor.get_assignment", return_value=assignment,
        ), patch(
            "pages.assignment_editor.list_submissions_for_assignment", return_value=[],
        ):
            app.run()
            self.assertFalse(app.exception)
            open_problems(app, assignment_id)
            app.selectbox(key=f"selected_problem_{assignment_id}").set_value("new").run()
            app.text_area(key=content_key).set_value("New problem")
            panels = app.get("bidi_component")

        self.assertFalse(app.exception)
        self.assertEqual(app.text_area(key=content_key).value, "New problem")
        self.assertEqual(len(panels), 1)
        panel_data = json.loads(panels[0].proto.json)
        self.assertEqual(
            [target["key"] for target in panel_data["targets"]],
            [
                content_key,
                f"new_problem_{assignment_id}_reference_answer",
                f"new_problem_{assignment_id}_grading_guidance",
            ],
        )

    def test_proof_table_keeps_its_symbol_insertion_control(self):
        app = AppTest.from_string('''
import streamlit as st
from components.logic_symbol_editor import logic_symbol_editor, logic_symbol_workspace

with st.form("proof"):
    with logic_symbol_workspace("proof"):
        logic_symbol_editor("Answer", "proof_answer", "P")
        st.form_submit_button("Save")
''').run()

        app.button(key="proof_answer__proof_table").click().run()
        self.assertFalse(app.exception)
        app.selectbox(key="proof_answer__table_symbol").select("→")
        app.button(key="proof_answer__insert_table_symbol").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(
            app.session_state["proof_answer__proof_base"].loc[0, "Formula"],
            "→",
        )

    def test_four_column_proof_table_has_correct_headers(self):
        frame = proof_table_frame(
            headers=PROOF_FORMATS["Four-column"]
        )

        self.assertEqual(
            list(frame.columns),
            ["Line", "Assumptions", "Justification", "Formula"],
        )
        self.assertEqual(len(frame),3)

    def test_two_column_proof_table_has_no_line_numbers(self):
        frame = proof_table_frame(
            headers=PROOF_FORMATS["Two-column"]
        )

        self.assertEqual(
            list(frame.columns),
            ["Formula", "Justification"],
        )

    def test_normalize_proof_lines(self):
        frame = proof_table_frame()

        frame.loc[0, "Line"] = "10"
        frame.loc[1, "Line"] = "20"
        frame.loc[2, "Line"] = "30"

        result = normalize_proof_lines(frame)

        self.assertEqual(
            result["Line"].tolist(),
            ["1", "2", "3"],
        )

    def test_insert_symbol_in_proof_cell(self):
        frame = proof_table_frame()

        frame.loc[0, "Formula"] = "P"

        result = insert_symbol_in_cell(
            frame, 0, "Formula", "→",
        )

        self.assertEqual(result.loc[0, "Formula"], "P→")

    def test_apply_proof_edits(self):
        frame = proof_table_frame()

        edits = {
            "edited_rows": {
                0: {"Formula": "P"},
            },
            "added_rows": [
                {
                    "Line": "",
                    "Assumptions": "",
                    "Justification": "",
                    "Formula": "Q",
                }
            ],
            "deleted_rows": [],
        }

        result = apply_proof_edits(frame, edits)

        self.assertEqual(len(result), 4)
        self.assertEqual(result.loc[0, "Formula"], "P")
        self.assertEqual(result.loc[3, "Formula"], "Q")
        self.assertEqual(
            result["Line"].tolist(),
            ["1", "2", "3", "4"],
        )

    def test_proof_table_markdown(self):
        frame = proof_table_frame()

        frame.loc[0, "Formula"] = "P → Q"
        frame.loc[0, "Justification"] = "Premise"

        result = proof_table_markdown(frame)

        self.assertIn("| Line", result)
        self.assertIn("P → Q", result)
        self.assertIn("Premise", result)

    def test_empty_proof_table_returns_empty_string(self):
        frame = proof_table_frame()

        self.assertEqual(proof_table_markdown(frame), "")

if __name__ == "__main__":
    unittest.main()
