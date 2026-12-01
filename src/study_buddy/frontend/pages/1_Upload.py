import httpx
import streamlit as st

from study_buddy.frontend.api_client import error_message, upload_file, upload_youtube

st.title("Upload")
st.caption("Add your study material: a .txt, .md or .pdf file, or a YouTube link.")


st.subheader("File")
# keep in sync with LOADERS in ingestion/loaders/router.py
uploaded = st.file_uploader("Pick a file", type=["txt", "md", "pdf"])

if uploaded and st.button("Upload"):
    # spinner so people know something is happening
    with st.spinner(f"Reading {uploaded.name}..."):
        try:
            result = upload_file(uploaded.name, uploaded.getvalue())
            st.success(
                f"Uploaded **{result['filename']}** (document id {result['document_id']})"
            )
        except httpx.HTTPError as error:
            st.error(error_message(error))

st.subheader("YouTube")
# a form so pressing Enter in the box also submits
with st.form("youtube"):
    url = st.text_input("YouTube link")
    add = st.form_submit_button("Add video")

if add and url.strip():
    with st.spinner("Fetching the transcript..."):
        try:
            result = upload_youtube(url.strip())
            st.success(
                f"Added **{result['filename']}** (document id {result['document_id']})"
            )
        except httpx.HTTPError as error:
            # 503 = YouTube is blocking us, 400 = bad link or no transcript
            st.error(error_message(error))
