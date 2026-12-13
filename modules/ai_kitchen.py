from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Union

import streamlit as st

from modules.notifications import push_notification
from services.notification_service import create_notification
from services.recipe_service import (
    INGREDIENT_EMOJIS,
    all_ingredient_options,
    detect_ingredients,
    detector_available,
    generate_recipes,
    ingredient_catalog,
)
from utils.file_handler import save_temp_upload, validate_upload
from utils.logger import log_event

try:
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    Image = None
    ImageDraw = None


def _init_ai_state(user) -> None:
    source_signature = (
        user.get("diet", "Flexible"),
        tuple(user.get("allergies", [])),
        tuple(user.get("preferences", [])),
        tuple(user.get("dislikes", [])),
    )
    if "ai_detected_items" not in st.session_state:
        st.session_state["ai_detected_items"] = []
    if "ai_detector_status" not in st.session_state:
        st.session_state["ai_detector_status"] = "idle"
    if "ai_manual_ingredients" not in st.session_state:
        st.session_state["ai_manual_ingredients"] = []
    if "ai_profile_filters" not in st.session_state or st.session_state.get("ai_profile_signature") != source_signature:
        st.session_state["ai_profile_filters"] = {
            "diet": user.get("diet", "Flexible"),
            "allergies": user.get("allergies", []),
            "preferences": user.get("preferences", []),
            "dislikes": user.get("dislikes", []),
        }
        st.session_state["ai_profile_signature"] = source_signature
    if "ai_generated_recipes" not in st.session_state:
        st.session_state["ai_generated_recipes"] = []
    if "ai_last_upload" not in st.session_state:
        st.session_state["ai_last_upload"] = ""
    if "saved_recipes" not in st.session_state:
        st.session_state["saved_recipes"] = []


