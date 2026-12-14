"""LabelLens - NiceGUI food-tech lab app for checking nutrition labels."""

from pathlib import Path
import requests
from nicegui import app, run, ui
import logic

# Serve local CSS, GSAP, and animation JS so offline demo mode needs no internet
STATIC_DIR = Path(__file__).parent / "static"
app.add_static_files("/static", str(STATIC_DIR))


def build_nutriscore_html(grade):
    """Build the A-E Nutri-Score pill bar HTML with the active grade highlighted."""
    pills = []
    for letter in ("A", "B", "C", "D", "E"):
        active = "nutri-active" if grade == letter else ""
        pills.append(f'<div class="nutri-pill nutri-{letter.lower()} {active}">{letter}</div>')
    status = f"Grade {grade}" if grade else "Not available"
    return (
        '<div class="flex items-center justify-between gap-4 flex-wrap">'
        '  <div>'
        '    <div class="text-xs uppercase tracking-widest text-slate-400 font-bold">Nutri-Score</div>'
        f'   <div class="text-lg font-extrabold text-white mt-1">{status}</div>'
        '  </div>'
        f' <div class="flex items-center gap-2">{"".join(pills)}</div>'
        '</div>'
    )


def build_gauge_html(card):
    """Build one SVG circular gauge card for Sugar, Salt, or Saturated fat."""
    val = card["value"]
    pct = card["percent"]
    is_high = card["is_high"]

    if val is None:
        stroke = "#475569"
        value_html = '<div class="text-xl font-extrabold text-slate-400 mt-1">No data</div>'
    elif is_high:
        stroke = "#ff4d5e"
        value_html = (
            f'<div class="text-2xl font-black text-rose-400 mt-1 count-num" '
            f'data-target="{val}" data-decimals="1" data-suffix=" g">0.0 g</div>'
        )
    else:
        stroke = "#2ee6d6" if card["label"] == "Salt" else "#a3ff6f"
        value_html = (
            f'<div class="text-2xl font-black text-white mt-1 count-num" '
            f'data-target="{val}" data-decimals="1" data-suffix=" g">0.0 g</div>'
        )

    badge = (
        '<span class="ml-2 px-2 py-0.5 rounded-full text-xs font-bold bg-rose-500/30 text-rose-200">HIGH</span>'
        if is_high else ""
    )
    svg = (
        '<svg class="gauge-svg" viewBox="0 0 100 100">'
        '  <circle class="gauge-track" cx="50" cy="50" r="40"></circle>'
        f' <circle class="gauge-ring" cx="50" cy="50" r="40" stroke="{stroke}" data-percent="{pct}"></circle>'
        '</svg>'
    )
    return (
        '<div class="flex items-center justify-between gap-3">'
        '  <div>'
        f'   <div class="text-sm font-bold text-slate-300">{card["label"]}{badge}</div>'
        f'   {value_html}'
        '    <div class="text-xs text-slate-400 mt-1">per 100 g</div>'
        '  </div>'
        f' {svg}'
        '</div>'
    )


