import streamlit as st
import asyncio
from app.services.rag import rag  # <-- import your rag instance
from app.config import settings

st.set_page_config(page_title="PMS Assistant", page_icon="🤖", layout="wide")

# Chat history in Streamlit session state
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Hi 👋 I'm your Departmental chatbot. Ask me anything about iCog departments.",
        }
    ]

# Sidebar
with st.sidebar:
    st.title("⚙️ Settings")
    st.write("Demo RAG MVP")
    n_results = st.slider("Number of retrieved results", 1, 10, 5)

# Chat display
st.title("Departmental Chatbot")
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Input box
if prompt := st.chat_input("Ask a question about PMS data..."):
    # User message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Assistant response
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                # Since rag.answer is async, wrap it
                async def get_answer():
                    return await rag.answer(prompt, n_results)

                answer = asyncio.run(get_answer())

                response_text = (
                    answer if answer else "I don’t have that information yet."
                )
            except Exception as e:
                response_text = f"⚠️ Error: {e}"

            st.markdown(response_text)
            st.session_state.messages.append(
                {"role": "assistant", "content": response_text}
            )
