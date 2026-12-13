from __future__ import annotations

import streamlit as st

from modules.notifications import push_notification
from services.auth_service import login_user, register_user
from services.notification_service import create_notification
from utils.file_handler import save_media_upload, validate_upload
from utils.logger import log_event
from utils.rate_limiter import is_rate_limited
from utils.validators import (
    password_strength,
    validate_confirm_password,
    validate_email,
    validate_otp,
    validate_password,
    validate_required,
    validate_terms,
    validate_username,
)


def init_auth_state() -> None:
    if "user" not in st.session_state:
        st.session_state["user"] = None
    if "auth_mode" not in st.session_state:
        st.session_state["auth_mode"] = "login"
    if "remember_me" not in st.session_state:
        st.session_state["remember_me"] = False


def render_auth_page(config, logger) -> None:
    init_auth_state()
    left, right = st.columns([1.05, 0.95], gap="large")
    with left:
        st.markdown(
            """
            <div class="fc-hero">
                <div class="fc-eyebrow">FreshConnect</div>
                <h1>Welcome to FreshConnect</h1>
                <p>Secure login, green marketplace workflows, and modular services built on a stable SQLite core.</p>
                <div class="fc-chip-row">
                    <span class="fc-chip">SQLite + WAL</span>
                    <span class="fc-chip">Transactional writes</span>
                    <span class="fc-chip">Session-safe auth</span>
                </div>
            </div>
            <div class="fc-card">
                <h3>Demo access</h3>
                <p class="fc-muted">Email: <strong>demo@freshconnect.app</strong><br/>Password: <strong>Fresh@123</strong></p>
                <p class="fc-muted">Use signup if you want a fresh account. OTP simulation code is <strong>123456</strong>.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown('<div class="fc-auth-panel">', unsafe_allow_html=True)
        mode = st.radio(
            "Mode",
            ["login", "signup"],
            index=0 if st.session_state.auth_mode == "login" else 1,
            horizontal=True,
            label_visibility="collapsed",
        )
        st.session_state.auth_mode = mode
        if mode == "login":
            _render_login(config, logger)
        else:
            _render_signup(config, logger)
        st.markdown("</div>", unsafe_allow_html=True)


def _render_login(config, logger) -> None:
    st.subheader("Login")
    with st.form("login_form", clear_on_submit=False):
        email = st.text_input("Email", placeholder="demo@freshconnect.app")
        show_password = st.checkbox("Show password", key="login_show_password")
        password = st.text_input(
            "Password",
            type="default" if show_password else "password",
            placeholder="Fresh@123",
        )
        remember_me = st.checkbox("Remember me", value=st.session_state.remember_me)
        submitted = st.form_submit_button("Login", use_container_width=True)
        if submitted:
            if is_rate_limited("login_submit", 2):
                st.warning("Please wait a moment before trying again.")
                return
            error = validate_email(email) or validate_required("Password", password)
            if error:
                st.error(error)
                return
            user = login_user(config.db_path, email, password)
            if user is None:
                log_event(logger, "login_failed", f"email={email}")
                st.error("Invalid login credentials.")
                return
            st.session_state.user = user
            st.session_state.remember_me = remember_me
            create_notification(config.db_path, int(user["id"]), "Welcome back to FreshConnect.")
            push_notification("success", "Logged in successfully.")
            log_event(logger, "login_success", f"email={email}", user=str(user["id"]))
            st.rerun()
    with st.expander("Forgot password?"):
        st.info("Reset flow is not wired yet. For now, use signup OTP simulation and demo access for testing.")
    if st.button("Need an account? Switch to Signup", key="to_signup", use_container_width=True):
        st.session_state.auth_mode = "signup"
        st.rerun()


def _render_signup(config, logger) -> None:
    st.subheader("Create account")
    with st.form("signup_form", clear_on_submit=False):
        username = st.text_input("Username", placeholder="fresh_user")
        email = st.text_input("Email", placeholder="you@example.com")
        show_password = st.checkbox("Show password", key="signup_show_password")
        password = st.text_input("Password", type="default" if show_password else "password")
        confirm_password = st.text_input(
            "Confirm password", type="default" if show_password else "password"
        )
        diet = st.selectbox("Diet", ["Flexible", "Vegetarian", "Vegan", "Eggetarian", "Non-Vegetarian"])
        preferences = st.multiselect(
            "Preferences",
            ["Healthy meals", "Local produce", "Budget friendly", "Quick recipes"],
        )
        dislikes = st.multiselect(
            "Dislikes",
            ["Capsicum", "Prawn", "Egg", "Milk", "Paneer", "Spinach", "Rice"],
        )
        location = st.text_input("Location", placeholder="Coimbatore")
        uploaded = st.file_uploader("Profile image (optional)", type=["png", "jpg", "jpeg"])
        accepted = st.checkbox("I agree to the terms and privacy policy")
        otp = st.text_input("OTP simulation", placeholder="123456")
        score, label = password_strength(password)
        st.progress(min(score / 5, 1.0))
        st.caption("Password strength: " + label)
        submitted = st.form_submit_button("Create account", use_container_width=True)
        if submitted:
            if is_rate_limited("signup_submit", 2):
                st.warning("Please wait a moment before trying again.")
                return
            error = (
                validate_username(username)
                or validate_email(email)
                or validate_password(password)
                or validate_confirm_password(password, confirm_password)
                or validate_terms(accepted)
                or validate_otp(otp)
            )
            if uploaded is not None:
                upload_error = validate_upload(uploaded.name, len(uploaded.getvalue()), config)
                error = error or upload_error
            if error:
                st.error(error)
                return
            try:
                profile_image_path = ""
                if uploaded is not None:
                    saved_media = save_media_upload(uploaded.name, uploaded.getvalue(), config, "profiles")
                    profile_image_path = str(saved_media)
                register_user(
                    config.db_path,
                    username=username,
                    email=email,
                    password=password,
                    diet=diet,
                    preferences=preferences,
                    dislikes=dislikes,
                    profile_image_path=profile_image_path,
                    location=location,
                )
            except Exception as exc:
                log_event(logger, "signup_failed", str(exc), user=email.lower())
                st.error("Unable to create account. Email may already exist.")
                return
            push_notification("success", "Account created. Please login.")
            log_event(logger, "signup_success", f"email={email}")
            st.session_state.auth_mode = "login"
            st.rerun()
    if st.button("Already have an account? Go to Login", key="to_login", use_container_width=True):
        st.session_state.auth_mode = "login"
        st.rerun()
