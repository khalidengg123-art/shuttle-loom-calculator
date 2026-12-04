import csv
from datetime import datetime
import io
import math
import streamlit as st
from supabase import create_client

st.set_page_config(
    page_title="Bhiwandi / Malegaon Powerloom Calculator",
    page_icon="🧵",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #f8f9fa !important;
        border: 1px solid #d0d7de !important;
        padding: 12px 16px;
        border-radius: 10px;
        color: #111827 !important;
    }
    div[data-testid="stMetric"] label,
    div[data-testid="stMetricValue"] {
        color: #111827 !important;
    }
    div.stButton > button {
        min-height: 46px;
        font-size: 16px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_supabase_client():
    try:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]
        return create_client(url, key)
    except Exception:
        return None


supabase = get_supabase_client()

DEFAULTS = {
    "business_model": "Job-Work (Merchant / Marwadi Mal)",
    "unit_system": "Indian (Meters & Kg)",
    "order_mode": "Ready Beams Supplied (Tayar Beam)",
    "beam_measure_basis": "Length per Beam (Meters / Yards)",
    "nav_mode": "🧮 1. Program & Yarn Calculator",
    "warp_yarn_unit": "Ne (Cotton)",
    "weft_yarn_unit": "Ne (Cotton)",
    "warp_raw_val": 40.0,
    "weft_raw_val": 60.0,
    "epi": 68.0,
    "ppi": 68.0,
    "finished_width_in": 60.0,
    "order_length_input": 5000.0,
    "num_beams_target": 5,
    "num_beams_supplied": 5,
    "length_per_beam_input": 1091.8,
    "weight_per_beam_kg": 77.54,
    "ends_per_dent": 2,
    "selvedge_ends": 48,
    "warp_crimp": 6.0,
    "weft_crimp": 6.0,
    "sizing_pct": 10.0,
    "waste_pct": 3.0,
    "num_looms": 10,
    "rpm": 180.0,
    "eff_pct": 85.0,
    "hrs_shift": 8.0,
    "shifts_day": 2,
    "gaiting_hrs": 4.0,
    "curr": "₹",
    "daily_cost": 520.0,
    "billing_mode": "Rate per Pick (Merchant → Loom Owner)",
    "rate_per_pick": 0.20,
    "direct_rate_meter": 13.60,
    "warp_rate_kg": 260.0,
    "weft_rate_kg": 290.0,
    "sizing_rate_kg": 28.0,
    "grey_sell_rate_m": 58.0,
    "tana_weight_mode": "Auto-Calculate From Beam Input",
    "supplied_tana_kg": 0.0,
    "weft_bags_received": 2,
    "loose_weft_kg": 0.0,
    "bag_weight_kg": 60.0,
    "actual_cloth_wt_kg": 310.0,
}

# for k, v in DEFAULTS.items():
#     if k not in st.session_state:
#         st.session_state[k] = v

persisted = st.session_state.setdefault("persisted", dict(DEFAULTS))

if "_pending_nav" in st.session_state:
    st.session_state["nav_mode"] = st.session_state.pop("_pending_nav")
    persisted["nav_mode"] = st.session_state["nav_mode"]

for k, default_val in DEFAULTS.items():
    if k in st.session_state:
        persisted[k] = st.session_state[k]
    else:
        st.session_state[k] = persisted.get(k, default_val)

if "calc_flash" in st.session_state:
    st.success(st.session_state.pop("calc_flash"))

st.title("🧵 Powerloom Production & Merchant Hisab")
st.caption(
    "Bhiwandi / Malegaon Loom Calculator — Tana (Warp), Bana (60kg Bags), GSM & Majduri Billing"
)

if "_pending_nav" in st.session_state:
    st.session_state["nav_mode"] = st.session_state.pop("_pending_nav")

nav_mode = st.radio(
    "👇 Select Section:",
    [
        "🧮 1. Program & Yarn Calculator",
        "⚖️ 2. Merchant / Marwadi Hisab (Beams & 60kg Bags)",
        "💾 3. Saved Lots (Cloud DB)",
    ],
    horizontal=True,
    key="nav_mode",
)

