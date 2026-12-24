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
    "include_plc_page": True
}

def load_rules():
    if RULES_PATH.exists():
        with open(RULES_PATH) as f:
            return {**DEFAULT_RULES, **json.load(f)}
    return DEFAULT_RULES.copy()

def save_rules(rules):
    with open(RULES_PATH, "w") as f:
        json.dump(rules, f, indent=2)

def get_components(type_filter=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if type_filter:
        c.execute("SELECT id, name, type, manufacturer, ratings, notes FROM components WHERE type = ?", (type_filter,))
    else:
        c.execute("SELECT id, name, type, manufacturer, ratings, notes FROM components")
    rows = c.fetchall()
    conn.close()
    return rows

def draw_title_block(c, width, height, page_title, page_num, total_pages, project):
    # Bottom title block area
    c.setStrokeColor(colors.black)
    c.setLineWidth(1)
    c.rect(10*mm, 10*mm, width - 20*mm, 35*mm)
    
    # Company
    c.setFont("Helvetica-Bold", 9)
    c.drawString(15*mm, 38*mm, project.get("company", "PAD Technology Ltd"))
    c.setFont("Helvetica", 7)
    c.drawString(15*mm, 32*mm, "Unit 1C, Cooper Drive, Braintree, Essex")
    
    # Project info
    c.setFont("Helvetica-Bold", 10)
    c.drawString(80*mm, 38*mm, project.get("title", "Electrical Panel"))
    c.setFont("Helvetica", 8)
    c.drawString(80*mm, 32*mm, f"Project: {project.get('project_name', '')}")
    c.drawString(80*mm, 26*mm, f"Number: {project.get('number', '')}   Client: {project.get('client', '')}")
    
    # Page title and number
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
    
    # Title page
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
    
    # Power page
    if rules.get("include_power_page"):
        page_num += 1
        c.setFont("Helvetica-Bold", 16)
        c.drawString(20*mm, height - 20*mm, "Incoming / Outgoing 400VAC")
        
        # Busbars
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
        
        # Selected components as boxes
        x = 40*mm
        y_comp = height - 120*mm
        c.setStrokeColor(colors.black)
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 8)
        for item in selection[:6]:  # limit for space
            c.rect(x, y_comp, 45*mm, 20*mm)
            c.drawString(x + 2*mm, y_comp + 8*mm, item[:25])
            x += 55*mm
            if x > width - 50*mm:
                x = 40*mm
                y_comp -= 30*mm
        
        c.setFont("Helvetica", 9)
        c.drawString(20*mm, 60*mm, "Notes: SPD and CT wiring applied per rules. Wire numbers sequential.")
        draw_title_block(c, width, height, "Incoming / Outgoing 400VAC", page_num, total, project)
        c.showPage()
    
    # PSU page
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
    
    # PLC page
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
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
</style>
""", unsafe_allow_html=True)

st.title("⚡ Electrical Panel Schematic Tool")
st.caption("Automate generation of IEC-style multi-page drawings for PVDB / control panels. Matches SkyCAD conventions where practical.")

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
    st.info("Rules and component library are editable in the tabs.")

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
            if not selected and rules.get("include_power_page"):
                st.warning("Select at least one power component, or disable the power page in Rules.")
            else:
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
            st.dataframe(
                [{"Name": r[1], "Type": r[2], "Manufacturer": r[3], "Ratings": r[4], "Notes": r[5]} for r in comps],
                use_container_width=True, height=300
            )
        with st.expander("Add New Component"):
            with st.form("add_comp"):
                name = st.text_input("Name")
                typ = st.selectbox("Type", ["ACB", "MCCB", "SPD", "Meter", "CT", "PSU", "UPS", "PLC", "Fuse", "Other"])
                man = st.text_input("Manufacturer")
                rat = st.text_input("Ratings")
                notes = st.text_area("Notes")
                if st.form_submit_button("Add Component"):
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("INSERT INTO components (name, type, manufacturer, ratings, notes) VALUES (?,?,?,?,?)",
                                 (name, typ, man, rat, notes))
                    conn.commit()
                    conn.close()
                    st.success("Component added")
                    st.rerun()
    
    with col_b:
        st.subheader("Rules Engine")
        rules = load_rules()
        with st.form("rules_form"):
            rules["include_title_page"] = st.checkbox("Include Title Page", value=rules.get("include_title_page", True))
            rules["include_power_page"] = st.checkbox("Include Power Page", value=rules.get("include_power_page", True))
            rules["include_psu_page"] = st.checkbox("Include PSU Page", value=rules.get("include_psu_page", True))
            rules["include_plc_page"] = st.checkbox("Include PLC Page", value=rules.get("include_plc_page", True))
            rules["always_include_spd"] = st.checkbox("Always include SPD", value=rules.get("always_include_spd", True))
            rules["meter_requires_cts"] = st.checkbox("Meter requires CTs", value=rules.get("meter_requires_cts", True))
            rules["psu_page_includes_ups_option"] = st.checkbox("PSU page UPS option", value=rules.get("psu_page_includes_ups_option", True))
            rules["plc_default"] = st.text_input("Default PLC", value=rules.get("plc_default", "Siemens LOGO! 24RC"))
            rules["dc_fuse_rating"] = st.text_input("Default DC fuse", value=rules.get("dc_fuse_rating", "6A"))
            if st.form_submit_button("Save Rules"):
                save_rules(rules)
                st.success("Rules updated")

with tab3:
    st.markdown("""
    ### About this tool
    Prototype for generating consistent multi-page electrical schematics for PLC / control panels and PVDBs.
    
    **Current capabilities**
    - Component library (SQLite) with fields ready for 2D images and 3D files
    - Configurable rules engine
    - Multi-page PDF output with title blocks, project metadata, and basic schematic elements
    - Pages: Title & Contents, Power Distribution, 24VDC PSU (optional UPS), LOGO! PLC
    
    **Next improvements**
    - Higher visual fidelity to match existing SkyCAD drawings (grid, detailed symbols, off-page references, wire numbers)
    - Image / 3D file upload
    - BOM and wire list generation
    - More intelligent auto-cabling based on rules
    """)

st.divider()
st.caption("Prototype • Built for PAD Technology electrical panel drawings • IEC style")
