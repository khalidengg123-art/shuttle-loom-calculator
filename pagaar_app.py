import csv
from datetime import date, datetime, timedelta
import io
import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(
    page_title="Shuttle Loom Weekly Pagaar (Payroll)",
    page_icon="👷",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# High-contrast mobile styling for Light & Dark mode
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
def get_supabase():
    try:
        return create_client(
            st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"]
        )
    except Exception:
        return None


supabase = get_supabase()

st.title("👷 Shuttle Loom Weekly Pagaar (Payroll)")
st.caption(
    "Loom-Wise Taggi Meter Tracking, Badli Substitute Management & Weekly Net Pagaar"
)

if supabase is None:
    st.error(
        "Supabase credentials missing. Add SUPABASE_URL and SUPABASE_KEY in Streamlit Secrets."
    )
    st.stop()


def fetch_workers():
    res = (
        supabase.table("workers")
        .select("*")
        .eq("is_active", True)
        .order("worker_name")
        .execute()
    )
    return res.data or []


def fetch_rates():
    res = (
        supabase.table("worker_rate_chart")
        .select("*")
        .order("quality_name")
        .execute()
    )
    return res.data or []


def parse_loom_list(loom_str):
    """Converts '1-8' or '1, 2, 5-8' into a sorted list of unique loom numbers."""
    looms = set()
    for part in str(loom_str).replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-")
            if len(bounds) == 2 and bounds[0].isdigit() and bounds[1].isdigit():
                start_l, end_l = int(bounds[0]), int(bounds[1])
                if start_l <= end_l and (end_l - start_l) <= 500:
                    looms.update(range(start_l, end_l + 1))
        elif part.isdigit():
            looms.add(int(part))
    return sorted(looms)
tab_entry, tab_adv, tab_pagaar, tab_setup = st.tabs(
    [
        "1️⃣ Daily Taggi Entry",
        "2️⃣ Advance (Kharchi)",
        "3️⃣ Weekly Pagaar Sheet",
        "4️⃣ Workers & Rate Chart",
    ]
)

workers_list = fetch_workers()
rates_list = fetch_rates()
worker_names = [w["worker_name"] for w in workers_list]
worker_map = {w["worker_name"]: w for w in workers_list}
rate_map = {r["quality_name"]: r for r in rates_list}

# ==============================================================================
# TAB 1: DAILY LOOM-WISE TAGGI ENTRY (DAY & NIGHT SHIFT)
# ==============================================================================
with tab_entry:
    st.subheader("Log Loom-Wise Taggi Meters (Shift-Wise)")

    if not worker_names or not rate_map:
        st.warning(
            "First add at least 1 Worker and 1 Fabric Rate in Tab 4 ('Workers & Rate Chart')."
        )
    else:
        ec1, ec2, ec3 = st.columns(3)
        with ec1:
            work_date = st.date_input("Work Date", value=date.today())
            selected_worker = st.selectbox(
                "Actual Weaver (Regular / Badli)", worker_names
            )
        with ec2:
            shift_name = st.selectbox(
                "Shift", ["Day Shift (Morning)", "Night Shift"]
            )
            shift_hours = st.selectbox("Shift Duration (Hrs)", [8, 12], index=0)
        with ec3:
            selected_quality = st.selectbox(
                "Fabric Quality", list(rate_map.keys())
            )
            q_info = rate_map[selected_quality]
            rate_m = float(q_info["rate_per_meter"])
            st.info(
                f"Worker Rate: **₹ {rate_m:.2f} / meter** ({q_info['ppi']} PPI × ₹ {q_info['rate_per_pick']}/pick)"
            )

        default_loom_txt = (
            worker_map[selected_worker].get("default_looms") or "1-8"
        )
        loom_range_input = st.text_input(
            "Loom Numbers Operated This Shift (e.g., '1-8' or '1, 2, 5-10' — supports any loom count)",
            value=default_loom_txt,
        )
        parsed_looms = parse_loom_list(loom_range_input)

        if not parsed_looms:
            st.error(
                "Enter valid loom numbers (for example: 1-8 or 101-106)."
            )
        else:
            st.markdown(
                f"**Enter Taggi Meters for Each of the {len(parsed_looms)} Looms Below:**"
            )
            initial_df = pd.DataFrame(
                {
                    "Loom No.": parsed_looms,
                    "Taggi Meters": [0.0] * len(parsed_looms),
                }
            )
            edited_df = st.data_editor(
                initial_df,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Loom No.": st.column_config.NumberColumn(
                        "Loom No.", disabled=True, format="%d"
                    ),
                    "Taggi Meters": st.column_config.NumberColumn(
                        "Taggi Meters (m)",
                        min_value=0.0,
                        step=0.5,
                        format="%.2f",
                    ),
                },
                key=f"editor_{selected_worker}_{loom_range_input}",
            )

            valid_rows = edited_df[edited_df["Taggi Meters"] > 0]
            total_shift_meters = float(valid_rows["Taggi Meters"].sum())
            total_shift_wage = total_shift_meters * rate_m

            sc1, sc2, sc3 = st.columns(3)
            sc1.metric("Looms With Production", f"{len(valid_rows)} Looms")
            sc2.metric("Total Shift Taggi", f"{total_shift_meters:,.2f} m")
            sc3.metric("Shift Gross Wage", f"₹ {total_shift_wage:,.2f}")

            if st.button(
                "💾 Save Shift Taggi Entries",
                type="primary",
                use_container_width=True,
            ):
                if valid_rows.empty:
                    st.error(
                        "Please enter Taggi Meters (> 0) for at least one loom."
                    )
                else:
                    rows_to_insert = []
                    for _, row in valid_rows.iterrows():
                        m_val = float(row["Taggi Meters"])
                        rows_to_insert.append(
                            {
                                "work_date": str(work_date),
                                "shift_name": shift_name,
                                "shift_hours": int(shift_hours),
                                "loom_number": int(row["Loom No."]),
                                "worker_name": selected_worker,
                                "quality_name": selected_quality,
                                "taggi_meters": round(m_val, 2),
                                "worker_rate_meter": round(rate_m, 4),
                                "gross_wage": round(m_val * rate_m, 2),
                            }
                        )
                    supabase.table("loom_taggi_logs").insert(
                        rows_to_insert
                    ).execute()
                    st.success(
                        f"Saved {len(rows_to_insert)} loom entries ({total_shift_meters:,.2f} m | ₹ {total_shift_wage:,.2f}) for {selected_worker}!"
                    )

    st.divider()
    st.markdown("**Recent Shift Logs (View / Delete Mistakes)**")
    recent_logs = (
        supabase.table("loom_taggi_logs")
        .select("*")
        .order("id", desc=True)
        .limit(30)
        .execute()
        .data
        or []
    )
    if recent_logs:
        logs_df = pd.DataFrame(recent_logs)[
            [
                "id",
                "work_date",
                "shift_name",
                "loom_number",
                "worker_name",
                "quality_name",
                "taggi_meters",
                "gross_wage",
            ]
        ]
        st.dataframe(logs_df, use_container_width=True, hide_index=True)

        del_c1, del_c2 = st.columns([2, 1])
        with del_c1:
            del_log_id = st.selectbox(
                "Select Log ID to Delete",
                [r["id"] for r in recent_logs],
                format_func=lambda x: f"ID #{x}",
            )
        with del_c2:
            st.write("")
            if st.button("🗑️ Delete Log Entry", use_container_width=True):
                supabase.table("loom_taggi_logs").delete().eq(
                    "id", del_log_id
                ).execute()
                st.rerun()
