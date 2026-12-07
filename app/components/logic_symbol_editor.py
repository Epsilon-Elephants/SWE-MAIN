"""Logic-aware text inputs and one shared symbol palette per form."""

from contextlib import contextmanager
from contextvars import ContextVar

import pandas as pd
import streamlit as st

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

LOGIC_SYMBOL_OPTIONS = tuple(
    (symbol, description)
    for _, symbols in LOGIC_SYMBOL_CATEGORIES
    for symbol, description in symbols
)

_ACTIVE_LOGIC_TARGETS: ContextVar[list[dict[str, str]] | None] = ContextVar(
    "active_logic_targets", default=None,
)


def _logic_symbol_panel_component():
    """Register the component in the active Streamlit script context."""
    return st.components.v2.component(
        "swe_logic_symbol_panel",
        html="""
        <section class="logic-panel" data-logic-symbol-panel>
            <div class="logic-panel__heading">Logic symbols</div>
            <div class="logic-panel__target" data-target-status>
                Click a text field to begin.
            </div>
            <div class="logic-panel__tabs" data-category-tabs role="tablist"></div>
            <div class="logic-panel__symbols" data-symbols></div>
        </section>
    """,
        css="""
        :host {
            display: block;
            position: sticky;
            top: 1rem;
        }

        .logic-panel {
            border: 1px solid var(--st-border-color, #d1d5db);
            border-radius: 0.75rem;
            background: var(--st-secondary-background-color, #f8fafc);
            color: var(--st-text-color, #111827);
            font-family: var(--st-font, sans-serif);
            padding: 0.75rem;
        }

        .logic-panel__heading {
            font-weight: 650;
            margin-bottom: 0.25rem;
        }

        .logic-panel__target {
            font-size: 0.78rem;
            line-height: 1.25;
            min-height: 2em;
            opacity: 0.75;
            margin-bottom: 0.65rem;
        }

        .logic-panel__tabs {
            display: grid;
            grid-template-columns: 1fr;
            gap: 0.3rem;
            margin-bottom: 0.65rem;
        }

        .logic-panel button {
            border: 1px solid var(--st-border-color, #d1d5db);
            border-radius: 0.45rem;
            background: transparent;
            color: inherit;
            cursor: pointer;
            font: inherit;
        }

        .logic-panel button:hover:not(:disabled) {
            border-color: var(--st-primary-color, #ff4b4b);
        }

        .logic-panel button:focus-visible {
            outline: 2px solid var(--st-primary-color, #ff4b4b);
            outline-offset: 1px;
        }

        .logic-panel__tab {
            font-size: 0.72rem;
            line-height: 1.1;
            min-height: 1.8rem;
            padding: 0.3rem 0.45rem;
            text-align: left;
        }

        .logic-panel__tab[aria-selected="true"] {
            border-color: var(--st-primary-color, #ff4b4b);
            color: var(--st-primary-color, #ff4b4b);
            font-weight: 600;
        }

        .logic-panel__symbols {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(2.35rem, 1fr));
            gap: 0.4rem;
        }

        .logic-panel__symbol {
            font-size: 1.15rem;
            min-height: 2.35rem;
        }

        .logic-panel__symbol:disabled {
            cursor: not-allowed;
            opacity: 0.4;
        }
    """,
        js="""
        export default function ({ parentElement, data }) {
            const root = parentElement.querySelector("[data-logic-symbol-panel]");
            if (!root) return;

            const targets = Array.isArray(data?.targets) ? data.targets : [];
            const categories = Array.isArray(data?.categories) ? data.categories : [];
            const status = root.querySelector("[data-target-status]");
            const tabs = root.querySelector("[data-category-tabs]");
            const symbols = root.querySelector("[data-symbols]");
            const controller = new AbortController();
            const boundTextareas = new WeakSet();
            let activeTarget = null;
            let activeCategory = 0;

            function textareaFor(target) {
                const wrapper = document.getElementsByClassName(`st-key-${target.key}`)[0];
                return wrapper?.querySelector("textarea") ?? null;
            }

            function setPaletteEnabled(enabled) {
                root.querySelectorAll("[data-symbol]").forEach((button) => {
                    button.disabled = !enabled;
                });
            }

            function rememberSelection(target, textarea) {
                activeTarget = {
                    target,
                    textarea,
                    start: textarea.selectionStart ?? textarea.value.length,
                    end: textarea.selectionEnd ?? textarea.value.length,
                };
                status.textContent = `Insert into: ${target.label}`;
                setPaletteEnabled(true);
            }

            function bindTargets() {
                for (const target of targets) {
                    const textarea = textareaFor(target);
                    if (!textarea || boundTextareas.has(textarea)) continue;

                    const remember = () => rememberSelection(target, textarea);
                    for (const eventName of ["focus", "click", "keyup", "select", "input"]) {
                        textarea.addEventListener(eventName, remember, {
                            signal: controller.signal,
                        });
                    }
                    boundTextareas.add(textarea);

                    if (document.activeElement === textarea) remember();
                }
            }

            function insertSymbol(symbol) {
                if (!activeTarget || !activeTarget.textarea.isConnected) return;

                const { textarea } = activeTarget;
                const start = activeTarget.start;
                const end = activeTarget.end;
                const nextValue =
                    textarea.value.slice(0, start) + symbol + textarea.value.slice(end);
                const valueSetter = Object.getOwnPropertyDescriptor(
                    window.HTMLTextAreaElement.prototype, "value",
                )?.set;

                if (valueSetter) valueSetter.call(textarea, nextValue);
                else textarea.value = nextValue;

                textarea.dispatchEvent(new Event("input", {
                    bubbles: true,
                    composed: true,
                }));
                const nextCursor = start + symbol.length;
                textarea.focus({ preventScroll: true });
                textarea.setSelectionRange(nextCursor, nextCursor);
                rememberSelection(activeTarget.target, textarea);
            }

            function renderSymbols() {
                symbols.replaceChildren();
                const category = categories[activeCategory];
                if (!category) return;

                for (const item of category.symbols) {
                    const button = document.createElement("button");
                    button.type = "button";
                    button.className = "logic-panel__symbol";
                    button.dataset.symbol = item.symbol;
                    button.textContent = item.symbol;
                    button.title = item.description;
                    button.setAttribute("aria-label", `${item.description}: ${item.symbol}`);
                    button.disabled = !activeTarget;
                    button.addEventListener("pointerdown", (event) => event.preventDefault(), {
                        signal: controller.signal,
                    });
                    button.addEventListener("click", () => insertSymbol(item.symbol), {
                        signal: controller.signal,
                    });
                    symbols.append(button);
                }
            }

            function renderTabs() {
                tabs.replaceChildren();
                categories.forEach((category, index) => {
                    const button = document.createElement("button");
                    button.type = "button";
                    button.className = "logic-panel__tab";
                    button.textContent = category.label;
                    button.setAttribute("role", "tab");
                    button.setAttribute("aria-selected", String(index === activeCategory));
                    button.addEventListener("pointerdown", (event) => event.preventDefault(), {
                        signal: controller.signal,
                    });
                    button.addEventListener("click", () => {
                        activeCategory = index;
                        renderTabs();
                        renderSymbols();
                    }, { signal: controller.signal });
                    tabs.append(button);
                });
            }

            renderTabs();
            renderSymbols();
            bindTargets();

            const observer = new MutationObserver(bindTargets);
            observer.observe(document.body, { childList: true, subtree: true });

            return () => {
                observer.disconnect();
                controller.abort();
            };
        }
    """,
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

def insert_logic_symbol(
    content: str,
    symbol: str,
    start: int | None = None,
    end: int | None = None,
) -> str:
    """Insert ``symbol`` at a cursor or replace the selected text range."""
    start = len(content) if start is None else max(0, min(start, len(content)))
    end = start if end is None else max(start, min(end, len(content)))
    return f"{content[:start]}{symbol}{content[end:]}"


def append_logic_symbol(content: str, symbol: str) -> str:
    """Append a selected symbol without changing the user's existing text."""
    return insert_logic_symbol(content, symbol)


def _register_logic_target(key: str, label: str):
    targets = _ACTIVE_LOGIC_TARGETS.get()
    if targets is not None and not any(target["key"] == key for target in targets):
        targets.append({"key": key, "label": label})


def logic_symbol_panel(targets: list[dict[str, str]], *, key: str):
    """Render one browser-side palette for the text areas in ``targets``."""
    if not targets:
        return

    categories = [
        {
            "label": category.replace(" Logic", ""),
            "symbols": [
                {"symbol": symbol, "description": description}
                for symbol, description in symbols
            ],
        }
        for category, symbols in LOGIC_SYMBOL_CATEGORIES
    ]
    _logic_symbol_panel_component()(
        key=key,
        data={"targets": targets, "categories": categories},
        height="content",
    )


@contextmanager
def logic_symbol_workspace(key: str):
    """Place related text areas beside one persistent shared symbol palette."""
    targets: list[dict[str, str]] = []
    token = _ACTIVE_LOGIC_TARGETS.set(targets)
    editor_column, panel_column = st.columns(
        [4, 1.35], gap="medium", vertical_alignment="top",
    )

    try:
        with editor_column:
            yield
    finally:
        _ACTIVE_LOGIC_TARGETS.reset(token)
        with panel_column:
            # Components v2 reserves double underscores in component keys.
            panel_key = f"{key}_logic_panel".replace("__", "_")
            logic_symbol_panel(targets, key=panel_key)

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
    """Render one text area registered with the form's shared symbol palette."""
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

    _register_logic_target(key, label)

    if has_table:
        frame = current_frame()
        active_headers = tuple(frame.columns)
        default_symbol_column = (
            "Formula" if "Formula" in active_headers else active_headers[-1]
        )

        with st.container(border=True):
            st.caption("Insert a symbol into the proof table")
            row_column, header_column, symbol_column = st.columns([1, 2, 2])
            cell_row = row_column.number_input(
                "Row",
                min_value=1,
                max_value=max(1, len(frame)),
                step=1,
                key=f"{key}__symbol_row",
            )
            cell_column = header_column.selectbox(
                "Column",
                active_headers,
                index=active_headers.index(default_symbol_column),
                key=f"{key}__symbol_column",
            )
            table_symbol = symbol_column.selectbox(
                "Symbol",
                [symbol for symbol, _ in LOGIC_SYMBOL_OPTIONS],
                format_func=lambda symbol: f"{symbol} ({dict(LOGIC_SYMBOL_OPTIONS)[symbol]})",
                key=f"{key}__table_symbol",
            )
            with st.container(horizontal=True):
                insert_table_symbol = st.form_submit_button(
                    "Insert symbol",
                    icon=":material/functions:",
                    key=f"{key}__insert_table_symbol",
                )
                remove_table = st.form_submit_button(
                    "Remove table",
                    icon=":material/delete:",
                    key=f"{key}__proof_table_remove",
                    help="Remove the proof table from this answer.",
                )

        if insert_table_symbol:
            st.session_state[pending_cell_key] = (
                int(cell_row) - 1,
                cell_column,
                table_symbol,
            )
            st.rerun()
        if remove_table:
            st.session_state[pending_proof_key] = "remove"
            st.rerun()

    else:
        format_column, button_column = st.columns([3, 2])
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
