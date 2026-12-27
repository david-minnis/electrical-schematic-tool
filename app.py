import streamlit as st
import sqlite3
import json
from pathlib import Path
from io import BytesIO
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from svglib.svglib import svg2rlg
from reportlab.graphics import renderPDF

DB_PATH = Path("components.db")
RULES_PATH = Path("rules.json")
SYMBOLS_DIR = Path("symbols")

DEFAULT_RULES = {
    "always_include_spd": True,
    "meter_requires_cts": True,
    "psu_page_includes_ups_option": True,
    "plc_default": "Siemens LOGO! 24RC",
    "dc_fuse_rating": "6A",
    "title_block_company": "PAD Technology Ltd",
    "include_title_page": True,
    "include_power_page": True,
    "include_psu_page": True,
    "include_plc_page": True,
    "custom_pages": []
}

def load_rules():
    if RULES_PATH.exists():
        with open(RULES_PATH) as f:
            data = json.load(f)
            return {**DEFAULT_RULES, **data}
    return DEFAULT_RULES.copy()

def save_rules(rules):
    with open(RULES_PATH, "w") as f:
        json.dump(rules, f, indent=2)

def get_components(type_filter=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if type_filter:
        c.execute("SELECT id, name, type, manufacturer, ratings, notes, image_data, symbol FROM components WHERE type = ?", (type_filter,))
    else:
        c.execute("SELECT id, name, type, manufacturer, ratings, notes, image_data, symbol FROM components")
    rows = c.fetchall()
    conn.close()
    return rows

def get_available_symbols():
    if not SYMBOLS_DIR.exists():
        return []
    return sorted([f.name for f in SYMBOLS_DIR.glob("*.svg")])

def export_db():
    with open(DB_PATH, "rb") as f:
        return f.read()

def import_db(data):
    with open(DB_PATH, "wb") as f:
        f.write(data)

def draw_title_block(c, width, height, page_title, page_num, total_pages, project):
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.8)
    c.rect(8*mm, 8*mm, width - 16*mm, 32*mm)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(12*mm, 34*mm, "PAD Technology Ltd")
    c.setFont("Helvetica", 6.5)
    c.drawString(12*mm, 30*mm, "Unit 1C, Cooper Drive, Braintree, Essex")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(70*mm, 34*mm, project.get("title", "Incoming 400VAC"))
    c.setFont("Helvetica", 7)
    c.drawString(70*mm, 29*mm, f"PROJECT: {project.get('project_name', '')}")
    c.drawString(70*mm, 25*mm, f"NUMBER: {project.get('number', '')}")
    c.setFont("Helvetica-Bold", 8)
    c.drawRightString(width - 12*mm, 34*mm, f"PAGE: {page_num} of {total_pages}")
    c.setFont("Helvetica", 7)
    c.drawRightString(width - 12*mm, 29*mm, "As Built")
    c.drawRightString(width - 12*mm, 25*mm, f"Rev {project.get('revision', 'A')}")

def draw_border_and_zones(c, width, height):
    margin = 6*mm
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.7)
    c.rect(margin, margin, width - 2*margin, height - 2*margin)
    letters = list("ABCDEFGHIJKLM")
    zone_h = (height - 2*margin) / len(letters)
    c.setFont("Helvetica", 5.5)
    for i, letter in enumerate(letters):
        y = height - margin - (i + 0.5) * zone_h
        c.drawCentredString(margin/2 + 1*mm, y - 1, letter)
        c.drawCentredString(width - margin/2 - 1*mm, y - 1, letter)
    nums = list(range(1, 22))
    zone_w = (width - 2*margin) / len(nums)
    for i, num in enumerate(nums):
        x = margin + (i + 0.5) * zone_w
        c.drawCentredString(x, height - margin/2, str(num))
        c.drawCentredString(x, margin/2, str(num))

def place_symbol(c, symbol_name, x, y, scale=0.4):
    """Place an SVG symbol from the library at (x, y)."""
    if not symbol_name:
        return
    path = SYMBOLS_DIR / symbol_name
    if not path.exists():
        return
    try:
        drawing = svg2rlg(str(path))
        if drawing:
            drawing.scale(scale, scale)
            renderPDF.draw(drawing, c, x, y)
    except Exception:
        pass  # fall back silently