def render_product(container, product):
    """Render a full product breakdown inside the given container and run GSAP motion."""
    container.clear()
    if not product:
        return

    with container:
        if product.get("is_sample"):
            ui.html(
                '<div class="sample-banner anim-card">SAMPLE DATA — Offline Demo Mode (not live Open Food Facts data)</div>',
                sanitize=False,
            )

        # Product header card (title, brand, optional packet image)
        with ui.card().classes("glass-card anim-card w-full p-5"):
            with ui.row().classes("items-center justify-between w-full gap-4 no-wrap"):
                with ui.column().classes("gap-1"):
                    ui.label(product.get("product_name", "Unnamed")).classes("text-2xl font-black text-white")
                    brands = product.get("brands") or ""
                    if brands:
                        ui.label(brands).classes("text-sm text-cyan-300 font-semibold")
                if product.get("image_front_url"):
                    ui.image(product["image_front_url"]).classes("w-20 h-20 rounded-xl object-cover border border-white/20")

        # Nutri-Score A-E bar
        grade = logic.get_nutriscore(product)
        with ui.card().classes("glass-card anim-card w-full p-4"):
            ui.html(build_nutriscore_html(grade), sanitize=False)

        # Sugar, Salt, Saturated fat circular gauges
        with ui.grid(columns=3).classes("w-full gap-3 grid-cols-1 md:grid-cols-3"):
            for card in logic.get_nutrient_cards(product):
                cls = "glass-card anim-card p-4 " + ("card-high" if card["is_high"] else "")
                with ui.card().classes(cls):
                    ui.html(build_gauge_html(card), sanitize=False)

        # Per-100g nutrition table (missing = "No data", high = red text)
        with ui.card().classes("glass-card anim-card w-full p-4"):
            ui.label("Nutrition Table (per 100 g)").classes("text-base font-extrabold text-lime-300 mb-2")
            rows = logic.get_nutrition_rows(product)
            columns = [
                {"name": "nutrient", "label": "Nutrient", "field": "nutrient", "align": "left"},
                {"name": "per_100g", "label": "Per 100 g", "field": "per_100g", "align": "right"},
            ]
            table = ui.table(columns=columns, rows=rows, row_key="nutrient").classes("w-full bg-transparent")
            table.props("flat bordered dark dense")
            table.add_slot(
                "body-cell-per_100g",
                """
                <q-td :props="props">
                    <span :class="props.row.is_high ? 'text-rose-400 font-extrabold' : (props.value === 'No data' ? 'text-slate-400 italic' : 'text-slate-100 font-semibold')">
                        {{ props.value }}
                    </span>
                </q-td>
                """,
            )

        # Allergens and Ingredients
        with ui.card().classes("glass-card anim-card w-full p-4 gap-3"):
            allergens = logic.get_allergens(product)
            if allergens:
                with ui.row().classes("items-center gap-2 p-3 rounded-xl bg-rose-500/20 border border-rose-400/50 w-full"):
                    ui.icon("warning", color="red-4")
                    ui.label("Allergens: " + ", ".join(allergens)).classes("text-rose-200 font-bold")
            else:
                with ui.row().classes("items-center gap-2 p-3 rounded-xl bg-cyan-500/15 border border-cyan-400/40 w-full"):
                    ui.icon("info", color="cyan-3")
                    ui.label("No allergens listed. Always check the packet.").classes("text-cyan-100 font-medium")

            with ui.expansion("Ingredients", icon="science").classes("w-full text-slate-200 font-bold"):
                ui.label(product.get("ingredients_text") or "Not available").classes("text-sm text-slate-300 font-normal")

    # Trigger GSAP card stagger, gauge fill, Nutri-Score pop, and count-up
    ui.run_javascript(f'animateResults("{container.html_id}")')


