from datetime import date, timedelta
import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(
    page_title="Shuttle Loom Weekly Pagaar (Payroll)",
    page_icon="👷",
    layout="wide",
    initial_sidebar_state="collapsed",
)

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
    except Exception as e:
        st.error(f"Database connection failed: {e}")
        return None


supabase = get_supabase()

st.title("👷 Shuttle Loom Weekly Pagaar (Payroll)")
st.caption(
    "Loom-Wise Taggi Meter Tracking, Badli Substitute Management & Weekly Net Pagaar"
)

if supabase is None:
    st.stop()

# Optional PIN protection if SHED_PIN is set in Streamlit Secrets
required_pin = st.secrets.get("SHED_PIN", "")
if required_pin:
    if not st.session_state.get("pin_verified", False):
        pin_in = st.text_input("🔒 Enter Shed Admin PIN", type="password")
        if st.button("Unlock Payroll"):
            if pin_in == str(required_pin):
                st.session_state["pin_verified"] = True
                st.rerun()
            else:
                st.error("Incorrect PIN.")
        st.stop()

# Display persistent confirmation message after rerun
if "flash_msg" in st.session_state:
    st.success(st.session_state.pop("flash_msg"))


def fetch_all_workers():
    res = (
        supabase.table("workers")
        .select("*")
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


def fetch_paginated_logs(start_dt, end_dt):
    rows, offset = [], 0
    while True:
        batch = (
            supabase.table("loom_taggi_logs")
            .select("*")
            .gte("work_date", str(start_dt))
            .lte("work_date", str(end_dt))
            .order("id")
            .range(offset, offset + 999)
            .execute()
            .data
            or []
        )
        rows.extend(batch)
        if len(batch) < 1000:
            break
        offset += 1000
    return rows


def fetch_paginated_advances(start_dt, end_dt):
    rows, offset = [], 0
    while True:
        batch = (
            supabase.table("worker_advances")
            .select("*")
            .gte("advance_date", str(start_dt))
            .lte("advance_date", str(end_dt))
            .order("id")
            .range(offset, offset + 999)
            .execute()
            .data
            or []
        )
        rows.extend(batch)
        if len(batch) < 1000:
            break
        offset += 1000
    return rows


def parse_loom_list(loom_str):
    looms, ignored = set(), []
    for part in str(loom_str).replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-")
            if len(bounds) == 2 and bounds[0].isdigit() and bounds[1].isdigit():
                start_l, end_l = int(bounds[0]), int(bounds[1])
                if start_l <= end_l and (end_l - start_l) <= 500:
                    looms.update(range(start_l, end_l + 1))
                else:
                    ignored.append(part)
            else:
                ignored.append(part)
        elif part.isdigit():
            looms.add(int(part))
        else:
            ignored.append(part)
    return sorted(looms), ignored
tab_entry, tab_adv, tab_pagaar, tab_setup = st.tabs(
    [
        "1️⃣ Daily Taggi Entry",
        "2️⃣ Advance (Kharchi)",
        "3️⃣ Weekly Pagaar Sheet",
        "4️⃣ Workers & Rate Chart",
    ]
)

all_workers = fetch_all_workers()
active_workers = [w for w in all_workers if w.get("is_active", True)]
rates_list = fetch_rates()

active_worker_names = [w["worker_name"] for w in active_workers]
all_worker_map = {w["worker_name"]: w for w in all_workers}
rate_map = {r["quality_name"]: r for r in rates_list}

# ==============================================================================
# TAB 1: DAILY LOOM-WISE TAGGI ENTRY (ATOMIC UPSERT & DUPLICATE PROTECTION)
# ==============================================================================
with tab_entry:
    st.subheader("Log Loom-Wise Taggi Meters (Shift-Wise)")

    if not active_worker_names or not rate_map:
        st.warning(
            "First add at least 1 Worker and 1 Fabric Rate in Tab 4 ('Workers & Rate Chart')."
        )
    else:
        ec1, ec2, ec3 = st.columns(3)
        with ec1:
            work_date = st.date_input("Work Date", value=date.today())
            selected_worker = st.selectbox(
                "Actual Weaver (Regular / Badli)", active_worker_names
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
            all_worker_map[selected_worker].get("default_looms") or "1-8"
        )
        loom_range_input = st.text_input(
            "Loom Numbers Operated This Shift (e.g., '1-8' or '1, 2, 5-10')",
            value=default_loom_txt,
        )
        parsed_looms, ignored_parts = parse_loom_list(loom_range_input)

        if ignored_parts:
            st.warning(f"Ignored invalid loom entries: {', '.join(ignored_parts)}")

        if not parsed_looms:
            st.error("Enter valid loom numbers (for example: 1-8 or 101-106).")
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

            overwrite_dups = st.checkbox(
                "⚠️ Overwrite existing entries if this Date + Shift + Loom is already saved",
                value=False,
            )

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
                    loom_nums = [
                        int(r["Loom No."]) for _, r in valid_rows.iterrows()
                    ]
                    existing = (
                        supabase.table("loom_taggi_logs")
                        .select("id, loom_number, worker_name, taggi_meters")
                        .eq("work_date", str(work_date))
                        .eq("shift_name", shift_name)
                        .in_("loom_number", loom_nums)
                        .execute()
                        .data
                        or []
                    )

                    if existing and not overwrite_dups:
                        dup_list = ", ".join(
                            f"Loom {e['loom_number']} ({e['worker_name']}: {e['taggi_meters']}m)"
                            for e in existing
                        )
                        st.error(
                            f"Duplicate blocked! Already saved for {work_date} ({shift_name}): {dup_list}. "
                            "Check the 'Overwrite existing entries' box above if you want to replace them."
                        )
                    else:
                        rows_to_upsert = []
                        for _, row in valid_rows.iterrows():
                            m_val = float(row["Taggi Meters"])
                            rows_to_upsert.append(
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
                        supabase.table("loom_taggi_logs").upsert(
                            rows_to_upsert,
                            on_conflict="work_date,shift_name,loom_number",
                        ).execute()
                        action_word = (
                            "Overwrote & saved" if existing else "Saved"
                        )
                        st.session_state["flash_msg"] = (
                            f"{action_word} {len(rows_to_upsert)} loom entries ({total_shift_meters:,.2f} m | ₹ {total_shift_wage:,.2f}) for {selected_worker}!"
                        )
                        st.rerun()
    # --- SEARCH & INLINE EDIT EXISTING SHIFT RECORDS ---
    st.divider()
    st.subheader("🔍 Search, Edit or Delete Existing Shift Records")

    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        filter_date = st.date_input(
            "Filter by Date", value=date.today(), key="filter_log_date"
        )
    with fc2:
        filter_worker = st.selectbox(
            "Filter by Worker",
            ["All Workers"] + active_worker_names,
            key="filter_log_worker",
        )
    with fc3:
        filter_shift = st.selectbox(
            "Filter by Shift",
            ["All Shifts", "Day Shift (Morning)", "Night Shift"],
            key="filter_log_shift",
        )

    q = (
        supabase.table("loom_taggi_logs")
        .select("*")
        .eq("work_date", str(filter_date))
    )
    if filter_worker != "All Workers":
        q = q.eq("worker_name", filter_worker)
    if filter_shift != "All Shifts":
        q = q.eq("shift_name", filter_shift)

    matched_logs = q.order("loom_number").execute().data or []

    if not matched_logs:
        st.info("No shift records found for this filter.")
    else:
        edit_df = pd.DataFrame(matched_logs)[
            [
                "id",
                "work_date",
                "shift_name",
                "loom_number",
                "worker_name",
                "quality_name",
                "taggi_meters",
                "worker_rate_meter",
                "gross_wage",
            ]
        ]
        updated_logs_df = st.data_editor(
            edit_df,
            hide_index=True,
            use_container_width=True,
            disabled=[
                "id",
                "work_date",
                "shift_name",
                "loom_number",
                "quality_name",
                "worker_rate_meter",
                "gross_wage",
            ],
            column_config={
                "worker_name": st.column_config.SelectboxColumn(
                    "Worker Name", options=active_worker_names
                ),
                "taggi_meters": st.column_config.NumberColumn(
                    "Taggi Meters", min_value=0.0, step=0.5, format="%.2f"
                ),
            },
            key="edit_existing_logs_table",
        )

        ec_save, ec_del = st.columns(2)
        with ec_save:
            if st.button(
                "🔄 Save Edits (Overwrite Rows)", use_container_width=True
            ):
                for _, r in updated_logs_df.iterrows():
                    new_m = float(r["taggi_meters"])
                    rate_val = float(r["worker_rate_meter"])
                    supabase.table("loom_taggi_logs").update(
                        {
                            "worker_name": r["worker_name"],
                            "taggi_meters": round(new_m, 2),
                            "gross_wage": round(new_m * rate_val, 2),
                        }
                    ).eq("id", int(r["id"])).execute()
                st.session_state["flash_msg"] = (
                    "Updated existing shift entries in database!"
                )
                st.rerun()

        with ec_del:
            del_col1, del_col2 = st.columns([2, 1])
            with del_col1:
                del_log_id = st.selectbox(
                    "Row ID to Delete",
                    [r["id"] for r in matched_logs],
                    format_func=lambda x: f"ID #{x}",
                    label_visibility="collapsed",
                )
            with del_col2:
                if st.button("🗑️ Delete", use_container_width=True):
                    supabase.table("loom_taggi_logs").delete().eq(
                        "id", del_log_id
                    ).execute()
                    st.session_state["flash_msg"] = (
                        f"Deleted shift log ID #{del_log_id}."
                    )
                    st.rerun()

# ==============================================================================
# TAB 2: MID-WEEK ADVANCE (KHARCHI / UPAD) LEDGER
# ==============================================================================
with tab_adv:
    st.subheader("Record Worker Advance (Kharchi / Upad)")

    if not active_worker_names:
        st.warning("Add workers in Tab 4 first.")
    else:
        ac1, ac2 = st.columns(2)
        with ac1:
            adv_date = st.date_input(
                "Advance Date", value=date.today(), key="adv_date"
            )
            adv_worker = st.selectbox(
                "Select Worker", active_worker_names, key="adv_worker"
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
            st.session_state["flash_msg"] = (
                f"Recorded ₹ {adv_amount:,.2f} advance for {adv_worker}."
            )
            st.rerun()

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
                st.session_state["flash_msg"] = (
                    f"Deleted advance ID #{del_adv_id}."
                )
                st.rerun()
# ==============================================================================
# TAB 3: WEEKLY PAGAAR CALCULATION & PAYOUT SHEET (PAGINATED FOR 100+ LOOMS)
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
        week_logs = fetch_paginated_logs(week_start, week_end)
        week_advs = fetch_paginated_advances(week_start, week_end)

        if not week_logs and not week_advs:
            st.info(
                f"No production or advance records found between {week_start} and {week_end}."
            )
        else:
            logs_df = pd.DataFrame(week_logs)
            advs_df = pd.DataFrame(week_advs)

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
            negative_workers = []

            for w_name in all_week_workers:
                w_type = all_worker_map.get(w_name, {}).get(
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

                net_payable = round(gross_pay - tot_adv, 2)
                if net_payable < 0:
                    negative_workers.append(
                        f"{w_name} (₹ {net_payable:,.2f})"
                    )

                summary_rows.append(
                    {
                        "Worker Name": w_name,
                        "Type": w_type,
                        "Shifts": shifts_worked,
                        "Looms Worked": looms_str,
                        "Total Taggi (m)": round(tot_meters, 2),
                        "Gross Pagaar (₹)": round(gross_pay, 2),
                        "Advance Deducted (₹)": round(tot_adv, 2),
                        "Net Payable Pagaar (₹)": net_payable,
                    }
                )

            pagaar_df = pd.DataFrame(summary_rows)

            if negative_workers:
                st.warning(
                    f"⚠️ Advance exceeds weekly wage for: {', '.join(negative_workers)}. Carry remaining balance to next week."
                )

            tot_m_all = pagaar_df["Total Taggi (m)"].sum()
            tot_gross_all = pagaar_df["Gross Pagaar (₹)"].sum()
            tot_adv_all = pagaar_df["Advance Deducted (₹)"].sum()
            tot_net_all = pagaar_df["Net Payable Pagaar (₹)"].sum()

            pm1, pm2 = st.columns(2)
            with pm1:
                st.metric(
                    "Active Looms & Weavers",
                    f"{len(active_looms_set)} Looms | {len(all_week_workers)} Workers",
                    f"Total Taggi: {tot_m_all:,.2f} meters ({len(week_logs)} entries)",
                )
            with pm2:
                st.metric(
                    "Total Net Cash Payout",
                    f"₹ {tot_net_all:,.2f}",
                    f"Gross: ₹ {tot_gross_all:,.2f} | Adv: ₹ {tot_adv_all:,.2f}",
                )

            st.dataframe(pagaar_df, use_container_width=True, hide_index=True)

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
        w_clean = new_w_name.strip()
        if not w_clean:
            st.error("Worker Name is required.")
        else:
            existing_w = all_worker_map.get(w_clean, {})
            payload = {
                "worker_name": w_clean,
                "worker_type": new_w_type,
                "phone": (
                    new_w_phone.strip()
                    if new_w_phone.strip()
                    else existing_w.get("phone", "")
                ),
                "default_looms": (
                    new_w_looms.strip()
                    if new_w_looms.strip()
                    else existing_w.get("default_looms", "")
                ),
                "is_active": True,
            }
            supabase.table("workers").upsert(
                payload, on_conflict="worker_name"
            ).execute()
            st.session_state["flash_msg"] = f"Saved worker '{w_clean}'!"
            st.rerun()

    if active_workers:
        st.dataframe(
            pd.DataFrame(active_workers)[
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
            st.session_state["flash_msg"] = (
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