# ==============================================================================
# TAB 2: MID-WEEK ADVANCE (KHARCHI / UPAD) LEDGER
# ==============================================================================
with tab_adv:
    st.subheader("Record Worker Advance (Kharchi / Upad)")

    if not worker_names:
        st.warning("Add workers in Tab 4 first.")
    else:
        ac1, ac2 = st.columns(2)
        with ac1:
            adv_date = st.date_input(
                "Advance Date", value=date.today(), key="adv_date"
            )
            adv_worker = st.selectbox(
                "Select Worker", worker_names, key="adv_worker"
            )
        with ac2:
            adv_amount = st.number_input(
                "Advance Amount (₹)", min_value=1.0, value=500.0, step=100.0
            )
            adv_remarks = st.text_input(
                "Remarks (Optional)", placeholder="e.g. Mid-week kharchi"
            )

        if st.button(
            "💸 Save Advance Entry", type="primary", use_container_width=True
        ):
            supabase.table("worker_advances").insert(
                {
                    "advance_date": str(adv_date),
                    "worker_name": adv_worker,
                    "amount": round(float(adv_amount), 2),
                    "remarks": adv_remarks.strip() or "Weekly Advance",
                }
            ).execute()
            st.success(
                f"Recorded ₹ {adv_amount:,.2f} advance for {adv_worker}."
            )

    st.divider()
    st.markdown("**Recent Advance Entries**")
    recent_adv = (
        supabase.table("worker_advances")
        .select("*")
        .order("id", desc=True)
        .limit(30)
        .execute()
        .data
        or []
    )
    if recent_adv:
        adv_df = pd.DataFrame(recent_adv)[
            ["id", "advance_date", "worker_name", "amount", "remarks"]
        ]
        st.dataframe(adv_df, use_container_width=True, hide_index=True)

        da1, da2 = st.columns([2, 1])
        with da1:
            del_adv_id = st.selectbox(
                "Select Advance ID to Delete",
                [a["id"] for a in recent_adv],
                format_func=lambda x: f"Advance ID #{x}",
            )
        with da2:
            st.write("")
            if st.button("🗑️ Delete Advance", use_container_width=True):
                supabase.table("worker_advances").delete().eq(
                    "id", del_adv_id
                ).execute()
                st.rerun()
