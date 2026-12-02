from datetime import date, timedelta
import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(
    page_title="Simple Shed Pagaar (Payroll)",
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
        min-height: 48px;
        font-size: 16px;
        font-weight: 600;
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
        st.error(f"Database connection error: {e}")
        return None


supabase = get_supabase()

st.title("🧵 Simple Shed Pagaar")
st.caption("Fast Daily Taggi Entry, Instant Worker Balance & Weekly Payout")

if supabase is None:
    st.stop()

required_pin = st.secrets.get("SHED_PIN", "")
if required_pin:
    if not st.session_state.get("simple_pin_ok", False):
        pin_in = st.text_input("🔒 Enter Shed PIN to Open", type="password")
        if st.button("🔓 Unlock App", type="primary", use_container_width=True):
            if pin_in == str(required_pin):
                st.session_state["simple_pin_ok"] = True
                st.rerun()
            else:
                st.error("Wrong PIN. Please try again.")
        st.stop()

if "simple_flash" in st.session_state:
    st.success(st.session_state.pop("simple_flash"))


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
all_workers = fetch_all_workers()
active_workers = [w for w in all_workers if w.get("is_active", True)]
rates_list = fetch_rates()

active_worker_names = [w["worker_name"] for w in active_workers]
all_worker_map = {w["worker_name"]: w for w in all_workers}
rate_map = {r["quality_name"]: r for r in rates_list}

today = date.today()
cur_week_start = today - timedelta(days=today.weekday())
cur_week_end = cur_week_start + timedelta(days=6)

action_mode = st.radio(
    "👇 Tap What You Want To Do:",
    [
        "📝 1. Enter Taggi & Advance",
        "💰 2. Check Weekly Pagaar & Pay Slips",
        "⚙️ 3. Add Worker or Fabric Rate",
    ],
    horizontal=True,
)
st.divider()

# ==============================================================================
# MODE 1: DAILY TAGGI ENTRY + LIVE WORKER BALANCE + WORKER-BASED SEARCH
# ==============================================================================
if action_mode.startswith("📝"):
    if not active_worker_names or not rate_map:
        st.warning(
            "No workers or fabric rates found yet. Tap '⚙️ 3. Add Worker or Fabric Rate' above first."
        )
    else:
        c1, c2 = st.columns(2)
        with c1:
            selected_worker = st.selectbox(
                "👷 Select Weaver (Regular or Badli)", active_worker_names
            )
            work_date = st.date_input("📅 Date", value=today)
            default_looms = (
                all_worker_map[selected_worker].get("default_looms") or "1-8"
            )
            loom_range_in = st.text_input(
                "Loom Numbers (e.g. 1-8 or 5, 6)", value=default_looms
            )
        with c2:
            shift_name = st.selectbox(
                "🌗 Shift", ["Day Shift (Morning)", "Night Shift"]
            )
            selected_quality = st.selectbox(
                "🧵 Cloth Quality", list(rate_map.keys())
            )
            rate_m = float(rate_map[selected_quality]["rate_per_meter"])
            st.info(f"Wage Rate: **₹ {rate_m:.2f} per meter**")

        # --- LIVE RUNNING BALANCE (INCLUDES LAST 14 DAYS SO RECENT WORK NEVER HIDES) ---
        recent_cutoff = today - timedelta(days=14)
        w_cur_logs = (
            supabase.table("loom_taggi_logs")
            .select("work_date, taggi_meters, gross_wage")
            .eq("worker_name", selected_worker)
            .gte("work_date", str(recent_cutoff))
            .order("work_date", desc=True)
            .execute()
            .data
            or []
        )
        w_cur_advs = (
            supabase.table("worker_advances")
            .select("amount")
            .eq("worker_name", selected_worker)
            .gte("advance_date", str(recent_cutoff))
            .execute()
            .data
            or []
        )
        wk_m = sum(float(x["taggi_meters"]) for x in w_cur_logs)
        wk_gross = sum(float(x["gross_wage"]) for x in w_cur_logs)
        wk_adv = sum(float(x["amount"]) for x in w_cur_advs)
        wk_net = round(wk_gross - wk_adv, 2)
        last_dt = w_cur_logs[0]["work_date"] if w_cur_logs else "No recent work"

        st.markdown(
            f"**📊 {selected_worker}'s Recent Summary (Last 14 Days | Last Worked: `{last_dt}`):**"
        )
        b1, b2, b3 = st.columns(3)
        b1.metric("Total Meters", f"{wk_m:,.2f} m")
        b2.metric("Advance Taken", f"₹ {wk_adv:,.2f}")
        b3.metric("Net Payable", f"₹ {wk_net:,.2f}")


        st.divider()
        st.subheader("Step A: Enter Loom Taggi Meters")

        parsed_looms, ignored = parse_loom_list(loom_range_in)
        if ignored:
            st.warning(f"Ignored invalid numbers: {', '.join(ignored)}")

        if not parsed_looms:
            st.error("Please enter valid loom numbers like 1-8.")
        else:
            grid_df = pd.DataFrame(
                {
                    "Loom No.": parsed_looms,
                    "Taggi Meters": [0.0] * len(parsed_looms),
                }
            )
            edited_grid = st.data_editor(
                grid_df,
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
                key=f"simple_grid_{selected_worker}_{loom_range_in}",
            )

            valid_rows = edited_grid[edited_grid["Taggi Meters"] > 0]
            tot_m = float(valid_rows["Taggi Meters"].sum())
            tot_rs = tot_m * rate_m

            m1, m2 = st.columns(2)
            m1.metric("New Meters Entered", f"{tot_m:,.2f} m")
            m2.metric("New Shift Earnings", f"₹ {tot_rs:,.2f}")

            allow_overwrite = st.checkbox(
                "Replace old entry if this Loom + Shift was already saved on this date",
                value=False,
            )

            if st.button(
                "✅ SAVE TAGGI METERS",
                type="primary",
                use_container_width=True,
            ):
                if valid_rows.empty:
                    st.error("Enter meters (> 0) for at least one loom.")
                else:
                    loom_nums = [
                        int(r["Loom No."]) for _, r in valid_rows.iterrows()
                    ]
                    existing = (
                        supabase.table("loom_taggi_logs")
                        .select("loom_number, worker_name, taggi_meters")
                        .eq("work_date", str(work_date))
                        .eq("shift_name", shift_name)
                        .in_("loom_number", loom_nums)
                        .execute()
                        .data
                        or []
                    )

                    if existing and not allow_overwrite:
                        dups = ", ".join(
                            f"Loom {e['loom_number']} ({e['worker_name']} - {e['taggi_meters']}m)"
                            for e in existing
                        )
                        st.error(
                            f"Already saved for {work_date} ({shift_name}): {dups}. Tick 'Replace old entry' above to overwrite."
                        )
                    else:
                        rows_upsert = []
                        for _, r in valid_rows.iterrows():
                            mv = float(r["Taggi Meters"])
                            rows_upsert.append(
                                {
                                    "work_date": str(work_date),
                                    "shift_name": shift_name,
                                    "shift_hours": 8,
                                    "loom_number": int(r["Loom No."]),
                                    "worker_name": selected_worker,
                                    "quality_name": selected_quality,
                                    "taggi_meters": round(mv, 2),
                                    "worker_rate_meter": round(rate_m, 4),
                                    "gross_wage": round(mv * rate_m, 2),
                                }
                            )
                        supabase.table("loom_taggi_logs").upsert(
                            rows_upsert,
                            on_conflict="work_date,shift_name,loom_number",
                        ).execute()
                        st.session_state["simple_flash"] = (
                            f"Saved {tot_m:,.2f} meters (₹ {tot_rs:,.2f}) for {selected_worker}!"
                        )
                        st.rerun()
        # --- STEP B: QUICK CASH ADVANCE (KHARCHI) ---
        st.divider()
        st.subheader("Step B: Give Cash Advance / Kharchi (Optional)")

        ac1, ac2, ac3 = st.columns(3)
        with ac1:
            adv_worker = st.selectbox(
                "Worker Taking Cash",
                active_worker_names,
                index=active_worker_names.index(selected_worker),
                key="s_adv_w",
            )
        with ac2:
            adv_amt = st.number_input(
                "Cash Amount (₹)", min_value=1.0, value=500.0, step=100.0
            )
        with ac3:
            adv_note = st.text_input("Note (Optional)", value="Kharchi")

        if st.button("💸 SAVE CASH ADVANCE", use_container_width=True):
            supabase.table("worker_advances").insert(
                {
                    "advance_date": str(work_date),
                    "worker_name": adv_worker,
                    "amount": round(float(adv_amt), 2),
                    "remarks": adv_note.strip() or "Kharchi",
                }
            ).execute()
            st.session_state["simple_flash"] = (
                f"Saved ₹ {adv_amt:,.2f} cash advance for {adv_worker}!"
            )
            st.rerun()

        # --- STEP C: SEARCH & FIX SAVED ENTRIES BY WORKER NAME (NO DATE PICKING NEEDED) ---
        st.divider()
        st.subheader("🔍 Search & Fix Saved Entries by Weaver Name")

        search_worker = st.selectbox(
            "Filter Saved Entries by Weaver",
            [selected_worker, "All Weavers"]
            + [w for w in active_worker_names if w != selected_worker],
            key="search_by_worker_box",
        )

        q_logs = supabase.table("loom_taggi_logs").select("*")
        if search_worker != "All Weavers":
            q_logs = q_logs.eq("worker_name", search_worker)
        worker_recent_logs = (
            q_logs.order("work_date", desc=True)
            .order("id", desc=True)
            .limit(40)
            .execute()
            .data
            or []
        )

        if not worker_recent_logs:
            st.info(f"No saved entries found for {search_worker}.")
        else:
            d_df = pd.DataFrame(worker_recent_logs)[
                [
                    "id",
                    "work_date",
                    "shift_name",
                    "loom_number",
                    "worker_name",
                    "taggi_meters",
                    "worker_rate_meter",
                    "gross_wage",
                ]
            ]
            edited_day = st.data_editor(
                d_df,
                hide_index=True,
                use_container_width=True,
                disabled=[
                    "id",
                    "work_date",
                    "shift_name",
                    "loom_number",
                    "worker_rate_meter",
                    "gross_wage",
                ],
                column_config={
                    "worker_name": st.column_config.SelectboxColumn(
                        "Weaver", options=active_worker_names
                    ),
                    "taggi_meters": st.column_config.NumberColumn(
                        "Meters", min_value=0.0, step=0.5, format="%.2f"
                    ),
                },
                key="simple_worker_edit",
            )
            b1, b2 = st.columns(2)
            with b1:
                if st.button(
                    "🔄 Save Meter Corrections", use_container_width=True
                ):
                    for _, r in edited_day.iterrows():
                        nm = float(r["taggi_meters"])
                        rv = float(r["worker_rate_meter"])
                        supabase.table("loom_taggi_logs").update(
                            {
                                "worker_name": r["worker_name"],
                                "taggi_meters": round(nm, 2),
                                "gross_wage": round(nm * rv, 2),
                            }
                        ).eq("id", int(r["id"])).execute()
                    st.session_state["simple_flash"] = (
                        "Updated saved entries!"
                    )
                    st.rerun()
            with b2:
                del_id = st.selectbox(
                    "Pick Row ID to Delete",
                    [r["id"] for r in worker_recent_logs],
                    format_func=lambda x: f"Delete Row #{x}",
                    label_visibility="collapsed",
                )
                if st.button("🗑️ Delete Selected Row", use_container_width=True):
                    supabase.table("loom_taggi_logs").delete().eq(
                        "id", del_id
                    ).execute()
                    st.session_state["simple_flash"] = (
                        f"Deleted row #{del_id}."
                    )
                    st.rerun()
# ==============================================================================
# MODE 2: WEEKLY PAGAAR SHEET (SMART PERIOD SELECTOR + WORKER FILTER)
# ==============================================================================
elif action_mode.startswith("💰"):
    st.subheader("Weekly Worker Payout Sheet")

    period_choice = st.selectbox(
        "📆 Select Period",
        [
            "Last 14 Days (Shows This & Last Week)",
            "This Week (Mon–Sun)",
            "Last Week (Previous Mon–Sun)",
            "All Records (All Dates)",
            "Custom Date Range",
        ],
    )

    if period_choice.startswith("Last 14"):
        w_start, w_end = today - timedelta(days=14), today + timedelta(days=1)
    elif period_choice.startswith("This Week"):
        w_start, w_end = cur_week_start, cur_week_end
    elif period_choice.startswith("Last Week"):
        w_start = cur_week_start - timedelta(days=7)
        w_end = cur_week_start - timedelta(days=1)
    elif period_choice.startswith("All Records"):
        w_start, w_end = date(2020, 1, 1), today + timedelta(days=365)
    else:
        dc1, dc2 = st.columns(2)
        with dc1:
            w_start = st.date_input("From Date", value=cur_week_start)
        with dc2:
            w_end = st.date_input("To Date", value=cur_week_end)

    filter_w_pagaar = st.selectbox(
        "👷 Filter by Weaver", ["All Weavers"] + active_worker_names
    )

    if w_start > w_end:
        st.error("'From Date' must be before 'To Date'.")
    else:
        logs = fetch_paginated_logs(w_start, w_end)
        advs = fetch_paginated_advances(w_start, w_end)

        if not logs and not advs:
            st.info(f"No records found between {w_start} and {w_end}.")
        else:
            logs_df = pd.DataFrame(logs)
            advs_df = pd.DataFrame(advs)

            if filter_w_pagaar != "All Weavers":
                if not logs_df.empty:
                    logs_df = logs_df[
                        logs_df["worker_name"] == filter_w_pagaar
                    ]
                if not advs_df.empty:
                    advs_df = advs_df[
                        advs_df["worker_name"] == filter_w_pagaar
                    ]

            active_looms = (
                sorted(logs_df["loom_number"].unique().tolist())
                if not logs_df.empty
                else []
            )
            workers_in_week = sorted(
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

            if not workers_in_week:
                st.info(
                    f"No entries found for {filter_w_pagaar} in this date range."
                )
            else:
                rows = []
                neg_list = []
                for wn in workers_in_week:
                    if not logs_df.empty:
                        wl = logs_df[logs_df["worker_name"] == wn]
                        m_tot = float(wl["taggi_meters"].sum())
                        g_pay = float(wl["gross_wage"].sum())
                        looms_txt = ", ".join(
                            str(x)
                            for x in sorted(
                                wl["loom_number"].unique().tolist()
                            )
                        )
                        dates_txt = ", ".join(
                            sorted(wl["work_date"].unique().tolist())
                        )
                    else:
                        m_tot, g_pay, looms_txt, dates_txt = 0.0, 0.0, "-", "-"

                    if not advs_df.empty:
                        a_tot = float(
                            advs_df[advs_df["worker_name"] == wn][
                                "amount"
                            ].sum()
                        )
                    else:
                        a_tot = 0.0

                    net_pay = round(g_pay - a_tot, 2)
                    if net_pay < 0:
                        neg_list.append(f"{wn} (₹ {net_pay:,.2f})")

                    rows.append(
                        {
                            "Weaver Name": wn,
                            "Dates Worked": dates_txt,
                            "Looms": looms_txt,
                            "Total Meters": round(m_tot, 2),
                            "Earned Wage (₹)": round(g_pay, 2),
                            "Advance Cut (₹)": round(a_tot, 2),
                            "Net Cash to Pay (₹)": net_pay,
                        }
                    )

                out_df = pd.DataFrame(rows)

                if neg_list:
                    st.warning(
                        f"⚠️ Advance is more than earned wage for: {', '.join(neg_list)}"
                    )

                sm1, sm2 = st.columns(2)
                sm1.metric(
                    "Total Cloth Woven",
                    f"{out_df['Total Meters'].sum():,.2f} m",
                    f"{len(active_looms)} Looms | {len(workers_in_week)} Weavers",
                )
                sm2.metric(
                    "Total Cash to Pay",
                    f"₹ {out_df['Net Cash to Pay (₹)'].sum():,.2f}",
                    f"Earned: ₹ {out_df['Earned Wage (₹)'].sum():,.2f} | Advance: ₹ {out_df['Advance Cut (₹)'].sum():,.2f}",
                )

                st.dataframe(out_df, use_container_width=True, hide_index=True)

                # One-Tap WhatsApp Copyable Pay Slip Message
                slips = [
                    f"*WEEKLY PAGAAR ({w_start} to {w_end})*",
                    "--------------------------------",
                ]
                for r in rows:
                    slips.extend(
                        [
                            f"👷 *{r['Weaver Name']}* (Looms: {r['Looms']})",
                            f"   Meters: {r['Total Meters']:,.2f} m | Wage: ₹ {r['Earned Wage (₹)']:,.2f}",
                            f"   Advance: -₹ {r['Advance Cut (₹)']:,.2f} | *NET PAY: ₹ {r['Net Cash to Pay (₹)']:,.2f}*",
                            "--------------------------------",
                        ]
                    )
                whatsapp_msg = "\n".join(slips)

                with st.expander(
                    "📲 Copy Pay Slip for WhatsApp", expanded=False
                ):
                    st.code(whatsapp_msg, language="text")

                d1, d2 = st.columns(2)
                with d1:
                    st.download_button(
                        "⬇️ Download Excel Sheet (.csv)",
                        data=out_df.to_csv(index=False).encode("utf-8-sig"),
                        file_name=f"simple_pagaar_{w_start}_{w_end}.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                with d2:
                    st.download_button(
                        "⬇️ Download Pay Slips (.txt)",
                        data=whatsapp_msg.encode("utf-8"),
                        file_name=f"payslips_{w_start}_{w_end}.txt",
                        mime="text/plain",
                        use_container_width=True,
                    )

# ==============================================================================
# MODE 3: SIMPLE SETUP (ADD WORKER OR FABRIC RATE)
# ==============================================================================
else:
    st.subheader("1. Add a New Weaver")
    w1, w2, w3 = st.columns(3)
    with w1:
        w_name = st.text_input("Weaver Name", placeholder="e.g. Suresh Patil")
    with w2:
        w_cat = st.selectbox("Type", ["Regular", "Badli (Substitute)"])
    with w3:
        w_looms = st.text_input("Usual Looms", placeholder="e.g. 1-8")

    if st.button("➕ SAVE WEAVER", type="primary", use_container_width=True):
        wc = w_name.strip()
        if not wc:
            st.error("Please type a Weaver Name.")
        else:
            old_w = all_worker_map.get(wc, {})
            supabase.table("workers").upsert(
                {
                    "worker_name": wc,
                    "worker_type": w_cat,
                    "phone": old_w.get("phone", ""),
                    "default_looms": (
                        w_looms.strip()
                        if w_looms.strip()
                        else old_w.get("default_looms", "")
                    ),
                    "is_active": True,
                },
                on_conflict="worker_name",
            ).execute()
            st.session_state["simple_flash"] = f"Saved weaver '{wc}'!"
            st.rerun()

    if active_workers:
        st.dataframe(
            pd.DataFrame(active_workers)[
                ["worker_name", "worker_type", "default_looms"]
            ],
            use_container_width=True,
            hide_index=True,
        )

    st.divider()
    st.subheader("2. Add a Fabric Wage Rate")
    r1, r2, r3 = st.columns(3)
    with r1:
        q_name = st.text_input(
            "Cloth Quality Name", placeholder="e.g. 40x60 Poplin"
        )
    with r2:
        q_ppi = st.number_input("PPI", min_value=1.0, value=68.0, step=1.0)
    with r3:
        rate_type = st.selectbox(
            "Rate Type", ["Rate per Meter (₹/m)", "Rate per Pick (₹/pick)"]
        )

    if rate_type.startswith("Rate per Meter"):
        m_rate = st.number_input(
            "Worker Rate per Meter (₹)", min_value=0.01, value=3.06, step=0.10
        )
        p_rate = round(m_rate / q_ppi, 5)
    else:
        p_rate = st.number_input(
            "Worker Rate per Pick (₹)",
            min_value=0.001,
            value=0.045,
            step=0.005,
            format="%.4f",
        )
        m_rate = round(q_ppi * p_rate, 4)
        st.info(f"Calculated Rate: **₹ {m_rate:.2f} per meter**")

    if st.button(
        "➕ SAVE FABRIC RATE", type="primary", use_container_width=True
    ):
        qn = q_name.strip()
        if not qn:
            st.error("Please type a Cloth Quality Name.")
        else:
            supabase.table("worker_rate_chart").upsert(
                {
                    "quality_name": qn,
                    "ppi": float(q_ppi),
                    "rate_per_pick": float(p_rate),
                    "rate_per_meter": float(m_rate),
                },
                on_conflict="quality_name",
            ).execute()
            st.session_state["simple_flash"] = (
                f"Saved rate for '{qn}' (₹ {m_rate:.2f}/m)!"
            )
            st.rerun()

    if rates_list:
        st.dataframe(
            pd.DataFrame(rates_list)[
                ["quality_name", "ppi", "rate_per_meter"]
            ],
            use_container_width=True,
            hide_index=True,
        )
