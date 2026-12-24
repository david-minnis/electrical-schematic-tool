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
    c.setStrokeColor(colors.black)
    c.setLineWidth(1)
    c.rect(10*mm, 10*mm, width - 20*mm, 35*mm)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(15*mm, 38*mm, project.get("company", "PAD Technology Ltd"))
    c.setFont("Helvetica", 7)
    c.drawString(15*mm, 32*mm, "Unit 1C, Cooper Drive, Braintree, Essex")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(80*mm, 38*mm, project.get("title", "Electrical Panel"))
    c.setFont("Helvetica", 8)
    c.drawString(80*mm, 32*mm, f"Project: {project.get('project_name', '')}")
    c.drawString(80*mm, 26*mm, f"Number: {project.get('number', '')}   Client: {project.get('client', '')}")
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(width/2, 20*mm, page_title)
    c.setFont("Helvetica", 8)
    c.drawRightString(width - 15*mm, 38*mm, f"Page {page_num} of {total_pages}")
    c.drawRightString(width - 15*mm, 32*mm, f"Rev: {project.get('revision', 'A')}")
    c.drawRightString(width - 15*mm, 26*mm, "As Built")

def draw_border_and_zones(c, width, height):
    margin = 8*mm
    c.setStrokeColor(colors.black)
    c.setLineWidth(1.0)
    c.rect(margin, margin, width - 2*margin, height - 2*margin)
    letters = list("ABCDEFGHIJKLM")
    zone_h = (height - 2*margin) / len(letters)
    c.setFont("Helvetica", 6.5)
    for i, letter in enumerate(letters):
        y = height - margin - (i + 0.5) * zone_h
        c.drawCentredString(margin/2 + 0.5*mm, y - 1.5, letter)
        c.drawCentredString(width - margin/2 - 0.5*mm, y - 1.5, letter)
        c.line(margin, height - margin - i*zone_h, margin + 1.5*mm, height - margin - i*zone_h)
        c.line(width - margin - 1.5*mm, height - margin - i*zone_h, width - margin, height - margin - i*zone_h)
    nums = list(range(1, 22))
    zone_w = (width - 2*margin) / len(nums)
    for i, num in enumerate(nums):
        x = margin + (i + 0.5) * zone_w
        c.drawCentredString(x, height - margin/2 - 0.5*mm, str(num))
        c.drawCentredString(x, margin/2 + 0.5*mm, str(num))
        c.line(margin + i*zone_w, height - margin, margin + i*zone_w, height - margin - 1.5*mm)
        c.line(margin + i*zone_w, margin, margin + i*zone_w, margin + 1.5*mm)

def classify_component(item):
    item_l = item.lower()
    if any(k in item_l for k in ["acb", "mccb"]) and "outgoing" not in item_l:
        return "series_main"
    if "ct" in item_l:
        return "series_ct"
    if any(k in item_l for k in ["spd", "meter"]):
        return "parallel"
    return "outgoing"

