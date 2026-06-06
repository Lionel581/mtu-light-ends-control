from pathlib import Path
from html import escape
from urllib.parse import quote
import csv
import io
import re

import streamlit as st
import streamlit.components.v1 as components


BASE = Path(__file__).resolve().parent
ASSETS = BASE / "assets"
EXPORTS = BASE / "exports"

PROCESS_SVG = ASSETS / "MTU_process_overview.svg"
CONTROL_SVG = ASSETS / "MTU_control_architecture.svg"
PROCESS_PNG = ASSETS / "MTU_process_overview.png"
CONTROL_PNG = ASSETS / "MTU_control_architecture.png"

DISCLAIMER = (
    "Presentation-grade control scheme; not IFC / not for construction until reviewed "
    "and stamped by qualified process and controls engineers."
)

SECTIONS = [
    "Executive Overview",
    "Process Flow",
    "Control Architecture",
    "Operating Logic",
    "Instrument Index",
    "Engineering Handoff",
    "Downloads",
]


EQUIPMENT = [
    {
        "Tag": "T-101",
        "Item": "Crude Tower",
        "Function": "Source of overhead light ends / no-condensables",
        "Status": "Conceptual tag from draft",
    },
    {
        "Tag": "E-101",
        "Item": "Overhead Condenser",
        "Function": "Condenses light ends to control vapor/LPG split",
        "Status": "Needs datasheet and duty range",
    },
    {
        "Tag": "V-103",
        "Item": "Overhead Separator",
        "Function": "Separates vapor gas and recovered LPG liquid",
        "Status": "Needs design P/T and internals",
    },
    {
        "Tag": "FH-101",
        "Item": "Fired Heater",
        "Function": "Primary fuel-gas consumer; heat-duty priority",
        "Status": "Needs burner/fuel train details",
    },
    {
        "Tag": "GEG",
        "Item": "Gas-Engine Generator",
        "Function": "Secondary fuel-gas consumer / electrical power generation",
        "Status": "Needs fuel specs and load profile",
    },
    {
        "Tag": "FGH-500",
        "Item": "Fuel Gas Header",
        "Function": "Main energy-balance pressure/quality point",
        "Status": "Needs operating pressure range",
    },
]

INSTRUMENTS = [
    {
        "Tag": "PT-500",
        "Type": "Pressure transmitter",
        "Location": "Fuel gas header",
        "Function": "Header pressure PV to PIC-500",
        "Final data needed": "Range, alarm/trip points",
    },
    {
        "Tag": "PIC-500",
        "Type": "Pressure indicating controller",
        "Location": "Control system",
        "Function": "Master controller; sends remote SP to TIC-101",
        "Final data needed": "Normal SP, tuning, limits",
    },
    {
        "Tag": "TT-101",
        "Type": "Temperature transmitter",
        "Location": "E-101 outlet",
        "Function": "Condenser outlet temperature PV to TIC-101",
        "Final data needed": "Range, thermowell details",
    },
    {
        "Tag": "TIC-101",
        "Type": "Temperature indicating controller",
        "Location": "Control system",
        "Function": "Slave controller; manipulates TCV-101",
        "Final data needed": "SP limits, tuning, override actions",
    },
    {
        "Tag": "TCV-101",
        "Type": "Temperature control valve",
        "Location": "Cooling medium to E-101",
        "Function": "Controls condenser cooling duty",
        "Final data needed": "Cv, fail position, actuator, valve body",
    },
    {
        "Tag": "PIC-501",
        "Type": "Pressure override controller",
        "Location": "Fuel gas header",
        "Function": "High-pressure override; max condensation",
        "Final data needed": "Override threshold and reset logic",
    },
    {
        "Tag": "PIC-502",
        "Type": "Pressure override controller",
        "Location": "Fuel gas header",
        "Function": "Low-pressure override; min condensation",
        "Final data needed": "Burner stability/trip margin",
    },
    {
        "Tag": "AIC-501",
        "Type": "Analyzer indicating controller",
        "Location": "Fuel gas header",
        "Function": "Optional Wobbe/LHV analyzer or trim controller",
        "Final data needed": "Fuel quality target and analyzer spec",
    },
]

STREAMS = [
    {
        "Stream": "S-101",
        "From": "T-101 overhead",
        "To": "E-101",
        "Service": "Overhead vapor / light ends",
        "Known now": "Functional routing only",
    },
    {
        "Stream": "S-102",
        "From": "E-101",
        "To": "V-103",
        "Service": "Two-phase overhead",
        "Known now": "Temperature controlled by TIC-101",
    },
    {
        "Stream": "S-103",
        "From": "V-103 vapor",
        "To": "Fuel gas header",
        "Service": "Vapor fuel gas",
        "Known now": "Balances furnace + generator demand",
    },
    {
        "Stream": "S-104",
        "From": "V-103 liquid",
        "To": "LPG product",
        "Service": "Recovered LPG liquid",
        "Known now": "Maximized when LE surplus exists",
    },
    {
        "Stream": "S-105",
        "From": "Tower overhead no-condensables",
        "To": "Fuel gas header",
        "Service": "No-condensables / light ends",
        "Known now": "Functional contribution to fuel header",
    },
    {
        "Stream": "S-106",
        "From": "Fuel gas header",
        "To": "FH-101",
        "Service": "Fuel gas to fired heater",
        "Known now": "Priority consumer",
    },
    {
        "Stream": "S-107",
        "From": "Fuel gas header",
        "To": "GEG",
        "Service": "Fuel gas to generator",
        "Known now": "Secondary sink",
    },
    {
        "Stream": "U-101",
        "From": "Cooling medium supply",
        "To": "E-101 via TCV-101",
        "Service": "Cooling medium",
        "Known now": "Manipulated variable",
    },
]

