import httpx
import streamlit as st

from study_buddy.frontend.api_client import error_message, list_documents

st.title("Documents")
st.caption("Everything you have uploaded, newest first.")

# the page asks the backend again every time you open it or press this,
# so a new upload shows up right away
st.button("Refresh")

try:
    documents = list_documents()
except httpx.HTTPError as error:
    st.error(error_message(error))
    st.stop()

if not documents:
    st.info("Nothing uploaded yet. Add something on the Upload page.")
    st.stop()

rows = []
for document in documents:
    rows.append(
        {
            "File": document["filename"],
            "Type": document["source_type"],
            # "ready" once saved in both databases (#56), empty if not
            "Status": document["status"] or "",
            # "2026-11-30T09:15:00.123" -> "2026-11-30 09:15"
            "Added": document["created_at"][:16].replace("T", " "),
        }
    )

st.caption(f"{len(rows)} document(s)")
st.dataframe(rows, hide_index=True, width="stretch")
