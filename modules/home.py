from __future__ import annotations

import random
import time
from pathlib import Path
from typing import List, Tuple

import streamlit as st

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    Image = None
    ImageDraw = None
    ImageFont = None


ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
HOME_CARDS: List[Tuple[str, str, str]] = [
    ("🧠 AI Kitchen", "Detect ingredients and prepare structured recipes with stable fallbacks.", "AI Kitchen"),
    ("🛒 Marketplace", "List produce, buy local items, and move toward transactional trade flows.", "Marketplace"),
    ("🥦 Veg Exchange", "Swap what you have with what nearby users need through simple matching.", "Veg Exchange"),
]


def _ensure_assets() -> List[Path]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    paths: List[Path] = []
    for index in range(1, 4):
        path = ASSETS_DIR / f"home_slide_{index}.png"
        paths.append(path)
        if path.exists() or Image is None or ImageDraw is None:
            continue
        image = Image.new("RGB", (1280, 720), color=(245 - index * 10, 252, 245 - index * 8))
        draw = ImageDraw.Draw(image)
        for _ in range(14):
            x0 = random.randint(0, 1160)
            y0 = random.randint(0, 600)
            radius = random.randint(30, 110)
            color = (
                random.randint(45, 90),
                random.randint(150, 210),
                random.randint(80, 135),
            )
            draw.ellipse((x0, y0, x0 + radius, y0 + radius), fill=color)
        try:
            title_font = ImageFont.truetype("arial.ttf", 56)
            sub_font = ImageFont.truetype("arial.ttf", 28)
        except Exception:
            title_font = ImageFont.load_default()
            sub_font = ImageFont.load_default()
        draw.rounded_rectangle((90, 85, 1180, 635), radius=40, fill=(255, 255, 255, 185))
        title = ["Farm to Home", "Cook with AI", "Trade Fresh Daily"][index - 1]
        subtitle = ["Community-powered kitchen flow", "Smart ingredient discovery", "Local exchange made simple"][index - 1]
        draw.text((150, 230), title, fill=(24, 50, 37), font=title_font)
        draw.text((155, 315), subtitle, fill=(45, 140, 79), font=sub_font)
        image.save(path)
    return paths


def render_home(user, config, unread_count: int) -> None:
    slides = _ensure_assets()
    slide_index = int(time.time() / 2) % len(slides) if slides else 0
    st.markdown(
        f"""
        <div class="fc-hero">
            <div class="fc-eyebrow">FreshConnect Dashboard</div>
            <h1>🌱 Welcome back, {user.get('username', 'friend')}</h1>
            <p>One clean workspace for recipes, local trading, and community exchange on top of a modular, DB-backed system.</p>
            <div class="fc-chip-row">
                <span class="fc-chip">DB ready</span>
                <span class="fc-chip">Logs live</span>
                <span class="fc-chip">Unread {unread_count}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if slides:
        st.image(str(slides[slide_index]), use_container_width=True)
        st.markdown(
            """
            <script>
            setTimeout(function() {
                window.parent.location.reload();
            }, 2000);
            </script>
            """,
            unsafe_allow_html=True,
        )
    stat1, stat2, stat3 = st.columns(3)
    with stat1:
        st.markdown(
            f'<div class="fc-stat"><div class="fc-muted">Coins</div><div class="fc-stat-value">{user.get("coins", 0)}</div></div>',
            unsafe_allow_html=True,
        )
    with stat2:
        st.markdown(
            f'<div class="fc-stat"><div class="fc-muted">Unread Alerts</div><div class="fc-stat-value">{unread_count}</div></div>',
            unsafe_allow_html=True,
        )
    with stat3:
        st.markdown(
            f'<div class="fc-stat"><div class="fc-muted">Backups Folder</div><div class="fc-stat-value">{config.backup_path.name}</div></div>',
            unsafe_allow_html=True,
        )
    st.markdown("### Explore")
    cols = st.columns(3)
    for index, (title, description, target) in enumerate(HOME_CARDS):
        with cols[index]:
            st.markdown(
                f"""
                <div class="fc-card">
                    <h3>{title}</h3>
                    <p class="fc-muted">{description}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(f"Open {target}", key=f"open_{target}", use_container_width=True):
                st.session_state.page = target
                st.rerun()
