import streamlit as st
import sqlite3
import json
from pathlib import Path
import svgwrite

DB_PATH = Path("components.db")
RULES_PATH = Path("rules.json")

# Default rules
DEFAULT_RULES = {
    "power_page_order": ["ACB or MCCB main", "SPD", "Meter + CTs", "Outgoing MCCBs"],
    "always_include_spd": True,
    "meter_requires_cts": True,
    "psu_page_includes_ups_option": True,
    "plc_default": "Siemens LOGO! 24RC",
    "dc_fuse_rating": "6A",
    "wire_numbering": "sequential",
    "title_block_company": "PAD Technology Ltd"
}

def load_rules():
    if RULES_PATH.exists():
        with open(RULES_PATH) as f:
            return json.load(f)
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

def generate_power_svg(selection, rules):
    dwg = svgwrite.Drawing(size=("800px", "600px"))
    # Title
    dwg.add(dwg.text("Power Distribution Page (Prototype)", insert=(20, 30), font_size="16px", font_weight="bold"))
    # Simple bus representation
    y = 80
    dwg.add(dwg.line((50, y), (750, y), stroke="red", stroke_width=3))
    dwg.add(dwg.text("L1", insert=(30, y+5), fill="red"))
    y += 30
    dwg.add(dwg.line((50, y), (750, y), stroke="yellow", stroke_width=3))
    dwg.add(dwg.text("L2", insert=(30, y+5), fill="orange"))
    y += 30
    dwg.add(dwg.line((50, y), (750, y), stroke="blue", stroke_width=3))
    dwg.add(dwg.text("L3", insert=(30, y+5), fill="blue"))
    y += 30
    dwg.add(dwg.line((50, y), (750, y), stroke="black", stroke_width=3))
    dwg.add(dwg.text("N", insert=(30, y+5)))
    
    # Place selected items simply
    x = 100
    for item in selection:
        dwg.add(dwg.rect((x, 250), (120, 60), fill="none", stroke="black"))
        dwg.add(dwg.text(item[:20], insert=(x+5, 285), font_size="10px"))
        x += 150
    
    dwg.add(dwg.text(f"Rules applied: SPD always={rules.get('always_include_spd')}, Meter+CTs={rules.get('meter_requires_cts')}", insert=(20, 550), font_size="12px"))
    return dwg.tostring()

st.set_page_config(page_title="Electrical Schematic Prototype", layout="wide")
st.title("Electrical Panel Schematic Tool - Prototype")

tab1, tab2, tab3, tab4 = st.tabs(["Components DB", "Rules Engine", "Generate Drawing", "About"])

with tab1:
    st.header("Components Database")
    st.caption("Stores components with support for 2D images and 3D files (paths for now; upload later).")
    comps = get_components()
    if comps:
        st.dataframe(
            [{"ID": r[0], "Name": r[1], "Type": r[2], "Manufacturer": r[3], "Ratings": r[4], "Notes": r[5]} for r in comps],
            use_container_width=True
        )
    st.subheader("Add New Component")
    with st.form("add_comp"):
        name = st.text_input("Name")
        typ = st.selectbox("Type", ["ACB", "MCCB", "SPD", "Meter", "CT", "PSU", "UPS", "PLC", "Fuse", "Other"])
        man = st.text_input("Manufacturer")
        rat = st.text_input("Ratings")
        notes = st.text_area("Notes")
        if st.form_submit_button("Add"):
            conn = sqlite3.connect(DB_PATH)
            conn.execute("INSERT INTO components (name, type, manufacturer, ratings, notes) VALUES (?,?,?,?,?)",
                         (name, typ, man, rat, notes))
            conn.commit()
            conn.close()
            st.success("Added")
            st.rerun()

with tab2:
    st.header("Rules Engine")
    st.caption("Define and edit generation rules. Changes are saved to rules.json.")
    rules = load_rules()
    with st.form("rules_form"):
        rules["always_include_spd"] = st.checkbox("Always include SPD on power page", value=rules.get("always_include_spd", True))
        rules["meter_requires_cts"] = st.checkbox("Meter requires CT wiring", value=rules.get("meter_requires_cts", True))
        rules["psu_page_includes_ups_option"] = st.checkbox("PSU page has UPS option", value=rules.get("psu_page_includes_ups_option", True))
        rules["plc_default"] = st.text_input("Default PLC", value=rules.get("plc_default", "Siemens LOGO! 24RC"))
        rules["dc_fuse_rating"] = st.text_input("Default DC fuse rating", value=rules.get("dc_fuse_rating", "6A"))
        rules["title_block_company"] = st.text_input("Title block company", value=rules.get("title_block_company", "PAD Technology Ltd"))
        if st.form_submit_button("Save Rules"):
            save_rules(rules)
            st.success("Rules saved")
    st.json(rules)

with tab3:
    st.header("Generate Drawing (Power Page Prototype)")
    st.info("Select components. Rules will be applied. Outputs a simple SVG for now (will evolve to full multi-page PDF matching SkyCAD style).")
    power_types = ["ACB", "MCCB", "SPD", "Meter", "CT"]
    selected = []
    for t in power_types:
        opts = get_components(t)
        if opts:
            choice = st.multiselect(f"Select {t}", [f"{o[1]} ({o[3]})" for o in opts])
            selected.extend(choice)
    
    if st.button("Generate Power SVG"):
        rules = load_rules()
        svg = generate_power_svg(selected, rules)
        st.components.v1.html(svg, height=650)
        st.download_button("Download SVG", svg, "power_page.svg", "image/svg+xml")

with tab4:
    st.markdown("""
    ### Prototype Scope
    - Components database (SQLite) with placeholders for 2D images and 3D files.
    - Configurable rules engine (JSON).
    - Basic form-driven selection and SVG generation for power distribution page.
    
    **Next steps**:
    - Expand to full multi-page (PSU, PLC control).
    - Improve visual fidelity toward SkyCAD style (title blocks, grids, proper symbols, off-page refs).
    - Add image/3D file upload and storage.
    - Wire numbering, BOM generation, etc.
    """)