def generate_multipage_pdf(selection, rules, project):
    buffer = BytesIO()
    pagesize = landscape(A3)
    width, height = pagesize
    c = canvas.Canvas(buffer, pagesize=pagesize)
    
    pages = []
    if rules.get("include_title_page"):
        pages.append("Title And Contents")
    if rules.get("include_power_page"):
        pages.append("Incoming 400VAC")
    if rules.get("include_psu_page"):
        pages.append("24VDC PSU")
    if rules.get("include_plc_page"):
        pages.append("LOGO! PLC")
    for custom in rules.get("custom_pages", []):
        pages.append(custom)
    
    total = len(pages)
    page_num = 0
    
    L1 = colors.Color(0.65, 0.16, 0.16)
    L2 = colors.black
    L3 = colors.Color(0.4, 0.4, 0.4)
    N = colors.blue
    
    if rules.get("include_title_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 20)
        c.drawCentredString(width/2, height - 70*mm, project.get("title", "Electrical Panel"))
        y = height - 110*mm
        c.setFont("Helvetica-Bold", 9)
        c.drawString(40*mm, y, "Number")
        c.drawString(70*mm, y, "Title")
        y -= 7*mm
        c.setFont("Helvetica", 8)
        for i, title in enumerate(pages, 1):
            c.drawString(40*mm, y, str(i))
            c.drawString(70*mm, y, title)
            y -= 5.5*mm
        draw_title_block(c, width, height, "Title And Contents", page_num, total, project)
        c.showPage()
    
    if rules.get("include_power_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        
        # Example: place Circuit_breaker symbol if available
        place_symbol(c, "Circuit_breaker.svg", 30*mm, height - 70*mm, scale=0.35)
        c.setFont("Helvetica", 7)
        c.drawString(20*mm, height - 45*mm, "Main Incoming (series)")
        
        # Phase lines
        y_base = height - 65*mm
        for i, (col, lab, wn) in enumerate([(L1, "L1", 1), (L2, "L2", 2), (L3, "L3", 3), (N, "N", 100)]):
            c.setStrokeColor(col)
            c.setLineWidth(1.2)
            c.line(55*mm, y_base - i*7*mm, 180*mm, y_base - i*7*mm)
            c.setFillColor(colors.black)
            c.setFont("Helvetica", 5)
            c.drawString(60*mm, y_base - i*7*mm + 1, f"{wn:03d}")
        
        # Place PE / ground if available
        place_symbol(c, "PE.svg", 160*mm, height - 110*mm, scale=0.4)
        
        c.setFont("Helvetica", 6)
        c.drawString(20*mm, 45*mm, "Symbols from IEC library • Wire numbers • Series/parallel placement")
        draw_title_block(c, width, height, "Incoming 400VAC", page_num, total, project)
        c.showPage()
    
    if rules.get("include_psu_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(25*mm, height - 30*mm, "24VDC PSU")
        draw_title_block(c, width, height, "24VDC PSU", page_num, total, project)
        c.showPage()
    
    if rules.get("include_plc_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(25*mm, height - 30*mm, "LOGO! PLC")
        draw_title_block(c, width, height, "LOGO! PLC", page_num, total, project)
        c.showPage()
    
    for custom_title in rules.get("custom_pages", []):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(25*mm, height - 30*mm, custom_title)
        draw_title_block(c, width, height, custom_title, page_num, total, project)
        c.showPage()
    
    c.save()
    buffer.seek(0)
    return buffer

# --- UI ---
st.set_page_config(page_title="Electrical Schematic Tool", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    .main { background-color: #f8f9fa; }
    h1 { color: #1a5276; }
</style>
""", unsafe_allow_html=True)

st.title("⚡ Electrical Panel Schematic Tool")
st.caption("IEC symbol library integrated. Assign symbols to parts when adding them.")

with st.sidebar:
    st.header("Project Details")
    project = {
        "title": st.text_input("Drawing Title", "Incoming 400VAC"),
        "project_name": st.text_input("Project Name", "Westwood Energy - Wren Zone 1-3"),
        "number": st.text_input("Project Number", "P2113-1"),
        "client": st.text_input("Client", "Westwood Energy Ltd"),
        "revision": st.text_input("Revision", "A"),
        "company": st.text_input("Company", "PAD Technology Ltd")
    }
    st.divider()
    st.subheader("Database Backup")
    st.download_button("⬇️ Export Components DB", data=export_db(), file_name="components.db", mime="application/octet-stream", use_container_width=True)
    uploaded_db = st.file_uploader("⬆️ Import Components DB", type=["db"])
    if uploaded_db is not None:
        if st.button("Restore Database"):
            import_db(uploaded_db.getvalue())
            st.success("Database restored – refresh")
            st.rerun()

tab1, tab2, tab3 = st.tabs(["📋 Generate Drawings", "🔧 Components & Rules", "ℹ️ About"])

with tab1:
    st.header("Generate Multi-Page PDF")
    rules = load_rules()
    st.subheader("Select Pages")
    col_p1, col_p2, col_p3, col_p4 = st.columns(4)
    with col_p1:
        rules["include_title_page"] = st.checkbox("Title & Contents", value=rules.get("include_title_page", True), key="gen_title")
    with col_p2:
        rules["include_power_page"] = st.checkbox("Power / Incoming", value=rules.get("include_power_page", True), key="gen_power")
    with col_p3:
        rules["include_psu_page"] = st.checkbox("24VDC PSU", value=rules.get("include_psu_page", True), key="gen_psu")
    with col_p4:
        rules["include_plc_page"] = st.checkbox("LOGO! PLC", value=rules.get("include_plc_page", True), key="gen_plc")
    
    with st.expander("Add Custom Page"):
        new_page = st.text_input("Custom page title")
        if st.button("Add Page") and new_page:
            rules.setdefault("custom_pages", []).append(new_page)
            save_rules(rules)
            st.rerun()
    
    if st.button("Save Page Selection"):
        save_rules(rules)
        st.success("Saved")
    
    st.subheader("Select Components")
    power_types = ["ACB", "MCCB", "SPD", "Meter", "CT"]
    selected = []
    for t in power_types:
        opts = get_components(t)
        if opts:
            choices = st.multiselect(f"{t}s", [f"{o[1]} ({o[3]} – {o[4]})" for o in opts], key=t)
            selected.extend(choices)
    
    if st.button("Generate Multi-Page PDF", type="primary", use_container_width=True):
        save_rules(rules)
        pdf_buffer = generate_multipage_pdf(selected, rules, project)
        st.success("PDF generated using symbol library where available.")
        st.download_button("⬇️ Download PDF", data=pdf_buffer, file_name=f"{project['number'] or 'schematic'}.pdf", mime="application/pdf", use_container_width=True)

with tab2:
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Components Database")
        comps = get_components()
        if comps:
            display_data = [{"ID": r[0], "Name": r[1], "Type": r[2], "Manufacturer": r[3], "Ratings": r[4], "Symbol": r[7] or "—"} for r in comps]
            st.dataframe(display_data, use_container_width=True, height=200)
        
        symbols = get_available_symbols()
        with st.expander("➕ Add New Component"):
            with st.form("add_comp"):
                name = st.text_input("Name")
                typ = st.selectbox("Type", ["ACB", "MCCB", "SPD", "Meter", "CT", "PSU", "UPS", "PLC", "Fuse", "Other"])
                man = st.text_input("Manufacturer")
                rat = st.text_input("Ratings")
                notes = st.text_area("Notes")
                symbol_choice = st.selectbox("IEC Symbol", ["(none)"] + symbols)
                if st.form_submit_button("Add Component"):
                    sym = symbol_choice if symbol_choice != "(none)" else None
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute(
                        "INSERT INTO components (name, type, manufacturer, ratings, notes, symbol) VALUES (?,?,?,?,?,?)",
                        (name, typ, man, rat, notes, sym)
                    )
                    conn.commit()
                    conn.close()
                    st.success("Component added with symbol")
                    st.rerun()
        
        if comps:
            del_id = st.number_input("Delete component ID", min_value=1, value=1)
            if st.button("🗑️ Delete"):
                conn = sqlite3.connect(DB_PATH)
                conn.execute("DELETE FROM components WHERE id=?", (int(del_id),))
                conn.commit()
                conn.close()
                st.rerun()
    
    with col_b:
        st.subheader("Symbol Library")
        st.caption(f"{len(get_available_symbols())} IEC-style SVG symbols available")
        st.write("Examples: Circuit_breaker.svg, PE.svg, Relay_coil.svg, Switch_no.svg, ammeter.svg, transformer.svg …")
        st.subheader("Rules Engine")
        rules = load_rules()
        for key, value in list(rules.items()):
            if key == "custom_pages": continue
            cols = st.columns([3,1])
            cols[0].write(f"{key}: {value}")
            if cols[1].button("Del", key=f"d{key}"):
                del rules[key]
                save_rules(rules)
                st.rerun()
        with st.form("newrule"):
            k = st.text_input("New rule key")
            v = st.text_input("Value")
            if st.form_submit_button("Add Rule") and k:
                rules[k] = v
                save_rules(rules)
                st.rerun()

with tab3:
    st.markdown("""
    ### Symbol Library
    A set of **IEC-style SVG symbols** (from public-domain sources) is now included in the `symbols/` folder.
    
    When you add a component you can choose an appropriate symbol from the dropdown.  
    The generator places selected symbols (e.g. Circuit_breaker.svg, PE.svg) on the power page.
    
    **Next steps for visual parity**
    - Expand symbol placement so every selected component uses its assigned SVG
    - Improve wire routing to terminals
    - Add more industrial symbols (SPD, ACB details, etc.) if you upload them
    """)

st.divider()
st.caption("Prototype v9 • IEC symbol library + part-to-symbol matching")