# ==============================================================================
# TAB 3: WEEKLY PAGAAR CALCULATION & PAYOUT SHEET
# ==============================================================================
with tab_pagaar:
    st.subheader("Weekly Worker Pagaar Settlement Sheet")

    today = date.today()
    default_start = today - timedelta(days=today.weekday())
    default_end = default_start + timedelta(days=6)

    wc1, wc2 = st.columns(2)
    with wc1:
        week_start = st.date_input("Week Start Date", value=default_start)
    with wc2:
        week_end = st.date_input("Week End Date", value=default_end)

    if week_start > week_end:
        st.error("Week Start Date must be on or before Week End Date.")
    else:
        week_logs = (
            supabase.table("loom_taggi_logs")
            .select("*")
            .gte("work_date", str(week_start))
            .lte("work_date", str(week_end))
            .execute()
            .data
            or []
        )
        week_advs = (
            supabase.table("worker_advances")
            .select("*")
            .gte("advance_date", str(week_start))
            .lte("advance_date", str(week_end))
            .execute()
            .data
            or []
        )

        if not week_logs and not week_advs:
            st.info(
                f"No production or advance records found between {week_start} and {week_end}."
            )
        else:
            logs_df = pd.DataFrame(week_logs)
            advs_df = pd.DataFrame(week_advs)

            # Dynamic active loom count from actual logged entries this week
            active_looms_set = (
                sorted(logs_df["loom_number"].unique().tolist())
                if not logs_df.empty
                else []
            )

            all_week_workers = sorted(
                set(
                    (
                        logs_df["worker_name"].tolist()
                        if not logs_df.empty
                        else []
                    )
                    + (
                        advs_df["worker_name"].tolist()
                        if not advs_df.empty
                        else []
                    )
                )
            )

            summary_rows = []
            for w_name in all_week_workers:
                w_type = worker_map.get(w_name, {}).get(
                    "worker_type", "Regular"
                )
                if not logs_df.empty:
                    w_logs = logs_df[logs_df["worker_name"] == w_name]
                    tot_meters = float(w_logs["taggi_meters"].sum())
                    gross_pay = float(w_logs["gross_wage"].sum())
                    looms_worked = sorted(
                        w_logs["loom_number"].unique().tolist()
                    )
                    looms_str = ", ".join(str(x) for x in looms_worked)
                    shifts_worked = len(
                        w_logs[["work_date", "shift_name"]].drop_duplicates()
                    )
                else:
                    tot_meters = 0.0
                    gross_pay = 0.0
                    looms_str = "-"
                    shifts_worked = 0

                if not advs_df.empty:
                    tot_adv = float(
                        advs_df[advs_df["worker_name"] == w_name][
                            "amount"
                        ].sum()
                    )
                else:
                    tot_adv = 0.0

                net_payable = gross_pay - tot_adv
                summary_rows.append(
                    {
                        "Worker Name": w_name,
                        "Type": w_type,
                        "Shifts": shifts_worked,
                        "Looms Worked": looms_str,
                        "Total Taggi (m)": round(tot_meters, 2),
                        "Gross Pagaar (₹)": round(gross_pay, 2),
                        "Advance Deducted (₹)": round(tot_adv, 2),
                        "Net Payable Pagaar (₹)": round(net_payable, 2),
                    }
                )

            pagaar_df = pd.DataFrame(summary_rows)

            tot_m_all = pagaar_df["Total Taggi (m)"].sum()
            tot_gross_all = pagaar_df["Gross Pagaar (₹)"].sum()
            tot_adv_all = pagaar_df["Advance Deducted (₹)"].sum()
            tot_net_all = pagaar_df["Net Payable Pagaar (₹)"].sum()

            pm1, pm2 = st.columns(2)
            with pm1:
                st.metric(
                    "Active Looms & Weavers",
                    f"{len(active_looms_set)} Looms | {len(all_week_workers)} Workers",
                    f"Total Taggi: {tot_m_all:,.2f} meters",
                )
            with pm2:
                st.metric(
                    "Total Net Cash Payout",
                    f"₹ {tot_net_all:,.2f}",
                    f"Gross: ₹ {tot_gross_all:,.2f} | Adv: ₹ {tot_adv_all:,.2f}",
                )

            st.dataframe(pagaar_df, use_container_width=True, hide_index=True)

            # Printable Individual Worker Pay Slips
            slip_lines = [
                "=================================================================",
                f"   WEEKLY WORKER PAGAAR SLIPS ({week_start} to {week_end})",
                "=================================================================",
            ]
            for r in summary_rows:
                slip_lines.extend(
                    [
                        f"Worker : {r['Worker Name']} ({r['Type']}) | Shifts: {r['Shifts']}",
                        f"Looms  : {r['Looms Worked']}",
                        f"Meters : {r['Total Taggi (m)']:,.2f} m  |  Gross Wage : ₹ {r['Gross Pagaar (₹)']:,.2f}",
                        f"Advance: - ₹ {r['Advance Deducted (₹)']:,.2f}  |  NET PAGAAR : ₹ {r['Net Payable Pagaar (₹)']:,.2f}",
                        "-----------------------------------------------------------------",
                    ]
                )
            slip_text = "\n".join(slip_lines)

            dl1, dl2 = st.columns(2)
            with dl1:
                st.download_button(
                    "⬇️ Download Pagaar Excel/CSV",
                    data=pagaar_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"weekly_pagaar_{week_start}_to_{week_end}.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            with dl2:
                st.download_button(
                    "⬇️ Download Printable Pay Slips (.txt)",
                    data=slip_text.encode("utf-8"),
                    file_name=f"worker_payslips_{week_start}_to_{week_end}.txt",
                    mime="text/plain",
                    use_container_width=True,
                )
# ==============================================================================
# TAB 4: WORKERS MASTER & WORKER PIECE-RATE CHART
# ==============================================================================
with tab_setup:
    st.subheader("A. Manage Weavers (Regular & Badli Substitutes)")

    wc1, wc2 = st.columns(2)
    with wc1:
        new_w_name = st.text_input(
            "Worker Full Name", placeholder="e.g. Ramesh Yadav"
        )
        new_w_type = st.selectbox(
            "Worker Category", ["Regular", "Badli (Substitute)"]
        )
    with wc2:
        new_w_phone = st.text_input(
            "Mobile Number (Optional)", placeholder="e.g. 98230XXXXX"
        )
        new_w_looms = st.text_input(
            "Default Assigned Looms (Optional)",
            placeholder="e.g. 1-8 or 9-16",
        )

    if st.button("➕ Add / Update Worker", use_container_width=True):
        if not new_w_name.strip():
            st.error("Worker Name is required.")
        else:
            supabase.table("workers").upsert(
                {
                    "worker_name": new_w_name.strip(),
                    "worker_type": new_w_type,
                    "phone": new_w_phone.strip(),
                    "default_looms": new_w_looms.strip(),
                    "is_active": True,
                },
                on_conflict="worker_name",
            ).execute()
            st.success(f"Saved worker '{new_w_name.strip()}'!")
            st.rerun()

    if workers_list:
        st.dataframe(
            pd.DataFrame(workers_list)[
                ["worker_name", "worker_type", "default_looms", "phone"]
            ],
            use_container_width=True,
            hide_index=True,
        )

    st.divider()
    st.subheader("B. Worker Piece-Rate Chart (Pick Rate or Meter Rate)")

    rc1, rc2 = st.columns(2)
    with rc1:
        q_name = st.text_input(
            "Fabric Quality Name", placeholder="e.g. 40x60 Poplin (68x68)"
        )
        q_ppi = st.number_input(
            "Picks Per Inch (PPI)", min_value=1.0, value=68.0, step=1.0
        )
    with rc2:
        rate_basis = st.selectbox(
            "Worker Wage Basis",
            ["Rate per Pick (₹/pick)", "Fixed Rate per Meter (₹/m)"],
        )
        if rate_basis.startswith("Rate per Pick"):
            w_pick_rate = st.number_input(
                "Worker Rate per Pick (₹)",
                min_value=0.001,
                value=0.045,
                step=0.005,
                format="%.4f",
            )
            w_meter_rate = round(q_ppi * w_pick_rate, 4)
            st.caption(f"Calculated Worker Rate: **₹ {w_meter_rate:.2f} / meter**")
        else:
            w_meter_rate = st.number_input(
                "Worker Fixed Rate / Meter (₹)",
                min_value=0.01,
                value=3.06,
                step=0.10,
            )
            w_pick_rate = round(w_meter_rate / q_ppi, 5)

    if st.button("➕ Save Quality Rate", use_container_width=True):
        if not q_name.strip():
            st.error("Fabric Quality Name is required.")
        else:
            supabase.table("worker_rate_chart").upsert(
                {
                    "quality_name": q_name.strip(),
                    "ppi": float(q_ppi),
                    "rate_per_pick": float(w_pick_rate),
                    "rate_per_meter": float(w_meter_rate),
                },
                on_conflict="quality_name",
            ).execute()
            st.success(
                f"Saved rate for '{q_name.strip()}' (₹ {w_meter_rate:.2f}/m)!"
            )
            st.rerun()

    if rates_list:
        st.dataframe(
            pd.DataFrame(rates_list)[
                ["quality_name", "ppi", "rate_per_pick", "rate_per_meter"]
            ],
            use_container_width=True,
            hide_index=True,
        )
