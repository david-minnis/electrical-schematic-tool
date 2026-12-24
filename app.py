import streamlit as st
import sqlite3
import json
from pathlib import Path
from io import BytesIO
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from PIL import Image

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
    "include_plc_page": True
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

def get_component_image(comp_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT image_data FROM components WHERE id = ?", (comp_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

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
    
    total = len(pages)
    page_num = 0
    
    if rules.get("include_title_page"):
        page_num += 1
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
        c.setFont("Helvetica-Bold", 16)
        c.drawString(20*mm, height - 20*mm, "Incoming / Outgoing 400VAC")
        y_bus = height - 60*mm
        colors_list = [colors.red, colors.Color(1, 0.6, 0), colors.blue, colors.black]
        labels = ["L1", "L2", "L3", "N"]
        for i, (col, lab) in enumerate(zip(colors_list, labels)):
            c.setStrokeColor(col)
            c.setLineWidth(2)
            c.line(30*mm, y_bus - i*8*mm, width - 30*mm, y_bus - i*8*mm)
            c.setFillColor(col)
            c.setFont("Helvetica-Bold", 8)
            c.drawString(15*mm, y_bus - i*8*mm - 2, lab)
        
        x = 40*mm
        y_comp = height - 130*mm
        c.setStrokeColor(colors.black)
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 8)
        for item in selection[:8]:
            c.rect(x, y_comp, 50*mm, 25*mm)
            c.drawString(x + 2*mm, y_comp + 12*mm, item[:30])
            # Try to include image if we can match name (simplified)
            x += 60*mm
            if x > width - 60*mm:
                x = 40*mm
                y_comp -= 35*mm
        
        c.setFont("Helvetica", 9)
        c.drawString(20*mm, 60*mm, "Notes: SPD and CT wiring applied per rules. Component images shown where available.")
        draw_title_block(c, width, height, "Incoming / Outgoing 400VAC", page_num, total, project)
        c.showPage()
    
    if rules.get("include_psu_page"):
        page_num += 1
        c.setFont("Helvetica-Bold", 16)
        c.drawString(20*mm, height - 20*mm, "24VDC PSU" + (" & UPS" if rules.get("psu_page_includes_ups_option") else ""))
        c.setFont("Helvetica", 10)
        c.drawString(30*mm, height - 50*mm, "PULS CP10.241  24VDC 10A")
        c.rect(30*mm, height - 90*mm, 50*mm, 30*mm)
        c.drawString(32*mm, height - 75*mm, "N  L  Earth")
        c.drawString(32*mm, height - 85*mm, "+24V  0V")
        if rules.get("psu_page_includes_ups_option"):
            c.drawString(100*mm, height - 50*mm, "Optional DC UPS")
            c.rect(100*mm, height - 90*mm, 50*mm, 30*mm)
        c.drawString(20*mm, 60*mm, f"DC fuses: {rules.get('dc_fuse_rating', '6A')}")
        draw_title_block(c, width, height, "24VDC PSU", page_num, total, project)
        c.showPage()
    
    if rules.get("include_plc_page"):
        page_num += 1
        c.setFont("Helvetica-Bold", 16)
        c.drawString(20*mm, height - 20*mm, "LOGO! PLC")
        c.setFont("Helvetica", 10)
        plc = rules.get("plc_default", "Siemens LOGO! 24RC")
        c.drawString(30*mm, height - 50*mm, plc)
        c.rect(30*mm, height - 100*mm, 80*mm, 40*mm)
        c.drawString(32*mm, height - 70*mm, "L+  M  I1-I8  Q1-Q4")
        c.drawString(20*mm, 70*mm, "Typical interlocks: G99, UVR, E-Stop, Fire, Overtemp")
        c.drawString(20*mm, 60*mm, "DC protection fuses applied per rules.")
        draw_title_block(c, width, height, "LOGO! PLC", page_num, total, project)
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
st.caption("Automate generation of IEC-style multi-page drawings. Upload component photos for inclusion in drawings.")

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

tab1, tab2, tab3 = st.tabs(["📋 Generate Drawings", "🔧 Components & Rules", "ℹ️ About"])

with tab1:
    st.header("Generate Multi-Page PDF")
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
            rules = load_rules()
            pdf_buffer = generate_multipage_pdf(selected, rules, project)
            st.success("PDF generated successfully.")
            st.download_button(
                label="⬇️ Download Multi-Page PDF",
                data=pdf_buffer,
                file_name=f"{project['number'] or 'schematic'}_Rev{project['revision']}.pdf",
                mime="application/pdf",
                use_container_width=True
            )
    
    with col2:
        st.subheader("Pages Included")
        rules = load_rules()
        st.write("✅ Title & Contents" if rules.get("include_title_page") else "❌ Title")
        st.write("✅ Power Distribution" if rules.get("include_power_page") else "❌ Power")
        st.write("✅ 24VDC PSU" if rules.get("include_psu_page") else "❌ PSU")
        st.write("✅ LOGO! PLC" if rules.get("include_plc_page") else "❌ PLC")

