import streamlit as st
import sqlite3
import json
from pathlib import Path
from io import BytesIO
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors

DB_PATH = Path("components.db")
RULES_PATH = Path("rules.json")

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
        c.execute("SELECT id, name, type, manufacturer, ratings, notes, image_data FROM components WHERE type = ?", (type_filter,))
    else:
        c.execute("SELECT id, name, type, manufacturer, ratings, notes, image_data FROM components")
    rows = c.fetchall()
    conn.close()
    return rows

def export_db():
    with open(DB_PATH, "rb") as f:
        return f.read()

def import_db(data):
    with open(DB_PATH, "wb") as f:
        f.write(data)

def draw_title_block(c, width, height, page_title, page_num, total_pages, project):
    # Professional title block matching PAD style
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.8)
    c.rect(8*mm, 8*mm, width - 16*mm, 32*mm)
    
    # Company section
    c.setFont("Helvetica-Bold", 8)
    c.drawString(12*mm, 34*mm, "PAD Technology Ltd")
    c.setFont("Helvetica", 6.5)
    c.drawString(12*mm, 30*mm, "Unit 1C, Cooper Drive")
    c.drawString(12*mm, 27*mm, "Braintree, Essex")
    
    # Project info
    c.setFont("Helvetica-Bold", 10)
    c.drawString(70*mm, 34*mm, project.get("title", "Incoming 400VAC"))
    c.setFont("Helvetica", 7)
    c.drawString(70*mm, 29*mm, f"PROJECT: {project.get('project_name', '')}")
    c.drawString(70*mm, 25*mm, f"NUMBER: {project.get('number', '')}")
    
    # Revision table header
    c.setFont("Helvetica-Bold", 6)
    c.drawString(160*mm, 36*mm, "REV")
    c.drawString(175*mm, 36*mm, "DATE")
    c.drawString(195*mm, 36*mm, "DESCRIPTION")
    c.setFont("Helvetica", 6)
    c.drawString(160*mm, 32*mm, project.get("revision", "A"))
    c.drawString(175*mm, 32*mm, "26/08/2026")
    c.drawString(195*mm, 32*mm, "Initial Revision")
    
    # Page info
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
        c.line(margin, height - margin - i*zone_h, margin + 1*mm, height - margin - i*zone_h)
        c.line(width - margin - 1*mm, height - margin - i*zone_h, width - margin, height - margin - i*zone_h)
    
    nums = list(range(1, 22))
    zone_w = (width - 2*margin) / len(nums)
    for i, num in enumerate(nums):
        x = margin + (i + 0.5) * zone_w
        c.drawCentredString(x, height - margin/2, str(num))
        c.drawCentredString(x, margin/2, str(num))
        c.line(margin + i*zone_w, height - margin, margin + i*zone_w, height - margin - 1*mm)
        c.line(margin + i*zone_w, margin, margin + i*zone_w, margin + 1*mm)

def draw_offpage_ref(c, x, y, text, direction="right"):
    c.setStrokeColor(colors.black)
    c.setFillColor(colors.white)
    c.setFont("Helvetica", 5)
    if direction == "right":
        c.line(x, y, x + 8*mm, y)
        path = c.beginPath()
        path.moveTo(x + 8*mm, y)
        path.lineTo(x + 11*mm, y + 1.5*mm)
        path.lineTo(x + 11*mm, y - 1.5*mm)
        path.close()
        c.drawPath(path, fill=1, stroke=1)
        c.drawString(x + 12*mm, y - 1, text)
    else:
        c.drawString(x - 15*mm, y - 1, text)
        c.line(x, y, x - 8*mm, y)

def draw_ct_symbol(c, x, y, label):
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.6)
    c.circle(x, y, 4*mm)
    c.setFont("Helvetica", 5)
    c.drawCentredString(x, y - 1, label)

