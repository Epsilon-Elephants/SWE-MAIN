"""A "Read aloud" button that speaks question text with the browser's own voice."""

import re

import streamlit as st

# Longest tokens first so "<->" is not read as "<" followed by "->".
_SPOKEN = (
    ("<->", "if and only if"), ("->", "implies"),
    ("↔", "if and only if"), ("→", "implies"), ("⥽", "strictly implies"),
    ("∧", "and"), ("&", "and"), ("∨", "or"), ("¬", "not"), ("~", "not"),
    ("∀", "for all"), ("∃", "there exists"), ("◇", "possibly"), ("□", "necessarily"),
    ("⊢", "therefore"), ("∴", "therefore"), ("Φ", "phi"), ("Ψ", "psi"),
)
_LATEX = {
    "leftrightarrow": "↔", "rightarrow": "→", "to": "→", "implies": "→", "iff": "↔",
    "land": "∧", "wedge": "∧", "lor": "∨", "vee": "∨", "neg": "¬", "lnot": "¬", "sim": "~",
    "forall": "∀", "exists": "∃", "Diamond": "◇", "Box": "□", "vdash": "⊢",
    "therefore": "∴", "Phi": "Φ", "phi": "Φ", "Psi": "Ψ", "psi": "Ψ",
}


def spoken_text(content: str) -> str:
    """Turn Markdown, LaTeX and logic symbols into words a voice can say."""
    text = re.sub(r"\\([A-Za-z]+)", lambda m: f" {_LATEX.get(m[1], m[1])} ", content or "")
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links: keep the label
    text = re.sub(r"^\s{0,3}(#{1,6}|>)\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[$`*{}\\]", "", text)
    for symbol, words in _SPOKEN:
        text = text.replace(symbol, f" {words} ")
    text = re.sub(r"[ \t]+", " ", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


_JS = """
export default function ({ data, parentElement }) {
  const button = parentElement.querySelector("button");
  const synth = window.speechSynthesis;
  const idle = () => {
    button.textContent = "🔊 Read aloud";
    button.setAttribute("aria-pressed", "false");
    button.setAttribute("aria-label", "Read " + data.label + " aloud");
  };
  idle();
  if (!synth || !window.SpeechSynthesisUtterance) {
    button.disabled = true;
    button.title = "This browser cannot read text aloud.";
    return;
  }
  let speaking = false;
  const finish = () => { speaking = false; idle(); };
  const stop = () => { if (speaking) { finish(); synth.cancel(); } };
  button.onclick = () => {
    if (speaking) { stop(); return; }
    synth.cancel();  // Only one question is read at a time.
    // Short chunks: some browsers cut off long utterances partway through.
    const chunks = data.text.match(/[^.!?\\n]+[.!?]*/g) || [data.text];
    const utterances = chunks.map((chunk) => new SpeechSynthesisUtterance(chunk));
    utterances.forEach((utterance, index) => {
      utterance.rate = 0.95;
      utterance.onerror = finish;
      if (index === utterances.length - 1) utterance.onend = finish;
    });
    speaking = true;
    button.textContent = "⏹ Stop";
    button.setAttribute("aria-pressed", "true");
    button.setAttribute("aria-label", "Stop reading " + data.label);
    // Keep references so the browser does not drop queued utterances.
    button.utterances = utterances;
    utterances.forEach((utterance) => synth.speak(utterance));
  };
  return stop;  // Leaving the page silences the voice.
}
"""

_CSS = """
button {
  font: inherit; font-size: 0.875rem; cursor: pointer; white-space: nowrap;
  color: var(--st-text-color); background: transparent;
  border: 1px solid var(--st-border-color); border-radius: var(--st-button-radius, 0.5rem);
  padding: 0.25rem 0.75rem;
}
button:hover, button:focus-visible { border-color: var(--st-primary-color); }
button:disabled { cursor: not-allowed; opacity: 0.5; }
"""


def read_aloud_button(content: str, label: str, key: str) -> None:
    """Render a play/stop button for `content`; safe to use inside forms."""
    text = spoken_text(content)
    if not text:
        return
    # Registering per call is cheap and survives Streamlit runtime restarts.
    component = st.components.v2.component(
        "read_aloud", html='<button type="button"></button>', css=_CSS, js=_JS,
    )
    component(key=key, data={"text": f"{label}.\n{text}", "label": label}, width="content")
