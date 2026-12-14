"""Backend logic for LabelLens (Open Food Facts, thresholds, barcode decoding, and demo data)."""

import io
import time
import requests

# Request header and base URL for Open Food Facts API
HEAD = {"User-Agent": "LabelLens-StudentProject/1.0"}
BASE = "https://world.openfoodfacts.org"

# Nutrient key: (display label, high limit per 100 g, daily limit in grams)
RULES = {
    "sugars_100g": ("Sugar", 22.5, 50),
    "salt_100g": ("Salt", 1.5, 5),
    "saturated-fat_100g": ("Saturated fat", 5.0, 20),
}

# Rows shown in the per-100g nutrition table
NUTRITION_KEYS = {
    "Energy (kcal)": "energy-kcal_100g",
    "Fat (g)": "fat_100g",
    "Saturated fat (g)": "saturated-fat_100g",
    "Carbs (g)": "carbohydrates_100g",
    "Sugar (g)": "sugars_100g",
    "Protein (g)": "proteins_100g",
    "Salt (g)": "salt_100g",
}

# Simple in-memory cache so repeated searches are fast (expires after 1 hour)
_CACHE = {}
_CACHE_TTL = 3600


def sample(name, grade, kcal, sugar, salt, fat, allergens):
    """Build one offline sample product dictionary."""
    return {
        "product_name": name + " (sample data)",
        "nutriscore_grade": grade,
        "ingredients_text": "Offline sample for demo only",
        "allergens_tags": allergens,
        "is_sample": True,
        "nutriments": {
            "energy-kcal_100g": kcal,
            "sugars_100g": sugar,
            "salt_100g": salt,
            "saturated-fat_100g": fat,
        },
    }


SAMPLES = [
    sample("Choco Biscuit", "e", 480, 32, 0.6, 11, ["en:gluten", "en:milk"]),
    sample("Plain Oats", "a", 375, 1, 0.02, 1.2, ["en:gluten"]),
]


def search_products(query):
    """Search Open Food Facts by barcode (digits) or product name."""
    query = query.strip()
    if not query:
        return []

    now = time.time()
    if query in _CACHE:
        saved_time, saved_items = _CACHE[query]
        if now - saved_time < _CACHE_TTL:
            return saved_items

    if query.isdigit():
        r = requests.get(f"{BASE}/api/v2/product/{query}.json", headers=HEAD, timeout=15)
        if r.status_code == 404:
            items = []
        else:
            r.raise_for_status()
            data = r.json()
            items = [data["product"]] if data.get("status") == 1 else []
    else:
        r = requests.get(
            f"{BASE}/cgi/search.pl",
            headers=HEAD,
            timeout=15,
            params={
                "search_terms": query,
                "search_simple": 1,
                "action": "process",
                "json": 1,
                "page_size": 8,
            },
        )
        r.raise_for_status()
        items = [p for p in r.json().get("products", []) if p.get("product_name")]

    _CACHE[query] = (now, items)
    return items


def to_number(value):
    """Safely convert a nutrient value to float, or return None if missing."""
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_nutrient_cards(product):
    """Return card data (label, value, is_high, percent_of_high) for sugar, salt, fat."""
    nutriments = product.get("nutriments", {})
    cards = []
    for key, (label, high_limit, _) in RULES.items():
        val = to_number(nutriments.get(key))
        if val is None:
            cards.append({
                "key": key,
                "label": label,
                "value": None,
                "text": "No data",
                "is_high": False,
                "percent": 0,
            })
        else:
            # Cap gauge percentage at 100% when value exceeds 1.5x the high threshold
            pct = min(round((val / (high_limit * 1.5)) * 100, 1), 100)
            cards.append({
                "key": key,
                "label": label,
                "value": round(val, 2),
                "text": f"{val:.1f} g",
                "is_high": val > high_limit,
                "percent": pct,
            })
    return cards


def get_nutrition_rows(product):
    """Build rows for the per-100g nutrition table."""
    nutriments = product.get("nutriments", {})
    rows = []
    for label, key in NUTRITION_KEYS.items():
        val = to_number(nutriments.get(key))
        is_high = False
        if val is not None and key in RULES:
            is_high = val > RULES[key][1]
        if val is None:
            display = "No data"
        elif key == "energy-kcal_100g":
            display = f"{val:.0f} kcal"
        else:
            display = f"{val:.2f} g"
        rows.append({"nutrient": label, "per_100g": display, "is_high": is_high})
    return rows


def get_allergens(product):
    """Return clean allergen names from Open Food Facts tags."""
    tags = product.get("allergens_tags") or []
    return [tag.split(":")[-1].replace("-", " ").title() for tag in tags]


def get_nutriscore(product):
    """Return uppercase Nutri-Score letter ('A'-'E') or None."""
    grade = str(product.get("nutriscore_grade") or "").strip().lower()
    return grade.upper() if grade in ("a", "b", "c", "d", "e") else None


def decode_barcode(image_bytes):
    """Read a barcode string from uploaded image bytes using pyzbar."""
    try:
        from PIL import Image
        from pyzbar.pyzbar import decode
    except ImportError:
        return None, "pyzbar is not available. Type the barcode instead."

    try:
        image = Image.open(io.BytesIO(image_bytes))
        found = decode(image)
        if found:
            return found[0].data.decode("utf-8", errors="ignore"), None
        return None, "Barcode not detected. Try a closer, sharper photo."
    except Exception:
        return None, "Could not read image. Try a JPG or PNG photo."


def make_log_entry(product, grams):
    """Create a daily intake row for the chosen product and portion size."""
    nutriments = product.get("nutriments", {})
    entry = {
        "Food": product.get("product_name", "Unnamed"),
        "Grams": int(grams),
    }
    for key, (label, _, _) in RULES.items():
        val = to_number(nutriments.get(key)) or 0.0
        entry[label] = round(val * grams / 100.0, 2)
    return entry


def summarize_daily_log(log_entries):
    """Return total grams and limit progress for Sugar, Salt, and Saturated fat."""
    summary = []
    for label, _, daily_limit in RULES.values():
        total = round(sum(row.get(label, 0.0) for row in log_entries), 2)
        pct = min(round((total / daily_limit) * 100, 1), 100) if daily_limit else 0
        summary.append({
            "label": label,
            "total": total,
            "limit": daily_limit,
            "percent": pct,
            "over": total > daily_limit,
        })
    return summary