CONTROL_LOOP_MATRIX = [
    {
        "Loop": "PIC-500 / TIC-101 cascade",
        "Trigger": "Normal header pressure control",
        "Action": "PIC-500 changes TIC-101 remote SP",
        "Purpose": "Hold fuel gas header pressure while shifting energy between vapor fuel and liquid LPG",
    },
    {
        "Loop": "Lean crude / high demand response",
        "Trigger": "Fuel gas header pressure drops",
        "Action": "Raise condenser outlet temperature setpoint",
        "Purpose": "Less condensation; more light ends remain vapor fuel",
    },
    {
        "Loop": "Rich crude / low demand response",
        "Trigger": "Fuel gas header pressure rises",
        "Action": "Lower condenser outlet temperature setpoint",
        "Purpose": "More condensation; recover surplus as LPG liquid",
    },
    {
        "Loop": "PIC-501 high-pressure override",
        "Trigger": "Header pressure above safe/high limit",
        "Action": "Force maximum condensation",
        "Purpose": "Maximize LPG recovery and avoid routine flaring / pressure buildup",
    },
    {
        "Loop": "PIC-502 low-pressure override",
        "Trigger": "Header pressure approaches burner stability limit",
        "Action": "Force minimum condensation",
        "Purpose": "Keep light ends in vapor phase for fired heater and generator stability",
    },
    {
        "Loop": "AIC-501 fuel quality option",
        "Trigger": "Wobbe/LHV quality target selected",
        "Action": "Trim or replace master pressure objective",
        "Purpose": "Improve burner/generator fuel stability",
    },
]

CHECKLIST = [
    {
        "Area": "Piping",
        "Missing item": "Line numbers, line sizes, materials, piping class, insulation/heat tracing",
    },
    {
        "Area": "Valves",
        "Missing item": "Manual valves, block/bypass valves, check valves, drains, vents, sample points",
    },
    {
        "Area": "Control valves",
        "Missing item": "TCV-101 valve size/Cv, fail position, actuator type, air failure action",
    },
    {
        "Area": "Relief/safety",
        "Missing item": "PSV tags, relief cases, discharge destination, flare/closed vent philosophy",
    },
    {
        "Area": "Equipment",
        "Missing item": "Design pressure/temperature, normal operating data, nozzles, internals",
    },
    {
        "Area": "Instruments",
        "Missing item": "Instrument ranges, signal type, alarms, trips, interlocks, SIL/LOPA if applicable",
    },
    {
        "Area": "Process data",
        "Missing item": "Stream flowrates, composition, LHV/Wobbe, temperature, pressure, phase splits",
    },
    {
        "Area": "Utilities",
        "Missing item": "Cooling medium supply/return conditions and available duty",
    },
    {
        "Area": "Generator",
        "Missing item": "Fuel gas quality limits, load profile, pressure requirement, knock-out requirements",
    },
    {
        "Area": "Fired heater",
        "Missing item": "Burner pressure limits, minimum fuel pressure, trip limits, fuel train P&ID",
    },
]

PROCESS_NODES = [
    ("T-101", "Crude tower", "Overhead light ends and no-condensables leave the tower."),
    ("E-101", "Overhead condenser", "Cooling duty shifts the vapor/LPG split."),
    ("V-103", "Overhead separator", "Splits vapor fuel gas from recovered LPG liquid."),
    ("FGH-500", "Fuel Gas Header", "Pressure balance point for the control cascade."),
    ("FH-101", "Fired heater", "Priority fuel-gas consumer."),
    ("GEG", "Gas-engine generator", "Secondary fuel-gas sink for power generation."),
    ("LPG", "Recovered LPG", "Liquid recovery path during rich-crude or low-demand operation."),
    ("NCG", "No-condensables", "Light gas contribution to the fuel header."),
]

CONTROL_SIGNALS = [
    ("PT-500", "Header pressure PV"),
    ("PIC-500", "Pressure master"),
    ("TIC-101", "Temperature slave"),
    ("TCV-101", "Cooling-medium valve"),
]

DOWNLOAD_ASSETS = [
    ("Process overview SVG", PROCESS_SVG, "image/svg+xml"),
    ("Process overview PNG", PROCESS_PNG, "image/png"),
    ("Control architecture SVG", CONTROL_SVG, "image/svg+xml"),
    ("Control architecture PNG", CONTROL_PNG, "image/png"),
]


