# Electrical Schematic Drawing Tool - Prototype

Prototype for automating electrical panel schematics (PVDB / control panels), matching SkyCAD style where possible.

## Features in this version
- **Components Database** (SQLite `components.db`): stores components with fields for 2D image and 3D file paths (for future panel layout).
- **Rules Engine**: editable rules saved to `rules.json` (SPD inclusion, CT requirements, default PLC, fuse ratings, title block, etc.).
- **Generation tab**: select power components and produce a basic SVG power page (proof of concept).

## Local Run
```bash
cd electrical_tool
pip install -r requirements.txt
streamlit run app.py
```

## Deploy as a shareable web app (Streamlit Community Cloud – free)
1. Create a new GitHub repository and push this folder (app.py, components.db, rules.json, requirements.txt, README.md).
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Deploy the app, pointing to the repo and `app.py` as the main file.
4. Share the generated URL with colleagues. Changes pushed to the repo update the app.

The SQLite database and rules.json will work as-is on Streamlit Cloud (file system is writable for the session, but for persistence across restarts you may later want to move to a hosted DB).

## Next planned
- Full multi-page generation (PSU + UPS option, LOGO PLC control pages with DC fuses).
- Better visual matching to SkyCAD (title blocks, grids, symbols, off-page references, wire numbers).
- Image/3D upload support.
- BOM and wire list export.
- PDF multi-page output.
