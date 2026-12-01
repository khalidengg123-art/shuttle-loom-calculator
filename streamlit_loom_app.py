import csv
from datetime import datetime
import io
import math
import streamlit as st
from supabase import Client, create_client

st.set_page_config(
    page_title="Shuttle Loom Production, Hisab & Capacity Calculator",
    page_icon="🧵",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Force crisp dark text inside light metric cards even when phone is in Dark Mode
st.markdown(
    """
    <style>
    div[data-testid="stMetric"] {
        background-color: #f8f9fa !important;
        border: 1px solid #d0d7de !important;
        padding: 10px 14px;
        border-radius: 8px;
        color: #111827 !important;
    }
    div[data-testid="stMetric"] label,
    div[data-testid="stMetricValue"] {
        color: #111827 !important;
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

# Default input values stored in session_state so loading a DB record updates all widgets
DEFAULTS = {
    "business_model": "Job-Work (Merchant Supplies Yarn)",
    "unit_system": "Indian (Meters & Kg)",
    "order_mode": "Target Order Length",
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
    "working_days_month": 26.0,
    "curr": "₹",
    "daily_cost": 520.0,
    "billing_mode": "Rate per Pick",
    "rate_per_pick": 0.20,
    "direct_rate_meter": 13.60,
    "warp_rate_kg": 260.0,
    "weft_rate_kg": 290.0,
    "sizing_rate_kg": 28.0,
    "grey_sell_rate_m": 58.0,
    "supplied_warp_kg": 355.0,
    "supplied_weft_kg": 220.0,
    "actual_cloth_wt_kg": 589.0,
}

for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

st.title("🧵 Shuttle Power Loom Calculator")
st.caption(
    "Production, Job-Work & Own-Account Costing, Yarn Hisab & Cloud Records"
)

# --- CLOUD DATABASE: SAVE / LOAD PROGRAMS ---
with st.expander("💾 Save / Load Saved Programs (Cloud DB)", expanded=False):
    if supabase is None:
        st.warning(
            "Database not connected. Add SUPABASE_URL and SUPABASE_KEY in Streamlit Secrets to enable saving/loading."
        )
    else:
        db_c1, db_c2 = st.columns(2)
        with db_c1:
            prog_name_in = st.text_input(
                "Program / Lot Name", placeholder="e.g. Lot 12 - 40x60 Poplin"
            )
            merchant_name_in = st.text_input(
                "Merchant / Party Name", placeholder="e.g. Sharma Traders"
            )
            if st.button("💾 Save Current Record", use_container_width=True):
                if not prog_name_in.strip():
                    st.error("Please enter a Program / Lot Name before saving.")
                else:
                    payload = {k: st.session_state[k] for k in DEFAULTS}
                    supabase.table("loom_programs").insert(
                        {
                            "program_name": prog_name_in.strip(),
                            "merchant_name": merchant_name_in.strip() or "-",
                            "inputs_json": payload,
                            "summary_text": f"{payload['warp_raw_val']} x {payload['weft_raw_val']} / {payload['epi']}x{payload['ppi']}",
                        }
                    ).execute()
                    st.success(f"Saved '{prog_name_in.strip()}' to database!")

        with db_c2:
            try:
                res = (
                    supabase.table("loom_programs")
                    .select("id, created_at, program_name, merchant_name, inputs_json")
                    .order("created_at", desc=True)
                    .limit(50)
                    .execute()
                )
                records = res.data or []
            except Exception as e:
                records = []
                st.error(f"Could not fetch records: {e}")

            if records:
                options = {
                    f"#{r['id']} | {r['program_name']} ({r['merchant_name']})": r
                    for r in records
                }
                selected_label = st.selectbox(
                    "Select Saved Program", list(options.keys())
                )
                b_load, b_del = st.columns(2)
                with b_load:
                    if st.button("📂 Load Record", use_container_width=True):
                        loaded_data = options[selected_label]["inputs_json"]
                        for k, v in loaded_data.items():
                            if k in DEFAULTS:
                                st.session_state[k] = v
                        st.rerun()
                with b_del:
                    if st.button("🗑️ Delete", use_container_width=True):
                        rec_id = options[selected_label]["id"]
                        supabase.table("loom_programs").delete().eq(
                            "id", rec_id
                        ).execute()
                        st.rerun()
            else:
                st.info("No saved programs yet. Save your first calculation on the left!")
# --- TOP SETTINGS BAR ---
business_model = st.radio(
    "Business Model",
    [
        "Job-Work (Merchant Supplies Yarn)",
        "Own-Account (Buy Yarn & Sell Grey Cloth)",
    ],
    horizontal=True,
    key="business_model",
)

top_c1, top_c2 = st.columns(2)
with top_c1:
    unit_system = st.selectbox(
        "Measurement Units",
        ["Indian (Meters & Kg)", "Imperial (Yards & Lbs)"],
        key="unit_system",
    )
with top_c2:
    order_mode = st.selectbox(
        "Program Input Basis",
        ["Target Order Length", "Ready Beams Supplied"],
        key="order_mode",
    )

is_indian = unit_system.startswith("Indian")

# --- SECTION 1: BUYER / PROGRAM SPECIFICATIONS ---
with st.expander("1. Buyer / Program Specifications", expanded=True):
    yc1, yc2 = st.columns(2)
    with yc1:
        warp_yarn_unit = st.selectbox(
            "Warp Yarn System",
            ["Ne (Cotton)", "Denier (Polyester)"],
            key="warp_yarn_unit",
        )
    with yc2:
        weft_yarn_unit = st.selectbox(
            "Weft Yarn System",
            ["Ne (Cotton)", "Denier (Polyester)"],
            key="weft_yarn_unit",
        )

    warp_is_denier = warp_yarn_unit.startswith("Denier")
    weft_is_denier = weft_yarn_unit.startswith("Denier")

    c1, c2 = st.columns(2)
    with c1:
        warp_lbl = (
            "Warp Denier (D)" if warp_is_denier else "Warp Count (Ne)"
        )
        warp_raw_val = st.number_input(
            warp_lbl, min_value=1.0, step=1.0, key="warp_raw_val"
        )
        epi = st.number_input(
            "Ends Per Inch (EPI)", min_value=1.0, step=1.0, key="epi"
        )
        finished_width_in = st.number_input(
            "Finished Width (inches)",
            min_value=1.0,
            step=1.0,
            key="finished_width_in",
        )
    with c2:
        weft_lbl = (
            "Weft Denier (D)" if weft_is_denier else "Weft Count (Ne)"
        )
        weft_raw_val = st.number_input(
            weft_lbl, min_value=1.0, step=1.0, key="weft_raw_val"
        )
        ppi = st.number_input(
            "Picks Per Inch (PPI)", min_value=1.0, step=1.0, key="ppi"
        )
        if order_mode == "Target Order Length":
            len_lbl = (
                "Order Length (meters)"
                if is_indian
                else "Order Length (yards)"
            )
            order_length_input = st.number_input(
                len_lbl, min_value=1.0, step=100.0, key="order_length_input"
            )
            num_beams_target = st.number_input(
                "No. of Beams to Wind",
                min_value=1,
                step=1,
                key="num_beams_target",
            )
            num_beams_supplied = int(st.session_state["num_beams_supplied"])
            length_per_beam_input = float(
                st.session_state["length_per_beam_input"]
            )
        else:
            num_beams_supplied = st.number_input(
                "No. of Beams Supplied",
                min_value=1,
                step=1,
                key="num_beams_supplied",
            )
            beam_lbl = (
                "Length per Beam (meters)"
                if is_indian
                else "Length per Beam (yards)"
            )
            length_per_beam_input = st.number_input(
                beam_lbl,
                min_value=1.0,
                step=10.0,
                key="length_per_beam_input",
            )
            order_length_input = float(st.session_state["order_length_input"])
            num_beams_target = int(st.session_state["num_beams_target"])

# --- SECTION 2: OWNER TECHNICAL SETUP ---
with st.expander("2. Loom Setup & Allowances (Owner)", expanded=False):
    c1, c2 = st.columns(2)
    with c1:
        ends_per_dent = st.number_input(
            "Ends Per Dent", min_value=1, step=1, key="ends_per_dent"
        )
        warp_crimp = st.number_input(
            "Warp Crimp (%)", min_value=0.0, step=0.5, key="warp_crimp"
        )
        sizing_pct = st.number_input(
            "Sizing Pickup (%)", min_value=0.0, step=0.5, key="sizing_pct"
        )
    with c2:
        selvedge_ends = st.number_input(
            "Total Selvedge Ends", min_value=0, step=4, key="selvedge_ends"
        )
        weft_crimp = st.number_input(
            "Weft Crimp (%)", min_value=0.0, step=0.5, key="weft_crimp"
        )
        waste_pct = st.number_input(
            "Loom Waste (%)", min_value=0.0, step=0.5, key="waste_pct"
        )

# --- SECTION 3: LOOM SHED & SCHEDULE ---
with st.expander("3. Shuttle Loom Shed & Schedule", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        num_looms = st.number_input(
            "Number of Active Looms", min_value=1, step=1, key="num_looms"
        )
        eff_pct = st.number_input(
            "Loom Efficiency (%)",
            min_value=1.0,
            max_value=100.0,
            step=1.0,
            key="eff_pct",
        )
        shifts_day = st.number_input(
            "Shifts per Day", min_value=1, step=1, key="shifts_day"
        )
        working_days_month = st.number_input(
            "Working Days / Month",
            min_value=1.0,
            step=1.0,
            key="working_days_month",
        )
    with c2:
        rpm = st.number_input(
            "Shuttle Loom RPM", min_value=1.0, step=5.0, key="rpm"
        )
        hrs_shift = st.number_input(
            "Hours per Shift", min_value=1.0, step=0.5, key="hrs_shift"
        )
        gaiting_hrs = st.number_input(
            "Gaiting/Knotting Hrs/Beam",
            min_value=0.0,
            step=0.5,
            key="gaiting_hrs",
        )

# --- SECTION 4: BILLING & OWN-ACCOUNT COSTING ---
with st.expander("4. Billing & Costing Details", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        curr = st.text_input("Currency Symbol", key="curr")
    with c2:
        daily_cost = st.number_input(
            "Daily Shed Expense / Loom",
            min_value=0.0,
            step=10.0,
            key="daily_cost",
        )

    if business_model.startswith("Job-Work"):
        jc1, jc2 = st.columns(2)
        with jc1:
            billing_mode = st.selectbox(
                "Billing Basis",
                ["Rate per Pick", "Rate per Meter"],
                key="billing_mode",
            )
        with jc2:
            if billing_mode == "Rate per Pick":
                rate_per_pick = st.number_input(
                    "Rate per Pick (₹/pick)",
                    min_value=0.001,
                    step=0.01,
                    format="%.3f",
                    key="rate_per_pick",
                )
                direct_rate_meter = ppi * rate_per_pick
            else:
                direct_rate_meter = st.number_input(
                    "Fixed Rate per Meter",
                    min_value=0.01,
                    step=0.50,
                    key="direct_rate_meter",
                )
                rate_per_pick = direct_rate_meter / ppi
        warp_rate_kg = float(st.session_state["warp_rate_kg"])
        weft_rate_kg = float(st.session_state["weft_rate_kg"])
        sizing_rate_kg = float(st.session_state["sizing_rate_kg"])
        grey_sell_rate_m = float(st.session_state["grey_sell_rate_m"])
    else:
        billing_mode = "Own-Account Grey Sale"
        rate_per_pick = float(st.session_state["rate_per_pick"])
        oc1, oc2 = st.columns(2)
        with oc1:
            warp_rate_kg = st.number_input(
                "Warp Yarn Rate (₹/kg)",
                min_value=0.0,
                step=5.0,
                key="warp_rate_kg",
            )
            sizing_rate_kg = st.number_input(
                "Warping & Sizing Rate (₹/kg)",
                min_value=0.0,
                step=2.0,
                key="sizing_rate_kg",
            )
        with oc2:
            weft_rate_kg = st.number_input(
                "Weft Yarn Rate (₹/kg)",
                min_value=0.0,
                step=5.0,
                key="weft_rate_kg",
            )
            grey_sell_rate_m = st.number_input(
                "Grey Cloth Selling Price (₹/m)",
                min_value=0.0,
                step=1.0,
                key="grey_sell_rate_m",
            )
        direct_rate_meter = grey_sell_rate_m

# --- SECTION 5: MERCHANT YARN RECONCILIATION (HISAB) ---
with st.expander("5. Merchant Yarn Hisab (Reconciliation)", expanded=False):
    c1, c2, c3 = st.columns(3)
    with c1:
        supplied_warp_kg = st.number_input(
            "Supplied Raw Warp (kg)",
            min_value=0.0,
            step=5.0,
            key="supplied_warp_kg",
        )
    with c2:
        supplied_weft_kg = st.number_input(
            "Supplied Weft Bags (kg)",
            min_value=0.0,
            step=5.0,
            key="supplied_weft_kg",
        )
    with c3:
        actual_cloth_wt_kg = st.number_input(
            "Actual Cloth Delivered (kg)",
            min_value=0.0,
            step=5.0,
            key="actual_cloth_wt_kg",
        )
# --- CORE CALCULATIONS ---
YDS_TO_METERS = 0.9144
LBS_TO_KG = 0.45359237
YARDS_PER_LB_1NE = 840.0
DENIER_NE_CONST = 5314.96

warp_ne = (
    (DENIER_NE_CONST / warp_raw_val)
    if (warp_is_denier and warp_raw_val > 0)
    else warp_raw_val
)
weft_ne = (
    (DENIER_NE_CONST / weft_raw_val)
    if (weft_is_denier and weft_raw_val > 0)
    else weft_raw_val
)

warp_spec_str = (
    f"{warp_raw_val:g}D ({warp_ne:.1f}s Ne)"
    if warp_is_denier
    else f"{warp_raw_val:g}s Ne"
)
weft_spec_str = (
    f"{weft_raw_val:g}D ({weft_ne:.1f}s Ne)"
    if weft_is_denier
    else f"{weft_raw_val:g}s Ne"
)
fabric_spec_header = (
    f"{warp_spec_str} x {weft_spec_str} / {epi:g} x {ppi:g}"
)

warp_contraction_factor = (1 + (warp_crimp / 100.0)) * (
    1 + (waste_pct / 100.0)
)

if order_mode == "Target Order Length":
    if is_indian:
        order_length_meters = order_length_input
        order_length_yds = order_length_meters / YDS_TO_METERS
    else:
        order_length_yds = order_length_input
        order_length_meters = order_length_yds * YDS_TO_METERS

    warp_beam_yds = order_length_yds * warp_contraction_factor
    warp_beam_meters = warp_beam_yds * YDS_TO_METERS
    beam_count_used = int(num_beams_target)
else:
    total_supplied_beam = num_beams_supplied * length_per_beam_input
    if is_indian:
        warp_beam_meters = total_supplied_beam
        warp_beam_yds = warp_beam_meters / YDS_TO_METERS
    else:
        warp_beam_yds = total_supplied_beam
        warp_beam_meters = warp_beam_yds * YDS_TO_METERS

    order_length_yds = warp_beam_yds / warp_contraction_factor
    order_length_meters = order_length_yds * YDS_TO_METERS
    beam_count_used = int(num_beams_supplied)

beam_yds_each = warp_beam_yds / beam_count_used
beam_meters_each = warp_beam_meters / beam_count_used

reed_count_dpi = epi / ends_per_dent
fanny_count_stockport = reed_count_dpi * 2.0
reed_width_in = finished_width_in * (1 + (weft_crimp / 100.0))
body_warp_ends = math.ceil(epi * reed_width_in)
total_warp_ends = body_warp_ends + int(selvedge_ends)

# Yarn weights
warp_total_yds = total_warp_ends * warp_beam_yds
raw_warp_lbs = warp_total_yds / (warp_ne * YARDS_PER_LB_1NE)
raw_warp_kg = raw_warp_lbs * LBS_TO_KG

sized_warp_lbs = raw_warp_lbs * (1 + (sizing_pct / 100.0))
sized_warp_kg = sized_warp_lbs * LBS_TO_KG

total_picks_order = order_length_yds * 36.0 * ppi
weft_total_yds = ((total_picks_order * reed_width_in) / 36.0) * (
    1 + (waste_pct / 100.0)
)
weft_lbs = weft_total_yds / (weft_ne * YARDS_PER_LB_1NE)
weft_kg = weft_lbs * LBS_TO_KG

total_yarn_lbs = raw_warp_lbs + weft_lbs
total_yarn_kg = raw_warp_kg + weft_kg

# GSM & Cover Factor
warp_gsm = (epi / warp_ne) * (1 + (warp_crimp / 100.0)) * 23.25
weft_gsm = (ppi / weft_ne) * (1 + (weft_crimp / 100.0)) * 23.25
unsized_gsm = warp_gsm + weft_gsm
broker_gsm = ((epi / warp_ne) + (ppi / weft_ne)) * 25.6

warp_in_cloth_kg = sized_warp_kg / (1 + (waste_pct / 100.0))
weft_in_cloth_kg = weft_kg / (1 + (waste_pct / 100.0))
expected_grey_cloth_kg = warp_in_cloth_kg + weft_in_cloth_kg

finished_width_m = finished_width_in * 0.0254
cloth_area_sq_m = order_length_meters * finished_width_m
sized_grey_gsm = (
    (expected_grey_cloth_kg * 1000.0) / cloth_area_sq_m
    if cloth_area_sq_m > 0
    else 0
)

warp_cf = epi / math.sqrt(warp_ne)
weft_cf = ppi / math.sqrt(weft_ne)
cloth_cf = warp_cf + weft_cf - ((warp_cf * weft_cf) / 28.0)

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
    order_length_yds / shed_yds_per_day if shed_yds_per_day > 0 else 0
)
total_gaiting_hrs = beam_count_used * gaiting_hrs
shed_gaiting_days = (
    total_gaiting_hrs / (num_looms * working_hrs_per_day)
    if (num_looms * working_hrs_per_day) > 0
    else 0
)
total_delivery_days = weaving_days + shed_gaiting_days

# Billing & Own-Account Costing
shed_daily_cost = daily_cost * num_looms
total_operating_expense = total_delivery_days * shed_daily_cost

if business_model.startswith("Job-Work"):
    if billing_mode == "Rate per Pick":
        rate_per_meter = ppi * rate_per_pick
        billing_note = f"{ppi:g} PPI × {curr} {rate_per_pick:g}/pick"
    else:
        rate_per_meter = direct_rate_meter
        billing_note = f"Fixed rate ({curr} {rate_per_pick:.4f}/pick equiv.)"
    raw_material_cost_order = 0.0
    sizing_cost_order = 0.0
else:
    rate_per_meter = grey_sell_rate_m
    raw_material_cost_order = (raw_warp_kg * warp_rate_kg) + (
        weft_kg * weft_rate_kg
    )
    sizing_cost_order = raw_warp_kg * sizing_rate_kg
    billing_note = f"Grey Sale @ {curr} {grey_sell_rate_m:,.2f}/m"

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
    else 0
)
shed_daily_net_profit = shed_daily_gross_revenue - shed_daily_cost

# Hisab Check
total_supplied_raw_kg = supplied_warp_kg + supplied_weft_kg
warp_balance_kg = supplied_warp_kg - raw_warp_kg
weft_balance_kg = supplied_weft_kg - weft_kg
net_yarn_balance_kg = total_supplied_raw_kg - total_yarn_kg
cloth_weight_diff_kg = actual_cloth_wt_kg - expected_grey_cloth_kg

if abs(cloth_weight_diff_kg) <= 2.0:
    hisab_status = "BALANCED (Within ±2 kg tolerance)"
elif cloth_weight_diff_kg > 0:
    hisab_status = f"EXCESS CLOTH WEIGHT (+{cloth_weight_diff_kg:.2f} kg)"
else:
    hisab_status = f"SHORTAGE ALERT ({cloth_weight_diff_kg:.2f} kg)"

# Monthly Capacity
gaiting_days_1setup = (
    gaiting_hrs / working_hrs_per_day if working_hrs_per_day > 0 else 0
)
net_monthly_weaving_days = max(0.0, working_days_month - gaiting_days_1setup)
monthly_shed_yds = shed_yds_per_day * net_monthly_weaving_days
monthly_shed_meters = shed_meters_per_day * net_monthly_weaving_days

scale_factor = (
    monthly_shed_yds / order_length_yds if order_length_yds > 0 else 0
)
monthly_warp_kg = raw_warp_kg * scale_factor
monthly_weft_kg = weft_kg * scale_factor
monthly_total_yarn_kg = total_yarn_kg * scale_factor
monthly_warp_lbs = raw_warp_lbs * scale_factor
monthly_weft_lbs = weft_lbs * scale_factor
monthly_total_yarn_lbs = total_yarn_lbs * scale_factor

monthly_yarn_sizing_cost = (
    raw_material_cost_order + sizing_cost_order
) * scale_factor
monthly_gross_billing = monthly_shed_meters * rate_per_meter
monthly_operating_cost = (
    working_days_month * shed_daily_cost
) + monthly_yarn_sizing_cost
monthly_net_profit = monthly_gross_billing - monthly_operating_cost
# --- KEY HIGHLIGHT CARDS (HIGH CONTRAST FOR MOBILE DARK/LIGHT MODE) ---
st.divider()
st.subheader("📊 Production & Financial Snapshot")

m1, m2 = st.columns(2)
with m1:
    st.metric(
        "Cloth Volume & Fanny",
        (
            f"{order_length_meters:,.1f} m"
            if is_indian
            else f"{order_length_yds:,.1f} yds"
        ),
        f"{fanny_count_stockport:.0f}s Fanny ({reed_count_dpi:.1f} DPI)",
    )
    st.metric(
        "Total Raw Yarn Needed",
        (
            f"{total_yarn_kg:,.2f} kg"
            if is_indian
            else f"{total_yarn_lbs:,.2f} lbs"
        ),
        f"Grey GSM: {sized_grey_gsm:.1f} | Base: {unsized_gsm:.1f}",
    )
with m2:
    st.metric(
        "Order Net Profit",
        f"{curr} {net_profit_order:,.2f}",
        f"Cost/m: {curr} {cost_per_meter_produced:,.2f} ({total_delivery_days:.2f} days)",
    )
    st.metric(
        f"Monthly Net Profit ({int(num_looms)} Looms)",
        f"{curr} {monthly_net_profit:,.2f}",
        f"{monthly_shed_meters:,.0f} m/mo ({int(working_days_month)} days)",
    )

loom_label = f"{int(num_looms)} LOOM{'S' if num_looms > 1 else ''}"
beam_word = "beam" if beam_count_used == 1 else "beams"

if is_indian:
    order_vol_str = (
        f"{order_length_meters:,.1f} meters ({order_length_yds:,.1f} yards)"
    )
    reed_str = (
        f"{fanny_count_stockport:.0f}s Fanny / {reed_count_dpi:.1f} DPI "
        f"({int(ends_per_dent)} ends/dent)"
    )
    beam_str = (
        f"{warp_beam_meters:,.1f} meters ({beam_meters_each:,.1f} m/beam "
        f"across {beam_count_used} {beam_word})"
    )
    warp_wt_str = f"{raw_warp_kg:,.2f} kg  |  {raw_warp_lbs:,.2f} lbs"
    sized_wt_str = (
        f"{sized_warp_kg:,.2f} kg  |  {sized_warp_lbs:,.2f} lbs "
        f"(@ {sizing_pct}% starch)"
    )
    weft_wt_str = f"{weft_kg:,.2f} kg  |  {weft_lbs:,.2f} lbs"
    tot_wt_str = f"{total_yarn_kg:,.2f} kg  |  {total_yarn_lbs:,.2f} lbs"
    out_1loom_str = (
        f"{meters_per_day_1loom:.2f} m/day  ({yds_per_day_1loom:.2f} yds/day)"
    )
    out_shed_str = (
        f"{shed_meters_per_day:.2f} m/day  ({shed_yds_per_day:.2f} yds/day)"
    )
    month_cap_str = (
        f"{monthly_shed_meters:,.1f} meters  ({monthly_shed_yds:,.1f} yards)"
    )
    month_yarn_str = (
        f"{monthly_total_yarn_kg:,.2f} kg total "
        f"(Warp: {monthly_warp_kg:,.2f} kg | Weft: {monthly_weft_kg:,.2f} kg)"
    )
else:
    order_vol_str = (
        f"{order_length_yds:,.1f} yards ({order_length_meters:,.1f} meters)"
    )
    reed_str = (
        f"{reed_count_dpi:.1f} DPI / {fanny_count_stockport:.0f}s Fanny "
        f"({int(ends_per_dent)} ends/dent)"
    )
    beam_str = (
        f"{warp_beam_yds:,.1f} yards ({beam_yds_each:,.1f} yds/beam "
        f"across {beam_count_used} {beam_word})"
    )
    warp_wt_str = f"{raw_warp_lbs:,.2f} lbs  |  {raw_warp_kg:,.2f} kg"
    sized_wt_str = (
        f"{sized_warp_lbs:,.2f} lbs  |  {sized_warp_kg:,.2f} kg "
        f"(@ {sizing_pct}% starch)"
    )
    weft_wt_str = f"{weft_lbs:,.2f} lbs  |  {weft_kg:,.2f} kg"
    tot_wt_str = f"{total_yarn_lbs:,.2f} lbs  |  {total_yarn_kg:,.2f} kg"
    out_1loom_str = (
        f"{yds_per_day_1loom:.2f} yds/day  ({meters_per_day_1loom:.2f} m/day)"
    )
    out_shed_str = (
        f"{shed_yds_per_day:.2f} yds/day  ({shed_meters_per_day:.2f} m/day)"
    )
    month_cap_str = (
        f"{monthly_shed_yds:,.1f} yards  ({monthly_shed_meters:,.1f} meters)"
    )
    month_yarn_str = (
        f"{monthly_total_yarn_lbs:,.2f} lbs total "
        f"(Warp: {monthly_warp_lbs:,.2f} lbs | Weft: {monthly_weft_lbs:,.2f} lbs)"
    )

yarn_bal_label = "Surplus" if net_yarn_balance_kg >= 0 else "Shortage"
report = (
    "===========================================================================\n"
    f"        SHUTTLE POWER LOOM - PRODUCTION, HISAB & CAPACITY REPORT ({loom_label})\n"
    "===========================================================================\n"
    f"Unit & Mode    : {unit_system} | {order_mode}\n"
    f"Fabric Spec    : {fabric_spec_header} | Finished Width: {finished_width_in:g}\"\n"
    f"Cloth Volume   : {order_vol_str}\n"
    "---------------------------------------------------------------------------\n\n"
    "1. REED & WARP BEAM PREPARATION (FOR CURRENT ORDER)\n"
    f"   • Reed / Fanny Needed    : {reed_str}\n"
    f"   • Reed Width (Spread)    : {reed_width_in:.2f} inches (incl. {weft_crimp}% weft crimp)\n"
    f"   • Body Warp Ends         : {body_warp_ends:,} ends\n"
    f"   • Total Warp Ends        : {total_warp_ends:,} ends (incl. {int(selvedge_ends)} selvedge)\n"
    f"   • Total Warp Beam Length : {beam_str}\n\n"
    "2. RAW YARN & SIZING REQUIREMENTS (FOR CURRENT ORDER)\n"
    f"   • Raw Warp Yarn Needed   : {warp_wt_str}\n"
    f"   • Sized Warp Weight      : {sized_wt_str}\n"
    f"   • Weft Yarn Needed       : {weft_wt_str}\n"
    f"   • TOTAL RAW YARN         : {tot_wt_str}\n\n"
    "3. FABRIC QUALITY & DENSITY METRICS\n"
    f"   • Unsized Base GSM       : {unsized_gsm:.1f} g/m² (exact crimp formula)\n"
    f"   • Quick Broker GSM (25.6): {broker_gsm:.1f} g/m² (market shortcut formula)\n"
    f"   • Sized Grey GSM (Loom)  : {sized_grey_gsm:.1f} g/m² (incl. {sizing_pct}% starch & selvedge)\n"
    f"   • Warp / Weft Cover      : K1 = {warp_cf:.2f}  |  K2 = {weft_cf:.2f}\n"
    f"   • Cloth Cover Factor     : {cloth_cf:.2f} (Standard plain weave: 18–24)\n\n"
    f"4. SHUTTLE LOOM PRODUCTION SCHEDULE ({loom_label})\n"
    f"   • Speed & Efficiency     : {rpm:g} RPM @ {eff_pct:g}% efficiency ({working_hrs_per_day:g} hrs/day)\n"
    f"   • 1-Loom Daily Output    : {out_1loom_str}\n"
    f"   • Total Shed Daily Output: {out_shed_str}\n"
    f"   • Pure Weaving Time      : {weaving_days:.2f} days\n"
    f"   • Beam Gaiting/Knotting  : {shed_gaiting_days:.2f} days ({beam_count_used} {beam_word} × {gaiting_hrs:g} hrs across {int(num_looms)} looms)\n"
    f"   • TOTAL DELIVERY TIME    : {total_delivery_days:.2f} days (including setup downtime)\n\n"
    "5. ORDER BILLING, COSTING & PROFITABILITY\n"
    f"   • Business Model         : {business_model}\n"
    f"   • Rate / Selling Price   : {curr} {rate_per_meter:,.2f} / meter  ({billing_note})\n"
    f"   • Gross Order Revenue    : {curr} {gross_revenue_order:,.2f}\n"
    f"   • Yarn & Sizing Cost     : {curr} {(raw_material_cost_order + sizing_cost_order):,.2f} (Warp+Weft: {curr} {raw_material_cost_order:,.2f} | Sizing: {curr} {sizing_cost_order:,.2f})\n"
    f"   • Loom Operating Cost    : {curr} {total_operating_expense:,.2f} ({total_delivery_days:.2f} days @ {curr} {shed_daily_cost:,.2f}/day)\n"
    f"   • Break-Even Cost / Meter: {curr} {cost_per_meter_produced:,.2f} / meter\n"
    f"   • EST. ORDER NET PROFIT  : {curr} {net_profit_order:,.2f}\n\n"
    "6. MERCHANT YARN RECONCILIATION (HISAB CHECK)\n"
    f"   • Warp Supplied vs Needed: {supplied_warp_kg:,.2f} kg supplied vs {raw_warp_kg:,.2f} kg needed ({warp_balance_kg:+.2f} kg)\n"
    f"   • Weft Supplied vs Needed: {supplied_weft_kg:,.2f} kg supplied vs {weft_kg:,.2f} kg needed ({weft_balance_kg:+.2f} kg)\n"
    f"   • Net Raw Yarn Balance   : {net_yarn_balance_kg:+.2f} kg ({yarn_bal_label})\n"
    f"   • Expected Grey Cloth Wt : {expected_grey_cloth_kg:,.2f} kg (incl. {sizing_pct}% starch, excl. {waste_pct}% waste)\n"
    f"   • Actual Cloth Delivered : {actual_cloth_wt_kg:,.2f} kg ({cloth_weight_diff_kg:+.2f} kg variance)\n"
    f"   • HISAB STATUS           : {hisab_status}\n\n"
    f"7. MONTHLY SHED CAPACITY PLANNING ({working_days_month:g} WORKING DAYS/MONTH)\n"
    f"   • Active Weaving Days    : {net_monthly_weaving_days:.2f} days (after {gaiting_days_1setup:.2f} days beam setup)\n"
    f"   • Monthly Cloth Capacity : {month_cap_str}\n"
    f"   • Monthly Yarn Required  : {month_yarn_str}\n"
    f"   • Monthly Gross Revenue  : {curr} {monthly_gross_billing:,.2f}\n"
    f"   • Monthly Total Cost     : {curr} {monthly_operating_cost:,.2f} (Shed + Yarn/Sizing)\n"
    f"   • EST. MONTHLY NET PROFIT: {curr} {monthly_net_profit:,.2f} / month\n"
    "===========================================================================\n"
)

st.subheader("📄 Complete Production & Hisab Report")
st.code(report, language="text")

csv_row = {
    "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "Business_Model": business_model,
    "Unit_System": unit_system,
    "Order_Mode": order_mode,
    "Construction": fabric_spec_header,
    "Finished_Width_In": round(finished_width_in, 2),
    "Fanny_Stockport": round(fanny_count_stockport, 1),
    "Total_Warp_Ends": total_warp_ends,
    "Num_Beams": beam_count_used,
    "Meters_Per_Beam": round(beam_meters_each, 2),
    "Order_Meters": round(order_length_meters, 2),
    "Raw_Warp_Kg": round(raw_warp_kg, 2),
    "Sized_Warp_Kg": round(sized_warp_kg, 2),
    "Weft_Kg": round(weft_kg, 2),
    "Total_Yarn_Kg": round(total_yarn_kg, 2),
    "Unsized_GSM": round(unsized_gsm, 2),
    "Quick_Broker_GSM_25_6": round(broker_gsm, 2),
    "Sized_Grey_GSM": round(sized_grey_gsm, 2),
    "Active_Looms": int(num_looms),
    "Total_Delivery_Days": round(total_delivery_days, 2),
    "Rate_Or_Sell_Price_M": round(rate_per_meter, 2),
    "Break_Even_Cost_M": round(cost_per_meter_produced, 2),
    "Yarn_And_Sizing_Cost": round(
        raw_material_cost_order + sizing_cost_order, 2
    ),
    "Order_Gross_Revenue": round(gross_revenue_order, 2),
    "Order_Net_Profit": round(net_profit_order, 2),
    "Expected_Cloth_Kg": round(expected_grey_cloth_kg, 2),
    "Actual_Cloth_Kg": round(actual_cloth_wt_kg, 2),
    "Cloth_Wt_Variance_Kg": round(cloth_weight_diff_kg, 2),
    "Monthly_Meters": round(monthly_shed_meters, 2),
    "Monthly_Net_Profit": round(monthly_net_profit, 2),
}

csv_buffer = io.StringIO()
writer = csv.DictWriter(csv_buffer, fieldnames=list(csv_row.keys()))
writer.writeheader()
writer.writerow(csv_row)

dl_c1, dl_c2 = st.columns(2)
with dl_c1:
    st.download_button(
        label="⬇️ Download Report (.txt)",
        data=report.encode("utf-8"),
        file_name="shuttle_loom_production_hisab.txt",
        mime="text/plain",
        use_container_width=True,
    )
with dl_c2:
    st.download_button(
        label="⬇️ Download Excel / CSV (.csv)",
        data=csv_buffer.getvalue().encode("utf-8-sig"),
        file_name="shuttle_loom_quote.csv",
        mime="text/csv",
        use_container_width=True,
    )
