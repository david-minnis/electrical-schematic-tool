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
LOGO_PATH = Path("pad_logo.png")
METADATA_PATH = Path("symbols_metadata.json")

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

def get_symbols():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, filename, description FROM symbols ORDER BY name")
    rows = c.fetchall()
    conn.close()
    return rows

def get_symbol_terminals(filename):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT terminal_name, x, y, terminal_type, phase FROM symbol_terminals WHERE symbol_filename = ?", (filename,))
    rows = c.fetchall()
    conn.close()
    return rows

def load_symbol_metadata():
    if METADATA_PATH.exists():
        with open(METADATA_PATH) as f:
            return json.load(f)
    return {}

def get_symbol_thumbnail(filename, size=80):
    """Thumbnail generation disabled (cairosvg not available on Streamlit Cloud)."""
    return None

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
        pass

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
    
    if rules.get("include_title_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        # Large logo if available
        if LOGO_PATH.exists():
            try:
                c.drawImage(str(LOGO_PATH), width/2 - 40*mm, height - 90*mm, width=80*mm, height=40*mm, preserveAspectRatio=True, mask='auto')
            except Exception:
                pass
        c.setFont("Helvetica-Bold", 22)
        c.drawCentredString(width/2, height - 100*mm, project.get("title", "Electrical Panel Schematic"))
        c.setFont("Helvetica", 12)
        c.drawCentredString(width/2, height - 112*mm, "Document Book")
        y = height - 130*mm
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
        place_symbol(c, "Circuit_breaker.svg", 30*mm, height - 70*mm, scale=0.35)
        c.setFont("Helvetica", 7)
        c.drawString(20*mm, height - 45*mm, "Main Incoming (series)")
        y_base = height - 65*mm
        for i, (col, lab, wn) in enumerate([(colors.Color(0.65, 0.16, 0.16), "L1", 1), (colors.black, "L2", 2), (colors.Color(0.4, 0.4, 0.4), "L3", 3), (colors.blue, "N", 100)]):
            c.setStrokeColor(col)
            c.setLineWidth(1.2)
            c.line(55*mm, y_base - i*7*mm, 180*mm, y_base - i*7*mm)
            c.setFillColor(colors.black)
            c.setFont("Helvetica", 5)
            c.drawString(60*mm, y_base - i*7*mm + 1, f"{wn:03d}")
        place_symbol(c, "PE.svg", 160*mm, height - 110*mm, scale=0.4)
        c.setFont("Helvetica", 6)
        c.drawString(20*mm, 45*mm, "Symbols from library • Wire numbers • Series/parallel")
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
st.caption("Editable symbol library with thumbnails • Large logo on title page")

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
    st.subheader("Company Logo")
    logo_file = st.file_uploader("Upload PAD Technology logo (PNG)", type=["png"])
    if logo_file is not None:
        with open(LOGO_PATH, "wb") as f:
            f.write(logo_file.getvalue())
        st.success("Logo saved – it will appear large on the title page")
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), width=120)
    st.divider()
    st.subheader("Database Backup")
    st.download_button("⬇️ Export Components DB", data=export_db(), file_name="components.db", mime="application/octet-stream", use_container_width=True)
    uploaded_db = st.file_uploader("⬆️ Import Components DB", type=["db"])
    if uploaded_db is not None:
        if st.button("Restore Database"):
            import_db(uploaded_db.getvalue())
            st.success("Database restored – refresh")
            st.rerun()

tab1, tab2, tab3, tab4 = st.tabs(["📋 Generate Drawings", "🔧 Components", "🎨 Symbol Library", "ℹ️ About"])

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
        st.success("PDF generated.")
        st.download_button("⬇️ Download PDF", data=pdf_buffer, file_name=f"{project['number'] or 'schematic'}.pdf", mime="application/pdf", use_container_width=True)