def build_picker(on_select, with_barcode_upload=False):
    """Create a reusable product search + offline demo + optional barcode scanner box."""
    state = {"items": []}

    with ui.card().classes("glass-card w-full p-5 gap-4"):
        if with_barcode_upload:
            async def handle_upload(e):
                raw = await e.file.read()
                code, err = await run.io_bound(logic.decode_barcode, raw)
                if err:
                    status_label.set_text(err)
                    status_label.set_visibility(True)
                    ui.notify(err, type="warning")
                    return
                query_input.set_value(code)
                ui.notify(f"Barcode detected: {code}", type="positive")
                if offline_box.value:
                    status_label.set_text(f"Barcode {code} detected. Untick Offline demo mode to search online.")
                    status_label.set_visibility(True)
                else:
                    await run_search()

            ui.upload(
                label="Drop a barcode photo here or click + to upload (JPG / PNG)",
                auto_upload=True,
                on_upload=handle_upload,
            ).props('accept=".jpg,.jpeg,.png,image/*" flat').classes("lab-upload w-full")

        with ui.row().classes("w-full items-center gap-3 flex-wrap"):
            query_input = ui.input(
                label="Product name or barcode",
                placeholder="e.g. Nutella or 3017620422003",
            ).props("outlined dark clearable").classes("flex-1 min-w-[200px]")
            search_btn = ui.button("Scan / Search", icon="search").props("color=teal-5 text-color=dark").classes("lab-btn h-12")
            offline_box = ui.checkbox("Offline demo mode").classes("text-lime-300 font-bold")

        status_label = ui.label("").classes("text-sm text-amber-300 font-semibold")
        status_label.set_visibility(False)

        # Laser scan animation box shown only while an API request is running
        loader = ui.html(
            '<div class="laser-box flex items-center justify-center">'
            '  <div class="laser-beam"></div>'
            '  <span class="text-cyan-300 font-bold tracking-widest uppercase text-xs">Scanning product label...</span>'
            '</div>',
            sanitize=False,
        ).classes("w-full")
        loader.set_visibility(False)

        select_box = ui.select(options={}, label="Choose product").props("outlined dark").classes("w-full")
        select_box.set_visibility(False)

        def pick_item(index):
            if index is not None and 0 <= index < len(state["items"]):
                on_select(state["items"][index])
            else:
                on_select(None)

        select_box.on_value_change(lambda e: pick_item(e.value))

        async def run_search():
            status_label.set_visibility(False)

            if offline_box.value:
                state["items"] = logic.SAMPLES
                opts = {i: p.get("product_name", "Sample") for i, p in enumerate(state["items"])}
                select_box.set_options(opts, value=0)
                select_box.set_visibility(True)
                pick_item(0)
                return

            q = (query_input.value or "").strip()
            if not q:
                state["items"] = []
                select_box.set_visibility(False)
                pick_item(None)
                status_label.set_text("Enter a product name or barcode, or tick Offline demo mode.")
                status_label.set_visibility(True)
                return

            # Show laser scanner and call Open Food Facts in a worker thread
            loader.set_visibility(True)
            search_btn.disable()
            try:
                items = await run.io_bound(logic.search_products, q)
            except (requests.RequestException, ValueError):
                loader.set_visibility(False)
                search_btn.enable()
                select_box.set_visibility(False)
                pick_item(None)
                status_label.set_text("API not reachable. Retry or tick Offline demo mode.")
                status_label.set_visibility(True)
                return

            loader.set_visibility(False)
            search_btn.enable()

            if not items:
                state["items"] = []
                select_box.set_visibility(False)
                pick_item(None)
                status_label.set_text("No product found.")
                status_label.set_visibility(True)
                return

            state["items"] = items
            opts = {
                i: f"{p.get('product_name', 'Unnamed')} {p.get('brands', '')}".strip()
                for i, p in enumerate(items)
            }
            select_box.set_options(opts, value=0)
            select_box.set_visibility(True)
            pick_item(0)

        search_btn.on_click(run_search)
        query_input.on("keydown.enter", run_search)
        offline_box.on_value_change(run_search)