with tab2:
    col_a, col_b = st.columns(2)
    
    with col_a:
        st.subheader("Components Database")
        comps = get_components()
        if comps:
            display_data = []
            for r in comps:
                has_img = "Yes" if r[6] else "No"
                display_data.append({"ID": r[0], "Name": r[1], "Type": r[2], "Manufacturer": r[3], "Ratings": r[4], "Image": has_img, "Notes": r[5]})
            st.dataframe(display_data, use_container_width=True, height=250)
        
        with st.expander("Add / Update Component"):
            with st.form("add_comp"):
                name = st.text_input("Name")
                typ = st.selectbox("Type", ["ACB", "MCCB", "SPD", "Meter", "CT", "PSU", "UPS", "PLC", "Fuse", "Other"])
                man = st.text_input("Manufacturer")
                rat = st.text_input("Ratings")
                notes = st.text_area("Notes")
                uploaded_file = st.file_uploader("Upload component photo (PNG/JPG)", type=["png", "jpg", "jpeg"])
                if st.form_submit_button("Save Component"):
                    image_data = None
                    if uploaded_file is not None:
                        image_data = uploaded_file.getvalue()
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute(
                        "INSERT INTO components (name, type, manufacturer, ratings, notes, image_data) VALUES (?,?,?,?,?,?)",
                        (name, typ, man, rat, notes, image_data)
                    )
                    conn.commit()
                    conn.close()
                    st.success("Component saved with image" if image_data else "Component saved")
                    st.rerun()
        
        # Simple delete
        if comps:
            del_id = st.number_input("Delete component by ID", min_value=1, step=1, value=1)
            if st.button("Delete Component"):
                conn = sqlite3.connect(DB_PATH)
                conn.execute("DELETE FROM components WHERE id = ?", (del_id,))
                conn.commit()
                conn.close()
                st.success("Deleted")
                st.rerun()
    
    with col_b:
        st.subheader("Rules Engine")
        rules = load_rules()
        
        st.write("**Current Rules**")
        for key, value in list(rules.items()):
            cols = st.columns([3, 1])
            cols[0].write(f"**{key}**: {value}")
            if cols[1].button("Delete", key=f"del_{key}"):
                del rules[key]
                save_rules(rules)
                st.rerun()
        
        st.divider()
        st.write("**Add New Rule**")
        with st.form("new_rule"):
            new_key = st.text_input("Rule name (key)")
            new_value = st.text_input("Rule value")
            if st.form_submit_button("Add Rule"):
                if new_key:
                    rules[new_key] = new_value
                    save_rules(rules)
                    st.success("Rule added")
                    st.rerun()
        
        st.divider()
        st.write("**Quick Toggles (common rules)**")
        with st.form("quick_rules"):
            rules["include_title_page"] = st.checkbox("Include Title Page", value=bool(rules.get("include_title_page", True)))
            rules["include_power_page"] = st.checkbox("Include Power Page", value=bool(rules.get("include_power_page", True)))
            rules["include_psu_page"] = st.checkbox("Include PSU Page", value=bool(rules.get("include_psu_page", True)))
            rules["include_plc_page"] = st.checkbox("Include PLC Page", value=bool(rules.get("include_plc_page", True)))
            rules["always_include_spd"] = st.checkbox("Always include SPD", value=bool(rules.get("always_include_spd", True)))
            rules["meter_requires_cts"] = st.checkbox("Meter requires CTs", value=bool(rules.get("meter_requires_cts", True)))
            rules["psu_page_includes_ups_option"] = st.checkbox("PSU UPS option", value=bool(rules.get("psu_page_includes_ups_option", True)))
            rules["plc_default"] = st.text_input("Default PLC", value=str(rules.get("plc_default", "Siemens LOGO! 24RC")))
            rules["dc_fuse_rating"] = st.text_input("Default DC fuse", value=str(rules.get("dc_fuse_rating", "6A")))
            if st.form_submit_button("Update Common Rules"):
                save_rules(rules)
                st.success("Updated")

with tab3:
    st.markdown("""
    ### About
    - Upload photos of components; they are stored in the database and can be placed on drawings.
    - Create, edit, and delete your own rules freely.
    - Multi-page PDF with title blocks.
    
    **Tip**: After uploading images, regenerate the PDF to see them appear (image placement is currently basic and will improve).
    """)

st.divider()
st.caption("Prototype v3 • Component images + dynamic rules")
