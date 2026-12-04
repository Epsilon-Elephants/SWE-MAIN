"""Reusable append-only logic symbol input for Streamlit forms."""

import streamlit as st
import pandas as pd

LOGIC_SYMBOL_CATEGORIES = (
    ("Propositional Logic", (
        ("~", "Not"),
        ("&", "And"),
        ("→", "Implies"),
        ("↔", "Biconditional"),
        ("∨", "Or"),
    )),
    ("Predicate Logic", (
        ("∀", "Universal quantifier"),
        ("∃", "Existential quantifier"),
    )),
    ("Modal Logic", (
        ("◇", "Possibly (Diamond)"),
        ("□", "Necessarily (Box)"),
    )),
    ("Other", (
        ("⊢", "Therefore"),
        ("Φ", "Greek Phi"),
        ("Ψ", "Greek Psi"),
        ("⥽", "Strict Conditional (Fish Hook)"),
    )),
)

PROOF_FORMATS = {
    "Four-column": ("Line", "Assumptions", "Justification", "Formula"),
    "Three-column": ("Line", "Formula", "Justification"),
    "Two-column": ("Formula","Justification"),
}

DEFAULT_PROOF_FORMAT = "Four-column"
PROOF_TABLE_HEADERS = PROOF_FORMATS[DEFAULT_PROOF_FORMAT]
PROOF_LINE_COLUMN = "Line"
PROOF_TABLE_ROWS = 3
_PROOF_COLUMN_WIDTHS = {
    "Line": "small",
    "Assumptions": "small",
    "Formula": "large",
    "Justification": "medium",
}

def append_logic_symbol(content: str, symbol: str) -> str:
    """Append a selected symbol without changing the user's existing text."""
    return f"{content}{symbol}"

def proof_table_frame(
    rows: int = PROOF_TABLE_ROWS,
    headers: tuple[str, ...] = PROOF_TABLE_HEADERS,
) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                header: str(number) if header == PROOF_LINE_COLUMN else ""
                for header in headers
            }
            for number in range(1, rows + 1)
        ],
        columns=list(headers),
    )