# nav_mode = st.radio(
#     "👇 Select Section:",
#     [
#         "🧮 1. Program & Yarn Calculator",
#         "⚖️ 2. Merchant / Marwadi Hisab (Beams & 60kg Bags)",
#         "💾 3. Saved Lots (Cloud DB)",
#     ],
#     horizontal=True,
# )
st.divider()
if nav_mode.startswith("🧮"):
    st.radio(
        "Kaam Ka Type (Business Model)",
        [
            "Job-Work (Merchant / Marwadi Mal)",
            "Own-Account (Khud Ka Mal & Grey Sale)",
        ],
        horizontal=True,
        key="business_model",
    )

    tc1, tc2 = st.columns(2)
    with tc1:
        st.selectbox(
            "Measurement Units",
            ["Indian (Meters & Kg)", "Imperial (Yards & Lbs)"],
            key="unit_system",
        )
    with tc2:
        st.selectbox(
            "Program Basis",
            [
                "Ready Beams Supplied (Tayar Beam)",
                "Target Order Length (Order Meter)",
            ],
            key="order_mode",
        )

    is_indian = st.session_state["unit_system"].startswith("Indian")
    is_beam_mode = st.session_state["order_mode"].startswith("Ready Beams")

    with st.expander("1. Fabric & Beam Details (Kapda & Beam)", expanded=True):
        yc1, yc2 = st.columns(2)
        with yc1:
            st.selectbox(
                "Tana (Warp) Yarn System",
                ["Ne (Cotton)", "Denier (Polyester)"],
                key="warp_yarn_unit",
            )
        with yc2:
            st.selectbox(
                "Bana (Weft) Yarn System",
                ["Ne (Cotton)", "Denier (Polyester)"],
                key="weft_yarn_unit",
            )

        w_den = st.session_state["warp_yarn_unit"].startswith("Denier")
        f_den = st.session_state["weft_yarn_unit"].startswith("Denier")

        c1, c2 = st.columns(2)
        with c1:
            st.number_input(
                "Tana Denier (D)" if w_den else "Tana (Warp) Count (Ne)",
                min_value=1.0,
                step=1.0,
                key="warp_raw_val",
            )
            st.number_input(
                "EPI (Reed / Taar per Inch)",
                min_value=1.0,
                step=1.0,
                key="epi",
            )
            st.number_input(
                "Finished Width / Panna (inches)",
                min_value=1.0,
                step=1.0,
                key="finished_width_in",
            )
        with c2:
            st.number_input(
                "Bana Denier (D)" if f_den else "Bana (Weft) Count (Ne)",
                min_value=1.0,
                step=1.0,
                key="weft_raw_val",
            )
            st.number_input(
                "PPI (Pick per Inch)", min_value=1.0, step=1.0, key="ppi"
            )
            if is_beam_mode:
                st.number_input(
                    "No. of Beams Supplied (Kitne Beam Aaye)",
                    min_value=1,
                    step=1,
                    key="num_beams_supplied",
                )
            else:
                o_lbl = (
                    "Target Order Length (meters)"
                    if is_indian
                    else "Target Order Length (yards)"
                )
                st.number_input(
                    o_lbl,
                    min_value=1.0,
                    step=100.0,
                    key="order_length_input",
                )
                st.number_input(
                    "No. of Beams to Wind",
                    min_value=1,
                    step=1,
                    key="num_beams_target",
                )

        if is_beam_mode:
            st.radio(
                "Beam Measurement Available (Beam Ka Map):",
                [
                    "Length per Beam (Meters / Yards)",
                    "Net Yarn Weight per Beam (Kg — Sized Tana Weight)",
                ],
                horizontal=True,
                key="beam_measure_basis",
            )
            if st.session_state["beam_measure_basis"].startswith("Length"):
                b_lbl = (
                    "Length per Beam (meters)"
                    if is_indian
                    else "Length per Beam (yards)"
                )
                st.number_input(
                    b_lbl,
                    min_value=1.0,
                    step=10.0,
                    key="length_per_beam_input",
                )
            else:
                st.number_input(
                    "Net Sized Tana Weight per Beam (kg — excl. empty pipe weight)",
                    min_value=1.0,
                    step=1.0,
                    key="weight_per_beam_kg",
                )

    with st.expander(
        "2. Loom Setting & Allowances (Fani, Kinari, Sikudan, Kaanji)",
        expanded=False,
    ):
        c1, c2 = st.columns(2)
        with c1:
            st.number_input(
                "Ends Per Dent (Fani Bharai)",
                min_value=1,
                step=1,
                key="ends_per_dent",
            )
            st.number_input(
                "Tana Crimp / Sikudan (%)",
                min_value=0.0,
                step=0.5,
                key="warp_crimp",
            )
            st.number_input(
                "Sizing / Kaanji Pickup (%)",
                min_value=0.0,
                step=0.5,
                key="sizing_pct",
            )
        with c2:
            st.number_input(
                "Selvedge Ends / Kinari Taar",
                min_value=0,
                step=4,
                key="selvedge_ends",
            )
            st.number_input(
                "Bana Crimp / Sikudan (%)",
                min_value=0.0,
                step=0.5,
                key="weft_crimp",
            )
            st.number_input(
                "Loom Wastage / Chindi (%)",
                min_value=0.0,
                step=0.5,
                key="waste_pct",
            )

    with st.expander("3. Loom Shed & Time (Karkhana & Shift)", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            st.number_input(
                "Chalu Looms (Active Looms)",
                min_value=1,
                step=1,
                key="num_looms",
            )
            st.number_input(
                "Loom Efficiency (%)",
                min_value=1.0,
                max_value=100.0,
                step=1.0,
                key="eff_pct",
            )
            st.number_input(
                "Shifts per Day", min_value=1, step=1, key="shifts_day"
            )
        with c2:
            st.number_input(
                "Loom Speed (RPM)", min_value=1.0, step=5.0, key="rpm"
            )
            st.number_input(
                "Hours per Shift", min_value=1.0, step=0.5, key="hrs_shift"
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
            "Note: Below Majduri rate is what the Merchant/Marwadi pays the Loom Owner (for worker pagaar, use the Pagaar app)."
        )
        c1, c2 = st.columns(2)
        with c1:
            st.text_input("Currency", key="curr")
        with c2:
            st.number_input(
                "Daily Karkhana Kharcha / Loom (Bijli + Staff)",
                min_value=0.0,
                step=10.0,
                key="daily_cost",
            )

        if st.session_state["business_model"].startswith("Job-Work"):
            jc1, jc2 = st.columns(2)
            with jc1:
                st.selectbox(
                    "Merchant Majduri Rate Basis",
                    [
                        "Rate per Pick (Merchant → Loom Owner)",
                        "Fixed Rate per Meter (Merchant → Loom Owner)",
                    ],
                    key="billing_mode",
                )
            with jc2:
                if st.session_state["billing_mode"].startswith(
                    "Rate per Pick"
                ):
                    st.number_input(
                        "Merchant Majduri Rate per Pick (₹/pick)",
                        min_value=0.001,
                        step=0.01,
                        format="%.3f",
                        key="rate_per_pick",
                    )
                else:
                    st.number_input(
                        "Merchant Fixed Majduri per Meter (₹/m)",
                        min_value=0.01,
                        step=0.50,
                        key="direct_rate_meter",
                    )
        else:
            oc1, oc2 = st.columns(2)
            with oc1:
                st.number_input(
                    "Tana Yarn Rate (₹/kg)",
                    min_value=0.0,
                    step=5.0,
                    key="warp_rate_kg",
                )
                st.number_input(
                    "Warping & Kaanji Rate (₹/kg)",
                    min_value=0.0,
                    step=2.0,
                    key="sizing_rate_kg",
                )
            with oc2:
                st.number_input(
                    "Bana Yarn Rate (₹/kg)",
                    min_value=0.0,
                    step=5.0,
                    key="weft_rate_kg",
                )
                st.number_input(
                    "Kora Taka Selling Rate (₹/m)",
                    min_value=0.0,
                    step=1.0,
                    key="grey_sell_rate_m",
                )
# ==============================================================================
# CORE TEXTILE, BEAM WEIGHT/LENGTH, 60KG BAG & 4-GSM CALCULATIONS
# ==============================================================================
YDS_TO_METERS = 0.9144
LBS_TO_KG = 0.45359237
YARDS_PER_LB_1NE = 840.0
DENIER_NE_CONST = 5314.96

is_indian = st.session_state["unit_system"].startswith("Indian")
is_beam_mode = st.session_state["order_mode"].startswith("Ready Beams")
is_beam_weight_basis = st.session_state["beam_measure_basis"].startswith(
    "Net Yarn Weight"
)
w_den = st.session_state["warp_yarn_unit"].startswith("Denier")
f_den = st.session_state["weft_yarn_unit"].startswith("Denier")

warp_raw_val = float(st.session_state["warp_raw_val"])
weft_raw_val = float(st.session_state["weft_raw_val"])
epi = float(st.session_state["epi"])
ppi = float(st.session_state["ppi"])
finished_width_in = float(st.session_state["finished_width_in"])

ends_per_dent = int(st.session_state["ends_per_dent"])
selvedge_ends = int(st.session_state["selvedge_ends"])
warp_crimp = float(st.session_state["warp_crimp"])
weft_crimp = float(st.session_state["weft_crimp"])
sizing_pct = float(st.session_state["sizing_pct"])
waste_pct = float(st.session_state["waste_pct"])

num_looms = int(st.session_state["num_looms"])
rpm = float(st.session_state["rpm"])
eff_pct = float(st.session_state["eff_pct"])
hrs_shift = float(st.session_state["hrs_shift"])
shifts_day = int(st.session_state["shifts_day"])
gaiting_hrs = float(st.session_state["gaiting_hrs"])
curr = st.session_state["curr"]
daily_cost = float(st.session_state["daily_cost"])

warp_ne = (
    (DENIER_NE_CONST / warp_raw_val)
    if (w_den and warp_raw_val > 0)
    else warp_raw_val
)
weft_ne = (
    (DENIER_NE_CONST / weft_raw_val)
    if (f_den and weft_raw_val > 0)
    else weft_raw_val
)

warp_spec_str = (
    f"{warp_raw_val:g}D ({warp_ne:.1f}s Ne)" if w_den else f"{warp_raw_val:g}s Ne"
)
weft_spec_str = (
    f"{weft_raw_val:g}D ({weft_ne:.1f}s Ne)" if f_den else f"{weft_raw_val:g}s Ne"
)
fabric_spec_header = (
    f"{warp_spec_str} x {weft_spec_str} / {epi:g} x {ppi:g}"
)

reed_count_dpi = epi / ends_per_dent
fani_count_stockport = reed_count_dpi * 2.0
reed_width_in = finished_width_in * (1 + (weft_crimp / 100.0))
body_warp_ends = math.ceil(epi * reed_width_in)
total_warp_ends = body_warp_ends + selvedge_ends

warp_contraction_factor = (1 + (warp_crimp / 100.0)) * (
    1 + (waste_pct / 100.0)
)

# Resolve Beam Length & Expected Cloth Length from whichever basis was chosen
if not is_beam_mode:
    order_in = float(st.session_state["order_length_input"])
    if is_indian:
        order_length_meters = order_in
        order_length_yds = order_length_meters / YDS_TO_METERS
    else:
        order_length_yds = order_in
        order_length_meters = order_length_yds * YDS_TO_METERS
    warp_beam_yds = order_length_yds * warp_contraction_factor
    warp_beam_meters = warp_beam_yds * YDS_TO_METERS
    beam_count_used = int(st.session_state["num_beams_target"])
else:
    beam_count_used = int(st.session_state["num_beams_supplied"])
    if not is_beam_weight_basis:
        len_per_beam = float(st.session_state["length_per_beam_input"])
        total_supplied_beam = beam_count_used * len_per_beam
        if is_indian:
            warp_beam_meters = total_supplied_beam
            warp_beam_yds = warp_beam_meters / YDS_TO_METERS
        else:
            warp_beam_yds = total_supplied_beam
            warp_beam_meters = warp_beam_yds * YDS_TO_METERS
    else:
        # Calculate beam yards directly from Net Sized Tana Weight per Beam (kg)
        total_sized_beam_kg = beam_count_used * float(
            st.session_state["weight_per_beam_kg"]
        )
        raw_beam_kg_from_wt = total_sized_beam_kg / (1 + (sizing_pct / 100.0))
        raw_beam_lbs_from_wt = raw_beam_kg_from_wt / LBS_TO_KG
        total_warp_yds_from_wt = (
            raw_beam_lbs_from_wt * warp_ne * YARDS_PER_LB_1NE
        )
        warp_beam_yds = (
            total_warp_yds_from_wt / total_warp_ends
            if total_warp_ends > 0
            else 0.0
        )
        warp_beam_meters = warp_beam_yds * YDS_TO_METERS

    order_length_yds = warp_beam_yds / warp_contraction_factor
    order_length_meters = order_length_yds * YDS_TO_METERS

beam_yds_each = warp_beam_yds / beam_count_used
beam_meters_each = warp_beam_meters / beam_count_used

# Tana (Warp) & Bana (Weft) Weights
warp_total_yds = total_warp_ends * warp_beam_yds
raw_warp_lbs = warp_total_yds / (warp_ne * YARDS_PER_LB_1NE)
raw_warp_kg = raw_warp_lbs * LBS_TO_KG

sized_warp_lbs = raw_warp_lbs * (1 + (sizing_pct / 100.0))
sized_warp_kg = sized_warp_lbs * LBS_TO_KG
sized_kg_per_beam = sized_warp_kg / beam_count_used

total_picks_order = order_length_yds * 36.0 * ppi
weft_total_yds = ((total_picks_order * reed_width_in) / 36.0) * (
    1 + (waste_pct / 100.0)
)
weft_lbs = weft_total_yds / (weft_ne * YARDS_PER_LB_1NE)
weft_kg = weft_lbs * LBS_TO_KG

total_yarn_lbs = raw_warp_lbs + weft_lbs
total_yarn_kg = raw_warp_kg + weft_kg

# 60 kg Weft Bag (Bori) Calculations
bag_wt_kg = float(st.session_state["bag_weight_kg"])
total_weft_bags_exact = weft_kg / bag_wt_kg if bag_wt_kg > 0 else 0.0
total_weft_bags_ceil = math.ceil(total_weft_bags_exact)
meters_per_weft_bag = (
    order_length_meters / total_weft_bags_exact
    if total_weft_bags_exact > 0
    else 0.0
)

# All 4 GSM Metrics (Standard, Kora Taka Standard, Local 25.6, Kora Taka Local)
warp_gsm = (epi / warp_ne) * (1 + (warp_crimp / 100.0)) * 23.25
weft_gsm = (ppi / weft_ne) * (1 + (weft_crimp / 100.0)) * 23.25
standard_gsm = warp_gsm + weft_gsm

warp_in_cloth_kg = sized_warp_kg / (1 + (waste_pct / 100.0))
weft_in_cloth_kg = weft_kg / (1 + (waste_pct / 100.0))
expected_grey_cloth_kg = warp_in_cloth_kg + weft_in_cloth_kg

finished_width_m = finished_width_in * 0.0254
cloth_area_sq_m = order_length_meters * finished_width_m
kora_taka_gsm_std = (
    (expected_grey_cloth_kg * 1000.0) / cloth_area_sq_m
    if cloth_area_sq_m > 0
    else 0.0
)

local_market_gsm = ((epi / warp_ne) + (ppi / weft_ne)) * 25.6
local_warp_gsm = (epi / warp_ne) * 25.6
local_weft_gsm = (ppi / weft_ne) * 25.6
selvedge_factor = total_warp_ends / body_warp_ends if body_warp_ends > 0 else 1.0
kora_taka_gsm_local = (
    local_warp_gsm * selvedge_factor * (1 + (sizing_pct / 100.0))
) + local_weft_gsm

# Cover Factor (Kapda Ghansav / Bharav)
warp_cf = epi / math.sqrt(warp_ne)
weft_cf = ppi / math.sqrt(weft_ne)
cloth_cf = warp_cf + weft_cf - ((warp_cf * weft_cf) / 28.0)
if cloth_cf < 17.0:
    cf_status = "Loose / Open Weave (Halka / Jaali Kapda)"
elif cloth_cf <= 24.0:
    cf_status = "Standard Medium Weave (Normal Plain Kapda)"
else:
    cf_status = "Tight / Heavy Weave (Ghan / Bhari Kapda)"

# Production & Schedule
picks_per_hr = rpm * 60.0 * (eff_pct / 100.0)
yds_per_hr_1loom = (picks_per_hr / ppi) / 36.0
meters_per_hr_1loom = yds_per_hr_1loom * YDS_TO_METERS

working_hrs_per_day = hrs_shift * shifts_day
yds_per_day_1loom = yds_per_hr_1loom * working_hrs_per_day
meters_per_day_1loom = meters_per_hr_1loom * working_hrs_per_day

shed_yds_per_day = yds_per_day_1loom * num_looms
shed_meters_per_day = meters_per_day_1loom * num_looms

weaving_days = (
    order_length_yds / shed_yds_per_day if shed_yds_per_day > 0 else 0.0
)
total_gaiting_hrs = beam_count_used * gaiting_hrs
shed_gaiting_days = (
    total_gaiting_hrs / (num_looms * working_hrs_per_day)
    if (num_looms * working_hrs_per_day) > 0
    else 0.0
)
total_delivery_days = weaving_days + shed_gaiting_days

# Majduri Billing & Profit
shed_daily_cost = daily_cost * num_looms
total_operating_expense = total_delivery_days * shed_daily_cost

if st.session_state["business_model"].startswith("Job-Work"):
    if st.session_state["billing_mode"].startswith("Rate per Pick"):
        r_pick = float(st.session_state["rate_per_pick"])
        rate_per_meter = ppi * r_pick
        billing_note = f"{ppi:g} PPI × {curr} {r_pick:g}/pick"
    else:
        rate_per_meter = float(st.session_state["direct_rate_meter"])
        r_pick = rate_per_meter / ppi
        billing_note = f"Fixed rate ({curr} {r_pick:.4f}/pick equiv.)"
    raw_material_cost_order = 0.0
    sizing_cost_order = 0.0
else:
    rate_per_meter = float(st.session_state["grey_sell_rate_m"])
    raw_material_cost_order = (
        raw_warp_kg * float(st.session_state["warp_rate_kg"])
    ) + (weft_kg * float(st.session_state["weft_rate_kg"]))
    sizing_cost_order = raw_warp_kg * float(st.session_state["sizing_rate_kg"])
    billing_note = f"Kora Taka Sale @ {curr} {rate_per_meter:,.2f}/m"

rate_per_yard = rate_per_meter * YDS_TO_METERS
gross_revenue_order = order_length_meters * rate_per_meter
shed_daily_gross_revenue = shed_meters_per_day * rate_per_meter
total_order_all_costs = (
    total_operating_expense + raw_material_cost_order + sizing_cost_order
)
net_profit_order = gross_revenue_order - total_order_all_costs
cost_per_meter_produced = (
    total_order_all_costs / order_length_meters
    if order_length_meters > 0
    else 0.0
)
shed_daily_net_profit = shed_daily_gross_revenue - shed_daily_cost
if nav_mode.startswith("🧮"):
    st.divider()
    st.subheader("📊 Quick Summary (Ek Nazar Mein)")

    # Strict unit formatting: zero lbs or yards when Indian (Meters & Kg) is selected
    if is_indian:
        kapda_val = f"{order_length_meters:,.1f} m"
        kapda_sub = (
            f"{fani_count_stockport:.0f}s Fani ({reed_count_dpi:.1f} DPI) | "
            f"{sized_kg_per_beam:.1f} kg/beam"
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
            f"{sized_kg_per_beam / LBS_TO_KG:.1f} lbs/beam"
        )
        weft_sub = f"{weft_lbs:,.2f} lbs Bana ({total_weft_bags_exact:.2f} bags)"
        warp_val = f"{raw_warp_lbs:,.2f} lbs"
        warp_sub = f"With {sizing_pct:g}% Kaanji: {sized_warp_lbs:,.2f} lbs"
        tot_yarn_val = f"{total_yarn_lbs:,.2f} lbs"
        tot_yarn_sub = f"Tana {raw_warp_lbs:,.1f} + Bana {weft_lbs:,.1f} lbs"
        rate_disp = f"{curr} {rate_per_yard:,.2f}/yd"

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
            "5. Standard GSM (Pure + Crimp)",
            f"{standard_gsm:.1f} g/m²",
            f"Kora Taka: {kora_taka_gsm_std:.1f} ({sizing_pct:g}% kaanji, {selvedge_ends} kinari)",
            delta_color="off",
        )
    with r2_c2:
        st.metric(
            "6. Local GSM 25.6 (Pure Yarn)",
            f"{local_market_gsm:.1f} g/m²",
            f"Kora Taka: {kora_taka_gsm_local:.1f} ({sizing_pct:g}% kaanji, {selvedge_ends} kinari)",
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
            f"Bill: {curr} {gross_revenue_order:,.2f} ({rate_disp})",
            delta_color="normal" if net_profit_order >= 0 else "inverse",
        )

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
            f"| {sized_kg_per_beam / LBS_TO_KG:,.2f} lbs/beam across {beam_count_used} {beam_word})"
        )
        warp_wt_str = f"{raw_warp_lbs:,.2f} lbs"
        sized_wt_str = f"{sized_warp_lbs:,.2f} lbs (@ {sizing_pct:g}% kaanji)"
        weft_wt_str = (
            f"{weft_lbs:,.2f} lbs ({total_weft_bags_exact:.2f} bags of "
            f"{bag_wt_kg / LBS_TO_KG:,.1f} lbs)"
        )
        bag_out_str = (
            f"~{meters_per_weft_bag / YDS_TO_METERS:,.1f} yards kapda per "
            f"{bag_wt_kg / LBS_TO_KG:,.1f} lbs bag"
        )
        tot_wt_str = f"{total_yarn_lbs:,.2f} lbs"
        out_1loom_str = f"{yds_per_day_1loom:.2f} yds/day"
        out_shed_str = f"{shed_yds_per_day:.2f} yds/day"
        unit_name = "Yard"
        rate_unit_val = rate_per_yard
        breakeven_unit_val = cost_per_meter_produced * YDS_TO_METERS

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
        f"   • Local Market GSM (25.6)     : {local_market_gsm:.1f} g/m² (Bhiwandi/Malegaon pure yarn formula)\n"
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
        "Cover_Factor_Ghansav": round(cloth_cf, 2),
        "Majduri_Rate_Meter": round(rate_per_meter, 2),
        "Gross_Billing": round(gross_revenue_order, 2),
        "Net_Bachat": round(net_profit_order, 2),
    }
    csv_buf = io.StringIO()
    w = csv.DictWriter(csv_buf, fieldnames=list(csv_row.keys()))
    w.writeheader()
    w.writerow(csv_row)

    dc1, dc2 = st.columns(2)
    with dc1:
        st.download_button(
            "⬇️ Download Report (.txt)",
            data=report.encode("utf-8"),
            file_name="powerloom_report.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with dc2:
        st.download_button(
            "⬇️ Download Excel / CSV (.csv)",
            data=csv_buf.getvalue().encode("utf-8-sig"),
            file_name="powerloom_report.csv",
            mime="text/csv",
            use_container_width=True,
        )

# if nav_mode.startswith("🧮"):
#     st.divider()
#     st.subheader("📊 Quick Summary (Ek Nazar Mein)")

#     m1, m2 = st.columns(2)
#     with m1:
#         st.metric(
#             "Total Kora Kapda & Fani",
#             (
#                 f"{order_length_meters:,.1f} m"
#                 if is_indian
#                 else f"{order_length_yds:,.1f} yds"
#             ),
#             f"{fani_count_stockport:.0f}s Fani ({reed_count_dpi:.1f} DPI) | {sized_kg_per_beam:.1f} kg/beam",
#         )
#         st.metric(
#             "Bana (Weft) Bags Needed",
#             f"{total_weft_bags_exact:.2f} Bags ({total_weft_bags_ceil} Bori)",
#             f"{weft_kg:,.2f} kg Bana @ {bag_wt_kg:g} kg/bag",
#         )
#     with m2:
#         st.metric(
#             "Standard GSM (Pure vs Kora Taka)",
#             f"Std: {standard_gsm:.1f} | Kora Taka: {kora_taka_gsm_std:.1f}",
#             f"Local (25.6): {local_market_gsm:.1f} | Kora Taka Local: {kora_taka_gsm_local:.1f}",
#         )
#         st.metric(
#             "Net Bachat (Merchant Majduri Profit)",
#             f"{curr} {net_profit_order:,.2f}",
#             f"Total Bill: {curr} {gross_revenue_order:,.2f} ({total_delivery_days:.1f} days)",
#         )

#     loom_label = f"{num_looms} LOOM{'S' if num_looms > 1 else ''}"
#     beam_word = "beam" if beam_count_used == 1 else "beams"

#     if is_indian:
#         order_vol_str = (
#             f"{order_length_meters:,.1f} meters ({order_length_yds:,.1f} yards)"
#         )
#         reed_str = (
#             f"{fani_count_stockport:.0f}s Fani / {reed_count_dpi:.1f} DPI "
#             f"({ends_per_dent} taar/dent)"
#         )
#         beam_str = (
#             f"{warp_beam_meters:,.1f} meters ({beam_meters_each:,.1f} m/beam "
#             f"| {sized_kg_per_beam:,.2f} kg/beam across {beam_count_used} {beam_word})"
#         )
#         warp_wt_str = f"{raw_warp_kg:,.2f} kg  |  {raw_warp_lbs:,.2f} lbs"
#         sized_wt_str = (
#             f"{sized_warp_kg:,.2f} kg  |  {sized_warp_lbs:,.2f} lbs "
#             f"(@ {sizing_pct}% kaanji)"
#         )
#         weft_wt_str = (
#             f"{weft_kg:,.2f} kg  ({total_weft_bags_exact:.2f} bags of "
#             f"{bag_wt_kg:g} kg)"
#         )
#         tot_wt_str = f"{total_yarn_kg:,.2f} kg  |  {total_yarn_lbs:,.2f} lbs"
#         out_1loom_str = (
#             f"{meters_per_day_1loom:.2f} m/day  ({yds_per_day_1loom:.2f} yds/day)"
#         )
#         out_shed_str = (
#             f"{shed_meters_per_day:.2f} m/day  ({shed_yds_per_day:.2f} yds/day)"
#         )
#     else:
#         order_vol_str = (
#             f"{order_length_yds:,.1f} yards ({order_length_meters:,.1f} meters)"
#         )
#         reed_str = (
#             f"{reed_count_dpi:.1f} DPI / {fani_count_stockport:.0f}s Fani "
#             f"({ends_per_dent} taar/dent)"
#         )
#         beam_str = (
#             f"{warp_beam_yds:,.1f} yards ({beam_yds_each:,.1f} yds/beam "
#             f"| {sized_kg_per_beam:,.2f} kg/beam across {beam_count_used} {beam_word})"
#         )
#         warp_wt_str = f"{raw_warp_lbs:,.2f} lbs  |  {raw_warp_kg:,.2f} kg"
#         sized_wt_str = (
#             f"{sized_warp_lbs:,.2f} lbs  |  {sized_warp_kg:,.2f} kg "
#             f"(@ {sizing_pct}% kaanji)"
#         )
#         weft_wt_str = (
#             f"{weft_lbs:,.2f} lbs  ({weft_kg:,.2f} kg = "
#             f"{total_weft_bags_exact:.2f} bags)"
#         )
#         tot_wt_str = f"{total_yarn_lbs:,.2f} lbs  |  {total_yarn_kg:,.2f} kg"
#         out_1loom_str = (
#             f"{yds_per_day_1loom:.2f} yds/day  ({meters_per_day_1loom:.2f} m/day)"
#         )
#         out_shed_str = (
#             f"{shed_yds_per_day:.2f} yds/day  ({shed_meters_per_day:.2f} m/day)"
#         )

#     report = (
#         "===========================================================================\n"
#         f"     POWERLOOM PRODUCTION & COSTING REPORT - BHIWANDI / MALEGAON ({loom_label})\n"
#         "===========================================================================\n"
#         f"Mode & Units   : {st.session_state['order_mode']} | {st.session_state['unit_system']}\n"
#         f"Quality Spec   : {fabric_spec_header} | Panna (Width): {finished_width_in:g}\"\n"
#         f"Expected Kapda : {order_vol_str}\n"
#         "---------------------------------------------------------------------------\n\n"
#         "1. FANI (REED) & TANA BEAM SETTING\n"
#         f"   • Fani / Reed Needed     : {reed_str}\n"
#         f"   • Reed Panna (Spread)    : {reed_width_in:.2f} inches (incl. {weft_crimp}% bana sikudan)\n"
#         f"   • Body Tana Ends         : {body_warp_ends:,} taar\n"
#         f"   • Total Tana Ends        : {total_warp_ends:,} taar (incl. {selvedge_ends} kinari taar)\n"
#         f"   • Total Beam Spec        : {beam_str}\n\n"
#         "2. TANA (WARP) & BANA (WEFT 60KG BAG) REQUIREMENT\n"
#         f"   • Raw Tana Weight        : {warp_wt_str}\n"
#         f"   • Sized Tana (With Kaanji): {sized_wt_str}\n"
#         f"   • Total Bana (Weft) Needed: {weft_wt_str}\n"
#         f"   • 1 Bag ({bag_wt_kg:g} kg) Output : ~{meters_per_weft_bag:,.1f} meters kapda per bag\n"
#         f"   • TOTAL RAW YARN (Tana+Bana): {tot_wt_str}\n\n"
#         "3. KAPDA QUALITY, GSM & GHANSAV (COVER FACTOR)\n"
#         f"   • Standard Technical GSM      : {standard_gsm:.1f} g/m² (pure yarn + exact crimp)\n"
#         f"   • Kora Taka GSM (Standard)    : {kora_taka_gsm_std:.1f} g/m² (with {sizing_pct}% kaanji & kinari)\n"
#         f"   • Local Market GSM (25.6)     : {local_market_gsm:.1f} g/m² (Bhiwandi/Malegaon shortcut)\n"
#         f"   • Kora Taka GSM (Local 25.6)  : {kora_taka_gsm_local:.1f} g/m² (local shortcut + kaanji & kinari)\n"
#         f"   • Kapda Ghansav / Cover Factor: K1 = {warp_cf:.2f} | K2 = {weft_cf:.2f} | Total = {cloth_cf:.2f} ({cf_status})\n\n"
#         f"4. LOOM PRODUCTION & DELIVERY TIME ({loom_label})\n"
#         f"   • Speed & Efficiency     : {rpm:g} RPM @ {eff_pct:g}% ({working_hrs_per_day:g} hrs/day)\n"
#         f"   • 1-Loom Daily Output    : {out_1loom_str}\n"
#         f"   • Total Shed Daily Output: {out_shed_str}\n"
#         f"   • Pure Weaving Days      : {weaving_days:.2f} days\n"
#         f"   • Beam Gaanth / Knotting : {shed_gaiting_days:.2f} days ({beam_count_used} {beam_word} × {gaiting_hrs:g} hrs)\n"
#         f"   • TOTAL DELIVERY TIME    : {total_delivery_days:.2f} days\n\n"
#         "5. MAJDURI BILLING & BACHAT (MERCHANT → LOOM OWNER)\n"
#         f"   • Business Model         : {st.session_state['business_model']}\n"
#         f"   • Majduri Rate / Meter   : {curr} {rate_per_meter:,.2f} / meter  ({billing_note})\n"
#         f"   • Gross Order Billing    : {curr} {gross_revenue_order:,.2f}\n"
#         f"   • Yarn & Kaanji Cost     : {curr} {(raw_material_cost_order + sizing_cost_order):,.2f}\n"
#         f"   • Karkhana Kharcha       : {curr} {total_operating_expense:,.2f} ({total_delivery_days:.2f} days @ {curr} {shed_daily_cost:,.2f}/day)\n"
#         f"   • Break-Even Cost / Meter: {curr} {cost_per_meter_produced:,.2f} / meter\n"
#         f"   • EST. NET BACHAT (PROFIT): {curr} {net_profit_order:,.2f}\n"
#         "===========================================================================\n"
#     )

#     st.subheader("📄 Complete Production & Costing Report")
#     st.code(report, language="text")

#     csv_row = {
#         "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
#         "Quality_Spec": fabric_spec_header,
#         "Panna_Inches": round(finished_width_in, 2),
#         "Fani": round(fani_count_stockport, 1),
#         "Total_Tana_Taar": total_warp_ends,
#         "Beams": beam_count_used,
#         "Meters_Per_Beam": round(beam_meters_each, 2),
#         "Sized_Kg_Per_Beam": round(sized_kg_per_beam, 2),
#         "Expected_Cloth_Meters": round(order_length_meters, 2),
#         "Raw_Tana_Kg": round(raw_warp_kg, 2),
#         "Sized_Tana_Kg": round(sized_warp_kg, 2),
#         "Total_Bana_Kg": round(weft_kg, 2),
#         "Bana_Bags_60kg": round(total_weft_bags_exact, 2),
#         "Standard_GSM": round(standard_gsm, 2),
#         "Kora_Taka_GSM_Std": round(kora_taka_gsm_std, 2),
#         "Local_GSM_25_6": round(local_market_gsm, 2),
#         "Kora_Taka_GSM_Local": round(kora_taka_gsm_local, 2),
#         "Cover_Factor_Ghansav": round(cloth_cf, 2),
#         "Majduri_Rate_Meter": round(rate_per_meter, 2),
#         "Gross_Billing": round(gross_revenue_order, 2),
#         "Net_Bachat": round(net_profit_order, 2),
#     }
#     csv_buf = io.StringIO()
#     w = csv.DictWriter(csv_buf, fieldnames=list(csv_row.keys()))
#     w.writeheader()
#     w.writerow(csv_row)

#     dc1, dc2 = st.columns(2)
#     with dc1:
#         st.download_button(
#             "⬇️ Download Report (.txt)",
#             data=report.encode("utf-8"),
#             file_name="powerloom_report.txt",
#             mime="text/plain",
#             use_container_width=True,
#         )
#     with dc2:
#         st.download_button(
#             "⬇️ Download Excel / CSV (.csv)",
#             data=csv_buf.getvalue().encode("utf-8-sig"),
#             file_name="powerloom_report.csv",
#             mime="text/csv",
#             use_container_width=True,
#         )
# ==============================================================================
# MODE 2: MARWADI / MERCHANT HISAB (BEAMS + 60KG WEFT BAG INSTALLMENTS)
# ==============================================================================
elif nav_mode.startswith("⚖️"):
    st.subheader("⚖️ Merchant / Marwadi Mal Hisab (Beams & 60 kg Weft Bags)")
    st.caption(
        f"Active Program: **{fabric_spec_header}** | {beam_count_used} Beams ({warp_beam_meters:,.1f} m / {sized_warp_kg:,.1f} kg) → Expected Total Cloth: **{order_length_meters:,.1f} m**"
    )

    hc1, hc2 = st.columns(2)
    with hc1:
        st.markdown("**1. Tana (Beam) Weight Basis**")
        st.selectbox(
            "How do you want to enter Tana (Warp) weight?",
            [
                "Auto-Calculate From Beam Input",
                "Enter Beam Slip Raw Tana Weight Manually (kg)",
            ],
            key="tana_weight_mode",
        )
        if st.session_state["tana_weight_mode"].startswith("Auto-Calculate"):
            effective_raw_tana_kg = raw_warp_kg
            effective_sized_tana_kg = sized_warp_kg
            st.info(
                f"Auto Tana Weight: **{raw_warp_kg:,.2f} kg** raw (**{sized_warp_kg:,.2f} kg** with {sizing_pct}% kaanji)"
            )
        else:
            st.number_input(
                "Beam Slip Raw Tana Weight (kg)",
                min_value=0.0,
                step=5.0,
                key="supplied_tana_kg",
            )
            effective_raw_tana_kg = float(st.session_state["supplied_tana_kg"])
            effective_sized_tana_kg = effective_raw_tana_kg * (
                1 + (sizing_pct / 100.0)
            )
            diff_tana = effective_raw_tana_kg - raw_warp_kg
            st.caption(
                f"Formula Tana: {raw_warp_kg:,.2f} kg | Difference: **{diff_tana:+.2f} kg**"
            )

    with hc2:
        st.markdown("**2. Bana (Weft) Bags Received From Merchant**")
        bc1, bc2 = st.columns(2)
        with bc1:
            st.number_input(
                "No. of Weft Bags (Bori) Received",
                min_value=0,
                step=1,
                key="weft_bags_received",
            )
        with bc2:
            st.number_input(
                "Weight per Bag (kg)",
                min_value=1.0,
                step=1.0,
                key="bag_weight_kg",
            )
        st.number_input(
            "Extra Loose Bana Cones (kg)",
            min_value=0.0,
            step=1.0,
            key="loose_weft_kg",
        )

    bags_rec = int(st.session_state["weft_bags_received"])
    bag_kg = float(st.session_state["bag_weight_kg"])
    loose_kg = float(st.session_state["loose_weft_kg"])
    weft_received_kg = (bags_rec * bag_kg) + loose_kg

    weft_kg_per_meter = (
        weft_kg / order_length_meters if order_length_meters > 0 else 0.0
    )
    weavable_meters_from_bags = (
        weft_received_kg / weft_kg_per_meter if weft_kg_per_meter > 0 else 0.0
    )
    remaining_weft_kg = weft_kg - weft_received_kg
    remaining_weft_bags = remaining_weft_kg / bag_kg if bag_kg > 0 else 0.0

    st.divider()
    st.markdown("**3. Kora Taka (Finished Grey Cloth) Delivered to Merchant**")
    st.number_input(
        "Actual Kora Taka Weight Delivered So Far (kg)",
        min_value=0.0,
        step=5.0,
        key="actual_cloth_wt_kg",
    )
    actual_taka_kg = float(st.session_state["actual_cloth_wt_kg"])

    fraction_woven = min(
        1.0, weft_received_kg / weft_kg if weft_kg > 0 else 0.0
    )
    expected_taka_for_bags_kg = (
        (effective_sized_tana_kg * fraction_woven) + weft_received_kg
    ) / (1 + (waste_pct / 100.0))
    taka_variance_kg = actual_taka_kg - expected_taka_for_bags_kg

    hm1, hm2, hm3 = st.columns(3)
    hm1.metric(
        "Bana Received So Far",
        f"{weft_received_kg:,.2f} kg",
        f"{bags_rec} Bags × {bag_kg:g} kg + {loose_kg:g} kg",
    )
    hm2.metric(
        "Kapda Weavable From Bags",
        f"{weavable_meters_from_bags:,.1f} m",
        f"Out of {order_length_meters:,.1f} m full beam",
    )
    if remaining_weft_kg > 0:
        hm3.metric(
            "More Bana Due From Merchant",
            f"{remaining_weft_bags:.2f} Bags",
            f"{remaining_weft_kg:,.2f} kg still needed for full beam",
        )
    else:
        hm3.metric(
            "Bana Bag Status",
            "Full Bana Received",
            f"Surplus: {abs(remaining_weft_kg):,.2f} kg",
        )

    hisab_box = (
        "===========================================================================\n"
        "              MERCHANT / MARWADI MAL HISAB SUMMARY\n"
        "===========================================================================\n"
        f"Quality & Beams       : {fabric_spec_header} | {beam_count_used} Beams ({warp_beam_meters:,.1f} m)\n"
        f"Full Beam Cloth Target: {order_length_meters:,.1f} meters\n"
        "---------------------------------------------------------------------------\n"
        f"• Full Beam Bana Need : {weft_kg:,.2f} kg  ({total_weft_bags_exact:.2f} bags of {bag_kg:g} kg)\n"
        f"• Bana Received Now   : {weft_received_kg:,.2f} kg  ({bags_rec} bags + {loose_kg:g} kg loose)\n"
        f"• Kapda From This Bana: ~{weavable_meters_from_bags:,.1f} meters\n"
        f"• Balance Bana Due    : {max(0.0, remaining_weft_kg):,.2f} kg  ({max(0.0, remaining_weft_bags):.2f} bags due from merchant)\n"
        "---------------------------------------------------------------------------\n"
        f"• Expected Kora Taka Wt (for {weft_received_kg:,.1f} kg Bana): {expected_taka_for_bags_kg:,.2f} kg\n"
        f"• Actual Kora Taka Delivered                  : {actual_taka_kg:,.2f} kg\n"
        f"• Weight Difference (Chindi / Shortage Check) : {taka_variance_kg:+.2f} kg\n"
        "===========================================================================\n"
    )
    st.code(hisab_box, language="text")

# ==============================================================================
# MODE 3: SAVED LOTS (CLOUD DB — SEARCH, LOAD, OVERWRITE & SAVE)
# ==============================================================================
else:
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

                        saved_inputs = rec.get("inputs_json") or {}
                        for k, default_val in DEFAULTS.items():
                            if k == "nav_mode":
                                continue
                            raw_v = saved_inputs.get(k, default_val)
                            if raw_v is None:
                                clean_v = default_val
                            elif isinstance(default_val, bool):
                                clean_v = bool(raw_v)
                            elif isinstance(default_val, int):
                                clean_v = int(float(raw_v))
                            elif isinstance(default_val, float):
                                clean_v = float(raw_v)
                            else:
                                clean_v = str(raw_v)
                            st.session_state[k] = clean_v
                            persisted[k] = clean_v

                        st.session_state["_pending_nav"] = (
                            "🧮 1. Program & Yarn Calculator"
                        )

                    #     saved_inputs = rec.get("inputs_json") or {}
                    #     for k, default_val in DEFAULTS.items():
                    #         if k == "nav_mode":
                    #             continue
                    #         raw_v = saved_inputs.get(k, default_val)
                    #         if raw_v is None:
                    #             st.session_state[k] = default_val
                    #         elif isinstance(default_val, bool):
                    #             st.session_state[k] = bool(raw_v)
                    #         elif isinstance(default_val, int):
                    #             st.session_state[k] = int(float(raw_v))
                    #         elif isinstance(default_val, float):
                    #             st.session_state[k] = float(raw_v)
                    #         else:
                    #             st.session_state[k] = str(raw_v)

                    #     # st.session_state["nav_mode"] = (
                    #     #     "🧮 1. Program & Yarn Calculator"
                    #     # )
                    #     st.session_state["_pending_nav"] = (
                    #         "🧮 1. Program & Yarn Calculator"
                    # )

                        st.session_state["calc_flash"] = (
                            f"Loaded '{rec['program_name']}' successfully!"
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
                placeholder="e.g. Lot 5 - 27x60 Grey",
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
                        payload = {
                            k: persisted.get(k, v)
                            for k, v in DEFAULTS.items()
                            if k != "nav_mode"
                        }


                        # payload = {
                        #     k: st.session_state.get(k, v)
                        #     for k, v in DEFAULTS.items()
                        #     if k != "nav_mode"
                        # }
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
                        st.session_state["loaded_prog_name"] = (
                            prog_name_in.strip()
                        )
                        st.session_state["loaded_merchant_name"] = (
                            merchant_name_in.strip()
                        )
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
                    # payload = {
                    #     k: st.session_state.get(k, v)
                    #     for k, v in DEFAULTS.items()
                    #     if k != "nav_mode"
                    # }
                    payload = {
                        k: persisted.get(k, v)
                        for k, v in DEFAULTS.items()
                        if k != "nav_mode"
                    }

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

# else:
#     st.subheader("💾 Saved Programs & Merchant Lots (Cloud DB)")

#     if supabase is None:
#         st.warning(
#             "Database not connected. Add SUPABASE_URL and SUPABASE_KEY in Streamlit Secrets."
#         )
#     else:
#         search_txt = st.text_input(
#             "🔍 Search Saved Lots (by Lot Name or Merchant / Marwadi Name)",
#             placeholder="Type name to filter...",
#         )
#         try:
#             query = supabase.table("loom_programs").select(
#                 "id, created_at, program_name, merchant_name, inputs_json"
#             )
#             if search_txt.strip():
#                 query = query.or_(
#                     f"program_name.ilike.%{search_txt.strip()}%,"
#                     f"merchant_name.ilike.%{search_txt.strip()}%"
#                 )
#             records = (
#                 query.order("created_at", desc=True).limit(50).execute().data
#                 or []
#             )
#         except Exception as e:
#             records = []
#             st.error(f"Could not fetch records: {e}")

#         db_c1, db_c2 = st.columns(2)
#         with db_c1:
#             st.markdown("**1. Load or Delete Existing Lot**")
#             if records:
#                 options = {
#                     f"#{r['id']} | {r['program_name']} ({r['merchant_name']})": r
#                     for r in records
#                 }
#                 selected_label = st.selectbox(
#                     "Select Saved Lot", list(options.keys())
#                 )
#                 b_load, b_del = st.columns(2)
#                 with b_load:
#                     if st.button("📂 Load Lot", use_container_width=True):
#                         rec = options[selected_label]
#                         st.session_state["loaded_record_id"] = rec["id"]
#                         st.session_state["loaded_prog_name"] = rec[
#                             "program_name"
#                         ]
#                         st.session_state["loaded_merchant_name"] = rec[
#                             "merchant_name"
#                         ]
#                         saved_inputs = rec.get("inputs_json") or {}
#                         for k, default_val in DEFAULTS.items():
#                             raw_v = saved_inputs.get(k, default_val)
#                             if raw_v is None:
#                                 st.session_state[k] = default_val
#                             elif isinstance(default_val, int):
#                                 st.session_state[k] = int(float(raw_v))
#                             elif isinstance(default_val, float):
#                                 st.session_state[k] = float(raw_v)
#                             else:
#                                 st.session_state[k] = str(raw_v)
#                         st.session_state["nav_mode"] = (
#                             "🧮 1. Program & Yarn Calculator"
#                         )
#                         st.session_state["calc_flash"] = (
#                             f"Loaded '{rec['program_name']}'! "
#                             "Switch to Section 1 or 2 to view."
#                         )
#                         st.rerun()
#                 with b_del:
#                     if st.button("🗑️ Delete", use_container_width=True):
#                         rec_id = options[selected_label]["id"]
#                         supabase.table("loom_programs").delete().eq(
#                             "id", rec_id
#                         ).execute()
#                         if st.session_state.get("loaded_record_id") == rec_id:
#                             st.session_state.pop("loaded_record_id", None)
#                         st.session_state["calc_flash"] = (
#                             f"Deleted Lot #{rec_id}."
#                         )
#                         st.rerun()
#             else:
#                 st.info("No saved lots found.")

#         with db_c2:
#             st.markdown("**2. Save Current Lot**")
#             active_id = st.session_state.get("loaded_record_id")
#             prog_name_in = st.text_input(
#                 "Lot / Quality Name",
#                 value=st.session_state.get("loaded_prog_name", ""),
#                 placeholder="e.g. Lot 5 - 40x60 Poplin",
#             )
#             merchant_name_in = st.text_input(
#                 "Merchant / Marwadi Name",
#                 value=st.session_state.get("loaded_merchant_name", ""),
#                 placeholder="e.g. Oswal Textiles",
#             )

#             s_new, s_upd = st.columns(2)
#             with s_new:
#                 if st.button(
#                     "➕ Save as New", type="primary", use_container_width=True
#                 ):
#                     if not prog_name_in.strip():
#                         st.error("Enter a Lot Name.")
#                     else:
#                         payload = {k: st.session_state[k] for k in DEFAULTS}
#                         res = (
#                             supabase.table("loom_programs")
#                             .insert(
#                                 {
#                                     "program_name": prog_name_in.strip(),
#                                     "merchant_name": merchant_name_in.strip()
#                                     or "-",
#                                     "inputs_json": payload,
#                                     "summary_text": fabric_spec_header,
#                                 }
#                             )
#                             .execute()
#                         )
#                         if res.data:
#                             st.session_state["loaded_record_id"] = res.data[0][
#                                 "id"
#                             ]
#                         st.session_state["calc_flash"] = (
#                             f"Saved new lot '{prog_name_in.strip()}'!"
#                         )
#                         st.rerun()
#             with s_upd:
#                 upd_label = (
#                     f"🔄 Overwrite #{active_id}" if active_id else "🔄 Overwrite"
#                 )
#                 if st.button(
#                     upd_label,
#                     disabled=(active_id is None),
#                     use_container_width=True,
#                 ):
#                     payload = {k: st.session_state[k] for k in DEFAULTS}
#                     supabase.table("loom_programs").update(
#                         {
#                             "program_name": prog_name_in.strip(),
#                             "merchant_name": merchant_name_in.strip() or "-",
#                             "inputs_json": payload,
#                             "summary_text": fabric_spec_header,
#                         }
#                     ).eq("id", active_id).execute()
#                     st.session_state["calc_flash"] = (
#                         f"Updated Lot #{active_id}!"
#                     )
#                     st.rerun()
