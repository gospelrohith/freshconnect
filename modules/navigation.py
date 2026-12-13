from __future__ import annotations

from typing import Dict, List

import streamlit as st


PAGE_META: List[Dict[str, str]] = [
    {"name": "Home", "icon": "🏠"},
    {"name": "AI Kitchen", "icon": "🧠"},
    {"name": "Marketplace", "icon": "🛒"},
    {"name": "Veg Exchange", "icon": "🥦"},
    {"name": "Messages", "icon": "💬"},
    {"name": "Profile", "icon": "👤"},
    {"name": "Settings", "icon": "⚙️"},
]
BOTTOM_PAGES = ["Home", "Marketplace", "AI Kitchen", "Messages", "Profile"]


def inject_global_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --fc-primary: #2d8c4f;
            --fc-primary-dark: #1d5f35;
            --fc-bg: #f4fbf5;
            --fc-card: rgba(255, 255, 255, 0.82);
            --fc-border: rgba(45, 140, 79, 0.14);
            --fc-shadow: 0 20px 45px rgba(33, 90, 51, 0.12);
            --fc-text: #183225;
            --fc-muted: #637466;
            --fc-radius: 22px;
        }
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(182, 235, 196, 0.5), transparent 28%),
                linear-gradient(180deg, #fbfffc 0%, #eef8ef 100%);
            color: var(--fc-text);
        }
        .block-container {
            max-width: 1180px;
            padding-top: 1.3rem;
            padding-bottom: 5rem;
        }
        .fc-card, .fc-hero, .fc-auth-panel, .fc-sidebar-card, .fc-shell-card {
            background: var(--fc-card);
            border-radius: var(--fc-radius);
            box-shadow: var(--fc-shadow);
            border: 1px solid rgba(255,255,255,0.6);
            backdrop-filter: blur(14px);
        }
        .fc-hero, .fc-card, .fc-auth-panel, .fc-shell-card {
            padding: 1.25rem;
            margin-bottom: 1rem;
        }
        .fc-eyebrow {
            text-transform: uppercase;
            font-size: 0.78rem;
            letter-spacing: 0.12rem;
            color: var(--fc-primary);
            font-weight: 700;
        }
        .fc-muted {
            color: var(--fc-muted);
        }
        .fc-chip-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-top: 0.8rem;
        }
        .fc-chip {
            padding: 0.35rem 0.8rem;
            border-radius: 999px;
            background: rgba(45, 140, 79, 0.12);
            color: var(--fc-primary-dark);
            font-size: 0.88rem;
        }
        .fc-stat {
            padding: 1rem;
            border-radius: 18px;
            background: rgba(255,255,255,0.72);
            border: 1px solid var(--fc-border);
        }
        .fc-stat-value {
            font-size: 1.7rem;
            font-weight: 700;
            color: var(--fc-text);
        }
        .stButton > button,
        .stDownloadButton > button {
            border-radius: 999px;
            border: none;
            min-height: 2.7rem;
            font-weight: 600;
            background: linear-gradient(135deg, var(--fc-primary), #46b56b);
            color: white;
            box-shadow: 0 12px 24px rgba(45, 140, 79, 0.18);
        }
        .stButton > button:hover,
        .stDownloadButton > button:hover {
            color: white;
            background: linear-gradient(135deg, var(--fc-primary-dark), var(--fc-primary));
        }
        div[data-testid="stSidebar"] {
            background: rgba(255,255,255,0.7);
            border-right: 1px solid rgba(45,140,79,0.1);
        }
        .fc-bottom-space {
            height: 3rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_navigation() -> None:
    if "page" not in st.session_state:
        st.session_state["page"] = "Home"


def render_sidebar(unread_count: int = 0) -> None:
    init_navigation()
    user = st.session_state.get("user")
    with st.sidebar:
        st.markdown("## FreshConnect")
        st.caption("AI Chef + Marketplace + Chat + Trade")
        if user:
            st.markdown(
                f"""
                <div class="fc-sidebar-card" style="padding:1rem; margin-bottom:1rem;">
                    <div class="fc-muted">Signed in as</div>
                    <div style="font-size:1.2rem; font-weight:700;">{user.get('username', 'User')}</div>
                    <div class="fc-muted">{user.get('email', '')}</div>
                    <div class="fc-chip-row">
                        <span class="fc-chip">Coins {user.get('coins', 0)}</span>
                        <span class="fc-chip">Unread {unread_count}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        for meta in PAGE_META:
            label = f"{meta['icon']} {meta['name']}"
            if st.button(label, key=f"nav_{meta['name']}", use_container_width=True):
                st.session_state.page = meta["name"]
                st.rerun()
        if user and st.button("Logout", key="logout_button", use_container_width=True):
            st.session_state.user = None
            st.session_state.page = "Home"
            st.rerun()


def render_bottom_nav() -> None:
    cols = st.columns(len(BOTTOM_PAGES))
    for index, page_name in enumerate(BOTTOM_PAGES):
        label = "Explore" if page_name == "AI Kitchen" else page_name
        with cols[index]:
            if st.button(label, key=f"bottom_{page_name}", use_container_width=True):
                st.session_state.page = page_name
                st.rerun()
    st.markdown('<div class="fc-bottom-space"></div>', unsafe_allow_html=True)