def normalize_proof_lines(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()

    if PROOF_LINE_COLUMN in frame.columns:
        frame[PROOF_LINE_COLUMN] = [
            str(number) for number in range(1, len(frame) + 1)
        ]
    return frame

def apply_proof_edits(frame: pd.DataFrame, edits: dict | None) -> pd.DataFrame:
    frame = frame.copy()
    edits = edits or {}

    for row, changes in (edits.get("edited_rows") or {}).items():
        for column, value in changes.items():
            frame.iat[int(row), frame.columns.get_loc(column)] = (
                "" if value is None else str(value)
            )

    deleted = [int(row) for row in (edits.get("deleted_rows") or [])]
    if deleted:
        frame = frame.drop(frame.index[deleted]).reset_index(drop=True)

    added = edits.get("added_rows") or []
    if added:
        new_rows = [
            {
                column: "" if row.get(column) is None else str(row.get(column))
                for column in frame.columns
            }
            for row in added
        ]
        frame = pd.concat(
            [frame, pd.DataFrame(new_rows, columns=frame.columns)],
            ignore_index=True,
        )

    return normalize_proof_lines(frame)

def insert_symbol_in_cell(
    frame: pd.DataFrame, row: int, column: str, symbol: str,
) -> pd.DataFrame:
    frame = frame.copy()

    if frame.empty or column not in frame.columns:
        return frame

    row = max(0, min(row, len(frame) - 1))
    column_index = frame.columns.get_loc(column)
    current = frame.iat[row, column_index]

    frame.iat[row, column_index] = (
        f"{'' if pd.isna(current) else str(current)}{symbol}"
    )

    return frame

def proof_table_markdown(frame: pd.DataFrame) -> str:
    headers = list(frame.columns)

    rows = [
        [str(cell).replace("\n", " ").replace("|", "\\|") for cell in row]
        for row in frame.fillna("").astype(str).values.tolist()
    ]

    has_content = any(
        cell.strip()
        for row in rows
        for header, cell in zip(headers, row)
        if header != PROOF_LINE_COLUMN
    )

    if not has_content:
        return ""

    widths = [
        max([len(header)] + [len(row[index]) for row in rows])
        for index, header in enumerate(headers)
    ]

    def line(cells):
        return "| " + " | ".join(
            cell.ljust(width) for cell, width in zip(cells, widths)
        ) + " |"

    return "\n".join(
        [
            line(headers),
            "|" + "|".join("-" * (width + 2) for width in widths) + "|",
        ]
        + [line(row) for row in rows]
    )

def logic_symbol_editor(
    label: str,
    key: str,
    initial_content: str = "",
    *,
    height: int = 160,
    help: str | None = None,
    placeholder: str | None = None,
) -> str:
    """Render a text area and a categorized symbol popover in a Streamlit form.

    A symbol button submits the current form values, stores the selected symbol,
    and reruns the page. On the next run, the symbol is appended before the text
    area is created. This keeps ordinary typing intact and avoids custom
    JavaScript or cursor-position handling.
    """
    pending_key = f"{key}__pending_logic_symbol"
    pending_cell_key = f"{key}__pending_table_symbol"
    pending_proof_key = f"{key}__pending_proof_table"
    base_key = f"{key}__proof_base"
    version_key = f"{key}__proof_version"
    format_key = f"{key}__proof_format"

    def editor_key() -> str:
        return f"{key}__proof_editor_{st.session_state.get(version_key, 0)}"

    def current_frame():
        base = st.session_state.get(base_key)
        if base is None:
            return None
        return apply_proof_edits(base, st.session_state.get(editor_key()))
    
    pending_symbol = st.session_state.pop(pending_key, None)
    if pending_symbol is not None:
        current_content = st.session_state.get(key, initial_content)
        st.session_state[key] = append_logic_symbol(current_content, pending_symbol)
    pending_cell = st.session_state.pop(pending_cell_key, None)

    if pending_cell is not None:
        frame = current_frame()
        if frame is not None:
            row, column, symbol = pending_cell
            st.session_state[base_key] = insert_symbol_in_cell(
                frame, row, column, symbol
            )
            st.session_state[version_key] = (
                st.session_state.get(version_key, 0) + 1
            )
    pending_proof = st.session_state.pop(pending_proof_key, None)

    if (
        isinstance(pending_proof, tuple)
        and pending_proof[0] == "add"
        and base_key not in st.session_state
    ):
        selected_format = pending_proof[1]
        headers = PROOF_FORMATS[selected_format]
        st.session_state[format_key] = selected_format
        st.session_state[base_key] = proof_table_frame(headers=headers)
        st.session_state[version_key] = (
            st.session_state.get(version_key, 0) + 1
        )

    elif pending_proof == "remove":
        st.session_state.pop(base_key, None)
        st.session_state.pop(format_key, None)

    has_table = base_key in st.session_state

    if key in st.session_state:
        value = st.text_area(
            label, key=key, height=height, help=help, placeholder=placeholder,
        )
    else:
        value = st.text_area(
            label, value=initial_content, key=key, height=height, help=help,
            placeholder=placeholder,
        )
        
    symbols_column, format_column, button_column = st.columns([1, 3, 2])

    with symbols_column.popover(
        "Logic symbols",
        icon=":material/functions:",
        key=f"{key}__logic_symbols",
    ):
        target = "Answer text"

        active_headers = (
            tuple(st.session_state[base_key].columns)
            if has_table else PROOF_TABLE_HEADERS
        )

        default_symbol_column = (
            "Formula" if "Formula" in active_headers else active_headers[-1]
        )

        cell_row, cell_column = 1, default_symbol_column

        if has_table:
            st.caption("Choose where the symbol goes, then select a symbol.")

            target = st.radio(
                "Insert into",
                ["Answer text", "Proof table"],
                horizontal=True,
                key=f"{key}__symbol_target",
            )

            row_column, header_column = st.columns(2)

            cell_row = row_column.number_input(
                "Table row",
                min_value=1,
                step=1,
                key=f"{key}__symbol_row",
            )

            cell_column = header_column.selectbox(
                "Table column",
                active_headers,
                index=active_headers.index(default_symbol_column),
                key=f"{key}__symbol_column",
            )

        else:
            st.caption("Select a symbol to append it to the end of this field.")

        tabs = st.tabs([category for category, _ in LOGIC_SYMBOL_CATEGORIES])
        symbol_index = 0

        for tab, (_, symbols) in zip(tabs, LOGIC_SYMBOL_CATEGORIES):
            with tab:
                columns = st.columns(len(symbols))

                for column, (symbol, description) in zip(columns, symbols):
                    if column.form_submit_button(
                        symbol,
                        key=f"{key}__logic_symbol_{symbol_index}",
                        help=description,
                    ):
                        if has_table and target == "Proof table":
                            st.session_state[pending_cell_key] = (
                                int(cell_row) - 1,
                                cell_column,
                                symbol,
                            )
                        else:
                            st.session_state[pending_key] = symbol

                        st.rerun()

                    symbol_index += 1
    if has_table:
        if button_column.form_submit_button(
            "Remove table",
            icon=":material/delete:",
            key=f"{key}__proof_table_remove",
            help="Remove the proof table from this answer.",
        ):
            st.session_state[pending_proof_key] = "remove"
            st.rerun()

    else:
        selected_format = format_column.selectbox(
            "Proof format",
            options=list(PROOF_FORMATS.keys()),
            key=format_key,
            label_visibility="collapsed",
        )

        if button_column.form_submit_button(
            "Add proof table",
            icon=":material/table_chart:",
            key=f"{key}__proof_table",
            help="Add an editable proof grid using the selected layout.",
        ):
            st.session_state[pending_proof_key] = ("add", selected_format)
            st.rerun()
                            
    if not has_table:
        return value

    active_format = st.session_state.get(format_key, DEFAULT_PROOF_FORMAT)

    edited = st.data_editor(
        st.session_state[base_key],
        key=editor_key(),
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        column_config={
            header: st.column_config.TextColumn(
                header,
                width=_PROOF_COLUMN_WIDTHS.get(header, "medium"),
            )
            for header in st.session_state[base_key].columns
        },
    )

    edited = normalize_proof_lines(edited)
    table_text = proof_table_markdown(edited)

    if not table_text:
        return value

    return f"{value}\n\n{table_text}" if value.strip() else table_text
