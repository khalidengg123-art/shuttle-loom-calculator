from datetime import date, timedelta
import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(
    page_title="Khalid App Pagaar (Payroll)",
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

st.title("🧵 Khalid App Pagaar")
st.caption(
    "Fast Daily Taggi Entry, Shift-Linked Kharchi & Date-Wise Payout"
)

if supabase is None:
    st.stop()

required_pin = st.secrets.get("SHED_PIN", "")
if required_pin:
    if not st.session_state.get("simple_pin_ok", False):
        pin_in = st.text_input("🔒 Enter Shed PIN to Open", type="password")
        if st.button(
            "🔓 Unlock App", type="primary", use_container_width=True
        ):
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
            if (
                len(bounds) == 2
                and bounds[0].isdigit()
                and bounds[1].isdigit()
            ):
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
        "📝 1. Enter Taggi & Kharchi",
        "💰 2. Check Weekly Pagaar & Date-Wise Details",
        "⚙️ 3. Add Worker or Fabric Rate",
    ],
    horizontal=True,
)
st.divider()

# ==============================================================================
# MODE 1: AUTO-POPULATED TAGGI ENTRY + SHIFT-LINKED KHARCHI
# ==============================================================================
if action_mode.startswith("📝"):
    if not active_worker_names or not rate_map:
        st.warning(
            "No workers or fabric rates found yet. "
            "Tap '⚙️ 3. Add Worker or Fabric Rate' above first."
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
            q_info = rate_map[selected_quality]
            rate_m = float(q_info["rate_per_meter"])
            q_ppi_val = float(q_info.get("ppi") or 0.0)
            st.info(
                f"Wage Rate: **₹ {rate_m:.2f} per meter** "
                f"(₹ {rate_m * 100:,.2f} / 100m Taka | {q_ppi_val:g} PPI)"
            )

        # Live running balance (last 14 days so recent work never hides)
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
        last_dt = (
            w_cur_logs[0]["work_date"] if w_cur_logs else "No recent work"
        )

        st.markdown(
            f"**📊 {selected_worker}'s Recent Summary "
            f"(Last 14 Days | Last Worked: `{last_dt}`):**"
        )
        b1, b2, b3 = st.columns(3)
        b1.metric("Total Meters", f"{wk_m:,.2f} m")
        b2.metric("Kharchi Taken", f"₹ {wk_adv:,.2f}")
        b3.metric("Net Payable", f"₹ {wk_net:,.2f}")
        st.divider()
        st.subheader(
            f"Enter / Edit Loom Taggi & Kharchi for {work_date} ({shift_name})"
        )
        existing_shift_rows = (
            supabase.table("loom_taggi_logs")
            .select("*")
            .eq("worker_name", selected_worker)
            .eq("work_date", str(work_date))
            .eq("shift_name", shift_name)
            .execute()
            .data
            or []
        )
        existing_meter_map = {
            int(r["loom_number"]): float(r["taggi_meters"])
            for r in existing_shift_rows
        }

        shift_tag = f"Shift: {shift_name}"
        existing_shift_adv = (
            supabase.table("worker_advances")
            .select("*")
            .eq("worker_name", selected_worker)
            .eq("advance_date", str(work_date))
            .eq("remarks", shift_tag)
            .execute()
            .data
            or []
        )
        prefill_kharchi = sum(float(a["amount"]) for a in existing_shift_adv)

        parsed_looms, ignored = parse_loom_list(loom_range_in)
        if ignored:
            st.warning(f"Ignored invalid numbers: {', '.join(ignored)}")

        combined_looms = sorted(
            set(parsed_looms).union(existing_meter_map.keys())
        )

        if existing_shift_rows:
            st.info(
                f"📌 Loaded **{len(existing_shift_rows)} saved loom entries** "
                f"for {selected_worker} on **{work_date}** ({shift_name}). "
                f"Edit meters or Kharchi below and click Save to update."
            )

        if not combined_looms:
            st.error("Please enter valid loom numbers like 1-8.")
        else:
            grid_df = pd.DataFrame(
                {
                    "Loom No.": combined_looms,
                    "Taggi Meters": [
                        existing_meter_map.get(l_no, 0.0)
                        for l_no in combined_looms
                    ],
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
                key=(
                    f"grid_{selected_worker}_{work_date}_"
                    f"{shift_name}_{loom_range_in}"
                ),
            )

            valid_rows = edited_grid[edited_grid["Taggi Meters"] > 0]
            tot_m = float(valid_rows["Taggi Meters"].sum())
            tot_rs = tot_m * rate_m

            kc1, kc2, kc3 = st.columns(3)
            with kc1:
                st.metric("Shift Total Meters", f"{tot_m:,.2f} m")
            with kc2:
                st.metric("Shift Gross Wage", f"₹ {tot_rs:,.2f}")
            with kc3:
                kharchi_amt = st.number_input(
                    f"💸 Kharchi Taken on {work_date} (₹)",
                    min_value=0.0,
                    value=float(prefill_kharchi),
                    step=100.0,
                    key=f"kharchi_{selected_worker}_{work_date}_{shift_name}",
                )

            if st.button(
                "✅ SAVE TAGGI & KHARCHI",
                type="primary",
                use_container_width=True,
            ):
                if valid_rows.empty and kharchi_amt <= 0:
                    st.error("Enter Taggi Meters (> 0) or Kharchi (> 0).")
                else:
                    loom_nums = [
                        int(r["Loom No."]) for _, r in valid_rows.iterrows()
                    ]
                    other_worker_dups = (
                        supabase.table("loom_taggi_logs")
                        .select("loom_number, worker_name, taggi_meters")
                        .eq("work_date", str(work_date))
                        .eq("shift_name", shift_name)
                        .neq("worker_name", selected_worker)
                        .in_("loom_number", loom_nums)
                        .execute()
                        .data
                        or []
                    )

                    if other_worker_dups:
                        dups = ", ".join(
                            f"Loom {e['loom_number']} "
                            f"({e['worker_name']} - {e['taggi_meters']}m)"
                            for e in other_worker_dups
                        )
                        st.error(
                            f"Conflict! Another weaver already logged on "
                            f"{work_date} ({shift_name}): {dups}."
                        )
                    else:
                        zeroed_looms = [
                            int(r["Loom No."])
                            for _, r in edited_grid[
                                edited_grid["Taggi Meters"] <= 0
                            ].iterrows()
                            if int(r["Loom No."]) in existing_meter_map
                        ]
                        if zeroed_looms:
                            (
                                supabase.table("loom_taggi_logs")
                                .delete()
                                .eq("worker_name", selected_worker)
                                .eq("work_date", str(work_date))
                                .eq("shift_name", shift_name)
                                .in_("loom_number", zeroed_looms)
                                .execute()
                            )

                        if not valid_rows.empty:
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

                        if existing_shift_adv:
                            adv_ids = [a["id"] for a in existing_shift_adv]
                            supabase.table("worker_advances").delete().in_(
                                "id", adv_ids
                            ).execute()
                        if kharchi_amt > 0:
                            supabase.table("worker_advances").insert(
                                {
                                    "advance_date": str(work_date),
                                    "worker_name": selected_worker,
                                    "amount": round(float(kharchi_amt), 2),
                                    "remarks": shift_tag,
                                }
                            ).execute()

                        st.session_state["simple_flash"] = (
                            f"Saved {tot_m:,.2f} m "
                            f"(Wage: ₹ {tot_rs:,.2f} | "
                            f"Kharchi: ₹ {kharchi_amt:,.2f}) "
                            f"for {selected_worker} on {work_date}!"
                        )
                        st.rerun()
        st.divider()
        st.subheader("🔍 View / Delete Saved History by Weaver Name")

        search_worker = st.selectbox(
            "Filter History by Weaver",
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
                    "gross_wage",
                ]
            ]
            st.dataframe(d_df, use_container_width=True, hide_index=True)

            del_c1, del_c2 = st.columns([2, 1])
            with del_c1:
                del_id = st.selectbox(
                    "Pick Row ID to Delete",
                    [r["id"] for r in worker_recent_logs],
                    format_func=lambda x: f"Delete Row #{x}",
                    label_visibility="collapsed",
                )
            with del_c2:
                if st.button(
                    "🗑️ Delete Selected Row", use_container_width=True
                ):
                    supabase.table("loom_taggi_logs").delete().eq(
                        "id", del_id
                    ).execute()
                    st.session_state["simple_flash"] = (
                        f"Deleted row #{del_id}."
                    )
                    st.rerun()
# ==============================================================================
# MODE 2: WEEKLY PAGAAR SHEET (CONSOLIDATED SUMMARY + DATE-WISE BREAKDOWN)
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
        w_start = today - timedelta(days=14)
        w_end = today + timedelta(days=1)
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
                        m_tot, g_pay, looms_txt, dates_txt = (
                            0.0,
                            0.0,
                            "-",
                            "-",
                        )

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
                            "Kharchi Cut (₹)": round(a_tot, 2),
                            "Net Cash to Pay (₹)": net_pay,
                        }
                    )

                out_df = pd.DataFrame(rows)

                if neg_list:
                    st.warning(
                        f"⚠️ Kharchi is more than earned wage for: "
                        f"{', '.join(neg_list)}"
                    )

                sm1, sm2 = st.columns(2)
                sm1.metric(
                    "Total Cloth Woven",
                    f"{out_df['Total Meters'].sum():,.2f} m",
                    f"{len(active_looms)} Looms | "
                    f"{len(workers_in_week)} Weavers",
                )
                sm2.metric(
                    "Total Cash to Pay",
                    f"₹ {out_df['Net Cash to Pay (₹)'].sum():,.2f}",
                    f"Earned: ₹ {out_df['Earned Wage (₹)'].sum():,.2f} | "
                    f"Kharchi: ₹ {out_df['Kharchi Cut (₹)'].sum():,.2f}",
                )

                st.markdown("**1. Overall Net Payout Summary**")
                st.dataframe(out_df, use_container_width=True, hide_index=True)
                st.markdown(
                    "**2. Date-Wise & Shift-Wise Work Breakdown "
                    "(Exact Verification)**"
                )
                date_keys = set()
                if not logs_df.empty:
                    for _, r in (
                        logs_df[["worker_name", "work_date", "shift_name"]]
                        .drop_duplicates()
                        .iterrows()
                    ):
                        date_keys.add(
                            (r["worker_name"], r["work_date"], r["shift_name"])
                        )
                if not advs_df.empty:
                    for _, r in advs_df.iterrows():
                        rem = str(r.get("remarks", ""))
                        s_lbl = (
                            rem.replace("Shift: ", "")
                            if rem.startswith("Shift: ")
                            else "General / Other"
                        )
                        date_keys.add(
                            (r["worker_name"], r["advance_date"], s_lbl)
                        )

                daily_rows = []
                for wn, dt_str, sh_str in sorted(date_keys):
                    sub_l = (
                        logs_df[
                            (logs_df["worker_name"] == wn)
                            & (logs_df["work_date"] == dt_str)
                            & (logs_df["shift_name"] == sh_str)
                        ]
                        if not logs_df.empty
                        else pd.DataFrame()
                    )
                    dm = (
                        float(sub_l["taggi_meters"].sum())
                        if not sub_l.empty
                        else 0.0
                    )
                    dw = (
                        float(sub_l["gross_wage"].sum())
                        if not sub_l.empty
                        else 0.0
                    )
                    dl = (
                        ", ".join(
                            str(x)
                            for x in sorted(
                                sub_l["loom_number"].unique().tolist()
                            )
                        )
                        if not sub_l.empty
                        else "-"
                    )

                    if not advs_df.empty:
                        if sh_str == "General / Other":
                            sub_a = advs_df[
                                (advs_df["worker_name"] == wn)
                                & (advs_df["advance_date"] == dt_str)
                                & (
                                    ~advs_df["remarks"]
                                    .fillna("")
                                    .str.startswith("Shift: ")
                                )
                            ]
                        else:
                            sub_a = advs_df[
                                (advs_df["worker_name"] == wn)
                                & (advs_df["advance_date"] == dt_str)
                                & (advs_df["remarks"] == f"Shift: {sh_str}")
                            ]
                        da = float(sub_a["amount"].sum())
                    else:
                        da = 0.0

                    daily_rows.append(
                        {
                            "Weaver Name": wn,
                            "Date": dt_str,
                            "Shift": sh_str,
                            "Looms Run": dl,
                            "Meters (m)": round(dm, 2),
                            "Shift Wage (₹)": round(dw, 2),
                            "Shift Kharchi (₹)": round(da, 2),
                            "Day Net (₹)": round(dw - da, 2),
                        }
                    )

                daily_df = pd.DataFrame(daily_rows)
                st.dataframe(
                    daily_df, use_container_width=True, hide_index=True
                )

                slips = [
                    f"*WEEKLY PAGAAR ({w_start} to {w_end})*",
                    "--------------------------------",
                ]
                for r in rows:
                    slips.extend(
                        [
                            f"👷 *{r['Weaver Name']}* "
                            f"(Dates: {r['Dates Worked']})",
                            f"   Looms: {r['Looms']} | "
                            f"Total Meters: {r['Total Meters']:,.2f} m",
                            f"   Earned: ₹ {r['Earned Wage (₹)']:,.2f} | "
                            f"Kharchi: -₹ {r['Kharchi Cut (₹)']:,.2f}",
                            f"   *NET PAY: ₹ {r['Net Cash to Pay (₹)']:,.2f}*",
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
                        "⬇️ Download Date-Wise Excel (.csv)",
                        data=daily_df.to_csv(index=False).encode("utf-8-sig"),
                        file_name=f"datewise_pagaar_{w_start}_{w_end}.csv",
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
            "Cloth Quality Name", placeholder="e.g. 27x60 Grey 28x28"
        )
    with r2:
        q_ppi = st.number_input(
            "Quality PPI (Pick)", min_value=1.0, value=28.0, step=1.0
        )
    with r3:
        rate_type = st.selectbox(
            "Rate Type",
            [
                "Pick Slab Rate (e.g. 10 Pick = 100m @ ₹1.01/m)",
                "Rate per Meter (₹/m)",
                "Rate per Pick (₹/pick)",
            ],
        )

    if rate_type.startswith("Pick Slab"):
        s1, s2, s3 = st.columns(3)
        with s1:
            base_pick = st.number_input(
                "Base Pick Benchmark",
                min_value=1.0,
                value=10.0,
                step=1.0,
            )
        with s2:
            slab_meters = st.number_input(
                "Base Taka Length (m)",
                min_value=1.0,
                value=100.0,
                step=10.0,
            )
        with s3:
            slab_rate_per_m = st.number_input(
                "Base Rate per 1m at Base Pick (₹/m)",
                min_value=0.01,
                value=1.01,
                step=0.01,
                format="%.2f",
            )

        base_taka_rs = slab_meters * slab_rate_per_m
        m_rate = round((float(q_ppi) / float(base_pick)) * float(slab_rate_per_m), 4)
        p_rate = round(m_rate / float(q_ppi), 5)
        st.info(
            f"Slab Rule: **{base_pick:g} Pick = {slab_meters:g}m @ ₹ {slab_rate_per_m:.2f}/m** "
            f"(₹ {base_taka_rs:,.2f} per {slab_meters:g}m taka)  →  "
            f"At **{q_ppi:g} PPI**: **₹ {m_rate:.2f} / meter** "
            f"(**₹ {m_rate * slab_meters:,.2f}** per {slab_meters:g}m taka | "
            f"₹ {p_rate:.4f}/pick)"
        )
    elif rate_type.startswith("Rate per Meter"):
        m_rate = st.number_input(
            "Worker Rate per Meter (₹)", min_value=0.01, value=3.06, step=0.10
        )
        p_rate = round(m_rate / float(q_ppi), 5)
        st.info(
            f"Rate: **₹ {m_rate:.2f} / meter** "
            f"(₹ {m_rate * 100:,.2f} per 100m taka | ₹ {p_rate:.4f}/pick)"
        )
    else:
        p_rate = st.number_input(
            "Worker Rate per Pick (₹)",
            min_value=0.001,
            value=0.045,
            step=0.005,
            format="%.4f",
        )
        m_rate = round(float(q_ppi) * p_rate, 4)
        st.info(
            f"Calculated Rate: **₹ {m_rate:.2f} per meter** "
            f"(₹ {m_rate * 100:,.2f} per 100m taka)"
        )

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
                f"Saved rate for '{qn}' (₹ {m_rate:.2f}/m | "
                f"₹ {m_rate * 100:,.2f} per 100m)!"
            )
            st.rerun()

    if rates_list:
        disp_rates = pd.DataFrame(rates_list)[
            ["quality_name", "ppi", "rate_per_meter", "rate_per_pick"]
        ].copy()
        disp_rates["Rate / 100m Taka (₹)"] = (
            disp_rates["rate_per_meter"].astype(float) * 100.0
        ).round(2)
        st.dataframe(
            disp_rates,
            use_container_width=True,
            hide_index=True,
        )
