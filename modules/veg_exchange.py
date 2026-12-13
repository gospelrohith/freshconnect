from __future__ import annotations

import streamlit as st

from modules.notifications import push_notification
from services.veg_service import complete_exchange_trade, create_exchange_trade, find_matches, list_user_exchange_trades
from utils.logger import log_event


def render_veg_exchange(config, logger, user) -> None:
    st.markdown(
        """
        <div class="fc-hero">
            <div class="fc-eyebrow">Veg Exchange</div>
            <h1>🥦 Community Swap Desk</h1>
            <p>Post what you have, find reciprocal matches, and complete local exchanges with fixed coin rewards.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    top_left, top_right = st.columns([0.48, 0.52], gap="large")
    with top_left:
        have = st.text_input("🥕 I HAVE", key="veg_have", placeholder="Tomato")
        need = st.text_input("🍠 I NEED", key="veg_need", placeholder="Spinach")
        if st.button("Find or create exchange", key="veg_match_button", use_container_width=True):
            preview_matches = find_matches(config.db_path, int(user["id"]), have, need)
            try:
                result = create_exchange_trade(config.db_path, int(user["id"]), have, need)
            except ValueError as exc:
                st.error(str(exc))
                return
            if result["status"] == "matched":
                push_notification("success", "Veg exchange match found.")
                log_event(logger, "veg_match_found", f"trade_id={result['trade_id']}", user=str(user["id"]))
            else:
                push_notification("info", "Exchange intent saved. Waiting for a reciprocal match.")
                log_event(logger, "veg_intent_open", f"trade_id={result['trade_id']}", user=str(user["id"]))
            if preview_matches:
                st.success(f"Found {len(preview_matches)} reciprocal match(es).")
            st.rerun()
    with top_right:
        preview = find_matches(
            config.db_path,
            int(user["id"]),
            st.session_state.get("veg_have", ""),
            st.session_state.get("veg_need", ""),
        )
        st.markdown("### Reciprocal Matches")
        if preview:
            for match in preview:
                st.markdown(
                    f"- {match['username']} can swap `{match['itemA']}` for `{match['itemB']}`",
                )
        else:
            st.info("No reciprocal matches preview yet.")

    st.markdown("### Your Exchange Activity")
    trades = list_user_exchange_trades(config.db_path, int(user["id"]))
    if not trades:
        st.info("No exchange activity yet.")
        return
    for trade in trades:
        st.markdown(
            f"""
            <div class="fc-card">
                <h3>Trade #{trade['id']}</h3>
                <p class="fc-muted">Offer: {trade['itemA']} | Need: {trade['itemB']}</p>
                <p class="fc-muted">Status: {trade['status']} | Updated: {trade['updated_at']}</p>
                <p class="fc-muted">Users: {trade['user_a_name']} ↔ {trade['user_b_name']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if trade["status"] == "matched":
            if st.button(f"Complete Trade {trade['id']}", key=f"complete_trade_{trade['id']}", use_container_width=True):
                try:
                    complete_exchange_trade(config.db_path, int(trade["id"]), int(user["id"]))
                except ValueError as exc:
                    st.error(str(exc))
                    return
                push_notification("success", "Veg exchange completed. +5 coins awarded.")
                log_event(logger, "veg_complete", f"trade_id={trade['id']}", user=str(user["id"]))
                st.rerun()