def render_ai_kitchen(config, logger, user) -> None:
    _init_ai_state(user)
    st.markdown(
        """
        <div class="fc-hero">
            <div class="fc-eyebrow">AI Kitchen</div>
            <h1>🧠 Ingredient Detection And Recipe Engine</h1>
            <p>Upload, detect, filter with your profile, and generate deterministic recipes without introducing any new AI model dependency.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    upload_col, builder_col = st.columns([1.1, 0.9], gap="large")
    with upload_col:
        _render_detection_panel(config, logger, user)
    with builder_col:
        _render_builder_panel(user)

    filter_col, recipe_col = st.columns([0.95, 1.05], gap="large")
    with filter_col:
        _render_profile_filters(user)
    with recipe_col:
        _render_recipe_engine(config, logger, user)

    _render_recipe_cards(config, logger, user)


def _render_detection_panel(config, logger, user) -> None:
    st.markdown("### Step 1: Detect Ingredients")
    min_confidence = st.slider("Confidence threshold", 0.0, 1.0, 0.5, 0.05, key="ai_threshold")
    uploaded = st.file_uploader("Upload an image", type=["png", "jpg", "jpeg"], key="ai_upload")
    if st.button("Detect ingredients", key="ai_detect_button", use_container_width=True):
        log_event(logger, "ai_detect_start", "started", user=str(user["id"]))
        if uploaded is None:
            st.session_state["ai_detector_status"] = "no_file"
            st.warning("Upload an image before running detection.")
            return
        error = validate_upload(uploaded.name, len(uploaded.getvalue()), config)
        if error:
            st.session_state["ai_detector_status"] = "invalid_upload"
            st.error(error)
            return
        saved_path = save_temp_upload(uploaded.name, uploaded.getvalue(), config)
        detections, status = detect_ingredients(uploaded, saved_path, min_confidence)
        st.session_state["ai_last_upload"] = str(saved_path)
        st.session_state["ai_detected_items"] = detections
        st.session_state["ai_detector_status"] = status
        if status == "ready":
            log_event(logger, "ai_detect_success", f"count={len(detections)}", user=str(user["id"]))
            push_notification("success", f"Detected {len(detections)} ingredient(s).")
        elif status == "unavailable":
            log_event(logger, "ai_detect_unavailable", "adapter missing", user=str(user["id"]))
            push_notification("info", "Detector model is unavailable. You can continue manually.")
        else:
            log_event(logger, "ai_detect_error", "detector failed", user=str(user["id"]))
            push_notification("warning", "Detection failed. Continue with manual ingredients.")

    _render_detection_feedback()


def _render_detection_feedback() -> None:
    status = st.session_state["ai_detector_status"]
    if status == "unavailable":
        st.info("`model/detector.py` is not available right now. Manual ingredient selection remains fully usable.")
    elif status == "error":
        st.error("Detector execution failed. Manual ingredient selection remains available.")
    elif status == "no_file":
        st.info("Upload an image to attempt detection.")
    elif status == "invalid_upload":
        st.warning("Please provide a valid image file under the configured upload limit.")
    elif status == "ready" and st.session_state["ai_detected_items"]:
        saved_path = st.session_state.get("ai_last_upload")
        if saved_path:
            boxed = _draw_bounding_boxes(Path(saved_path), st.session_state["ai_detected_items"])
            if boxed is not None:
                st.image(boxed, use_container_width=True, caption="Detection preview")
        for item in st.session_state["ai_detected_items"]:
            st.markdown(
                f"""
                <div class="fc-card">
                    <h3>{item['emoji']} {item['label']}</h3>
                    <p class="fc-muted">Confidence: {int(float(item['confidence']) * 100)}%</p>
                    <p class="fc-muted">Bounding box: {item.get('bbox') or 'Not available'}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        availability = "ready" if detector_available() else "missing"
        st.caption(f"Detector adapter status: {availability}")


def _draw_bounding_boxes(image_path: Path, detected_items: List[Dict[str, Union[str, float, tuple, None]]]):
    if Image is None or ImageDraw is None or not image_path.exists():
        return None
    try:
        image = Image.open(image_path).convert("RGB")
    except Exception:
        return None
    draw = ImageDraw.Draw(image)
    for item in detected_items:
        bbox = item.get("bbox")
        if bbox:
            draw.rectangle(bbox, outline=(45, 140, 79), width=4)
            draw.text((bbox[0], max(0, bbox[1] - 18)), str(item["label"]), fill=(25, 51, 36))
    return image


def _render_builder_panel(user) -> None:
    st.markdown("### Step 2: Build Ingredient List")
    query = st.text_input("Search ingredients", placeholder="tomato, paneer, rice", key="ai_search_ingredients")
    selected: List[str] = []
    catalog = ingredient_catalog()
    for category, items in catalog.items():
        filtered = [item for item in items if not query or query.lower() in item.lower()]
        selected.extend(
            st.multiselect(
                category,
                filtered,
                default=[item for item in st.session_state["ai_manual_ingredients"] if item in filtered],
                key=f"ai_multi_{category}",
                placeholder=f"Select {category.lower()} ingredients",
            )
        )
    st.session_state["ai_manual_ingredients"] = sorted(set(selected))
    if st.session_state["ai_manual_ingredients"]:
        st.markdown(
            "".join(
                [
                    f'<span class="fc-chip">{INGREDIENT_EMOJIS.get(item, "🥘")} {item}</span>'
                    for item in st.session_state["ai_manual_ingredients"]
                ]
            ),
            unsafe_allow_html=True,
        )
    st.caption(f"Profile diet: {user.get('diet', 'Flexible')} | Preferences: {', '.join(user.get('preferences', [])) or 'None'}")


def _render_profile_filters(user) -> None:
    st.markdown("### Step 3: Profile Filters")
    profile_filters = st.session_state["ai_profile_filters"]
    options = all_ingredient_options()
    diet_options = ["Flexible", "Vegetarian", "Vegan", "Eggetarian", "Non-Vegetarian"]
    current_diet = profile_filters.get("diet", user.get("diet", "Flexible"))
    profile_filters["diet"] = st.selectbox(
        "Diet",
        diet_options,
        index=diet_options.index(current_diet) if current_diet in diet_options else 0,
        key="ai_filter_diet",
    )
    profile_filters["allergies"] = st.multiselect(
        "Allergies",
        options,
        default=profile_filters.get("allergies", []),
        key="ai_filter_allergies",
    )
    profile_filters["dislikes"] = st.multiselect(
        "Dislikes",
        options,
        default=profile_filters.get("dislikes", []),
        key="ai_filter_dislikes",
    )
    profile_filters["preferences"] = user.get("preferences", [])
    st.session_state["ai_profile_filters"] = profile_filters
    st.info("These filters apply immediately to recipe generation. Profile page remains the source of truth for saved preferences.")


def _render_recipe_engine(config, logger, user) -> None:
    st.markdown("### Step 4: Recipe Engine")
    cuisine = st.selectbox("Cuisine", ["South Indian", "North Indian", "Continental", "Asian", "Fusion"], key="ai_cuisine")
    cooking_mode = st.selectbox("Cooking mode", ["Quick", "Home-style", "Healthy", "Party"], key="ai_mode")
    recipe_count = st.selectbox("Recipe count", [5, 10, 20], index=0, key="ai_recipe_count")
    custom_prompt = st.text_area(
        "Custom prompt",
        placeholder="Use known tags like high-protein, kid-friendly, spicy, low-oil.",
        key="ai_custom_prompt",
    )
    if st.button("Generate recipes", key="ai_generate_button", use_container_width=True):
        recipes = generate_recipes(
            profile_filters=st.session_state["ai_profile_filters"],
            detected_items=st.session_state["ai_detected_items"],
            manual_items=st.session_state["ai_manual_ingredients"],
            options={
                "cuisine": cuisine,
                "diet": st.session_state["ai_profile_filters"]["diet"],
                "cooking_mode": cooking_mode,
                "recipe_count": recipe_count,
                "custom_prompt": custom_prompt,
            },
        )
        st.session_state["ai_generated_recipes"] = recipes
        push_notification("success", f"Generated {len(recipes)} recipe(s).")
        create_notification(config.db_path, int(user["id"]), f"{len(recipes)} recipes generated in AI Kitchen.")
        log_event(logger, "ai_recipe_generate", f"count={len(recipes)}", user=str(user["id"]))


def _recipe_to_text(recipe: Dict[str, Union[str, int, List[str]]]) -> str:
    return (
        f"Name: {recipe['name']}\n"
        f"Ingredients: {', '.join(recipe['ingredients'])}\n"
        f"Steps:\n- " + "\n- ".join(recipe["steps"]) + "\n"
        f"Calories: {recipe['calories']}\n"
        f"Time: {recipe['time']} mins\n"
        f"Difficulty: {recipe['difficulty']}\n"
        f"Diet: {recipe['diet']}\n"
        f"Cooking mode: {recipe['cooking_mode']}\n"
    )


def _render_recipe_cards(config, logger, user) -> None:
    recipes = st.session_state["ai_generated_recipes"]
    if not recipes:
        st.info("Recipes will appear here once you generate them.")
        return

    st.markdown("### Recipe Output")
    for index, recipe in enumerate(recipes):
        ingredient_tags = "".join(
            [
                f'<span class="fc-chip">{INGREDIENT_EMOJIS.get(item, "🥘")} {item}</span>'
                for item in recipe["ingredients"]
            ]
        )
        st.markdown(
            f"""
            <div class="fc-card">
                <h3>{recipe['name']}</h3>
                <p class="fc-muted">Calories: {recipe['calories']} | Time: {recipe['time']} mins | Difficulty: {recipe['difficulty']}</p>
                <p class="fc-muted">Diet: {recipe['diet']} | Cooking mode: {recipe['cooking_mode']}</p>
                <div class="fc-chip-row">{ingredient_tags}</div>
                <p class="fc-muted"><strong>Steps:</strong> {' | '.join(recipe['steps'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        save_col, download_col, regen_col = st.columns(3)
        with save_col:
            if st.button("❤️ Save", key=f"ai_save_recipe_{index}", use_container_width=True):
                st.session_state["saved_recipes"].append(recipe)
                create_notification(config.db_path, int(user["id"]), f"Saved recipe: {recipe['name']}")
                push_notification("success", f"Saved {recipe['name']}.")
                log_event(logger, "ai_recipe_save", recipe["name"], user=str(user["id"]))
        with download_col:
            st.download_button(
                "📥 Download",
                data=_recipe_to_text(recipe),
                file_name=f"freshconnect_recipe_{index + 1}.txt",
                mime="text/plain",
                key=f"ai_download_recipe_{index}",
                use_container_width=True,
                on_click=lambda recipe_name=recipe["name"]: log_event(
                    logger, "ai_recipe_download", str(recipe_name), user=str(user["id"])
                ),
            )
        with regen_col:
            if st.button("🔄 Regenerate", key=f"ai_regen_recipe_{index}", use_container_width=True):
                st.session_state["ai_generated_recipes"] = recipes[1:] + recipes[:1]
                push_notification("info", "Recipe order regenerated.")
                st.rerun()
