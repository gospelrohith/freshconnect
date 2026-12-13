from __future__ import annotations

import streamlit as st

from modules.notifications import push_notification
from services.auth_service import list_other_users
from services.chat_service import list_messages, list_threads, mark_thread_seen, send_message
from services.notification_service import create_notification
from utils.logger import log_event


def render_chat(config, logger, user) -> None:
    _init_chat_state()
    st.markdown(
        """
        <div class="fc-hero">
            <div class="fc-eyebrow">Messages</div>
            <h1>💬 Community Chat</h1>
            <p>User-to-user threads, marketplace context messages, and pagination-friendly conversation history.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    search = st.text_input("Search chats", placeholder="Search by user or message", key="chat_search")
    left, right = st.columns([0.38, 0.62], gap="large")
    threads = list_threads(config.db_path, int(user["id"]), search=search)
    with left:
        _render_thread_list(config, user, threads)
    with right:
        _render_active_thread(config, logger, user)


def _init_chat_state() -> None:
    if "active_chat_partner_id" not in st.session_state:
        st.session_state["active_chat_partner_id"] = None
    if "chat_page" not in st.session_state:
        st.session_state["chat_page"] = 0


def _render_thread_list(config, user, threads) -> None:
    st.markdown("### Threads")
    others = list_other_users(config.db_path, int(user["id"]))
    if others:
        start_user = st.selectbox(
            "Start chat with",
            options=[None] + [int(other["id"]) for other in others],
            format_func=lambda value: "Choose a user" if value is None else next(
                (str(other["username"]) for other in others if int(other["id"]) == value),
                "Unknown",
            ),
            key="chat_start_user",
        )
        if start_user is not None and st.button("Open chat", key="chat_start_button", use_container_width=True):
            st.session_state["active_chat_partner_id"] = int(start_user)
            st.session_state["chat_page"] = 0
            st.rerun()
    if not threads:
        st.info("No conversations yet.")
        return
    for thread in threads:
        label = f"{thread['partner_name']} ({thread['unread_count']})" if int(thread["unread_count"]) else thread["partner_name"]
        if st.button(label, key=f"thread_{thread['partner_id']}", use_container_width=True):
            st.session_state["active_chat_partner_id"] = int(thread["partner_id"])
            st.session_state["chat_page"] = 0
            st.rerun()
        st.caption(f"{thread['last_message']} • {thread['last_timestamp']}")


def _render_active_thread(config, logger, user) -> None:
    partner_id = st.session_state.get("active_chat_partner_id")
    if partner_id is None:
        st.info("Select a thread to open the conversation.")
        return
    mark_thread_seen(config.db_path, int(user["id"]), int(partner_id))
    messages = list_messages(
        config.db_path,
        int(user["id"]),
        int(partner_id),
        page=int(st.session_state["chat_page"]),
        per_page=20,
    )
    if st.button("Load older", key="chat_load_older", use_container_width=True):
        st.session_state["chat_page"] = int(st.session_state["chat_page"]) + 1
        st.rerun()
    if not messages:
        st.info("No messages in this thread yet.")
    for message in messages:
        bubble_class = "fc-card" if int(message["sender"]) != int(user["id"]) else "fc-shell-card"
        status = "Seen" if int(message["seen"]) else "Sent"
        st.markdown(
            f"""
            <div class="{bubble_class}">
                <div>{message['message']}</div>
                <div class="fc-muted">{message['timestamp']} | {message['context_type']} | {status}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with st.form("chat_send_form", clear_on_submit=True):
        text = st.text_input("Message", placeholder="Type a message")
        sent = st.form_submit_button("Send", use_container_width=True)
        if sent and text.strip():
            send_message(
                config.db_path,
                sender_id=int(user["id"]),
                receiver_id=int(partner_id),
                message=text.strip(),
            )
            create_notification(config.db_path, int(partner_id), f"New message from {user['username']}.")
            push_notification("info", "Message sent.")
            log_event(logger, "chat_send", f"to={partner_id}", user=str(user["id"]))
            st.rerun()
