from __future__ import annotations

import importlib.util
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union


INGREDIENT_CATEGORIES: Dict[str, List[str]] = {
    "Veg": ["Tomato", "Onion", "Carrot", "Spinach", "Potato", "Capsicum", "Beans", "Peas"],
    "Non-veg": ["Chicken", "Egg", "Fish", "Prawn"],
    "Dairy": ["Milk", "Paneer", "Cheese", "Curd"],
    "Spices": ["Turmeric", "Chili Powder", "Cumin", "Pepper", "Garam Masala"],
    "Oils": ["Olive Oil", "Sunflower Oil", "Ghee", "Coconut Oil"],
    "Pantry": ["Rice", "Pasta", "Bread", "Flour", "Lentils"],
}

INGREDIENT_EMOJIS = {
    "Tomato": "🍅",
    "Onion": "🧅",
    "Carrot": "🥕",
    "Spinach": "🥬",
    "Potato": "🥔",
    "Capsicum": "🫑",
    "Beans": "🫛",
    "Peas": "🫛",
    "Chicken": "🍗",
    "Egg": "🥚",
    "Fish": "🐟",
    "Prawn": "🦐",
    "Milk": "🥛",
    "Paneer": "🧀",
    "Cheese": "🧀",
    "Curd": "🥣",
    "Turmeric": "🟡",
    "Chili Powder": "🌶️",
    "Cumin": "🌱",
    "Pepper": "⚫",
    "Garam Masala": "✨",
    "Olive Oil": "🫒",
    "Sunflower Oil": "🌻",
    "Ghee": "🧈",
    "Coconut Oil": "🥥",
    "Rice": "🍚",
    "Pasta": "🍝",
    "Bread": "🍞",
    "Flour": "🌾",
    "Lentils": "🥣",
    "Salt": "🧂",
    "Oil": "🛢️",
    "Mixed Spices": "🌶️",
}

DETECT_DEFAULTS = {
    "Tomato": (0.92, (60, 50, 220, 210)),
    "Onion": (0.87, (250, 90, 410, 250)),
    "Carrot": (0.84, (440, 140, 600, 320)),
    "Spinach": (0.79, (640, 120, 860, 360)),
}

RecipeItem = Dict[str, Union[str, int, List[str]]]
DetectionItem = Dict[str, Union[str, float, Tuple[int, int, int, int], None]]


def ingredient_catalog() -> Dict[str, List[str]]:
    return INGREDIENT_CATEGORIES


@lru_cache(maxsize=1)
def load_detector():
    detector_path = Path(__file__).resolve().parent.parent / "model" / "detector.py"
    if not detector_path.exists():
        return None
    spec = importlib.util.spec_from_file_location("freshconnect_detector", str(detector_path))
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "detect"):
        return None
    return module


def detector_available() -> bool:
    return load_detector() is not None


def detect_ingredients(uploaded_file, saved_path: Path, min_confidence: float) -> Tuple[List[DetectionItem], str]:
    detector = load_detector()
    if detector is None:
        return [], "unavailable"
    try:
        raw_result = detector.detect(str(saved_path), min_confidence)
    except TypeError:
        try:
            raw_result = detector.detect(uploaded_file, min_confidence)
        except Exception:
            return [], "error"
    except Exception:
        return [], "error"

    normalized = normalize_detections(raw_result, min_confidence)
    return normalized, "ready"


def normalize_detections(raw_result, min_confidence: float) -> List[DetectionItem]:
    normalized: List[DetectionItem] = []
    if not isinstance(raw_result, list):
        return normalized

    for item in raw_result:
        label: Optional[str] = None
        confidence: float = 0.0
        bbox: Optional[Tuple[int, int, int, int]] = None
        emoji = "🌿"

        if isinstance(item, dict):
            label = str(item.get("label") or item.get("name") or "").strip() or None
            confidence = float(item.get("confidence", 0.0) or 0.0)
            raw_bbox = item.get("bbox")
            if isinstance(raw_bbox, (list, tuple)) and len(raw_bbox) == 4:
                bbox = tuple(int(value) for value in raw_bbox)  # type: ignore[assignment]
            emoji = str(item.get("emoji") or INGREDIENT_EMOJIS.get(label or "", "🌿"))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            label = str(item[0]).strip() or None
            confidence = float(item[1] or 0.0)
            if len(item) >= 3 and isinstance(item[2], (list, tuple)) and len(item[2]) == 4:
                bbox = tuple(int(value) for value in item[2])  # type: ignore[assignment]
            emoji = INGREDIENT_EMOJIS.get(label or "", "🌿")
        elif isinstance(item, str):
            label = item.strip() or None
            default = DETECT_DEFAULTS.get(label or "", (0.75, None))
            confidence = float(default[0])
            bbox = default[1]
            emoji = INGREDIENT_EMOJIS.get(label or "", "🌿")

        if label is None or confidence < min_confidence:
            continue
        normalized.append(
            {
                "label": label,
                "confidence": round(confidence, 3),
                "emoji": emoji,
                "bbox": bbox,
            }
        )
    return normalized