with tab2:
    st.subheader("Components Database")
    comps = get_components()
    if comps:
        display_data = [{"ID": r[0], "Name": r[1], "Type": r[2], "Manufacturer": r[3], "Ratings": r[4], "Symbol": r[7] or "—"} for r in comps]
        st.dataframe(display_data, use_container_width=True, height=200)
    
    symbols = get_symbols()
    symbol_options = ["(none)"] + [s[1] for s in symbols]
    with st.expander("➕ Add New Component"):
        with st.form("add_comp"):
            name = st.text_input("Name")
            typ = st.selectbox("Type", ["ACB", "MCCB", "SPD", "Meter", "CT", "PSU", "UPS", "PLC", "Fuse", "Other"])
            man = st.text_input("Manufacturer")
            rat = st.text_input("Ratings")
            notes = st.text_area("Notes")
            symbol_choice = st.selectbox("IEC Symbol", symbol_options)
            if st.form_submit_button("Add Component"):
                sym = symbol_choice if symbol_choice != "(none)" else None
                # Find filename
                filename = None
                for s in symbols:
                    if s[1] == sym:
                        filename = s[2]
                        break
                conn = sqlite3.connect(DB_PATH)
                conn.execute(
                    "INSERT INTO components (name, type, manufacturer, ratings, notes, symbol) VALUES (?,?,?,?,?,?)",
                    (name, typ, man, rat, notes, filename)
                )
                conn.commit()
                conn.close()
                st.success("Component added")
                st.rerun()
    
    if comps:
        del_id = st.number_input("Delete component ID", min_value=1, value=1)
        if st.button("🗑️ Delete Component"):
            conn = sqlite3.connect(DB_PATH)
            conn.execute("DELETE FROM components WHERE id=?", (int(del_id),))
            conn.commit()
            conn.close()
            st.rerun()

with tab3:
    st.header("Symbol Library")
    st.caption("Editable library of IEC symbols. Thumbnails shown below. You can rename or delete symbols.")
    symbols = get_symbols()
    
    # Display grid of thumbnails
    cols = st.columns(5)
    for idx, (sid, name, filename, desc) in enumerate(symbols):
        with cols[idx % 5]:
            thumb = get_symbol_thumbnail(filename)
            if thumb:
                st.image(thumb, caption=name, width=90)
            else:
                st.write(name)
            st.caption(filename)
    
    st.divider()
    st.subheader("Edit / Delete Symbol")
    if symbols:
        selected_sym = st.selectbox("Select symbol to edit", [f"{s[0]}: {s[1]}" for s in symbols])
        sid = int(selected_sym.split(":")[0])
        new_name = st.text_input("New name", value=next(s[1] for s in symbols if s[0] == sid))
        if st.button("Rename Symbol"):
            conn = sqlite3.connect(DB_PATH)
            conn.execute("UPDATE symbols SET name = ? WHERE id = ?", (new_name, sid))
            conn.commit()
            conn.close()
            st.success("Renamed")
            st.rerun()
        if st.button("Delete Symbol", type="secondary"):
            conn = sqlite3.connect(DB_PATH)
            conn.execute("DELETE FROM symbols WHERE id = ?", (sid,))
            conn.commit()
            conn.close()
            st.success("Deleted")
            st.rerun()
    
    st.subheader("Add New Symbol")
    with st.form("add_symbol"):
        new_sym_name = st.text_input("Symbol name")
        uploaded_svg = st.file_uploader("Upload SVG file", type=["svg"])
        if st.form_submit_button("Add Symbol"):
            if new_sym_name and uploaded_svg:
                filename = uploaded_svg.name
                dest = SYMBOLS_DIR / filename
                dest.write_bytes(uploaded_svg.getvalue())
                conn = sqlite3.connect(DB_PATH)
                conn.execute("INSERT OR IGNORE INTO symbols (name, filename) VALUES (?, ?)", (new_sym_name, filename))
                conn.commit()
                conn.close()
                st.success("Symbol added")
                st.rerun()

with tab4:
    st.markdown("""
    ### About
    - **Phase 1 foundation active**: Terminal metadata is stored for key symbols.
    - Symbol Library tab still supports rename / delete / upload.
    - Title page supports large uploaded logo.
    - Components can be linked to symbols.
    - New tables exist for placed components and connections (ready for Phase 2 routing).
    """)
    
    st.subheader("Symbol Terminal Metadata (Phase 1)")
    meta = load_symbol_metadata()
    if meta:
        for fname, info in meta.items():
            with st.expander(fname):
                st.write(info.get("description", ""))
                terminals = get_symbol_terminals(fname)
                if terminals:
                    st.write("Terminals:")
                    for t in terminals:
                        st.write(f"- {t[0]} at ({t[1]}, {t[2]}) type={t[3]} phase={t[4]}")
                else:
                    st.write("No terminal data yet")

st.divider()
st.caption("Prototype v10 • Editable symbol library with thumbnails • Large logo on title page")
