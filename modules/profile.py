from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.notifications import push_notification
from services.auth_service import get_user_by_id, update_profile
from services.marketplace_service import list_user_listings, list_user_trade_history
from services.notification_service import count_unread_notifications, list_notifications
from services.veg_service import list_user_exchange_trades
from utils.file_handler import save_media_upload, validate_upload
from utils.logger import log_event


PREFERENCE_OPTIONS = ["Healthy meals", "Local produce", "Budget friendly", "Quick recipes"]
INGREDIENT_OPTIONS = ["Capsicum", "Prawn", "Egg", "Milk", "Paneer", "Spinach", "Rice", "Fish", "Chicken"]


def render_profile(config, logger, user) -> None:
    user = get_user_by_id(config.db_path, int(user["id"])) or user
    unread_count = count_unread_notifications(config.db_path, int(user["id"]))
    st.markdown(
        f"""
        <div class="fc-hero">
            <div class="fc-eyebrow">Profile</div>
            <h1>👤 {user.get('username', 'User')}</h1>
            <p>{user.get('email', '')}</p>
            <div class="fc-chip-row">
                <span class="fc-chip">Coins {user.get('coins', 0)}</span>
                <span class="fc-chip">Unread {unread_count}</span>
                <span class="fc-chip">{user.get('location', 'Location not set')}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    left, right = st.columns([0.95, 1.05], gap="large")
    with left:
        _render_profile_form(config, logger, user)
    with right:
        _render_profile_history(config, user, unread_count)


def _render_profile_form(config, logger, user) -> None:
    image_path = str(user.get("profile_image_path", ""))
    if image_path and Path(image_path).exists():
        st.image(image_path, width=180)
    diet_options = ["Flexible", "Vegetarian", "Vegan", "Eggetarian", "Non-Vegetarian"]
    current_diet = str(user.get("diet", "Flexible"))
    with st.form("profile_update_form", clear_on_submit=False):
        location = st.text_input("Location", value=str(user.get("location", "")))
        diet = st.selectbox(
            "Diet",
            diet_options,
            index=diet_options.index(current_diet) if current_diet in diet_options else 0,
        )
        allergies = st.multiselect("Allergies", INGREDIENT_OPTIONS, default=user.get("allergies", []))
        dislikes = st.multiselect("Dislikes", INGREDIENT_OPTIONS, default=user.get("dislikes", []))
        preferences = st.multiselect("Preferences", PREFERENCE_OPTIONS, default=user.get("preferences", []))
        uploaded = st.file_uploader("Profile image", type=["png", "jpg", "jpeg"], key="profile_image")
        submitted = st.form_submit_button("Save profile", use_container_width=True)
        if submitted:
            profile_image_path = None
            if uploaded is not None:
                error = validate_upload(uploaded.name, len(uploaded.getvalue()), config)
                if error:
                    st.error(error)
                    return
                profile_image_path = str(save_media_upload(uploaded.name, uploaded.getvalue(), config, "profiles"))
            update_profile(
                config.db_path,
                user_id=int(user["id"]),
                diet=diet,
                allergies=list(allergies),
                preferences=list(preferences),
                dislikes=list(dislikes),
                location=location,
                profile_image_path=profile_image_path,
            )
            push_notification("success", "Profile updated.")
            log_event(logger, "profile_update", "saved", user=str(user["id"]))
            st.rerun()


def _render_profile_history(config, user, unread_count: int) -> None:
    listings = list_user_listings(config.db_path, int(user["id"]))
    marketplace_trades = list_user_trade_history(config.db_path, int(user["id"]))
    exchange_trades = list_user_exchange_trades(config.db_path, int(user["id"]))
    notifications = list_notifications(config.db_path, int(user["id"]), limit=5)
    st.markdown("### Marketplace History")
    if listings:
        for listing in listings[:5]:
            st.markdown(f"- {listing['item']} • {listing['status']} • {listing['quantity_value']} {listing['quantity_unit']}")
    else:
        st.info("No listings yet.")
    st.markdown("### Trade History")
    if marketplace_trades:
        for trade in marketplace_trades[:5]:
            st.markdown(f"- {trade['kind']} • {trade['itemA']} • {trade['status']} • coins {trade['coins_awarded']}")
    else:
        st.caption("No marketplace trades yet.")
    if exchange_trades:
        for trade in exchange_trades[:5]:
            st.markdown(f"- exchange • {trade['itemA']} ↔ {trade['itemB']} • {trade['status']}")
    st.markdown("### Notifications")
    if notifications:
        for item in notifications:
            label = "Unread" if int(item["seen"]) == 0 else "Seen"
            st.markdown(f"- {item['text']} • {label}")
    else:
        st.caption("No notifications yet.")
    st.markdown("### Saved Recipes (Session)")
    for recipe in st.session_state.get("saved_recipes", [])[-5:]:
        st.markdown(f"- {recipe['name']}")
