# 10 KBD MTU - Overhead Light Ends Control Scheme

This folder contains the final local Streamlit deliverable for the presentation-grade P&ID / controls handoff package.

## Fast Windows Start

Double-click this file from inside the project folder:

```text
START_HERE_WINDOWS.bat
```

The batch file changes into the correct folder before installing requirements and starting Streamlit.

## PowerShell Start

Open PowerShell and run exactly:

```powershell
Set-Location -LiteralPath "C:\Users\Noah\OneDrive\Desktop\DUMP HERE\P ID - Quick draft\MTU_PID_Streamlit_Complete_READY"
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Then open:

```text
http://localhost:8501
```

If your Windows Python launcher is installed, `py` also works:

```powershell
py -m pip install -r requirements.txt
py -m streamlit run streamlit_app.py
```

## Important

Do not run the commands from `C:\WINDOWS\system32`. Run them inside the folder that contains:

- `streamlit_app.py`
- `requirements.txt`
- `assets`
- `exports`

## App Sections

- Executive Overview
- Process Flow
- Control Architecture
- Operating Logic
- Instrument Index
- Engineering Handoff
- Downloads

## Package Contents

- `streamlit_app.py` - polished Streamlit dashboard
- `requirements.txt` - dependency list
- `assets/MTU_process_overview.svg` - process overview diagram
- `assets/MTU_process_overview.png` - PNG process overview
- `assets/MTU_control_architecture.svg` - cascade / override architecture diagram
- `assets/MTU_control_architecture.png` - PNG control architecture
- `exports/*.csv` - equipment, instrument, stream, loop, and engineering-gap tables
- `ENGINEERING_HANDOFF.md` - static handoff reference

## Status

Presentation-grade control scheme; not IFC / not for construction until reviewed and stamped by qualified process and controls engineers.
