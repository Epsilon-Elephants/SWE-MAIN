from streamlit.testing.v1 import AppTest

from components.read_aloud import spoken_text


def test_logic_symbols_are_spoken_as_words():
    assert spoken_text("∀x (P(x) → ~Q(x))") == "for all x (P(x) implies not Q(x))"
    assert spoken_text("P <-> Q & R ∨ S") == "P if and only if Q and R or S"
    assert spoken_text("□P ⊢ ◇P") == "necessarily P therefore possibly P"


def test_latex_and_markdown_are_cleaned():
    assert spoken_text(r"**Prove** $p \to \neg q$") == "Prove p implies not q"
    assert spoken_text("## Title\n\nSee [notes](http://x.test).") == "Title\nSee notes."


def test_empty_content_has_nothing_to_say():
    assert spoken_text("") == ""
    assert spoken_text(None) == ""


def test_button_renders_inside_a_form():
    app = AppTest.from_string('''
import streamlit as st
from components.read_aloud import read_aloud_button
with st.form("f"):
    read_aloud_button("P → Q", "Question 1", key="one")
    read_aloud_button("", "Question 2", key="two")
    st.form_submit_button("Go")
''').run()
    assert not app.exception