st.set_page_config(
    page_title="MTU Overhead Light Ends Control Scheme",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
    :root {
        --app-bg: #f5f6f1;
        --ink: #1f262a;
        --muted: #677279;
        --line: #d8ddd5;
        --panel: #ffffff;
        --panel-soft: #fbfaf6;
        --charcoal: #23292d;
        --teal: #147d76;
        --copper: #b65f3a;
        --gold: #d39c2a;
        --green: #477d47;
    }

    html, body, .stApp {
        background: var(--app-bg);
        color: var(--ink);
        font-family: Inter, "Segoe UI", Roboto, Arial, sans-serif;
    }

    .block-container {
        max-width: 1480px;
        padding: 1.1rem 2.2rem 2.8rem;
    }

    header[data-testid="stHeader"] {
        background: rgba(245, 246, 241, 0.94);
        border-bottom: 1px solid rgba(35, 41, 45, 0.08);
        left: 300px !important;
        width: calc(100% - 300px) !important;
    }

    section[data-testid="stSidebar"] {
        display: none !important;
        background: #22282c;
        color: #f8f5eb;
        border-right: 1px solid rgba(0, 0, 0, 0.25);
        min-width: 300px !important;
        width: 300px !important;
        transform: translateX(0) !important;
    }

    section[data-testid="stSidebar"] > div:first-child {
        min-width: 300px !important;
        width: 300px !important;
    }

    button[data-testid="stExpandSidebarButton"] {
        display: none !important;
    }

    section[data-testid="stMain"] {
        margin-left: 300px !important;
        width: calc(100% - 300px) !important;
    }

    .app-sidebar {
        position: fixed;
        top: 0;
        left: 0;
        bottom: 0;
        width: 300px;
        background: #22282c;
        color: #f8f5eb;
        border-right: 1px solid rgba(0, 0, 0, 0.28);
        padding: 1.4rem 1.25rem;
        z-index: 1000;
        overflow-y: auto;
        box-shadow: 12px 0 28px rgba(28, 34, 38, 0.16);
    }

    .app-sidebar .sidebar-brand {
        padding-bottom: 1rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.14);
        margin-bottom: 1rem;
    }

    .app-sidebar .project {
        color: #ffffff;
        font-size: 1.03rem;
        font-weight: 760;
        line-height: 1.25;
        letter-spacing: 0;
    }

    .app-sidebar .sub {
        color: rgba(248, 245, 235, 0.72);
        font-size: 0.82rem;
        margin-top: 0.35rem;
        line-height: 1.35;
    }

    .app-nav {
        display: grid;
        gap: 0.22rem;
        margin: 1rem 0 1.2rem;
    }

    .app-nav a {
        display: flex;
        align-items: center;
        gap: 0.55rem;
        min-height: 2.05rem;
        border-radius: 8px;
        padding: 0.28rem 0.42rem;
        text-decoration: none;
        color: rgba(248, 245, 235, 0.82);
        font-weight: 590;
        font-size: 0.92rem;
    }

    .app-nav a:hover {
        color: #ffffff;
        background: rgba(255, 255, 255, 0.07);
    }

    .app-nav a.active {
        color: #ffffff;
        background: rgba(211, 156, 42, 0.16);
    }

    .app-nav a .dot {
        width: 0.72rem;
        height: 0.72rem;
        border-radius: 999px;
        border: 1px solid rgba(248, 245, 235, 0.34);
        flex: 0 0 auto;
    }

    .app-nav a.active .dot {
        border-color: #f0c05b;
        background: #d33e4c;
        box-shadow: 0 0 0 3px rgba(211, 62, 76, 0.22);
    }

    .app-sidebar .status-row {
        color: rgba(248, 245, 235, 0.78);
    }

    .app-sidebar .mini-disclaimer {
        margin-top: 1rem;
        padding: 0.75rem;
        border: 1px solid rgba(240, 192, 91, 0.32);
        border-radius: 8px;
        color: rgba(248, 245, 235, 0.82);
        background: rgba(240, 192, 91, 0.08);
        font-size: 0.78rem;
        line-height: 1.42;
    }

    section[data-testid="stSidebar"] * {
        color: #f8f5eb;
    }

    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: rgba(248, 245, 235, 0.82);
    }

    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] [role="radiogroup"] label {
        border-radius: 8px;
        padding: 0.2rem 0.25rem;
    }

    section[data-testid="stSidebar"] [role="radiogroup"] label:hover {
        background: rgba(255, 255, 255, 0.07);
    }

    .sidebar-brand {
        padding: 0.35rem 0 1rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.14);
        margin-bottom: 1rem;
    }

    .sidebar-brand .project {
        color: #ffffff;
        font-size: 1.03rem;
        font-weight: 760;
        line-height: 1.25;
        letter-spacing: 0;
    }

    .sidebar-brand .sub {
        color: rgba(248, 245, 235, 0.72);
        font-size: 0.82rem;
        margin-top: 0.35rem;
    }

    .sidebar-status {
        border-top: 1px solid rgba(255, 255, 255, 0.14);
        margin-top: 1.2rem;
        padding-top: 1rem;
    }

    .status-row {
        display: flex;
        justify-content: space-between;
        gap: 0.75rem;
        margin: 0.48rem 0;
        font-size: 0.82rem;
    }

    .status-row span:first-child {
        color: rgba(248, 245, 235, 0.68);
    }

    .status-row span:last-child {
        color: #ffffff;
        font-weight: 650;
        text-align: right;
    }

    .hero {
        background: #23292d;
        color: #f9f6ec;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 8px;
        padding: 2rem;
        box-shadow: 0 18px 45px rgba(38, 48, 54, 0.18);
        margin-bottom: 1.25rem;
    }

    .hero-grid {
        display: grid;
        grid-template-columns: minmax(0, 1.25fr) minmax(320px, 0.75fr);
        gap: 1.5rem;
        align-items: start;
    }

    .eyebrow {
        color: #f0c05b;
        font-size: 0.78rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.08rem;
        margin-bottom: 0.65rem;
    }

    .hero h1 {
        color: #ffffff;
        font-size: 2.32rem;
        line-height: 1.05;
        margin: 0 0 0.85rem;
        letter-spacing: 0;
    }

    .hero p {
        color: rgba(249, 246, 236, 0.86);
        font-size: 1.02rem;
        line-height: 1.55;
        margin: 0;
    }

    .hero-panel {
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 8px;
        padding: 1.1rem;
    }

    .hero-panel h3 {
        color: #ffffff;
        font-size: 0.96rem;
        margin: 0 0 0.8rem;
    }

    .hero-bullet {
        border-left: 3px solid #d39c2a;
        padding-left: 0.75rem;
        margin: 0.72rem 0;
        color: rgba(249, 246, 236, 0.88);
        line-height: 1.42;
        font-size: 0.93rem;
    }

    .notice {
        border-radius: 8px;
        border: 1px solid #d7c28b;
        background: #fff8dd;
        color: #43380b;
        padding: 0.85rem 1rem;
        margin: 0.75rem 0 1.35rem;
        font-size: 0.93rem;
    }

    .section-header {
        margin: 1.35rem 0 0.75rem;
        padding-bottom: 0.75rem;
        border-bottom: 1px solid var(--line);
    }

    .section-header .kicker {
        color: var(--teal);
        font-size: 0.78rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.08rem;
        margin-bottom: 0.35rem;
    }

    .section-header h2 {
        font-size: 1.55rem;
        line-height: 1.2;
        margin: 0;
        color: var(--ink);
        letter-spacing: 0;
    }

    .section-header p {
        max-width: 900px;
        color: var(--muted);
        margin: 0.45rem 0 0;
        line-height: 1.5;
    }

    .card-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 0.9rem;
        margin: 0.85rem 0 1.25rem;
    }

    .info-card {
        background: var(--panel);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 1rem;
        box-shadow: 0 8px 22px rgba(39, 48, 53, 0.06);
        min-height: 126px;
    }

    .info-card .tag {
        display: inline-flex;
        align-items: center;
        border-radius: 999px;
        background: #edf3ee;
        color: #1f645f;
        font-size: 0.74rem;
        font-weight: 780;
        padding: 0.2rem 0.52rem;
        margin-bottom: 0.65rem;
    }

    .info-card h3 {
        font-size: 1rem;
        color: var(--ink);
        margin: 0 0 0.35rem;
        line-height: 1.25;
        letter-spacing: 0;
    }

    .info-card p {
        color: var(--muted);
        margin: 0;
        line-height: 1.45;
        font-size: 0.92rem;
    }

    .metric-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
        gap: 0.85rem;
        margin: 1rem 0 1.1rem;
    }

    .metric-card {
        background: var(--panel);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 1rem;
        min-height: 104px;
    }

    .metric-card .value {
        color: var(--ink);
        font-size: 2rem;
        font-weight: 820;
        line-height: 1;
    }

    .metric-card .label {
        color: var(--muted);
        margin-top: 0.4rem;
        font-size: 0.88rem;
        line-height: 1.35;
    }

    .split-panel {
        display: grid;
        grid-template-columns: minmax(0, 1fr) minmax(280px, 0.52fr);
        gap: 1rem;
        align-items: stretch;
        margin: 0.9rem 0 1.3rem;
    }

    .panel {
        background: var(--panel);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 1.05rem;
        box-shadow: 0 8px 22px rgba(39, 48, 53, 0.05);
    }

    .panel h3 {
        margin: 0 0 0.55rem;
        font-size: 1rem;
        color: var(--ink);
        letter-spacing: 0;
    }

    .panel p,
    .panel li {
        color: var(--muted);
        line-height: 1.52;
        font-size: 0.93rem;
    }

    .chain {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        align-items: center;
        margin: 1rem 0 0.4rem;
    }

    .chain-node {
        background: var(--panel);
        border: 1px solid var(--line);
        border-bottom: 3px solid var(--teal);
        border-radius: 8px;
        padding: 0.7rem 0.78rem;
        min-width: 128px;
    }

    .chain-node strong {
        display: block;
        color: var(--ink);
        font-size: 0.94rem;
    }

    .chain-node span {
        color: var(--muted);
        font-size: 0.78rem;
    }

    .chain-arrow {
        color: var(--copper);
        font-size: 1.15rem;
        font-weight: 820;
    }

    .mode-card {
        background: var(--panel);
        border: 1px solid var(--line);
        border-left: 4px solid var(--copper);
        border-radius: 8px;
        padding: 1rem;
        min-height: 136px;
    }

    .mode-card h3 {
        color: var(--ink);
        font-size: 1rem;
        margin: 0 0 0.45rem;
    }

    .mode-card p {
        color: var(--muted);
        margin: 0;
        line-height: 1.48;
        font-size: 0.92rem;
    }

    .summary-box {
        background: #fffdf7;
        border: 1px solid #d9d1bd;
        border-radius: 8px;
        padding: 1.15rem;
        box-shadow: 0 10px 24px rgba(39, 48, 53, 0.05);
    }

    .summary-box h3 {
        margin-top: 0;
        color: var(--ink);
        font-size: 1.06rem;
    }

    .summary-box p,
    .summary-box li {
        color: #4f585d;
        line-height: 1.55;
        font-size: 0.94rem;
    }

    .download-group {
        background: var(--panel);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 1rem;
        margin-bottom: 1rem;
    }

    .download-group h3 {
        color: var(--ink);
        font-size: 1rem;
        margin: 0 0 0.45rem;
    }

    .diagram-shell {
        border: 1px solid var(--line);
        background: #ffffff;
        border-radius: 8px;
        overflow: auto;
        box-shadow: 0 10px 26px rgba(39, 48, 53, 0.08);
        margin: 0.9rem 0 1.25rem;
    }

    .diagram-head {
        display: flex;
        justify-content: space-between;
        gap: 1rem;
        padding: 0.9rem 1rem;
        border-bottom: 1px solid #e3e7df;
        background: #fbfaf6;
    }

    .diagram-title {
        font-weight: 780;
        color: var(--ink);
        font-size: 0.96rem;
    }

    .diagram-caption {
        color: var(--muted);
        font-size: 0.84rem;
        line-height: 1.4;
        max-width: 760px;
        text-align: right;
    }

    .diagram-canvas {
        min-width: 1000px;
        padding: 0.75rem;
    }

    .diagram-canvas svg {
        width: 100%;
        height: auto;
        display: block;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 8px;
        overflow: hidden;
        box-shadow: 0 8px 22px rgba(39, 48, 53, 0.04);
    }

    div[data-testid="stDownloadButton"] button {
        width: 100%;
        min-height: 2.55rem;
        border-radius: 8px;
        border: 1px solid #c8d2cc;
        background: #ffffff;
        color: var(--ink);
        font-weight: 690;
    }

    div[data-testid="stDownloadButton"] button:hover {
        border-color: var(--teal);
        color: var(--teal);
        background: #f7fbf9;
    }

    .footer-disclaimer {
        margin-top: 1.6rem;
        padding-top: 1rem;
        border-top: 1px solid var(--line);
        color: var(--muted);
        font-size: 0.86rem;
    }

    @media (max-width: 900px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
        }

        .hero-grid,
        .split-panel {
            grid-template-columns: 1fr;
        }

        .hero h1 {
            font-size: 1.9rem;
        }

        section[data-testid="stSidebar"],
        section[data-testid="stSidebar"] > div:first-child {
            min-width: 270px !important;
            width: 270px !important;
        }

        header[data-testid="stHeader"] {
            left: 260px !important;
            width: calc(100% - 260px) !important;
        }

        section[data-testid="stMain"] {
            margin-left: 260px !important;
            width: calc(100% - 260px) !important;
        }

        .app-sidebar {
            width: 260px;
            padding-left: 1rem;
            padding-right: 1rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def clean_svg(path: Path) -> str:
    svg = path.read_text(encoding="utf-8")
    return re.sub(r"^\s*<\?xml.*?\?>", "", svg, flags=re.S).strip()


def csv_bytes(rows: list[dict[str, str]]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def markdown_table(rows: list[dict[str, str]]) -> str:
    columns = list(rows[0].keys())
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join(["---"] * len(columns)) + " |"
    lines = [header, separator]
    for row in rows:
        cells = [str(row[column]).replace("|", "/") for column in columns]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def build_markdown_summary() -> str:
    return f"""# 10 KBD Modular Topping Unit - Overhead Light Ends Control Scheme

## Document Status
{DISCLAIMER}

## Executive Summary
This handoff package describes a presentation-grade overhead light ends control scheme for a 10 KBD modular topping unit. The unit balances tower overhead light ends between vapor fuel gas demand and recoverable LPG liquid. The fuel gas header is treated as the energy-balance pressure point, with the condenser outlet temperature used as the manipulated process objective.

## Control Philosophy
- PIC-500 maintains fuel gas header pressure and acts as the master controller.
- TIC-101 controls E-101 condenser outlet temperature through TCV-101.
- PT-500 provides header pressure feedback to PIC-500.
- TT-101 provides condenser outlet temperature feedback to TIC-101.
- PIC-501 provides high-pressure override and drives maximum condensation.
- PIC-502 provides low-pressure override and drives minimum condensation to protect fired-heater and generator stability.
- AIC-501 is an optional fuel quality / Wobbe / LHV trim layer.

## Process Flow
T-101 overhead vapor flows through E-101 to V-103. V-103 separates vapor fuel gas to the fuel gas header and recovered LPG liquid to product handling. The fuel gas header supplies FH-101 and the gas-engine generator. Tower no-condensables contribute to the header fuel stream.

## Equipment List
{markdown_table(EQUIPMENT)}

## Instrument Index
{markdown_table(INSTRUMENTS)}

## Stream / Service List
{markdown_table(STREAMS)}

## Control Loop Matrix
{markdown_table(CONTROL_LOOP_MATRIX)}

## Missing Engineering Data Checklist
{markdown_table(CHECKLIST)}

## Final Handoff Summary
This package is ready for stakeholder communication, control-philosophy review, and early engineering alignment. It is not ready for construction issue. Before IFC release, qualified process and controls engineers must review and stamp the design after line sizes, valve actions, instrument ranges, relief cases, design pressure/temperature, stream composition, and equipment datasheets are completed.
"""


SUMMARY_MARKDOWN = build_markdown_summary()


def html_card(tag: str, title: str, body: str, card_class: str = "info-card") -> str:
    return (
        f'<div class="{card_class}">'
        f'<div class="tag">{escape(tag)}</div>'
        f"<h3>{escape(title)}</h3>"
        f"<p>{escape(body)}</p>"
        "</div>"
    )


def section_header(kicker: str, title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="section-header">
            <div class="kicker">{escape(kicker)}</div>
            <h2>{escape(title)}</h2>
            <p>{escape(body)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_cards(metrics: list[tuple[str, str]]) -> None:
    cards = "".join(
        f'<div class="metric-card">'
        f'<div class="value">{escape(value)}</div>'
        f'<div class="label">{escape(label)}</div>'
        "</div>"
        for value, label in metrics
    )
    st.markdown(f'<div class="metric-grid">{cards}</div>', unsafe_allow_html=True)


def render_cards(items: list[tuple[str, str, str]]) -> None:
    cards = "".join(html_card(tag, title, body) for tag, title, body in items)
    st.markdown(f'<div class="card-grid">{cards}</div>', unsafe_allow_html=True)


def render_mode_cards(items: list[tuple[str, str]]) -> None:
    cards = "".join(
        f'<div class="mode-card">'
        f"<h3>{escape(title)}</h3>"
        f"<p>{escape(body)}</p>"
        "</div>"
        for title, body in items
    )
    st.markdown(f'<div class="card-grid">{cards}</div>', unsafe_allow_html=True)


def render_signal_chain(nodes: list[tuple[str, str]]) -> None:
    pieces = []
    for index, (tag, text) in enumerate(nodes):
        if index:
            pieces.append('<div class="chain-arrow">-></div>')
        pieces.append(
            f'<div class="chain-node">'
            f"<strong>{escape(tag)}</strong>"
            f"<span>{escape(text)}</span>"
            "</div>"
        )
    st.markdown(f'<div class="chain">{"".join(pieces)}</div>', unsafe_allow_html=True)


def render_svg_panel(path: Path, title: str, caption: str, height: int = 760) -> None:
    svg = clean_svg(path)
    markup = (
        '<div class="diagram-shell">'
        '<div class="diagram-head">'
        f'<div class="diagram-title">{escape(title)}</div>'
        f'<div class="diagram-caption">{escape(caption)}</div>'
        "</div>"
        f'<div class="diagram-canvas">{svg}</div>'
        "</div>"
    )
    if hasattr(st, "html"):
        st.html(markup)
    else:
        components.html(markup, height=height, scrolling=True)


def file_data(path: Path):
    if path.suffix.lower() == ".svg":
        return path.read_text(encoding="utf-8")
    return path.read_bytes()


def download_asset_button(label: str, path: Path, mime: str) -> None:
    st.download_button(label, file_data(path), file_name=path.name, mime=mime)


def show_data_table(title: str, rows: list[dict[str, str]], height: int | None = None) -> None:
    st.markdown(f"### {title}")
    dataframe_options = {"width": "stretch", "hide_index": True}
    if height is not None:
        dataframe_options["height"] = height
    st.dataframe(rows, **dataframe_options)


def sidebar() -> str:
    query_section = st.query_params.get("section", SECTIONS[0])
    if query_section not in SECTIONS:
        query_section = SECTIONS[0]
    links = "".join(
        f'<a class="{"active" if section == query_section else ""}" href="?section={quote(section)}">'
        f'<span class="dot"></span><span>{escape(section)}</span></a>'
        for section in SECTIONS
    )
    st.markdown(
        f"""
        <aside class="app-sidebar">
            <div class="sidebar-brand">
                <div class="project">10 KBD MTU<br>Light Ends Control</div>
                <div class="sub">Investor-ready P&amp;ID handoff package</div>
            </div>
            <nav class="app-nav" aria-label="Sections">{links}</nav>
            <div class="sidebar-status">
                <div class="status-row"><span>Revision</span><span>Final visual draft</span></div>
                <div class="status-row"><span>Basis</span><span>Control philosophy</span></div>
                <div class="status-row"><span>Scope</span><span>Communication + handoff</span></div>
                <div class="status-row"><span>Status</span><span>Not IFC</span></div>
            </div>
            <div class="mini-disclaimer">{escape(DISCLAIMER)}</div>
        </aside>
        """,
        unsafe_allow_html=True,
    )
    return query_section


def show_global_disclaimer() -> None:
    st.markdown(
        f'<div class="notice"><strong>Document status:</strong> {escape(DISCLAIMER)}</div>',
        unsafe_allow_html=True,
    )


def page_executive_overview() -> None:
    st.markdown(
        """
        <div class="hero">
            <div class="hero-grid">
                <div>
                    <div class="eyebrow">Final visual control package</div>
                    <h1>10 KBD Modular Topping Unit — Overhead Light Ends Control Scheme</h1>
                    <p>
                        The unit balances overhead light ends between fuel gas demand and recoverable LPG.
                        The control strategy treats the fuel gas header as the pressure balance point and
                        uses condenser outlet temperature as the manipulated process target.
                    </p>
                </div>
                <div class="hero-panel">
                    <h3>Plain-language control story</h3>
                    <div class="hero-bullet">PIC-500 maintains fuel gas header pressure.</div>
                    <div class="hero-bullet">TIC-101 controls condenser outlet temperature through TCV-101.</div>
                    <div class="hero-bullet">PIC-501 and PIC-502 override the cascade for high/low pressure protection.</div>
                    <div class="hero-bullet">AIC-501 is optional fuel quality / Wobbe / LHV trim.</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    show_global_disclaimer()

    render_metric_cards(
        [
            (str(len(EQUIPMENT)), "Equipment tags in package"),
            (str(len(INSTRUMENTS)), "Instrument and control tags"),
            (str(len(STREAMS)), "Process and utility streams"),
            (str(len(CONTROL_LOOP_MATRIX)), "Control logic cases"),
        ]
    )

    section_header(
        "Executive Overview",
        "What this package communicates",
        "A compact technical dashboard for reviewing the overhead light ends balance, cascade pressure/temperature control, override protection, and remaining engineering closeout items.",
    )

    render_cards(
        [
            (
                "System intent",
                "Balance fuel gas and LPG recovery",
                "Condenser duty shifts light ends between vapor fuel gas and recovered LPG liquid as demand and crude richness change.",
            ),
            (
                "Master objective",
                "Hold fuel gas header pressure",
                "PIC-500 monitors PT-500 and moves TIC-101's remote setpoint to stabilize the fired heater and generator fuel supply.",
            ),
            (
                "Manipulated variable",
                "Condenser outlet temperature",
                "TIC-101 drives TCV-101 to change cooling-medium flow and therefore the vapor/liquid split across E-101 and V-103.",
            ),
            (
                "Protection layer",
                "Override selector / limiter",
                "PIC-501 and PIC-502 take priority when header pressure leaves the allowable operating band.",
            ),
        ]
    )

    section_header(
        "At a Glance",
        "Control concept summary",
        "The design is a cascade with pressure master, temperature slave, pressure overrides, and optional fuel-quality trim.",
    )
    render_signal_chain(CONTROL_SIGNALS)

    st.markdown(
        """
        <div class="split-panel">
            <div class="panel">
                <h3>Operating premise</h3>
                <p>
                    When fuel gas header pressure drops, the condenser target is allowed to run warmer so more light
                    ends remain in the vapor fuel phase. When header pressure rises, the condenser target is driven
                    cooler so more material is recovered as LPG liquid.
                </p>
            </div>
            <div class="panel">
                <h3>Review status</h3>
                <p>
                    Suitable for stakeholder review and controls discussion. Not suitable for IFC release until the
                    missing design basis, line data, relief design, valve action, and instrument ranges are completed.
                </p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def page_process_flow() -> None:
    section_header(
        "Process Flow",
        "Overhead light ends disposition",
        "The process flow view shows how tower overhead material moves through the condenser and separator before being split between fuel gas consumers and recovered LPG.",
    )
    render_svg_panel(
        PROCESS_SVG,
        "Process overview diagram",
        "T-101 overhead, E-101 condenser, V-103 separator, fuel gas header, fired heater, generator, LPG recovery, and no-condensables.",
    )

    render_cards(PROCESS_NODES)

    section_header(
        "Stream / Service List",
        "Routed streams represented in the visual package",
        "These are functional streams for a presentation-grade P&ID handoff. Final line numbers and process data are still required.",
    )
    show_data_table("Stream / service list", STREAMS)


def page_control_architecture() -> None:
    section_header(
        "Control Architecture",
        "Cascade, overrides, and optional quality trim",
        "The architecture ties fuel gas header pressure to condenser outlet temperature through a master/slave cascade, with pressure overrides and analyzer trim as supervisory functions.",
    )
    render_svg_panel(
        CONTROL_SVG,
        "Cascade and override architecture",
        "PT-500 -> PIC-500 -> TIC-101 -> TCV-101, with TT-101 feedback, AIC-501 trim, PIC-501/PIC-502 overrides, and selector/limiter logic.",
    )

    section_header(
        "Signal Path",
        "Primary cascade path",
        "Normal operation uses header pressure as the master objective and condenser outlet temperature as the slave control objective.",
    )
    render_signal_chain(CONTROL_SIGNALS)

    render_cards(
        [
            (
                "TT-101",
                "Temperature feedback",
                "Measures E-101 outlet temperature and closes the slave loop back to TIC-101.",
            ),
            (
                "AIC-501",
                "Optional Wobbe/LHV trim",
                "Provides fuel-quality trim or supervisory correction when composition stability is required.",
            ),
            (
                "PIC-501",
                "High-pressure override",
                "Forces maximum condensation when fuel gas header pressure exceeds the selected high-pressure limit.",
            ),
            (
                "PIC-502",
                "Low-pressure override",
                "Forces minimum condensation when header pressure approaches the fired-heater/generator stability margin.",
            ),
            (
                "Selector",
                "Override selector / limiter",
                "Selects the controlling demand among normal cascade output and high/low pressure override constraints.",
            ),
        ]
    )


def page_operating_logic() -> None:
    section_header(
        "Operating Logic",
        "How the cascade behaves under changing crude and load conditions",
        "The operating logic converts fuel gas pressure error into a condenser outlet temperature target while protecting against high and low header pressure excursions.",
    )

    render_mode_cards(
        [
            (
                "Normal mode",
                "PIC-500 watches fuel gas header pressure and adjusts TIC-101's remote setpoint. TIC-101 then drives TCV-101 to change cooling duty.",
            ),
            (
                "Lean crude or high fuel demand",
                "Header pressure drops. The condenser outlet temperature target increases, reducing condensation and keeping more light ends in vapor fuel service.",
            ),
            (
                "Rich crude or low fuel demand",
                "Header pressure rises. The condenser outlet temperature target decreases, increasing LPG recovery and reducing fuel header pressure.",
            ),
            (
                "High-pressure override",
                "PIC-501 takes priority and forces maximum condensation to reduce header pressure and avoid routine pressure buildup.",
            ),
            (
                "Low-pressure override",
                "PIC-502 takes priority and forces minimum condensation to preserve burner and generator fuel stability.",
            ),
            (
                "Fuel-quality trim",
                "AIC-501 can trim the objective when fuel quality, Wobbe index, or LHV stability becomes the tighter operating constraint.",
            ),
        ]
    )

    section_header(
        "Control Loop Matrix",
        "Operating cases and controller action",
        "Use this matrix as the handoff basis for controls review, alarm/trip definition, and tuning discussion.",
    )
    show_data_table("Control loop matrix", CONTROL_LOOP_MATRIX)


def page_instrument_index() -> None:
    section_header(
        "Instrument Index",
        "Tags, equipment, and functional scope",
        "The tables below provide the control package basis for process, instrument, controls, and mechanical review.",
    )
    render_cards(
        [
            ("Equipment", "Equipment list", "Major process equipment and fuel-gas users represented in the package."),
            ("Instruments", "Instrument index", "Control and transmitter tags, including each tag's Final data needed."),
            ("Streams", "Stream / service list", "Functional process and utility streams used by the handoff diagrams."),
        ]
    )
    show_data_table("Equipment list", EQUIPMENT)
    show_data_table("Instrument index", INSTRUMENTS, height=330)
    show_data_table("Stream / service list", STREAMS, height=330)


def page_engineering_handoff() -> None:
    section_header(
        "Engineering Handoff",
        "Final handoff summary and closeout checklist",
        "This section reads as the deliverable summary for stakeholder communication and engineering review.",
    )

    st.markdown(
        f"""
        <div class="summary-box">
            <h3>Final Handoff Summary</h3>
            <p>
                This package defines a presentation-grade overhead light ends control scheme for a 10 KBD modular
                topping unit. The core control intent is to stabilize the fuel gas header while maximizing recoverable
                LPG when surplus light ends are available.
            </p>
            <p>
                PIC-500 acts as the fuel gas header pressure master and sends a remote setpoint to TIC-101. TIC-101
                controls E-101 condenser outlet temperature through TCV-101. TT-101 closes the temperature loop.
                PIC-501 and PIC-502 provide high-pressure and low-pressure override protection through selector/limiter
                logic. AIC-501 is retained as an optional Wobbe/LHV fuel-quality trim layer.
            </p>
            <p>
                The package is ready for executive review, control philosophy alignment, and early engineering handoff.
                It is not a construction-issued P&amp;ID until the missing design basis and discipline review items below
                are completed.
            </p>
            <p><strong>{escape(DISCLAIMER)}</strong></p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.download_button(
        "Download generated Markdown handoff summary",
        SUMMARY_MARKDOWN.encode("utf-8"),
        file_name="MTU_final_handoff_summary.md",
        mime="text/markdown",
    )

    section_header(
        "Missing Engineering Data Checklist",
        "Items required before IFC issue",
        "These are the specific gaps that prevent this presentation package from being used as a construction-issued P&ID.",
    )
    show_data_table("Missing engineering data checklist", CHECKLIST)


def page_downloads() -> None:
    section_header(
        "Downloads",
        "Local exports for review and handoff",
        "Download the diagrams, tables, and generated Markdown summary directly from this local Streamlit package.",
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="download-group"><h3>Diagram assets</h3></div>', unsafe_allow_html=True)
        for label, path, mime in DOWNLOAD_ASSETS:
            download_asset_button(label, path, mime)
    with col2:
        st.markdown('<div class="download-group"><h3>Generated handoff</h3></div>', unsafe_allow_html=True)
        st.download_button(
            "Generated Markdown summary",
            SUMMARY_MARKDOWN.encode("utf-8"),
            file_name="MTU_final_handoff_summary.md",
            mime="text/markdown",
        )
        st.download_button(
            "Equipment list CSV",
            csv_bytes(EQUIPMENT),
            file_name="equipment_list.csv",
            mime="text/csv",
        )
        st.download_button(
            "Instrument index CSV",
            csv_bytes(INSTRUMENTS),
            file_name="instrument_index.csv",
            mime="text/csv",
        )
        st.download_button(
            "Stream / service list CSV",
            csv_bytes(STREAMS),
            file_name="stream_list.csv",
            mime="text/csv",
        )
        st.download_button(
            "Control loop matrix CSV",
            csv_bytes(CONTROL_LOOP_MATRIX),
            file_name="control_loop_matrix.csv",
            mime="text/csv",
        )
        st.download_button(
            "Missing engineering data checklist CSV",
            csv_bytes(CHECKLIST),
            file_name="engineering_gap_checklist.csv",
            mime="text/csv",
        )

    section_header(
        "Package Contents",
        "Files retained in the local deliverable",
        "The app uses only local project files. No external APIs or remote assets are required.",
    )
    render_cards(
        [
            ("App", "streamlit_app.py", "Final Streamlit dashboard and generated Markdown handoff logic."),
            ("Assets", "assets/*.svg and assets/*.png", "Process overview and control architecture diagrams in SVG and PNG form."),
            ("Tables", "exports/*.csv", "Static CSV exports retained with the package for offline handoff."),
            ("Readme", "README_WINDOWS.md", "Exact Windows run instructions for the local Streamlit package."),
        ]
    )


selected_section = sidebar()

if selected_section == "Executive Overview":
    page_executive_overview()
elif selected_section == "Process Flow":
    page_process_flow()
elif selected_section == "Control Architecture":
    page_control_architecture()
elif selected_section == "Operating Logic":
    page_operating_logic()
elif selected_section == "Instrument Index":
    page_instrument_index()
elif selected_section == "Engineering Handoff":
    page_engineering_handoff()
elif selected_section == "Downloads":
    page_downloads()

st.markdown(
    f'<div class="footer-disclaimer">{escape(DISCLAIMER)}</div>',
    unsafe_allow_html=True,
)
