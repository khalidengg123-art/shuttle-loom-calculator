import math
from datetime import datetime
import pandas as pd
import streamlit as st
from supabase import Client, create_client

st.set_page_config(
    page_title="Powerloom Production & Merchant Hisab",
    page_icon="🧵",
    layout="wide",
)

# ------------------------------------------------------------------------------
# SUPABASE CONNECTION (SAFE FALLBACK IF SECRETS NOT SET)
# ------------------------------------------------------------------------------
@st.cache_resource
def init_supabase() -> Client | None:
    try:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
        return create_client(url, key)
    except Exception:
        return None


supabase = init_supabase()

# ------------------------------------------------------------------------------
# DEFAULT SESSION STATE VALUES
# ------------------------------------------------------------------------------
DEFAULTS = {
    "nav_mode": "🧮 1. Program & Yarn Calculator",
    "business_model": "Job-Work (Merchant / Marwadi Mal)",
    "unit_system": "Indian (Meters & Kg)",
    "order_mode": "Ready Beams Supplied (Tayar Beam)",
    "beam_measure_type": "Net Yarn Weight per Beam (Kg — Sized Tana Weight)",
    "warp_system": "Ne (Cotton)",
    "warp_count": 27.0,
    "weft_system": "Ne (Cotton)",
    "weft_count": 60.0,
    "epi": 28.0,
    "ppi": 28.0,
    "finished_width_in": 29.0,
    "num_beams": 20,
    "beam_length_in": 5000.0,
    "sized_kg_per_beam_in": 110.0,
    "target_order_len_in": 50000.0,
    "ends_per_dent": 2,
    "selvedge_ends": 36,
    "warp_crimp": 6.0,
    "weft_crimp": 6.0,
    "sizing_pct": 10.0,
    "wastage_pct": 3.0,
    "num_looms": 20,
    "rpm": 180.0,
    "eff_pct": 85.0,
    "hrs_per_shift": 8.0,
    "shifts_per_day": 2,
    "gaiting_hrs": 4.0,
    "currency": "₹",
    "daily_expense_per_loom": 520.0,
    "billing_basis": "Rate per Pick (Merchant → Loom Owner)",
    "pick_rate": 0.20,
    "meter_rate": 5.60,
    "warp_yarn_rate": 240.0,
    "weft_yarn_rate": 260.0,
    "sizing_rate_per_kg": 35.0,
    "bag_wt_kg": 60.0,
    "beams_received_input": 20,
    "bags_received_input": 14.0,
    "meters_delivered_input": 93370.1,
}

for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v
# ------------------------------------------------------------------------------
# HEADER & TOP NAVIGATION
# ------------------------------------------------------------------------------
st.title("🧵 Powerloom Production & Merchant Hisab")
st.caption(
    "Bhiwandi / Malegaon Loom Calculator — Tana (Warp), Bana (60kg Bags), GSM & Majduri Billing"
)

if "calc_flash" in st.session_state:
    st.success(st.session_state.pop("calc_flash"))

nav_mode = st.radio(
    "Select Section:",
    [
        "🧮 1. Program & Yarn Calculator",
        "📦 2. Merchant / Marwadi Hisab (Beams & 60kg Bags)",
        "💾 3. Saved Lots (Cloud DB)",
    ],
    horizontal=True,
    key="nav_mode",
)

# ------------------------------------------------------------------------------
# INPUT PARAMETERS (SHARED ACROSS ALL MODES)
# ------------------------------------------------------------------------------
st.radio(
    "Kaam Ka Type (Business Model)",
    [
        "Job-Work (Merchant / Marwadi Mal)",
        "Own-Account (Khud Ka Mal & Grey Sale)",
    ],
    horizontal=True,
    key="business_model",
)

top_c1, top_c2 = st.columns(2)
with top_c1:
    st.selectbox(
        "Measurement Units",
        ["Indian (Meters & Kg)", "Imperial (Yards & Lbs)"],
        key="unit_system",
    )
with top_c2:
    st.selectbox(
        "Program Basis",
        [
            "Ready Beams Supplied (Tayar Beam)",
            "Target Kapda Order (Meter/Yard se Beam Nikalo)",
        ],
        key="order_mode",
    )

is_indian = st.session_state["unit_system"].startswith("Indian")
len_unit_lbl = "Meters" if is_indian else "Yards"
wt_unit_lbl = "kg" if is_indian else "lbs"

