"""Basic Streamlit interface for the existing Grounded Answer backend."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import Settings
from app.generation import OllamaError
from app.main import answer, build_retriever
from app.models import Response, Status


st.set_page_config(page_title="The Grounded Answer", page_icon="📚", layout="centered")


@st.cache_resource
def load_backend():
    settings = Settings()
    return settings, build_retriever(settings)


def show_response(response: Response, retriever) -> None:
    if response.status is Status.ANSWERED:
        st.success("ANSWERED")
    elif response.status is Status.CONFLICT:
        st.error("CONFLICTING POLICY")
    else:
        st.warning(f"REFUSED — {response.refusal_reason or 'UNSPECIFIED'}")

    st.write(response.answer)
    if response.citations:
        label = "Conflicting clauses" if response.status is Status.CONFLICT else "Sources"
        st.subheader(label)
        clauses = {clause.clause_id: clause for clause in retriever.clauses}
        for citation in response.citations:
            clause = clauses[citation.clause_id]
            st.markdown(f"- `{clause.clause_id}` — {clause.section}")
    if response.next_action:
        st.info(f"Next step: {response.next_action}")


def main() -> None:
    st.title("The Grounded Answer")
    st.caption("Ask questions grounded only in the Household Support Program policy manual.")

    try:
        settings, retriever = load_backend()
    except (FileNotFoundError, ValueError) as exc:
        st.error(str(exc))
        return

    question = st.text_area("Policy question", placeholder="e.g. What is the resource limit?")
    if st.button("Ask", type="primary"):
        if not question.strip():
            st.warning("Enter a policy question first.")
            return
        with st.spinner("Checking policy evidence..."):
            try:
                response = answer(question.strip(), retriever, settings)
            except OllamaError as exc:
                st.error(str(exc))
                return
        show_response(response, retriever)


if __name__ == "__main__":
    main()
