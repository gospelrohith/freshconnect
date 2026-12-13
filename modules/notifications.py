from __future__ import annotations

import streamlit as st


def render_notification_center() -> None:
    items = st.session_state.get("flash_notifications", [])
    recent_items = items[-3:]
    for item in recent_items:
        if item["kind"] == "success":
            st.success(item["text"])
        elif item["kind"] == "warning":
            st.warning(item["text"])
        else:
            st.info(item["text"])
    if recent_items:
        st.session_state["flash_notifications"] = []


def push_notification(kind: str, text: str) -> None:
    if "flash_notifications" not in st.session_state:
        st.session_state["flash_notifications"] = []
    st.session_state["flash_notifications"].append({"kind": kind, "text": text})