def generate_multipage_pdf(selection, rules, project):
    buffer = BytesIO()
    pagesize = landscape(A3)
    width, height = pagesize
    c = canvas.Canvas(buffer, pagesize=pagesize)
    
    pages = []
    if rules.get("include_title_page"):
        pages.append("Title And Contents")
    if rules.get("include_power_page"):
        pages.append("Incoming / Outgoing 400VAC")
    if rules.get("include_psu_page"):
        pages.append("24VDC PSU")
    if rules.get("include_plc_page"):
        pages.append("LOGO! PLC")
    for custom in rules.get("custom_pages", []):
        pages.append(custom)
    
    total = len(pages)
    page_num = 0
    
    phase_colors = [
        colors.Color(0.55, 0.27, 0.07),  # L1 Brown
        colors.black,                     # L2 Black
        colors.Color(0.5, 0.5, 0.5),     # L3 Grey
        colors.blue                       # N Blue
    ]
    phase_labels = ["L1", "L2", "L3", "N"]
    
    if rules.get("include_title_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 24)
        c.drawCentredString(width/2, height - 80*mm, project.get("title", "Electrical Panel Schematic"))
        c.setFont("Helvetica", 14)
        c.drawCentredString(width/2, height - 100*mm, "Document Book")
        y = height - 130*mm
        c.setFont("Helvetica-Bold", 10)
        c.drawString(40*mm, y, "Number")
        c.drawString(80*mm, y, "Title")
        y -= 8*mm
        c.setFont("Helvetica", 9)
        for i, title in enumerate(pages, 1):
            c.drawString(40*mm, y, str(i))
            c.drawString(80*mm, y, title)
            y -= 6*mm
        draw_title_block(c, width, height, "Title And Contents", page_num, total, project)
        c.showPage()
    
    if rules.get("include_power_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(25*mm, height - 25*mm, "Incoming / Outgoing 400VAC")
        y_bus = height - 58*mm
        for i, (col, lab) in enumerate(zip(phase_colors, phase_labels)):
            c.setStrokeColor(col)
            c.setLineWidth(2.4)
            c.line(30*mm, y_bus - i*10*mm, width - 30*mm, y_bus - i*10*mm)
            c.setFillColor(col)
            c.setFont("Helvetica-Bold", 8)
            c.drawString(16*mm, y_bus - i*10*mm - 2, lab)
        
        series_main = [s for s in selection if classify_component(s) == "series_main"]
        series_ct = [s for s in selection if classify_component(s) == "series_ct"]
        parallel = [s for s in selection if classify_component(s) == "parallel"]
        outgoing = [s for s in selection if classify_component(s) == "outgoing"]
        
        x = 50*mm
        y_series = height - 110*mm
        c.setStrokeColor(colors.black)
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 6.5)
        for item in (series_main + series_ct)[:3]:
            c.rect(x, y_series, 40*mm, 26*mm)
            c.drawString(x + 2*mm, y_series + 14*mm, item[:20])
            c.drawString(x + 2*mm, y_series + 6*mm, "SERIES")
            for i in range(4):
                bus_y = y_bus - i*10*mm
                c.setStrokeColor(phase_colors[i])
                c.setLineWidth(1.5)
                c.line(x + 4*mm + i*7*mm, bus_y, x + 4*mm + i*7*mm, y_series + 26*mm)
                c.line(x + 4*mm + i*7*mm, y_series, x + 4*mm + i*7*mm, y_series - 8*mm)
            x += 55*mm
        
        x = 50*mm
        y_par = y_series - 45*mm
        for item in (parallel + outgoing)[:5]:
            c.rect(x, y_par, 40*mm, 24*mm)
            c.drawString(x + 2*mm, y_par + 12*mm, item[:20])
            c.drawString(x + 2*mm, y_par + 5*mm, "PARALLEL")
            for i in range(4):
                bus_y = y_bus - i*10*mm
                c.setStrokeColor(phase_colors[i])
                c.setLineWidth(1)
                c.line(x + 8*mm + i*5*mm, bus_y, x + 8*mm + i*5*mm, y_par + 24*mm)
            x += 55*mm
        
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.black)
        c.drawString(25*mm, 48*mm, "L1 Brown • L2 Black • L3 Grey • N Blue   |   Main & CTs series • SPD/Meter/Outgoing parallel")
        draw_title_block(c, width, height, "Incoming / Outgoing 400VAC", page_num, total, project)
        c.showPage()
    
    if rules.get("include_psu_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(25*mm, height - 25*mm, "24VDC PSU" + (" & UPS" if rules.get("psu_page_includes_ups_option") else ""))
        c.setFont("Helvetica", 10)
        c.drawString(35*mm, height - 55*mm, "PULS CP10.241  24VDC 10A")
        c.rect(35*mm, height - 95*mm, 50*mm, 30*mm)
        if rules.get("psu_page_includes_ups_option"):
            c.drawString(105*mm, height - 55*mm, "Optional DC UPS")
            c.rect(105*mm, height - 95*mm, 50*mm, 30*mm)
        c.drawString(25*mm, 55*mm, f"DC fuses: {rules.get('dc_fuse_rating', '6A')}")
        draw_title_block(c, width, height, "24VDC PSU", page_num, total, project)
        c.showPage()
    
    if rules.get("include_plc_page"):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(25*mm, height - 25*mm, "LOGO! PLC")
        c.setFont("Helvetica", 10)
        plc = rules.get("plc_default", "Siemens LOGO! 24RC")
        c.drawString(35*mm, height - 55*mm, plc)
        c.rect(35*mm, height - 105*mm, 90*mm, 40*mm)
        c.drawString(37*mm, height - 80*mm, "L+  M  I1-I8  Q1-Q4")
        c.drawString(25*mm, 60*mm, "Inputs: G99 • UVR • E-Stop • Fire • Overtemp")
        draw_title_block(c, width, height, "LOGO! PLC", page_num, total, project)
        c.showPage()
    
    # Custom pages
    for custom_title in rules.get("custom_pages", []):
        page_num += 1
        draw_border_and_zones(c, width, height)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(25*mm, height - 25*mm, custom_title)
        c.setFont("Helvetica", 10)
        c.drawString(35*mm, height - 60*mm, "Custom page – content to be expanded")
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
st.caption("Database can be exported/imported so it survives redeploys. Page tick boxes work directly on the Generate tab.")

with st.sidebar:
    st.header("Project Details")
    project = {
        "title": st.text_input("Drawing Title", "LV PVDB and Comms"),
        "project_name": st.text_input("Project Name", "Westwood Energy - Wren Zone 1-3"),
        "number": st.text_input("Project Number", "P2113-1"),
        "client": st.text_input("Client", "Westwood Energy Ltd"),
        "revision": st.text_input("Revision", "A"),
        "company": st.text_input("Company", "PAD Technology Ltd")
    }
    st.divider()
    st.subheader("Database Backup")
    st.download_button(
        "⬇️ Export Components DB",
        data=export_db(),
        file_name="components.db",
        mime="application/octet-stream",
        use_container_width=True
    )
    uploaded_db = st.file_uploader("⬆️ Import Components DB", type=["db"])
    if uploaded_db is not None:
        if st.button("Restore Database"):
            import_db(uploaded_db.getvalue())
            st.success("Database restored – refresh the page")
            st.rerun()

tab1, tab2, tab3 = st.tabs(["📋 Generate Drawings", "🔧 Components & Rules", "ℹ️ About"])

with tab1:
    st.header("Generate Multi-Page PDF")
    
    # Working page selection checkboxes on the Generate tab
    st.subheader("Select Pages to Include")
    rules = load_rules()
    col_p1, col_p2, col_p3, col_p4 = st.columns(4)
    with col_p1:
        rules["include_title_page"] = st.checkbox("Title & Contents", value=rules.get("include_title_page", True), key="gen_title")
    with col_p2:
        rules["include_power_page"] = st.checkbox("Power Distribution", value=rules.get("include_power_page", True), key="gen_power")
    with col_p3:
        rules["include_psu_page"] = st.checkbox("24VDC PSU", value=rules.get("include_psu_page", True), key="gen_psu")
    with col_p4:
        rules["include_plc_page"] = st.checkbox("LOGO! PLC", value=rules.get("include_plc_page", True), key="gen_plc")
    
    # Add custom page
    with st.expander("➕ Add Custom Page"):
        new_page = st.text_input("Custom page title")
        if st.button("Add Page"):
            if new_page and new_page not in rules.get("custom_pages", []):
                rules.setdefault("custom_pages", []).append(new_page)
                save_rules(rules)
                st.success(f"Added page: {new_page}")
                st.rerun()
        if rules.get("custom_pages"):
            st.write("Custom pages:", ", ".join(rules["custom_pages"]))
            if st.button("Clear Custom Pages"):
                rules["custom_pages"] = []
                save_rules(rules)
                st.rerun()
    
    if st.button("💾 Save Page Selection", type="secondary"):
        save_rules(rules)
        st.success("Page selection saved")
    
    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("Select Power Components")
        power_types = ["ACB", "MCCB", "SPD", "Meter", "CT"]
        selected = []
        for t in power_types:
            opts = get_components(t)
            if opts:
                choices = st.multiselect(f"{t}s", [f"{o[1]} ({o[3]} – {o[4]})" for o in opts], key=t)
                selected.extend(choices)
        
        if st.button("Generate Multi-Page PDF", type="primary", use_container_width=True):
            save_rules(rules)  # ensure latest checkboxes are used
            pdf_buffer = generate_multipage_pdf(selected, rules, project)
            st.success("PDF generated.")
            st.download_button(
                label="⬇️ Download Multi-Page PDF",
                data=pdf_buffer,
                file_name=f"{project['number'] or 'schematic'}_Rev{project['revision']}.pdf",
                mime="application/pdf",
                use_container_width=True
            )
    
    with col2:
        st.subheader("Pages that will be generated")
        if rules.get("include_title_page"):
            st.write("✅ Title & Contents")
        if rules.get("include_power_page"):
            st.write("✅ Power Distribution")
        if rules.get("include_psu_page"):
            st.write("✅ 24VDC PSU")
        if rules.get("include_plc_page"):
            st.write("✅ LOGO! PLC")
        for cp in rules.get("custom_pages", []):
            st.write(f"✅ {cp}")

with tab2:
    col_a, col_b = st.columns(2)
    
    with col_a:
        st.subheader("Components Database")
        st.caption("Export the database from the sidebar before redeploying so your components are not lost.")
        comps = get_components()
        if comps:
            display_data = []
            for r in comps:
                has_img = "Yes" if r[6] else "No"
                display_data.append({"ID": r[0], "Name": r[1], "Type": r[2], "Manufacturer": r[3], "Ratings": r[4], "Image": has_img, "Notes": r[5]})
            st.dataframe(display_data, use_container_width=True, height=220)
        
        with st.expander("➕ Add New Component"):
            with st.form("add_comp"):
                name = st.text_input("Name (include ACB/CT/SPD so series/parallel is detected)")
                typ = st.selectbox("Type", ["ACB", "MCCB", "SPD", "Meter", "CT", "PSU", "UPS", "PLC", "Fuse", "Other"])
                man = st.text_input("Manufacturer")
                rat = st.text_input("Ratings")
                notes = st.text_area("Notes")
                uploaded_file = st.file_uploader("Upload photo (optional)", type=["png", "jpg", "jpeg"])
                if st.form_submit_button("Add Component"):
                    image_data = uploaded_file.getvalue() if uploaded_file else None
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute(
                        "INSERT INTO components (name, type, manufacturer, ratings, notes, image_data) VALUES (?,?,?,?,?,?)",
                        (name, typ, man, rat, notes, image_data)
                    )
                    conn.commit()
                    conn.close()
                    st.success("Component added")
                    st.rerun()
        
        if comps:
            del_id = st.number_input("Component ID to delete", min_value=1, step=1, value=1)
            if st.button("🗑️ Delete Component"):
                conn = sqlite3.connect(DB_PATH)
                conn.execute("DELETE FROM components WHERE id = ?", (int(del_id),))
                conn.commit()
                conn.close()
                st.success("Deleted")
                st.rerun()
    
    with col_b:
        st.subheader("Rules Engine")
        rules = load_rules()
        st.write("**Current Rules**")
        for key, value in list(rules.items()):
            if key == "custom_pages":
                continue
            cols = st.columns([3, 1])
            cols[0].write(f"**{key}**: {value}")
            if cols[1].button("Delete", key=f"del_{key}"):
                del rules[key]
                save_rules(rules)
                st.rerun()
        st.divider()
        with st.form("new_rule"):
            new_key = st.text_input("Rule name")
            new_value = st.text_input("Rule value")
            if st.form_submit_button("Add Rule"):
                if new_key:
                    rules[new_key] = new_value
                    save_rules(rules)
                    st.success("Rule added")
                    st.rerun()

with tab3:
    st.markdown("""
    ### About
    - **Database persistence**: Use the **Export Components DB** button in the sidebar before you redeploy, then **Import** it afterwards. This stops the library from resetting.
    - **Page tick boxes**: The checkboxes on the Generate tab now control which pages are produced. You can also add custom pages.
    - Phase colours, series/parallel placement, and SkyCAD-style borders remain.
    """)

st.divider()
st.caption("Prototype v7 • Database export/import • Working page selection on Generate tab")