with st.expander("1. Fabric & Beam Details (Kapda & Beam)", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        st.selectbox(
            "Tana (Warp) Yarn System",
            ["Ne (Cotton)", "Denier (Polyester/Filament)", "Tex"],
            key="warp_system",
        )
        st.number_input(
            f"Tana (Warp) Count ({st.session_state['warp_system'].split()[0]})",
            min_value=1.0,
            step=1.0,
            key="warp_count",
        )
        st.number_input(
            "EPI (Reed / Taar per Inch)", min_value=4.0, step=1.0, key="epi"
        )
        st.number_input(
            "Finished Width / Panna (inches)",
            min_value=10.0,
            step=1.0,
            key="finished_width_in",
        )
    with c2:
        st.selectbox(
            "Bana (Weft) Yarn System",
            ["Ne (Cotton)", "Denier (Polyester/Filament)", "Tex"],
            key="weft_system",
        )
        st.number_input(
            f"Bana (Weft) Count ({st.session_state['weft_system'].split()[0]})",
            min_value=1.0,
            step=1.0,
            key="weft_count",
        )
        st.number_input(
            "PPI (Pick per Inch)", min_value=4.0, step=1.0, key="ppi"
        )
        if st.session_state["order_mode"].startswith("Ready Beams"):
            st.number_input(
                "No. of Beams Supplied (Kitne Beam Aaye)",
                min_value=1,
                step=1,
                key="num_beams",
            )
        else:
            st.number_input(
                f"Target Kapda Order ({len_unit_lbl})",
                min_value=100.0,
                step=500.0,
                key="target_order_len_in",
            )

    if st.session_state["order_mode"].startswith("Ready Beams"):
        st.radio(
            "Beam Measurement Available (Beam Ka Map):",
            [
                f"Length per Beam ({len_unit_lbl})",
                f"Net Yarn Weight per Beam ({wt_unit_lbl.title()} — Sized Tana Weight)",
            ],
            horizontal=True,
            key="beam_measure_type",
        )
        if st.session_state["beam_measure_type"].startswith("Length"):
            st.number_input(
                f"Length per Beam ({len_unit_lbl})",
                min_value=50.0,
                step=100.0,
                key="beam_length_in",
            )
        else:
            st.number_input(
                f"Net Sized Tana Weight per Beam ({wt_unit_lbl} — excl. empty pipe weight)",
                min_value=5.0,
                step=1.0,
                key="sized_kg_per_beam_in",
            )
    else:
        st.number_input(
            f"Standard Length per Beam ({len_unit_lbl})",
            min_value=50.0,
            step=100.0,
            key="beam_length_in",
        )

with st.expander(
    "2. Loom Setting & Allowances (Fani, Kinari, Sikudan, Kaanji)",
    expanded=True,
):
    c1, c2 = st.columns(2)
    with c1:
        st.number_input(
            "Ends Per Dent (Fani Bharai)",
            min_value=1,
            max_value=8,
            step=1,
            key="ends_per_dent",
        )
        st.number_input(
            "Tana Crimp / Sikudan (%)",
            min_value=0.0,
            max_value=30.0,
            step=0.5,
            key="warp_crimp",
        )
        st.number_input(
            "Sizing / Kaanji Pickup (%)",
            min_value=0.0,
            max_value=30.0,
            step=0.5,
            key="sizing_pct",
        )
    with c2:
        st.number_input(
            "Selvedge Ends / Kinari Taar",
            min_value=0,
            step=2,
            key="selvedge_ends",
        )
        st.number_input(
            "Bana Crimp / Sikudan (%)",
            min_value=0.0,
            max_value=30.0,
            step=0.5,
            key="weft_crimp",
        )
        st.number_input(
            "Loom Wastage / Chindi (%)",
            min_value=0.0,
            max_value=20.0,
            step=0.5,
            key="wastage_pct",
        )

with st.expander(
    "3. Loom Shed & Time (Karkhana & Shift)", expanded=True
):
    c1, c2 = st.columns(2)
    with c1:
        st.number_input(
            "Chalu Looms (Active Looms)", min_value=1, step=1, key="num_looms"
        )
        st.number_input(
            "Loom Efficiency (%)",
            min_value=10.0,
            max_value=100.0,
            step=1.0,
            key="eff_pct",
        )
        st.number_input(
            "Shifts per Day",
            min_value=1.0,
            max_value=3.0,
            step=1.0,
            key="shifts_per_day",
        )
    with c2:
        st.number_input(
            "Loom Speed (RPM)", min_value=50.0, step=5.0, key="rpm"
        )
        st.number_input(
            "Hours per Shift",
            min_value=1.0,
            max_value=12.0,
            step=1.0,
            key="hrs_per_shift",
        )
        st.number_input(
            "Beam Gaanth / Knotting Hrs per Beam",
            min_value=0.0,
            step=0.5,
            key="gaiting_hrs",
        )

with st.expander(
    "4. Majduri / Billing & Kharcha Details (Merchant → Loom Owner)",
    expanded=True,
):
    st.caption(
        "Note: Below Majduri rate is what the Merchant/Marwadi pays the Loom Owner "
        "(for worker pagaar, use the Pagaar app)."
    )
    c1, c2 = st.columns(2)
    with c1:
        st.selectbox("Currency", ["₹", "$", "AED"], key="currency")
        if st.session_state["business_model"].startswith("Job-Work"):
            st.selectbox(
                "Merchant Majduri Rate Basis",
                [
                    "Rate per Pick (Merchant → Loom Owner)",
                    f"Flat Rate per {len_unit_lbl[:-1]} (Merchant → Loom Owner)",
                ],
                key="billing_basis",
            )
        else:
            st.number_input(
                f"Tana Yarn Rate ({st.session_state['currency']}/{wt_unit_lbl})",
                min_value=0.0,
                step=5.0,
                key="warp_yarn_rate",
            )
            st.number_input(
                f"Sizing / Kaanji Rate ({st.session_state['currency']}/{wt_unit_lbl})",
                min_value=0.0,
                step=1.0,
                key="sizing_rate_per_kg",
            )
    with c2:
        st.number_input(
            f"Daily Karkhana Kharcha / Loom ({st.session_state['currency']} Bijli + Staff)",
            min_value=0.0,
            step=10.0,
            key="daily_expense_per_loom",
        )
        if st.session_state["business_model"].startswith("Job-Work"):
            if st.session_state["billing_basis"].startswith("Rate per Pick"):
                st.number_input(
                    f"Merchant Majduri Rate per Pick ({st.session_state['currency']}/pick)",
                    min_value=0.0,
                    step=0.01,
                    format="%.3f",
                    key="pick_rate",
                )
            else:
                st.number_input(
                    f"Merchant Majduri Rate per {len_unit_lbl[:-1]} ({st.session_state['currency']})",
                    min_value=0.0,
                    step=0.10,
                    key="meter_rate",
                )
        else:
            st.number_input(
                f"Bana Yarn Rate ({st.session_state['currency']}/{wt_unit_lbl})",
                min_value=0.0,
                step=5.0,
                key="weft_yarn_rate",
            )
            st.number_input(
                f"Grey Kapda Sale Rate ({st.session_state['currency']}/{len_unit_lbl[:-1]})",
                min_value=0.0,
                step=0.25,
                key="meter_rate",
            )
# ------------------------------------------------------------------------------
# CORE TEXTILE & COSTING CALCULATIONS
# ------------------------------------------------------------------------------
M_TO_YDS = 1.0936133
KG_TO_LBS = 2.2046226

warp_sys = st.session_state["warp_system"]
weft_sys = st.session_state["weft_system"]
warp_cnt = float(st.session_state["warp_count"])
weft_cnt = float(st.session_state["weft_count"])
epi = float(st.session_state["epi"])
ppi = float(st.session_state["ppi"])
finished_width_in = float(st.session_state["finished_width_in"])
ends_per_dent = int(st.session_state["ends_per_dent"])
selvedge_ends = int(st.session_state["selvedge_ends"])
warp_crimp = float(st.session_state["warp_crimp"])
weft_crimp = float(st.session_state["weft_crimp"])
sizing_pct = float(st.session_state["sizing_pct"])
wastage_pct = float(st.session_state["wastage_pct"])


def count_to_tex(sys_name: str, val: float) -> float:
    if sys_name.startswith("Ne"):
        return 590.5 / val
    elif sys_name.startswith("Denier"):
        return val / 9.0
    return val


def count_to_ne(sys_name: str, val: float) -> float:
    if sys_name.startswith("Ne"):
        return val
    tex = count_to_tex(sys_name, val)
    return 590.5 / tex


warp_tex = count_to_tex(warp_sys, warp_cnt)
weft_tex = count_to_tex(weft_sys, weft_cnt)
warp_ne_eq = count_to_ne(warp_sys, warp_cnt)
weft_ne_eq = count_to_ne(weft_sys, weft_cnt)

# 1. Fani (Reed) & Ends
reed_width_in = finished_width_in * (1.0 + weft_crimp / 100.0)
body_warp_ends = math.ceil(finished_width_in * epi)
total_warp_ends = body_warp_ends + selvedge_ends
reed_count_dpi = epi / ends_per_dent
fani_count_stockport = reed_count_dpi * 2.0

# 2. Beam & Kapda Length Resolution
warp_takeup_factor = 1.0 + warp_crimp / 100.0
wastage_factor = 1.0 + wastage_pct / 100.0
sizing_factor = 1.0 + sizing_pct / 100.0

if st.session_state["order_mode"].startswith("Ready Beams"):
    beam_count_used = int(st.session_state["num_beams"])
    if st.session_state["beam_measure_type"].startswith("Length"):
        val_in = float(st.session_state["beam_length_in"])
        beam_meters_each = val_in if is_indian else (val_in / M_TO_YDS)
        warp_beam_meters = beam_meters_each * beam_count_used
        order_length_meters = warp_beam_meters / (
            warp_takeup_factor * wastage_factor
        )
        raw_warp_kg = (
            total_warp_ends * warp_beam_meters * warp_tex
        ) / 1_000_000.0
        sized_warp_kg = raw_warp_kg * sizing_factor
        sized_kg_per_beam = sized_warp_kg / beam_count_used
    else:
        wt_in = float(st.session_state["sized_kg_per_beam_in"])
        sized_kg_per_beam = wt_in if is_indian else (wt_in / KG_TO_LBS)
        sized_warp_kg = sized_kg_per_beam * beam_count_used
        raw_warp_kg = sized_warp_kg / sizing_factor
        warp_beam_meters = (raw_warp_kg * 1_000_000.0) / (
            total_warp_ends * warp_tex
        )
        beam_meters_each = warp_beam_meters / beam_count_used
        order_length_meters = warp_beam_meters / (
            warp_takeup_factor * wastage_factor
        )
else:
    target_in = float(st.session_state["target_order_len_in"])
    order_length_meters = target_in if is_indian else (target_in / M_TO_YDS)
    b_in = float(st.session_state["beam_length_in"])
    beam_meters_each = b_in if is_indian else (b_in / M_TO_YDS)
    warp_beam_meters = (
        order_length_meters * warp_takeup_factor * wastage_factor
    )
    beam_count_used = max(1, math.ceil(warp_beam_meters / beam_meters_each))
    raw_warp_kg = (
        total_warp_ends * warp_beam_meters * warp_tex
    ) / 1_000_000.0
    sized_warp_kg = raw_warp_kg * sizing_factor
    sized_kg_per_beam = sized_warp_kg / beam_count_used

order_length_yds = order_length_meters * M_TO_YDS
warp_beam_yds = warp_beam_meters * M_TO_YDS
beam_yds_each = beam_meters_each * M_TO_YDS

# 3. Bana (Weft) Weight & 60kg Bags
weft_meters_needed = (
    order_length_meters
    * (ppi * 39.3700787)
    * (reed_width_in * 0.0254)
    * wastage_factor
)
weft_kg = (weft_meters_needed * weft_tex) / 1_000_000.0

raw_warp_lbs = raw_warp_kg * KG_TO_LBS
sized_warp_lbs = sized_warp_kg * KG_TO_LBS
weft_lbs = weft_kg * KG_TO_LBS
total_yarn_kg = raw_warp_kg + weft_kg
total_yarn_lbs = total_yarn_kg * KG_TO_LBS

bag_wt_kg = float(st.session_state["bag_wt_kg"])
total_weft_bags_exact = weft_kg / bag_wt_kg
total_weft_bags_ceil = math.ceil(total_weft_bags_exact)
meters_per_weft_bag = (
    order_length_meters / total_weft_bags_exact
    if total_weft_bags_exact > 0
    else 0.0
)

# 4. GSM (Standard & Local 25.6 — Pure Yarn vs Complete Kora Taka with Kaanji + Kinari)
# Standard Technical Formula
warp_gsm_std = (epi * 39.3700787 * warp_tex * warp_takeup_factor) / 1000.0
weft_gsm_std = (
    ppi * 39.3700787 * weft_tex * (1.0 + weft_crimp / 100.0)
) / 1000.0
standard_gsm = warp_gsm_std + weft_gsm_std

# Complete Kora Taka GSM (Standard + Kaanji + Selvedge/Kinari)
effective_epi_with_kinari = total_warp_ends / finished_width_in
warp_gsm_std_kora = (
    (effective_epi_with_kinari * 39.3700787 * warp_tex * warp_takeup_factor)
    / 1000.0
) * sizing_factor
kora_taka_gsm_std = warp_gsm_std_kora + weft_gsm_std

# Local Market Formula (25.6 Constant)
local_market_gsm = (
    (epi / warp_ne_eq) * (1.0 + warp_crimp / 100.0)
    + (ppi / weft_ne_eq) * (1.0 + weft_crimp / 100.0)
) * 25.6
kora_taka_gsm_local = (
    (effective_epi_with_kinari / warp_ne_eq)
    * (1.0 + warp_crimp / 100.0)
    * sizing_factor
    + (ppi / weft_ne_eq) * (1.0 + weft_crimp / 100.0)
) * 25.6

# Cover Factor (Kapda Ghansav / Thasai)
warp_cf = epi / math.sqrt(warp_ne_eq)
weft_cf = ppi / math.sqrt(weft_ne_eq)
cloth_cf = warp_cf + weft_cf - (warp_cf * weft_cf) / 28.0
if cloth_cf < 18.0:
    cf_status = "Loose / Open Weave (Halka / Jaali Kapda)"
elif cloth_cf <= 24.0:
    cf_status = "Standard Medium Packing (Barabar Ghansav)"
else:
    cf_status = "Tight / Heavy Packing (Ghatt / Tight Kapda)"

# 5. Loom Shed Production & Delivery Time
num_looms = int(st.session_state["num_looms"])
rpm = float(st.session_state["rpm"])
eff_pct = float(st.session_state["eff_pct"])
working_hrs_per_day = float(st.session_state["hrs_per_shift"]) * float(
    st.session_state["shifts_per_day"]
)
gaiting_hrs = float(st.session_state["gaiting_hrs"])

picks_per_day_1loom = rpm * 60.0 * working_hrs_per_day * (eff_pct / 100.0)
inches_per_day_1loom = picks_per_day_1loom / ppi
meters_per_day_1loom = inches_per_day_1loom * 0.0254
yds_per_day_1loom = meters_per_day_1loom * M_TO_YDS

shed_meters_per_day = meters_per_day_1loom * num_looms
shed_yds_per_day = yds_per_day_1loom * num_looms

weaving_days = (
    order_length_meters / shed_meters_per_day if shed_meters_per_day > 0 else 0.0
)
shed_gaiting_days = (
    (beam_count_used * gaiting_hrs) / (num_looms * working_hrs_per_day)
    if (num_looms * working_hrs_per_day) > 0
    else 0.0
)
total_delivery_days = weaving_days + shed_gaiting_days

# 6. Majduri Billing, Kharcha & Net Bachat
curr = st.session_state["currency"]
daily_expense_per_loom = float(st.session_state["daily_expense_per_loom"])
shed_daily_cost = daily_expense_per_loom * num_looms
total_operating_expense = shed_daily_cost * total_delivery_days

if st.session_state["business_model"].startswith("Job-Work"):
    raw_material_cost_order = 0.0
    sizing_cost_order = 0.0
    if st.session_state["billing_basis"].startswith("Rate per Pick"):
        pick_rate = float(st.session_state["pick_rate"])
        rate_per_meter = ppi * pick_rate
        billing_note = f"{ppi:g} PPI × {curr} {pick_rate:g}/pick"
    else:
        m_rate = float(st.session_state["meter_rate"])
        rate_per_meter = m_rate if is_indian else (m_rate * M_TO_YDS)
        billing_note = f"Flat {curr} {m_rate:g}/{len_unit_lbl[:-1].lower()}"
else:
    w_rate = float(st.session_state["warp_yarn_rate"])
    f_rate = float(st.session_state["weft_yarn_rate"])
    s_rate = float(st.session_state["sizing_rate_per_kg"])
    m_rate = float(st.session_state["meter_rate"])

    w_rate_kg = w_rate if is_indian else (w_rate * KG_TO_LBS)
    f_rate_kg = f_rate if is_indian else (f_rate * KG_TO_LBS)
    s_rate_kg = s_rate if is_indian else (s_rate * KG_TO_LBS)

    raw_material_cost_order = (raw_warp_kg * w_rate_kg) + (weft_kg * f_rate_kg)
    sizing_cost_order = raw_warp_kg * s_rate_kg
    rate_per_meter = m_rate if is_indian else (m_rate * M_TO_YDS)
    billing_note = f"Grey Sale @ {curr} {m_rate:g}/{len_unit_lbl[:-1].lower()}"

gross_revenue_order = order_length_meters * rate_per_meter
total_cost_order = (
    raw_material_cost_order + sizing_cost_order + total_operating_expense
)
net_profit_order = gross_revenue_order - total_cost_order
cost_per_meter_produced = (
    total_cost_order / order_length_meters if order_length_meters > 0 else 0.0
)

fabric_spec_header = (
    f"{warp_cnt:g}s {warp_sys.split()[0]} × "
    f"{weft_cnt:g}s {weft_sys.split()[0]} / {epi:g} × {ppi:g}"
)

# ==============================================================================
# MODE 1: PROGRAM & YARN CALCULATOR (8-CARD SUMMARY + 5-SECTION REPORT TABS)
# ==============================================================================
if nav_mode.startswith("🧮"):
    st.divider()
    st.subheader("📊 Quick Summary (Ek Nazar Mein)")

    # Strict unit formatting: never mix lbs/yards when Indian (Meters & Kg) is selected
    if is_indian:
        kapda_val = f"{order_length_meters:,.1f} m"
        kapda_sub = (
            f"{fani_count_stockport:.0f}s Fani ({reed_count_dpi:.1f} DPI) | "
            f"{sized_kg_per_beam:.1f} kg/beam ({beam_count_used} beams)"
        )
        weft_sub = f"{weft_kg:,.2f} kg Bana @ {bag_wt_kg:g} kg/bag"
        warp_val = f"{raw_warp_kg:,.2f} kg"
        warp_sub = f"With {sizing_pct:g}% Kaanji: {sized_warp_kg:,.2f} kg"
        tot_yarn_val = f"{total_yarn_kg:,.2f} kg"
        tot_yarn_sub = f"Tana {raw_warp_kg:,.1f} + Bana {weft_kg:,.1f} kg"
        rate_disp = f"{curr} {rate_per_meter:,.2f}/m"
    else:
        kapda_val = f"{order_length_yds:,.1f} yds"
        kapda_sub = (
            f"{reed_count_dpi:.1f} DPI ({fani_count_stockport:.0f}s Fani) | "
            f"{sized_kg_per_beam * KG_TO_LBS:.1f} lbs/beam ({beam_count_used} beams)"
        )
        weft_sub = f"{weft_lbs:,.2f} lbs Bana ({total_weft_bags_exact:.2f} bags)"
        warp_val = f"{raw_warp_lbs:,.2f} lbs"
        warp_sub = f"With {sizing_pct:g}% Kaanji: {sized_warp_lbs:,.2f} lbs"
        tot_yarn_val = f"{total_yarn_lbs:,.2f} lbs"
        tot_yarn_sub = f"Tana {raw_warp_lbs:,.1f} + Bana {weft_lbs:,.1f} lbs"
        rate_disp = f"{curr} {(rate_per_meter / M_TO_YDS):,.2f}/yd"

    # Row 1: 1. Kapda & Fani | 2. Weft (Bana) | 3. Warp (Tana) | 4. Total Yarn
    r1_c1, r1_c2, r1_c3, r1_c4 = st.columns(4)
    with r1_c1:
        st.metric(
            "1. Total Kora Kapda & Fani",
            kapda_val,
            kapda_sub,
            delta_color="off",
        )
    with r1_c2:
        st.metric(
            "2. Bana (Weft) Needed",
            f"{total_weft_bags_exact:.2f} Bags ({total_weft_bags_ceil} Bori)",
            weft_sub,
            delta_color="off",
        )
    with r1_c3:
        st.metric(
            "3. Tana (Warp) Raw Weight",
            warp_val,
            warp_sub,
            delta_color="off",
        )
    with r1_c4:
        st.metric(
            "4. Total Raw Yarn (Tana + Bana)",
            tot_yarn_val,
            tot_yarn_sub,
            delta_color="off",
        )

    # Row 2: 5. Standard GSM | 6. Local GSM | 7. Delivery Time | 8. Net Bachat
    r2_c1, r2_c2, r2_c3, r2_c4 = st.columns(4)
    with r2_c1:
        st.metric(
            "5. Standard GSM (Pure Yarn + Crimp)",
            f"{standard_gsm:.1f} g/m²",
            f"Kora Taka: {kora_taka_gsm_std:.1f} g/m² ({sizing_pct:g}% kaanji, {selvedge_ends} kinari)",
            delta_color="off",
        )
    with r2_c2:
        st.metric(
            "6. Local GSM 25.6 (Pure Yarn + Crimp)",
            f"{local_market_gsm:.1f} g/m²",
            f"Kora Taka: {kora_taka_gsm_local:.1f} g/m² ({sizing_pct:g}% kaanji, {selvedge_ends} kinari)",
            delta_color="off",
        )
    with r2_c3:
        st.metric(
            "7. Total Delivery Time",
            f"{total_delivery_days:.2f} Days",
            f"{num_looms} Looms @ {rpm:g} RPM ({eff_pct:g}% eff.)",
            delta_color="off",
        )
    with r2_c4:
        profit_title = (
            "8. Net Bachat (Merchant Majduri)"
            if st.session_state["business_model"].startswith("Job-Work")
            else "8. Net Profit (Own-Account)"
        )
        st.metric(
            profit_title,
            f"{curr} {net_profit_order:,.2f}",
            f"Total Bill: {curr} {gross_revenue_order:,.2f} ({rate_disp})",
            delta_color="normal" if net_profit_order >= 0 else "inverse",
        )

    # --------------------------------------------------------------------------
    # COMPLETE PRODUCTION & COSTING REPORT (WITH 5 SECTION TABS)
    # --------------------------------------------------------------------------
    loom_label = f"{num_looms} LOOM{'S' if num_looms > 1 else ''}"
    beam_word = "beam" if beam_count_used == 1 else "beams"

    if is_indian:
        order_vol_str = f"{order_length_meters:,.1f} meters"
        reed_str = (
            f"{fani_count_stockport:.0f}s Fani / {reed_count_dpi:.1f} DPI "
            f"({ends_per_dent} taar/dent)"
        )
        beam_str = (
            f"{warp_beam_meters:,.1f} meters ({beam_meters_each:,.1f} m/beam "
            f"| {sized_kg_per_beam:,.2f} kg/beam across {beam_count_used} {beam_word})"
        )
        warp_wt_str = f"{raw_warp_kg:,.2f} kg"
        sized_wt_str = f"{sized_warp_kg:,.2f} kg (@ {sizing_pct:g}% kaanji)"
        weft_wt_str = (
            f"{weft_kg:,.2f} kg ({total_weft_bags_exact:.2f} bags of "
            f"{bag_wt_kg:g} kg)"
        )
        bag_out_str = f"~{meters_per_weft_bag:,.1f} meters kapda per {bag_wt_kg:g} kg bag"
        tot_wt_str = f"{total_yarn_kg:,.2f} kg"
        out_1loom_str = f"{meters_per_day_1loom:.2f} m/day"
        out_shed_str = f"{shed_meters_per_day:.2f} m/day"
        unit_name = "Meter"
        rate_unit_val = rate_per_meter
        breakeven_unit_val = cost_per_meter_produced
    else:
        order_vol_str = f"{order_length_yds:,.1f} yards"
        reed_str = (
            f"{reed_count_dpi:.1f} DPI / {fani_count_stockport:.0f}s Fani "
            f"({ends_per_dent} taar/dent)"
        )
        beam_str = (
            f"{warp_beam_yds:,.1f} yards ({beam_yds_each:,.1f} yds/beam "
            f"| {sized_kg_per_beam * KG_TO_LBS:,.2f} lbs/beam across {beam_count_used} {beam_word})"
        )
        warp_wt_str = f"{raw_warp_lbs:,.2f} lbs"
        sized_wt_str = f"{sized_warp_lbs:,.2f} lbs (@ {sizing_pct:g}% kaanji)"
        weft_wt_str = (
            f"{weft_lbs:,.2f} lbs ({total_weft_bags_exact:.2f} bags of "
            f"{bag_wt_kg * KG_TO_LBS:,.1f} lbs)"
        )
        bag_out_str = (
            f"~{meters_per_weft_bag * M_TO_YDS:,.1f} yards kapda per "
            f"{bag_wt_kg * KG_TO_LBS:,.1f} lbs bag"
        )
        tot_wt_str = f"{total_yarn_lbs:,.2f} lbs"
        out_1loom_str = f"{yds_per_day_1loom:.2f} yds/day"
        out_shed_str = f"{shed_yds_per_day:.2f} yds/day"
        unit_name = "Yard"
        rate_unit_val = rate_per_meter / M_TO_YDS
        breakeven_unit_val = cost_per_meter_produced / M_TO_YDS

    sec1_txt = (
        "1. FANI (REED) & TANA BEAM SETTING\n"
        f"   • Fani / Reed Needed     : {reed_str}\n"
        f"   • Reed Panna (Spread)    : {reed_width_in:.2f} inches (incl. {weft_crimp:g}% bana sikudan)\n"
        f"   • Body Tana Ends         : {body_warp_ends:,} taar\n"
        f"   • Kinari (Selvedge) Ends : {selvedge_ends:,} taar\n"
        f"   • Total Tana Ends        : {total_warp_ends:,} taar ({body_warp_ends:,} body + {selvedge_ends:,} kinari)\n"
        f"   • Total Beam Spec        : {beam_str}"
    )

    sec2_txt = (
        "2. TANA (WARP) & BANA (WEFT 60KG BAG) REQUIREMENT\n"
        f"   • Raw Tana Weight        : {warp_wt_str}\n"
        f"   • Sized Tana (With Kaanji): {sized_wt_str}\n"
        f"   • Total Bana (Weft) Needed: {weft_wt_str}\n"
        f"   • 1 Bag Output           : {bag_out_str}\n"
        f"   • TOTAL RAW YARN (Tana+Bana): {tot_wt_str}"
    )

    sec3_txt = (
        "3. KAPDA QUALITY, GSM & GHANSAV (COVER FACTOR)\n"
        f"   • Standard Technical GSM      : {standard_gsm:.1f} g/m² (pure yarn + exact crimp)\n"
        f"   • Kora Taka GSM (Standard)    : {kora_taka_gsm_std:.1f} g/m² (with {sizing_pct:g}% kaanji & {selvedge_ends} kinari taar)\n"
        f"   • Local Market GSM (25.6)     : {local_market_gsm:.1f} g/m² (Bhiwandi/Malegaon pure yarn + crimp)\n"
        f"   • Kora Taka GSM (Local 25.6)  : {kora_taka_gsm_local:.1f} g/m² (with {sizing_pct:g}% kaanji & {selvedge_ends} kinari taar)\n"
        f"   • Kapda Ghansav / Cover Factor: K1 = {warp_cf:.2f} | K2 = {weft_cf:.2f} | Total = {cloth_cf:.2f} ({cf_status})"
    )

    sec4_txt = (
        f"4. LOOM PRODUCTION & DELIVERY TIME ({loom_label})\n"
        f"   • Speed & Efficiency     : {rpm:g} RPM @ {eff_pct:g}% ({working_hrs_per_day:g} hrs/day)\n"
        f"   • 1-Loom Daily Output    : {out_1loom_str}\n"
        f"   • Total Shed Daily Output: {out_shed_str}\n"
        f"   • Pure Weaving Days      : {weaving_days:.2f} days\n"
        f"   • Beam Gaanth / Knotting : {shed_gaiting_days:.2f} days ({beam_count_used} {beam_word} × {gaiting_hrs:g} hrs)\n"
        f"   • TOTAL DELIVERY TIME    : {total_delivery_days:.2f} days"
    )

    sec5_txt = (
        "5. MAJDURI BILLING & BACHAT (MERCHANT -> LOOM OWNER)\n"
        f"   • Business Model         : {st.session_state['business_model']}\n"
        f"   • Majduri Rate / {unit_name:<6}  : {curr} {rate_unit_val:,.2f} / {unit_name.lower()}  ({billing_note})\n"
        f"   • Gross Order Billing    : {curr} {gross_revenue_order:,.2f}\n"
        f"   • Yarn & Kaanji Cost     : {curr} {(raw_material_cost_order + sizing_cost_order):,.2f}\n"
        f"   • Karkhana Kharcha       : {curr} {total_operating_expense:,.2f} ({total_delivery_days:.2f} days @ {curr} {shed_daily_cost:,.2f}/day)\n"
        f"   • Break-Even Cost / {unit_name}: {curr} {breakeven_unit_val:,.2f} / {unit_name.lower()}\n"
        f"   • EST. NET BACHAT (PROFIT): {curr} {net_profit_order:,.2f}"
    )

    report = (
        "===========================================================================\n"
        f"     POWERLOOM PRODUCTION & COSTING REPORT - BHIWANDI / MALEGAON ({loom_label})\n"
        "===========================================================================\n"
        f"Mode & Units   : {st.session_state['order_mode']} | {st.session_state['unit_system']}\n"
        f"Quality Spec   : {fabric_spec_header} | Panna (Width): {finished_width_in:g}\"\n"
        f"Expected Kapda : {order_vol_str}\n"
        "---------------------------------------------------------------------------\n\n"
        f"{sec1_txt}\n\n"
        f"{sec2_txt}\n\n"
        f"{sec3_txt}\n\n"
        f"{sec4_txt}\n\n"
        f"{sec5_txt}\n"
        "===========================================================================\n"
    )

    st.divider()
    st.subheader("📄 Complete Production & Costing Report")

    rep_tabs = st.tabs(
        [
            "📋 Full Report (All 5 Sections)",
            "1️⃣ Fani & Beam",
            "2️⃣ Tana & Bana (60kg)",
            "3️⃣ GSM & Ghansav",
            "4️⃣ Loom Time",
            "5️⃣ Majduri & Bachat",
        ]
    )
    with rep_tabs[0]:
        st.code(report, language="text")
    with rep_tabs[1]:
        st.code(sec1_txt, language="text")
    with rep_tabs[2]:
        st.code(sec2_txt, language="text")
    with rep_tabs[3]:
        st.code(sec3_txt, language="text")
    with rep_tabs[4]:
        st.code(sec4_txt, language="text")
    with rep_tabs[5]:
        st.code(sec5_txt, language="text")

    csv_row = {
        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Quality_Spec": fabric_spec_header,
        "Panna_Inches": round(finished_width_in, 2),
        "Fani": round(fani_count_stockport, 1),
        "Kinari_Taar": selvedge_ends,
        "Total_Tana_Taar": total_warp_ends,
        "Beams": beam_count_used,
        "Meters_Per_Beam": round(beam_meters_each, 2),
        "Sized_Kg_Per_Beam": round(sized_kg_per_beam, 2),
        "Expected_Cloth_Meters": round(order_length_meters, 2),
        "Raw_Tana_Kg": round(raw_warp_kg, 2),
        "Sized_Tana_Kg": round(sized_warp_kg, 2),
        "Total_Bana_Kg": round(weft_kg, 2),
        "Bana_Bags_60kg": round(total_weft_bags_exact, 2),
        "Standard_GSM": round(standard_gsm, 2),
        "Kora_Taka_GSM_Std": round(kora_taka_gsm_std, 2),
        "Local_GSM_25_6": round(local_market_gsm, 2),
        "Kora_Taka_GSM_Local": round(kora_taka_gsm_local, 2),
        "Cover_Factor": round(cloth_cf, 2),
        "Delivery_Days": round(total_delivery_days, 2),
        "Gross_Billing": round(gross_revenue_order, 2),
        "Net_Bachat": round(net_profit_order, 2),
    }
    csv_bytes = pd.DataFrame([csv_row]).to_csv(index=False).encode("utf-8")

    dl1, dl2 = st.columns(2)
    with dl1:
        st.download_button(
            "📥 Download Report (.txt)",
            data=report,
            file_name="powerloom_costing_report.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with dl2:
        st.download_button(
            "📊 Download Excel / CSV (.csv)",
            data=csv_bytes,
            file_name="powerloom_costing_report.csv",
            mime="text/csv",
            use_container_width=True,
        )
# ==============================================================================
# MODE 2: MERCHANT / MARWADI HISAB (BEAMS & 60KG BAGS RECONCILIATION)
# ==============================================================================
elif nav_mode.startswith("📦"):
    st.divider()
    st.subheader("📦 Merchant / Marwadi Hisab (Beams & 60kg Bags)")
    st.caption(
        "Reconcile Beams & Bana Bags received from the Merchant against actual Kora Kapda delivered."
    )

    h_c1, h_c2, h_c3 = st.columns(3)
    with h_c1:
        st.number_input(
            "Beams Received from Merchant",
            min_value=1,
            step=1,
            key="beams_received_input",
        )
    with h_c2:
        st.number_input(
            f"Bana Bags Received ({bag_wt_kg:g} kg/bag)",
            min_value=0.0,
            step=0.5,
            key="bags_received_input",
        )
    with h_c3:
        st.number_input(
            f"Actual Kora Kapda Delivered ({len_unit_lbl})",
            min_value=0.0,
            step=100.0,
            key="meters_delivered_input",
        )

    beams_rec = int(st.session_state["beams_received_input"])
    bags_rec = float(st.session_state["bags_received_input"])
    deliv_in = float(st.session_state["meters_delivered_input"])
    deliv_meters = deliv_in if is_indian else (deliv_in / M_TO_YDS)
    deliv_yds = deliv_meters * M_TO_YDS

    # Expected Kapda from received beams
    exp_beam_meters = beams_rec * beam_meters_each
    exp_kapda_from_beams_m = exp_beam_meters / (
        warp_takeup_factor * wastage_factor
    )
    exp_kapda_from_beams_yds = exp_kapda_from_beams_m * M_TO_YDS
    beam_diff_m = deliv_meters - exp_kapda_from_beams_m

    # Bana (Weft) reconciliation for actual delivered kapda
    weft_needed_for_deliv_m = (
        deliv_meters
        * (ppi * 39.3700787)
        * (reed_width_in * 0.0254)
        * wastage_factor
    )
    weft_needed_for_deliv_kg = (weft_needed_for_deliv_m * weft_tex) / 1_000_000.0
    weft_bags_needed_deliv = weft_needed_for_deliv_kg / bag_wt_kg
    weft_rec_kg = bags_rec * bag_wt_kg
    weft_balance_kg = weft_rec_kg - weft_needed_for_deliv_kg
    weft_balance_bags = bags_rec - weft_bags_needed_deliv

    # Majduri Bill for delivered kapda
    deliv_bill_amt = deliv_meters * rate_per_meter

    hm1, hm2, hm3, hm4 = st.columns(4)
    with hm1:
        st.metric(
            "Expected Kapda (From Beams)",
            (
                f"{exp_kapda_from_beams_m:,.1f} m"
                if is_indian
                else f"{exp_kapda_from_beams_yds:,.1f} yds"
            ),
            f"{beams_rec} beams × {sized_kg_per_beam:.1f} kg/beam",
            delta_color="off",
        )
    with hm2:
        diff_disp = (
            f"{beam_diff_m:+,.1f} m"
            if is_indian
            else f"{beam_diff_m * M_TO_YDS:+,.1f} yds"
        )
        st.metric(
            "Kapda Short / Excess vs Beam",
            diff_disp,
            "Delivered vs Expected",
            delta_color="normal" if beam_diff_m >= 0 else "inverse",
        )
    with hm3:
        bal_wt_disp = (
            f"{weft_balance_kg:+,.2f} kg"
            if is_indian
            else f"{weft_balance_kg * KG_TO_LBS:+,.2f} lbs"
        )
        st.metric(
            "Bana (Weft) Balance with Shed",
            f"{weft_balance_bags:+.2f} Bags",
            f"{bal_wt_disp} ({'Bachaa Hua' if weft_balance_kg >= 0 else 'Aur Chahiye'})",
            delta_color="normal" if weft_balance_kg >= 0 else "inverse",
        )
    with hm4:
        st.metric(
            "Majduri Bill (Delivered Kapda)",
            f"{curr} {deliv_bill_amt:,.2f}",
            f"@ {curr} {rate_per_meter:,.2f}/m",
            delta_color="off",
        )

    if is_indian:
        hisab_txt = (
            "===========================================================================\n"
            "  MERCHANT / MARWADI HISAB CHITTHI (BEAM & 60KG BANA RECONCILIATION)\n"
            "===========================================================================\n"
            f"Quality Spec          : {fabric_spec_header} | Panna: {finished_width_in:g}\"\n"
            f"Beams Received        : {beams_rec} beams ({sized_kg_per_beam:.2f} kg/beam | {beam_meters_each:,.1f} m/beam)\n"
            f"Expected Kapda Output : {exp_kapda_from_beams_m:,.1f} meters\n"
            f"Actual Kapda Delivered: {deliv_meters:,.1f} meters\n"
            f"Beam Kapda Difference : {beam_diff_m:+,.1f} meters\n"
            "---------------------------------------------------------------------------\n"
            f"Bana Bags Received    : {bags_rec:.2f} bags ({weft_rec_kg:,.2f} kg @ {bag_wt_kg:g} kg/bag)\n"
            f"Bana Consumed (Kapda) : {weft_bags_needed_deliv:.2f} bags ({weft_needed_for_deliv_kg:,.2f} kg)\n"
            f"Bana Balance at Shed  : {weft_balance_bags:+.2f} bags ({weft_balance_kg:+,.2f} kg)\n"
            "---------------------------------------------------------------------------\n"
            f"Majduri Rate          : {curr} {rate_per_meter:,.2f} / meter ({billing_note})\n"
            f"TOTAL MAJDURI BILL    : {curr} {deliv_bill_amt:,.2f}\n"
            "===========================================================================\n"
        )
    else:
        hisab_txt = (
            "===========================================================================\n"
            "  MERCHANT / MARWADI HISAB CHITTHI (BEAM & BANA RECONCILIATION)\n"
            "===========================================================================\n"
            f"Quality Spec          : {fabric_spec_header} | Panna: {finished_width_in:g}\"\n"
            f"Beams Received        : {beams_rec} beams ({sized_kg_per_beam * KG_TO_LBS:.2f} lbs/beam | {beam_yds_each:,.1f} yds/beam)\n"
            f"Expected Kapda Output : {exp_kapda_from_beams_yds:,.1f} yards\n"
            f"Actual Kapda Delivered: {deliv_yds:,.1f} yards\n"
            f"Beam Kapda Difference : {beam_diff_m * M_TO_YDS:+,.1f} yards\n"
            "---------------------------------------------------------------------------\n"
            f"Bana Bags Received    : {bags_rec:.2f} bags ({weft_rec_kg * KG_TO_LBS:,.2f} lbs)\n"
            f"Bana Consumed (Kapda) : {weft_bags_needed_deliv:.2f} bags ({weft_needed_for_deliv_kg * KG_TO_LBS:,.2f} lbs)\n"
            f"Bana Balance at Shed  : {weft_balance_bags:+.2f} bags ({weft_balance_kg * KG_TO_LBS:+,.2f} lbs)\n"
            "---------------------------------------------------------------------------\n"
            f"Majduri Rate          : {curr} {(rate_per_meter / M_TO_YDS):,.2f} / yard ({billing_note})\n"
            f"TOTAL MAJDURI BILL    : {curr} {deliv_bill_amt:,.2f}\n"
            "===========================================================================\n"
        )

    st.code(hisab_txt, language="text")
    st.download_button(
        "📥 Download Merchant Hisab Chitthi (.txt)",
        data=hisab_txt,
        file_name="merchant_hisab_chitthi.txt",
        mime="text/plain",
    )
# ==============================================================================
# MODE 3: SAVED LOTS (CLOUD DB — SEARCH, LOAD, OVERWRITE & SAVE)
# ==============================================================================
else:
    st.divider()
    st.subheader("💾 Saved Programs & Merchant Lots (Cloud DB)")

    if supabase is None:
        st.warning(
            "Database not connected. Add SUPABASE_URL and SUPABASE_KEY in Streamlit Secrets."
        )
    else:
        search_txt = st.text_input(
            "🔍 Search Saved Lots (by Lot Name or Merchant / Marwadi Name)",
            placeholder="Type name to filter...",
        )
        try:
            query = supabase.table("loom_programs").select(
                "id, created_at, program_name, merchant_name, inputs_json"
            )
            if search_txt.strip():
                query = query.or_(
                    f"program_name.ilike.%{search_txt.strip()}%,"
                    f"merchant_name.ilike.%{search_txt.strip()}%"
                )
            records = (
                query.order("created_at", desc=True).limit(50).execute().data
                or []
            )
        except Exception as e:
            records = []
            st.error(f"Could not fetch records: {e}")

        db_c1, db_c2 = st.columns(2)
        with db_c1:
            st.markdown("**1. Load or Delete Existing Lot**")
            if records:
                options = {
                    f"#{r['id']} | {r['program_name']} ({r['merchant_name']})": r
                    for r in records
                }
                selected_label = st.selectbox(
                    "Select Saved Lot", list(options.keys())
                )
                b_load, b_del = st.columns(2)
                with b_load:
                    if st.button("📂 Load Lot", use_container_width=True):
                        rec = options[selected_label]
                        st.session_state["loaded_record_id"] = rec["id"]
                        st.session_state["loaded_prog_name"] = rec[
                            "program_name"
                        ]
                        st.session_state["loaded_merchant_name"] = rec[
                            "merchant_name"
                        ]
                        for k, v in rec["inputs_json"].items():
                            if k in DEFAULTS:
                                st.session_state[k] = v
                        st.session_state["calc_flash"] = (
                            f"Loaded '{rec['program_name']}'! "
                            "Switch to Section 1 or 2 to view."
                        )
                        st.rerun()
                with b_del:
                    if st.button("🗑️ Delete", use_container_width=True):
                        rec_id = options[selected_label]["id"]
                        supabase.table("loom_programs").delete().eq(
                            "id", rec_id
                        ).execute()
                        if st.session_state.get("loaded_record_id") == rec_id:
                            st.session_state.pop("loaded_record_id", None)
                        st.session_state["calc_flash"] = (
                            f"Deleted Lot #{rec_id}."
                        )
                        st.rerun()
            else:
                st.info("No saved lots found.")

        with db_c2:
            st.markdown("**2. Save Current Lot**")
            active_id = st.session_state.get("loaded_record_id")
            prog_name_in = st.text_input(
                "Lot / Quality Name",
                value=st.session_state.get("loaded_prog_name", ""),
                placeholder="e.g. Lot 5 - 40x60 Poplin",
            )
            merchant_name_in = st.text_input(
                "Merchant / Marwadi Name",
                value=st.session_state.get("loaded_merchant_name", ""),
                placeholder="e.g. Oswal Textiles",
            )

            s_new, s_upd = st.columns(2)
            with s_new:
                if st.button(
                    "➕ Save as New", type="primary", use_container_width=True
                ):
                    if not prog_name_in.strip():
                        st.error("Enter a Lot Name.")
                    else:
                        payload = {k: st.session_state[k] for k in DEFAULTS}
                        res = (
                            supabase.table("loom_programs")
                            .insert(
                                {
                                    "program_name": prog_name_in.strip(),
                                    "merchant_name": merchant_name_in.strip()
                                    or "-",
                                    "inputs_json": payload,
                                    "summary_text": fabric_spec_header,
                                }
                            )
                            .execute()
                        )
                        if res.data:
                            st.session_state["loaded_record_id"] = res.data[0][
                                "id"
                            ]
                        st.session_state["calc_flash"] = (
                            f"Saved new lot '{prog_name_in.strip()}'!"
                        )
                        st.rerun()
            with s_upd:
                upd_label = (
                    f"🔄 Overwrite #{active_id}" if active_id else "🔄 Overwrite"
                )
                if st.button(
                    upd_label,
                    disabled=(active_id is None),
                    use_container_width=True,
                ):
                    payload = {k: st.session_state[k] for k in DEFAULTS}
                    supabase.table("loom_programs").update(
                        {
                            "program_name": prog_name_in.strip(),
                            "merchant_name": merchant_name_in.strip() or "-",
                            "inputs_json": payload,
                            "summary_text": fabric_spec_header,
                        }
                    ).eq("id", active_id).execute()
                    st.session_state["calc_flash"] = (
                        f"Updated Lot #{active_id}!"
                    )
                    st.rerun()