def build_info_sections():
    """Render 'How it works', 'What the red warnings mean', and Team sections."""
    # 1. How it works (3 animated steps)
    with ui.column().classes("w-full gap-4 pt-6"):
        ui.label("How it works").classes("text-2xl md:text-3xl font-black text-white scroll-reveal")
        steps = [
            ("01", "Scan or Search", "Type a product name or barcode, drop a barcode photo for pyzbar, or switch on Offline demo mode.", "qr_code_scanner"),
            ("02", "Inspect the Breakdown", "Review the Nutri-Score bar, circular gauges, per-100 g table, ingredient list, and allergen warnings.", "biotech"),
            ("03", "Compare & Track", "Place two products side by side in Compare or log grams eaten into your Daily Tracker.", "analytics"),
        ]
        with ui.grid(columns=3).classes("w-full gap-4 grid-cols-1 md:grid-cols-3"):
            for num, title, desc, icon in steps:
                with ui.card().classes("glass-card scroll-reveal p-5 gap-3"):
                    with ui.row().classes("items-center justify-between w-full"):
                        ui.label(num).classes("text-xs font-black tracking-widest px-2.5 py-1 rounded-full bg-lime-400/15 text-lime-300")
                        ui.icon(icon, size="sm", color="teal-3")
                    ui.label(title).classes("text-lg font-extrabold text-white")
                    ui.label(desc).classes("text-sm text-slate-300 leading-relaxed")

    # 2. What the red warnings mean (pulled directly from logic.RULES thresholds)
    with ui.column().classes("w-full gap-4 pt-4"):
        ui.label("What the red warnings mean").classes("text-2xl md:text-3xl font-black text-white scroll-reveal")
        ui.label(
            "Any nutrient above these per-100 g thresholds pulses red with a HIGH badge. Missing values always show 'No data'."
        ).classes("text-sm text-slate-300 scroll-reveal")

        with ui.grid(columns=3).classes("w-full gap-4 grid-cols-1 md:grid-cols-3"):
            for label, high_limit, daily_limit in logic.RULES.values():
                with ui.card().classes("glass-card card-high scroll-reveal p-5 gap-2"):
                    with ui.row().classes("items-center justify-between w-full"):
                        ui.label(label).classes("text-lg font-extrabold text-white")
                        ui.label("HIGH").classes("px-2.5 py-0.5 rounded-full text-xs font-black bg-rose-500/30 text-rose-200")
                    ui.label(f"> {high_limit:g} g per 100 g").classes("text-2xl font-black text-rose-300")
                    ui.label(f"Daily tracker limit: {daily_limit} g").classes("text-xs font-semibold text-slate-300")

    # 3. Team section (clear project roles, no fake stats or reviews)
    with ui.column().classes("w-full gap-4 pt-4"):
        ui.label("Team").classes("text-2xl md:text-3xl font-black text-white scroll-reveal")
        team = [
            ("Open Food Facts & Data", "Product search, caching, nutrition rules, and offline demo samples in Python.", "database"),
            ("Barcode & Label Engine", "Local barcode image decoding with pyzbar and per-serving daily intake math.", "qr_code_2"),
            ("Food-Tech Lab Interface", "Dark glassmorphism layout, NiceGUI reactivity, and local GSAP motion.", "auto_awesome"),
        ]
        with ui.grid(columns=3).classes("w-full gap-4 grid-cols-1 md:grid-cols-3"):
            for role, focus, icon in team:
                with ui.card().classes("glass-card scroll-reveal p-5 gap-2"):
                    ui.icon(icon, size="md", color="light-green-13")
                    ui.label(role).classes("text-base font-extrabold text-white mt-1")
                    ui.label(focus).classes("text-sm text-slate-300 leading-relaxed")


