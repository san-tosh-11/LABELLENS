import requests, pandas as pd, streamlit as st

st.set_page_config("LabelLens", "🥗", layout="wide")
st.markdown("""<style>
.stApp{background:radial-gradient(circle at 10% 0,#143d2e,#07090f 45%);color:#f4f7f5}
h1,h2,h3,p,label,[data-testid="stMetricValue"]{color:#f4f7f5!important}
.hero{font-size:3.4rem;font-weight:900;background:linear-gradient(90deg,#a3ff6f,#2ee6d6);-webkit-background-clip:text;color:transparent}
.card{background:#ffffff10;border:1px solid #ffffff25;border-radius:18px;padding:16px;margin:6px 0}
.bad{border-color:#ff4d5e;background:#ff4d5e30}
.big{font-size:1.8rem;font-weight:800}
button p,input{color:#111!important}
</style>""", unsafe_allow_html=True)

HEAD = {"User-Agent": "LabelLens-StudentProject/1.0"}
BASE = "https://world.openfoodfacts.org"
# nutrient key: (label, high per 100 g, daily limit)
RULES = {"sugars_100g": ("Sugar", 22.5, 50), "salt_100g": ("Salt", 1.5, 5),
         "saturated-fat_100g": ("Saturated fat", 5, 20)}

def sample(name, grade, kcal, sugar, salt, fat, allergens):
    return {"product_name": name + " (sample data)", "nutriscore_grade": grade,
            "ingredients_text": "Offline sample for demo only", "allergens_tags": allergens,
            "nutriments": {"energy-kcal_100g": kcal, "sugars_100g": sugar,
                           "salt_100g": salt, "saturated-fat_100g": fat}}

SAMPLES = [sample("Choco Biscuit", "e", 480, 32, 0.6, 11, ["en:gluten", "en:milk"]),
           sample("Plain Oats", "a", 375, 1, 0.02, 1.2, ["en:gluten"])]

@st.cache_data(ttl=3600, show_spinner="Reading the label...")
def search(query):
    if query.isdigit():
        r = requests.get(f"{BASE}/api/v2/product/{query}.json", headers=HEAD, timeout=15)
        if r.status_code == 404:
            return []
        r.raise_for_status()
        data = r.json()
        return [data["product"]] if data.get("status") == 1 else []
    r = requests.get(f"{BASE}/cgi/search.pl", headers=HEAD, timeout=15, params={
        "search_terms": query, "search_simple": 1, "action": "process",
        "json": 1, "page_size": 8})
    r.raise_for_status()
    return [p for p in r.json().get("products", []) if p.get("product_name")]

def picker(key, default=""):
    q = st.text_input("Product name or barcode", default, key=key).strip()
    if st.checkbox("Offline demo mode", key=key + "off"):
        items = SAMPLES
    elif q:
        try:
            items = search(q)
        except (requests.RequestException, ValueError):
            st.error("API not reachable. Retry or tick Offline demo mode.")
            return None
        if not items:
            st.warning("No product found.")
    else:
        return None
    if not items:
        return None
    i = st.selectbox("Choose", range(len(items)), key=key + "sel",
                     format_func=lambda n: f"{items[n].get('product_name', 'Unnamed')} {items[n].get('brands', '')}")
    return items[i]

def card(title, value, bad=False):
    st.markdown(f'<div class="card {"bad" if bad else ""}">{title}<div class="big">{value}</div></div>',
                unsafe_allow_html=True)

def show(p):
    n = p.get("nutriments", {})
    st.subheader(p.get("product_name", "Unnamed"))
    if p.get("image_front_url"):
        st.image(p["image_front_url"], width=160)
    grade = p.get("nutriscore_grade", "")
    card("Nutri-Score", grade.upper() if grade in list("abcde") else "Not available")
    for col, (key, (label, high, _)) in zip(st.columns(3), RULES.items()):
        v = n.get(key)
        with col:
            if v is None:
                card(label, "No data")
            else:
                card(label + (" ⚠ HIGH" if v > high else ""), f"{v:.1f} g", v > high)
    keys = {"Energy (kcal)": "energy-kcal_100g", "Fat (g)": "fat_100g",
            "Saturated fat (g)": "saturated-fat_100g", "Carbs (g)": "carbohydrates_100g",
            "Sugar (g)": "sugars_100g", "Protein (g)": "proteins_100g", "Salt (g)": "salt_100g"}
    st.table(pd.DataFrame({"Per 100 g": [str(n.get(k, "-")) for k in keys.values()]}, index=list(keys)))
    allergens = [a.split(":")[-1].title() for a in p.get("allergens_tags", [])]
    if allergens:
        st.error("Allergens: " + ", ".join(allergens))
    else:
        st.info("No allergens listed. Always check the packet.")
    with st.expander("Ingredients"):
        st.write(p.get("ingredients_text") or "Not available")

st.markdown('<div class="hero">LabelLens 🥗</div><p>Know what is in the packet before you eat it.</p>',
            unsafe_allow_html=True)
st.session_state.setdefault("log", [])
scan, compare, tracker = st.tabs(["🔍 Scan", "⚔️ Compare", "📊 Daily Tracker"])

with scan:
    code = ""
    photo = st.file_uploader("Upload a barcode photo", ["jpg", "jpeg", "png"])
    if photo:
        try:
            from PIL import Image
            from pyzbar.pyzbar import decode
            found = decode(Image.open(photo))
            if found:
                code = found[0].data.decode()
                st.success(f"Barcode: {code}")
            else:
                st.warning("Barcode not detected. Try a closer, sharper photo.")
        except ImportError:
            st.warning("pyzbar is not available. Type the barcode instead.")
    if code and code != st.session_state.get("last_code"):
        st.session_state.one = st.session_state.last_code = code
    p = picker("one")
    if p:
        show(p)
        grams = st.number_input("Grams eaten", 1, 1000, 50)
        if st.button("Add to today's intake"):
            n = p.get("nutriments", {})
            row = {"Food": p.get("product_name"), "Grams": grams}
            for key, (label, _, _) in RULES.items():
                row[label] = round(n.get(key, 0) * grams / 100, 2)
            st.session_state.log.append(row)
            st.toast("Added. Missing values count as 0.")

with compare:
    for col, key in zip(st.columns(2), ["left", "right"]):
        with col:
            item = picker(key)
            if item:
                show(item)

with tracker:
    if st.session_state.log:
        df = pd.DataFrame(st.session_state.log)
        for label, _, limit in RULES.values():
            total = df[label].sum()
            st.write(f"**{label}:** {total:.1f} g of {limit} g")
            st.progress(min(float(total) / limit, 1.0))
        st.dataframe(df, hide_index=True)
        if st.button("Reset day"):
            st.session_state.log = []
            st.rerun()
    else:
        st.info("Nothing logged yet. Add a food from the Scan tab.")
