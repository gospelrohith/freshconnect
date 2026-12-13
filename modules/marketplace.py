from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.notifications import push_notification
from services.chat_service import append_system_message
from services.marketplace_service import (
    buy_listing,
    create_listing,
    delete_listing,
    list_active_listings,
)
from services.notification_service import create_notification
from utils.file_handler import save_media_upload, validate_upload
from utils.logger import log_event
from utils.validators import validate_required


def render_marketplace(config, logger, user) -> None:
    st.markdown(
        """
        <div class="fc-hero">
            <div class="fc-eyebrow">Marketplace</div>
            <h1>🛒 Fresh Listings</h1>
            <p>Create produce listings, negotiate inside chat threads, and complete transactional purchases with coin rewards.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    left, right = st.columns([0.95, 1.05], gap="large")
    with left:
        _render_listing_form(config, logger, user)
    with right:
        _render_listing_feed(config, logger, user)


def _render_listing_form(config, logger, user) -> None:
    st.markdown("### Create Listing")
    with st.form("marketplace_form", clear_on_submit=True):
        item = st.text_input("Item name", placeholder="Organic Tomatoes")
        price = st.number_input("Price", min_value=1.0, step=1.0, value=35.0)
        quantity_value = st.number_input("Quantity", min_value=1, step=1, value=1)
        quantity_unit = st.selectbox("Unit", ["kg", "pack", "piece", "box", "bundle"])
        location = st.text_input("Location", value=user.get("location", ""))
        uploaded = st.file_uploader("Listing image (optional)", type=["png", "jpg", "jpeg"], key="marketplace_image")
        submitted = st.form_submit_button("Post listing", use_container_width=True)
        if submitted:
            error = validate_required("Item name", item) or validate_required("Location", location)
            if uploaded is not None:
                error = error or validate_upload(uploaded.name, len(uploaded.getvalue()), config)
            if error:
                st.error(error)
                return
            image_path = ""
            if uploaded is not None:
                image_path = str(save_media_upload(uploaded.name, uploaded.getvalue(), config, "marketplace"))
            listing_id = create_listing(
                config.db_path,
                owner_id=int(user["id"]),
                item=item,
                price=float(price),
                quantity_value=int(quantity_value),
                quantity_unit=quantity_unit,
                location=location,
                image_path=image_path,
            )
            push_notification("success", f"Listing created for {item}.")
            log_event(logger, "marketplace_create", f"listing_id={listing_id}", user=str(user["id"]))
            st.rerun()


def _render_listing_feed(config, logger, user) -> None:
    st.markdown("### Active Listings")
    listings = list_active_listings(config.db_path)
    if not listings:
        st.info("No active listings yet.")
        return
    for listing in listings:
        if listing.get("image_path") and Path(str(listing["image_path"])).exists():
            st.image(str(listing["image_path"]), use_container_width=True)
        st.markdown(
            f"""
            <div class="fc-card">
                <h3>{listing['item']}</h3>
                <p class="fc-muted">₹{listing['price']} | {listing['quantity_value']} {listing['quantity_unit']} | {listing['location']}</p>
                <p class="fc-muted">Seller: {listing['owner_name']}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if int(listing["owner"]) == int(user["id"]):
            if st.button("Delete listing", key=f"delete_listing_{listing['id']}", use_container_width=True):
                try:
                    delete_listing(config.db_path, int(listing["id"]), int(user["id"]))
                except ValueError as exc:
                    st.error(str(exc))
                    return
                push_notification("info", f"Deleted {listing['item']}.")
                log_event(logger, "marketplace_delete", f"listing_id={listing['id']}", user=str(user["id"]))
                st.rerun()
            continue

        qty = st.number_input(
            f"Buy quantity for {listing['item']}",
            min_value=1,
            max_value=int(listing["quantity_value"]),
            value=1,
            step=1,
            key=f"buy_qty_{listing['id']}",
        )
        offer = st.number_input(
            f"Offer price for {listing['item']}",
            min_value=1.0,
            value=max(float(listing["price"]) * 0.8, 1.0),
            step=1.0,
            key=f"offer_price_{listing['id']}",
        )
        chat_col, nego_col, buy_col = st.columns(3)
        with chat_col:
            if st.button("💬 Chat", key=f"chat_listing_{listing['id']}", use_container_width=True):
                append_system_message(
                    config.db_path,
                    sender_id=int(user["id"]),
                    receiver_id=int(listing["owner"]),
                    message=f"Hi, is {listing['item']} available?",
                    context_type="marketplace",
                    context_ref=int(listing["id"]),
                )
                create_notification(config.db_path, int(listing["owner"]), f"New marketplace chat about {listing['item']}.")
                st.session_state["active_chat_partner_id"] = int(listing["owner"])
                st.session_state.page = "Messages"
                st.rerun()
        with nego_col:
            if st.button("🤝 Negotiate", key=f"nego_listing_{listing['id']}", use_container_width=True):
                append_system_message(
                    config.db_path,
                    sender_id=int(user["id"]),
                    receiver_id=int(listing["owner"]),
                    message=f"₹{int(offer)}?",
                    context_type="marketplace",
                    context_ref=int(listing["id"]),
                )
                seller_reply = _seller_reply(float(offer), float(listing["price"]))
                append_system_message(
                    config.db_path,
                    sender_id=int(listing["owner"]),
                    receiver_id=int(user["id"]),
                    message=seller_reply,
                    context_type="marketplace",
                    context_ref=int(listing["id"]),
                )
                create_notification(config.db_path, int(listing["owner"]), f"Negotiation started for {listing['item']}.")
                create_notification(config.db_path, int(user["id"]), f"Negotiation response received for {listing['item']}.")
                push_notification("info", f"Negotiation message sent for {listing['item']}.")
                st.session_state["active_chat_partner_id"] = int(listing["owner"])
                st.session_state.page = "Messages"
                st.rerun()
        with buy_col:
            if st.button("🛍️ Buy", key=f"buy_listing_{listing['id']}", use_container_width=True):
                try:
                    result = buy_listing(
                        config.db_path,
                        listing_id=int(listing["id"]),
                        buyer_id=int(user["id"]),
                        quantity_to_buy=int(qty),
                    )
                except ValueError as exc:
                    st.error(str(exc))
                    return
                append_system_message(
                    config.db_path,
                    sender_id=int(user["id"]),
                    receiver_id=int(listing["owner"]),
                    message=f"Purchased {qty} {listing['quantity_unit']} of {listing['item']}.",
                    context_type="marketplace",
                    context_ref=int(result["trade_id"]),
                )
                push_notification("success", f"Purchase completed for {listing['item']}.")
                log_event(logger, "marketplace_buy", f"listing_id={listing['id']}", user=str(user["id"]))
                st.rerun()


def _seller_reply(offer: float, listed_price: float) -> str:
    if offer >= listed_price * 0.9:
        return "Accept"
    if offer >= listed_price * 0.7:
        return f"Counter ₹{int(listed_price * 0.92)}"
    return "Reject"
