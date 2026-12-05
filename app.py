import asyncio
import json
import streamlit as st
from core import DynaAgent
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="DynaAgent", layout="centered")

st.title("DynaAgent")

if "msgs" not in st.session_state:
    st.session_state.msgs = []

if "hist" not in st.session_state:
    st.session_state.hist = []

if "step" not in st.session_state:
    st.session_state.step = "Ready"

top_box = st.empty()
chat_box = st.empty()

def add(who, text, av, kind="text", name="", info=None):
    st.session_state.msgs.append(
        {"who": who, "text": text, "av": av, "kind": kind, "name": name, "info": info or {}}
    )

def codelang(text):
    raw = (text or "").strip()
    if not raw:
        return "text"
    if raw[0] in ["{", "["]:
        return "json"
    if raw.startswith("def ") or raw.startswith("import ") or "\ndef " in raw:
        return "python"
    return "text"

def detailtitle(item):
    return item["info"].get("title") or item["name"] or "Details"

def ask(text):
    if not st.session_state.hist:
        return text

    out = ["Chat so far:"]
    for item in st.session_state.hist[-4:]:
        out.append(f"User: {item['q']}\nAnswer: {item['a']}")
    out.append(f"New user message: {text}")
    return "\n\n".join(out)

def draw():
    if st.session_state.step in ["Ready", "Done"]:
        top_box.empty()
    else:
        top_box.info(st.session_state.step)

    with chat_box.container():
        for item in st.session_state.msgs:
            role = "user" if item["who"] == "You" else "assistant"

            with st.chat_message(role, avatar=item["av"]):
                if item["who"] != "You":
                    st.markdown(f"**{item['who']}**")

                st.markdown(item["text"])
                if item["kind"] == "code" and item["info"].get("code"):
                    with st.expander(detailtitle(item), expanded=False):
                        st.code(
                            item["info"]["code"],
                            language=item["info"].get("lang", codelang(item["info"]["code"])),
                        )

draw()

question = st.chat_input("Ask anything...")

if question:
    add("You", question, "🙂")
    st.session_state.step = "Working..."
    draw()

    def update(who, text, code=""):
        if who == "Agent":
            av = "🧠"
        else:
            av = "🤖"
            
        info = {}
        kind = "text"
        if code:
            kind = "code"
            info = {
                "code": code,
                "lang": codelang(code),
                "title": f"View Details"
            }
            
        add(who, text, av, kind, who, info)
        draw()

    async def go():
        dynaagent = DynaAgent()
        dynaagent.on_event(update)
        return await dynaagent.execute(ask(question))

    answer = asyncio.run(go())
    st.session_state.step = "Done"
    st.session_state.hist.append({"q": question, "a": answer})
    draw()