def draw_breaker_symbol(c, x, y, label, rating):
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.7)
    c.rect(x - 8*mm, y - 6*mm, 16*mm, 12*mm)
    c.setFont("Helvetica", 5)
    c.drawCentredString(x, y + 2*mm, label[:12])
    c.drawCentredString(x, y - 2*mm, rating)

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
    
    # IEC colours
    L1 = colors.Color(0.65, 0.16, 0.16)  # Brown-red
    L2 = colors.black
    L3 = colors.Color(0.4, 0.4, 0.4)     # Grey
    N = colors.blue
    
    if rules.get("include_title_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 20)
        c.drawCentredString(width/2, height - 70*mm, project.get("title", "Electrical Panel"))
        c.setFont("Helvetica", 12)
        c.drawCentredString(width/2, height - 85*mm, "Document Book")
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
        
        # Incoming ACB (series)
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(colors.black)
        c.drawString(20*mm, height - 40*mm, "4p LSI Fixed ABB ACB")
        c.drawString(20*mm, height - 44*mm, "250A 55kA")
        draw_breaker_symbol(c, 35*mm, height - 55*mm, "ACB", "250A")
        
        # Phase lines from ACB
        phases = [(L1, "L1", 1), (L2, "L2", 2), (L3, "L3", 3), (N, "N", 100)]
        y_base = height - 55*mm
        for i, (col, lab, wn) in enumerate(phases):
            c.setStrokeColor(col)
            c.setLineWidth(1.2)
            c.line(43*mm, y_base - i*6*mm, 180*mm, y_base - i*6*mm)
            c.setFillColor(col)
            c.setFont("Helvetica", 5)
            c.drawString(45*mm, y_base - i*6*mm + 1, lab)
            # Wire number
            c.setFillColor(colors.black)
            c.drawString(60*mm, y_base - i*6*mm + 1.5, f"{wn:03d}")
        
        # CTs in series
        for i, (col, lab, wn) in enumerate(phases[:3]):
            draw_ct_symbol(c, 90*mm + i*15*mm, y_base - i*6*mm, f"T{i+1}")
            c.setFont("Helvetica", 4.5)
            c.drawString(85*mm, y_base - i*6*mm - 8*mm, "2000/5A")
        
        # SPD in parallel
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 6)
        c.drawString(160*mm, height - 70*mm, "T1+T2 SPD")
        c.drawString(160*mm, height - 74*mm, "SP12.12k275V")
        c.setStrokeColor(colors.black)
        c.rect(165*mm, height - 90*mm, 18*mm, 22*mm)
        
        # Off-page references
        draw_offpage_ref(c, 175*mm, y_base, "(3-A-1)", "right")
        draw_offpage_ref(c, 175*mm, y_base - 6*mm, "(3-B-1)", "right")
        draw_offpage_ref(c, 175*mm, y_base - 12*mm, "(3-B-1)", "right")
        draw_offpage_ref(c, 175*mm, y_base - 18*mm, "(3-B-1)", "right")
        
        # Ground
        c.setStrokeColor(colors.green)
        c.line(170*mm, height - 100*mm, 170*mm, height - 108*mm)
        c.line(166*mm, height - 108*mm, 174*mm, height - 108*mm)
        c.drawString(172*mm, height - 106*mm, "GND")
        
        c.setFont("Helvetica", 6)
        c.setFillColor(colors.black)
        c.drawString(20*mm, 45*mm, "Wire numbers sequential • CTs in series • SPD in parallel • Off-page refs to outgoing pages")
        
        draw_title_block(c, width, height, "Incoming 400VAC", page_num, total, project)
        c.showPage()
    
    if rules.get("include_psu_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(25*mm, height - 30*mm, "24VDC PSU")
        c.setFont("Helvetica", 8)
        c.drawString(35*mm, height - 50*mm, "PULS CP10.241  24V 10A")
        c.rect(40*mm, height - 80*mm, 45*mm, 25*mm)
        c.drawString(42*mm, height - 68*mm, "N  L  PE")
        c.drawString(42*mm, height - 76*mm, "+24V  0V")
        if rules.get("psu_page_includes_ups_option"):
            c.drawString(100*mm, height - 50*mm, "Optional DC UPS")
            c.rect(100*mm, height - 80*mm, 40*mm, 25*mm)
        draw_title_block(c, width, height, "24VDC PSU", page_num, total, project)
        c.showPage()
    
    if rules.get("include_plc_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(25*mm, height - 30*mm, "LOGO! PLC")
        plc = rules.get("plc_default", "Siemens LOGO! 24RC")
        c.setFont("Helvetica", 8)
        c.drawString(35*mm, height - 50*mm, plc)
        c.rect(40*mm, height - 95*mm, 80*mm, 35*mm)
        c.drawString(42*mm, height - 75*mm, "L+  M   I1-I8   Q1-Q4")
        c.drawString(25*mm, 50*mm, "Typical inputs: G99 • UVR • E-Stop • Fire • Overtemp")
        draw_title_block(c, width, height, "LOGO! PLC", page_num, total, project)
        c.showPage()
    
    for custom_title in rules.get("custom_pages", []):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(25*mm, height - 30*mm, custom_title)
        c.setFont("Helvetica", 8)
        c.drawString(35*mm, height - 50*mm, "Custom page content")
        draw_title_block(c, width, height, custom_title, page_num, total, project)
        c.showPage()
    
    c.save()
    buffer.seek(0)
    return buffer

# --- UI (unchanged structure, improved captions) ---
st.set_page_config(page_title="Electrical Schematic Tool", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    .main { background-color: #f8f9fa; }
    h1 { color: #1a5276; }
</style>
""", unsafe_allow_html=True)

st.title("⚡ Electrical Panel Schematic Tool")
st.caption("Improved schematic quality: wire numbers, CT symbols, breaker symbols, off-page references, professional title block.")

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
        st.success("PDF generated with improved schematic elements.")
        st.download_button("⬇️ Download PDF", data=pdf_buffer, file_name=f"{project['number'] or 'schematic'}.pdf", mime="application/pdf", use_container_width=True)

with tab2:
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Components Database")
        comps = get_components()
        if comps:
            display_data = [{"ID": r[0], "Name": r[1], "Type": r[2], "Manufacturer": r[3], "Ratings": r[4], "Image": "Yes" if r[6] else "No"} for r in comps]
            st.dataframe(display_data, use_container_width=True, height=200)
        with st.expander("Add Component"):
            with st.form("add_comp"):
                name = st.text_input("Name")
                typ = st.selectbox("Type", ["ACB", "MCCB", "SPD", "Meter", "CT", "PSU", "UPS", "PLC", "Fuse", "Other"])
                man = st.text_input("Manufacturer")
                rat = st.text_input("Ratings")
                notes = st.text_area("Notes")
                if st.form_submit_button("Add"):
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("INSERT INTO components (name, type, manufacturer, ratings, notes) VALUES (?,?,?,?,?)", (name, typ, man, rat, notes))
                    conn.commit()
                    conn.close()
                    st.rerun()
        if comps:
            del_id = st.number_input("Delete ID", min_value=1, value=1)
            if st.button("Delete"):
                conn = sqlite3.connect(DB_PATH)
                conn.execute("DELETE FROM components WHERE id=?", (int(del_id),))
                conn.commit()
                conn.close()
                st.rerun()
    with col_b:
        st.subheader("Rules")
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
    ### Improvements in this version
    - **Better symbols**: Breaker rectangles with ratings, CT circles, SPD box
    - **Wire numbers** (001, 002, 003, 100) on phase lines
    - **Off-page reference arrows** (e.g. (3-A-1))
    - **Professional title block** closer to PAD Technology / SkyCAD style
    - Correct phase colours and series/parallel logic retained
    - Database export/import and working page checkboxes retained
    
    This is still a prototype. Full visual parity with SkyCAD would require a dedicated schematic engine or more advanced symbol library.
    """)

st.divider()
st.caption("Prototype v8 • Improved schematic quality closer to SkyCAD")
