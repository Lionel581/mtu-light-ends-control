# 10 KBD Modular Topping Unit - Overhead Light Ends Control Scheme

Polished Streamlit dashboard for a presentation-grade P&ID / controls handoff package. The app summarizes the overhead light ends control philosophy for a 10 KBD modular topping unit, including process flow, cascade control architecture, operating logic, instrument index, engineering handoff notes, and downloadable outputs.

## Public Deployment

This project is ready for Streamlit Community Cloud.

### Streamlit Community Cloud Settings

Use these settings when creating the app:

- Repository: `Lionel581/mtu-light-ends-control`
- Branch: `main`
- Main file path: `streamlit_app.py`
- Requirements file: `requirements.txt`

Public app URL:

```text
https://mtu-light-ends-control.streamlit.app/
```

### Deploy Steps

1. Push this folder to a GitHub repository.
2. Open [Streamlit Community Cloud](https://share.streamlit.io/).
3. Sign in with GitHub.
4. Choose **Create app** or **New app**.
5. Select the repository and branch.
6. Set the main file path to `streamlit_app.py`.
7. Deploy the app.
8. Open the public `https://<app-name>.streamlit.app` URL and verify the dashboard loads.

## Local Run

From this folder:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Then open:

```text
http://localhost:8501
```

## App Sections

- Executive Overview
- Process Flow
- Control Architecture
- Operating Logic
- Instrument Index
- Engineering Handoff
- Downloads

## Required Project Files

- `streamlit_app.py` - Streamlit application
- `requirements.txt` - Python dependency list
- `assets/` - SVG and PNG process/control diagrams
- `exports/` - CSV handoff tables
- `README_WINDOWS.md` - Windows local run instructions
- `ENGINEERING_HANDOFF.md` - static engineering handoff summary

## Document Status

Presentation-grade control scheme; not IFC / not for construction until reviewed and stamped by qualified process and controls engineers.
