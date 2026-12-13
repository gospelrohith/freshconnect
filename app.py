from __future__ import annotations

import time

import streamlit as st

from modules.ai_kitchen import render_ai_kitchen
from modules.auth import render_auth_page
from modules.chat import render_chat
from modules.home import render_home
from modules.marketplace import render_marketplace
from modules.navigation import inject_global_styles, render_bottom_nav, render_sidebar
from modules.notifications import render_notification_center, push_notification
from modules.profile import render_profile
from modules.veg_exchange import render_veg_exchange
from services.auth_service import ensure_demo_user, get_user_by_id
from services.notification_service import (
    count_unread_notifications,
    get_unread_notifications,
    mark_notifications_seen,
)
from utils.backup import backup_is_due, create_backup, list_backups
from utils.config import load_config
from utils.db import init_db
from utils.file_handler import cleanup_temp_files
from utils.logger import get_logger, log_event


def bootstrap():
    config = load_config()
    logger = get_logger(config.log_path)
    init_db(config)
    ensure_demo_user(config.db_path)
    _run_maintenance(config, logger, force="bootstrap_complete" not in st.session_state)
    if "bootstrap_complete" not in st.session_state:
        st.session_state.bootstrap_complete = True
        log_event(logger, "bootstrap", f"db={config.db_path}")
    if "user" not in st.session_state:
        st.session_state.user = None
    elif st.session_state.user is not None and st.session_state.user.get("id"):
        refreshed_user = get_user_by_id(config.db_path, int(st.session_state.user["id"]))
        st.session_state.user = refreshed_user
    return config, logger


def _run_maintenance(config, logger, force: bool = False) -> None:
    now = time.time()
    last_run = st.session_state.get("last_maintenance_at", 0.0)
    if force or now - float(last_run) >= config.maintenance_interval_seconds:
        cleaned = cleanup_temp_files(config)
        st.session_state["last_maintenance_at"] = now
        if cleaned:
            push_notification("info", f"Cleaned {cleaned} expired temp file(s).")
            log_event(logger, "maintenance_cleanup", f"cleaned={cleaned}")
    if backup_is_due(config):
        backup_path = create_backup(config)
        st.session_state["last_backup_at"] = now
        log_event(logger, "maintenance_backup", str(backup_path))


def render_shell(config, logger) -> None:
    user = st.session_state.user
    unread_count = 0
    unread_items = []
    if user and user.get("id"):
        unread_count = count_unread_notifications(config.db_path, int(user["id"]))
        unread_items = get_unread_notifications(config.db_path, int(user["id"]))

    render_sidebar(unread_count=unread_count)
    render_notification_center()
    meta_left, meta_mid, meta_right = st.columns([0.4, 0.3, 0.3], gap="large")
    with meta_left:
        st.caption(f"Database: {config.db_path}")
    with meta_mid:
        st.caption(f"Temp uploads: {config.upload_path}")
    with meta_right:
        st.caption(f"Media: {config.media_path}")

    if unread_items:
        with st.expander(f"Unread notifications ({unread_count})", expanded=False):
            for item in unread_items:
                st.write(item["text"])
                st.caption(item["timestamp"])
            if st.button("Mark all as seen", key="mark_seen", use_container_width=True):
                mark_notifications_seen(config.db_path, int(user["id"]))
                push_notification("success", "Notifications marked as seen.")
                st.rerun()

    page = st.session_state.page
    if page == "Home":
        render_home(user=user, config=config, unread_count=unread_count)
    elif page == "AI Kitchen":
        render_ai_kitchen(config, logger, user)
    elif page == "Marketplace":
        render_marketplace(config, logger, user)
    elif page == "Messages":
        render_chat(config, logger, user)
    elif page == "Veg Exchange":
        render_veg_exchange(config, logger, user)
    elif page == "Profile":
        render_profile(config, logger, user)
    elif page == "Settings":
        _render_settings(config)
    else:
        st.info("Unknown page requested. Returning to Home.")
        st.session_state.page = "Home"

    render_bottom_nav()
    if user and st.session_state.get("last_logged_page") != page:
        log_event(
            logger,
            "page_view",
            f"page={page}",
            user=str(user.get("id", user.get("email"))),
        )
        st.session_state.last_logged_page = page


def _render_settings(config) -> None:
    backups = list_backups(config)
    st.markdown(
        """
        <div class="fc-shell-card">
            <div class="fc-eyebrow">Settings</div>
            <h2>⚙️ System Information</h2>
            <p class="fc-muted">FreshConnect keeps this section intentionally light while the core flows stabilize.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info("Backups, temp cleanup, and notification maintenance are active.")
    st.caption(f"Available backups: {len(backups)}")
    if backups:
        st.caption(f"Latest backup: {backups[0]}")


def main() -> None:
    st.set_page_config(page_title="FreshConnect", page_icon="🌱", layout="wide")
    try:
        inject_global_styles()
        config, logger = bootstrap()
        if st.session_state.user is None:
            render_auth_page(config, logger)
            return
        render_shell(config, logger)
    except Exception as exc:
        st.error("FreshConnect entered safe mode. The action was stopped before data corruption.")
        st.info("Check logs/app.log for technical details.")
        try:
            config = load_config()
            logger = get_logger(config.log_path)
            log_event(logger, "fatal_error", str(exc))
        except Exception:
            pass


if __name__ == "__main__":
    main()