@ui.page("/")
def index():
    """Main LabelLens page with full-screen hero, interactive tool, and info sections."""
    ui.dark_mode(True)
    ui.page_title("LabelLens | Food-Tech Lab")

    # Load local CSS and local GSAP + animation helpers
    ui.add_head_html('<link rel="stylesheet" href="/static/style.css">')
    ui.add_head_html('<script src="/static/gsap.min.js"></script>')
    ui.add_head_html('<script src="/static/motion.js"></script>')

    # Animated dark lab gradient layer
    ui.html('<div class="lab-bg"></div>', sanitize=False)

    # Per-session state (stored safely in Python for this user's page)
    session = {"selected": None, "log": []}

    with ui.column().classes("lab-shell w-full px-4 pb-16 gap-10"):
        # Full-Screen Hero Section
        with ui.column().classes("hero-section w-full gap-5"):
            ui.html('<div class="hero-badge hero-anim">Food-Tech Nutrition Lab</div>', sanitize=False)
            ui.html('<h1 class="hero-title hero-anim">LabelLens</h1>', sanitize=False)
            ui.label("Know what is in the packet before you eat it.").classes(
                "text-slate-200 text-xl md:text-2xl font-medium max-w-2xl hero-anim"
            )
            with ui.row().classes("gap-2 flex-wrap hero-anim"):
                for tag in ("Barcode & Name Search", "Nutri-Score A–E", "Red High-Value Alerts", "Offline Demo Mode"):
                    ui.label(tag).classes(
                        "px-3 py-1 rounded-full text-xs font-bold text-cyan-200 bg-cyan-500/10 border border-cyan-400/30"
                    )
            start_btn = ui.button("Start Scanning", icon="qr_code_scanner").props(
                "color=light-green-13 text-color=dark size=lg"
            ).classes("lab-btn hero-anim mt-2 px-6")

        # Interactive Scanner / Compare / Daily Tracker Tool
        with ui.column().classes("w-full gap-5 pt-4") as scanner_tool:
            start_btn.on_click(lambda: ui.run_javascript(f'scrollToSection("{scanner_tool.html_id}")'))

            with ui.tabs().props('indicator-color="transparent"').classes("lab-tabs w-full") as tabs:
                tab_scan = ui.tab("Scan", icon="qr_code_scanner")
                tab_compare = ui.tab("Compare", icon="compare_arrows")
                tab_tracker = ui.tab("Daily Tracker", icon="analytics")

            with ui.tab_panels(tabs, value=tab_scan).classes("w-full bg-transparent") as panels:
                # --- TAB 1: SCAN ---
                with ui.tab_panel(tab_scan).classes("p-0 gap-5") as panel_scan:
                    scan_results = ui.column().classes("w-full gap-4")
                    intake_bar = ui.card().classes("glass-card w-full p-4")
                    intake_bar.set_visibility(False)

                    with intake_bar:
                        with ui.row().classes("w-full items-center justify-between gap-4 flex-wrap"):
                            grams_input = ui.number("Grams eaten", value=50, min=1, max=1000, step=5).props("outlined dark").classes("w-44")
                            add_btn = ui.button("Add to today's intake", icon="add_circle").props("color=light-green-13 text-color=dark").classes("lab-btn h-12")

                    def on_scan_select(product):
                        session["selected"] = product
                        render_product(scan_results, product)
                        intake_bar.set_visibility(product is not None)

                    def add_to_log():
                        prod = session["selected"]
                        if not prod:
                            return
                        grams = float(grams_input.value or 50)
                        grams = max(1.0, min(1000.0, grams))
                        entry = logic.make_log_entry(prod, grams)
                        entry["id"] = len(session["log"]) + 1
                        session["log"].append(entry)
                        refresh_tracker()
                        ui.notify("Added. Missing values count as 0.", type="positive")

                    add_btn.on_click(add_to_log)
                    build_picker(on_scan_select, with_barcode_upload=True)
                    scan_results.move(panel_scan)
                    intake_bar.move(panel_scan)

                # --- TAB 2: COMPARE ---
                with ui.tab_panel(tab_compare).classes("p-0") as panel_compare:
                    with ui.grid(columns=2).classes("w-full gap-5 grid-cols-1 lg:grid-cols-2"):
                        with ui.column().classes("w-full gap-4") as left_col:
                            ui.label("Product A").classes("text-lg font-extrabold text-lime-300")
                            left_results = ui.column().classes("w-full gap-4")
                            build_picker(lambda p: render_product(left_results, p))
                            left_results.move(left_col)

                        with ui.column().classes("w-full gap-4") as right_col:
                            ui.label("Product B").classes("text-lg font-extrabold text-cyan-300")
                            right_results = ui.column().classes("w-full gap-4")
                            build_picker(lambda p: render_product(right_results, p))
                            right_results.move(right_col)

                # --- TAB 3: DAILY TRACKER ---
                with ui.tab_panel(tab_tracker).classes("p-0 gap-4") as panel_tracker:
                    tracker_box = ui.column().classes("w-full gap-4")

            def refresh_tracker():
                tracker_box.clear()
                with tracker_box:
                    if not session["log"]:
                        with ui.card().classes("glass-card anim-card w-full p-6 text-center"):
                            ui.icon("restaurant", size="lg", color="cyan-3")
                            ui.label("Nothing logged yet. Add a food from the Scan tab.").classes("text-slate-300 font-semibold mt-2")
                        ui.run_javascript(f'animateResults("{tracker_box.html_id}")')
                        return

                    # Progress cards for Sugar, Salt, Saturated fat daily limits
                    with ui.grid(columns=3).classes("w-full gap-4 grid-cols-1 md:grid-cols-3"):
                        for item in logic.summarize_daily_log(session["log"]):
                            cls = "glass-card anim-card p-4 " + ("card-high" if item["over"] else "")
                            with ui.card().classes(cls):
                                ui.label(item["label"]).classes("text-sm font-bold text-slate-300")
                                ui.html(
                                    f'<div class="text-2xl font-black {"text-rose-400" if item["over"] else "text-white"} mt-1">'
                                    f'  <span class="count-num" data-target="{item["total"]}" data-decimals="1" data-suffix=" g">0.0 g</span>'
                                    f'  <span class="text-sm font-semibold text-slate-400"> / {item["limit"]} g</span>'
                                    '</div>',
                                    sanitize=False,
                                )
                                color = "red" if item["over"] else "teal"
                                ui.linear_progress(value=item["percent"] / 100.0, show_value=False, color=color).classes("mt-3 rounded-full")

                    # Logged foods table + Reset button
                    with ui.card().classes("glass-card anim-card w-full p-4 gap-3"):
                        ui.label("Today's Food Log").classes("text-base font-extrabold text-lime-300")
                        cols = [
                            {"name": "Food", "label": "Food", "field": "Food", "align": "left"},
                            {"name": "Grams", "label": "Grams", "field": "Grams", "align": "right"},
                            {"name": "Sugar", "label": "Sugar (g)", "field": "Sugar", "align": "right"},
                            {"name": "Salt", "label": "Salt (g)", "field": "Salt", "align": "right"},
                            {"name": "Saturated fat", "label": "Sat Fat (g)", "field": "Saturated fat", "align": "right"},
                        ]
                        ui.table(columns=cols, rows=session["log"], row_key="id").props("flat bordered dark dense").classes("w-full bg-transparent")

                        def reset_day():
                            session["log"] = []
                            refresh_tracker()
                            ui.notify("Daily intake reset.", type="info")

                        ui.button("Reset day", icon="restart_alt", on_click=reset_day).props("color=rose-6").classes("lab-btn mt-2")

                ui.run_javascript(f'animateResults("{tracker_box.html_id}")')

            refresh_tracker()

            # Smooth GSAP tab transition whenever user switches tabs
            tab_panel_ids = {
                tab_scan._props.get("name", "Scan"): panel_scan.html_id,
                tab_compare._props.get("name", "Compare"): panel_compare.html_id,
                tab_tracker._props.get("name", "Daily Tracker"): panel_tracker.html_id,
            }

            def on_tab_change(e):
                pid = tab_panel_ids.get(e.value)
                if pid:
                    ui.run_javascript(f'animateTab("{pid}")')

            panels.on_value_change(on_tab_change)

        # Informational sections below the interactive tool
        build_info_sections()

    # Run hero entrance and scroll-reveal animations once the page connects
    ui.timer(0.05, lambda: ui.run_javascript("animateHero(); initScrollReveal();"), once=True)


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="LabelLens", reload=False, show=False)