def all_ingredient_options() -> List[str]:
    items: List[str] = []
    for category_items in INGREDIENT_CATEGORIES.values():
        items.extend(category_items)
    items.extend(["Salt", "Oil", "Mixed Spices"])
    return sorted(set(items))


def apply_profile_filters(items: List[str], profile_filters: Dict[str, Union[str, List[str]]]) -> List[str]:
    allergies = set(profile_filters.get("allergies", []))
    dislikes = set(profile_filters.get("dislikes", []))
    diet = str(profile_filters.get("diet", "Flexible"))
    filtered: List[str] = []
    non_veg = {"Chicken", "Fish", "Prawn"}
    dairy = {"Milk", "Paneer", "Cheese", "Curd", "Ghee"}
    for item in items:
        if item in allergies or item in dislikes:
            continue
        if diet == "Vegetarian" and item in non_veg.union({"Egg"}):
            continue
        if diet == "Vegan" and item in non_veg.union({"Egg"}).union(dairy):
            continue
        if diet == "Eggetarian" and item in non_veg:
            continue
        filtered.append(item)
    return filtered


def _prompt_flags(custom_prompt: str) -> List[str]:
    lower_prompt = custom_prompt.lower()
    flags = []
    for token in ["high-protein", "kid-friendly", "spicy", "low-oil"]:
        if token in lower_prompt:
            flags.append(token)
    return flags


def generate_recipes(
    profile_filters: Dict[str, Union[str, List[str]]],
    detected_items: List[DetectionItem],
    manual_items: List[str],
    options: Dict[str, Union[str, int, List[str]]],
) -> List[RecipeItem]:
    pantry_items = INGREDIENT_CATEGORIES["Pantry"]
    prioritized: List[str] = []
    for item in detected_items:
        label = str(item.get("label") or "").strip()
        if label and label not in prioritized:
            prioritized.append(label)
    for item in manual_items + pantry_items:
        if item not in prioritized:
            prioritized.append(item)

    filtered = apply_profile_filters(prioritized, profile_filters)
    for default_item in ["Salt", "Oil", "Mixed Spices"]:
        if default_item not in filtered:
            filtered.append(default_item)
    if not filtered:
        filtered = ["Rice", "Salt", "Oil", "Mixed Spices"]

    flags = _prompt_flags(str(options.get("custom_prompt", "")))
    cuisine = str(options.get("cuisine", "Fusion"))
    cooking_mode = str(options.get("cooking_mode", "Home-style"))
    diet = str(profile_filters.get("diet", options.get("diet", "Flexible")))
    recipe_count = int(options.get("recipe_count", 5))

    templates = [
        ("Harvest Bowl", "Easy", 320, 20),
        ("Market Curry", "Medium", 410, 35),
        ("Pantry Stir Fry", "Easy", 280, 18),
        ("Village Rice", "Easy", 360, 24),
        ("Garden Wrap", "Medium", 390, 28),
        ("Comfort Soup", "Easy", 250, 22),
        ("Quick Tawa Mix", "Easy", 300, 16),
    ]
    recipes: List[RecipeItem] = []
    for index in range(recipe_count):
        template = templates[index % len(templates)]
        featured = filtered[index % len(filtered)]
        core_ingredients = [featured] + filtered[: min(6, len(filtered))]
        steps = [
            f"Prep {', '.join(core_ingredients[:3])} and keep seasonings ready.",
            f"Cook in {cooking_mode.lower()} style with {cuisine.lower()} flavor cues.",
            _final_step(flags),
        ]
        calories = template[2] + (12 if "high-protein" in flags else 0) - (20 if "low-oil" in flags else 0)
        name_prefix = "Spicy" if "spicy" in flags else "Fresh"
        if "kid-friendly" in flags:
            name_prefix = "Family"
        recipes.append(
            {
                "name": f"{name_prefix} {featured} {template[0]}",
                "ingredients": core_ingredients,
                "steps": steps,
                "calories": max(calories + index * 6, 180),
                "time": template[3] + index,
                "difficulty": template[1],
                "diet": diet,
                "cooking_mode": cooking_mode,
            }
        )
    return recipes


def _final_step(flags: List[str]) -> str:
    if "low-oil" in flags:
        return "Finish with salt, a light touch of oil, and mixed spices."
    if "spicy" in flags:
        return "Finish with salt, oil, mixed spices, and an extra spicy tempering."
    if "kid-friendly" in flags:
        return "Finish with salt, oil, and mixed spices while keeping the flavor gentle."
    return "Finish with salt, oil, and mixed spices."
