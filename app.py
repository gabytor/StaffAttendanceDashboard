import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine, text
from datetime import datetime, timedelta
import urllib

st.set_page_config(page_title="Staff Attendance Dashboard", layout="wide")

# -----------------------------
# DATABASE CONNECTION
# -----------------------------
@st.cache_resource
def get_connection():
    server = st.secrets["DB_SERVER"]
    database = st.secrets["DB_DATABASE"]
    username = st.secrets["DB_USERNAME"]
    password = st.secrets["DB_PASSWORD"]
    driver = st.secrets["DB_DRIVER"]

    params = urllib.parse.quote_plus(
        f"DRIVER={driver};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"UID={username};"
        f"PWD={password};"
        f"TrustServerCertificate=yes;"
    )

    return create_engine(f"mssql+pyodbc:///?odbc_connect={params}")


# -----------------------------
# LOAD ATTENDANCE SUMMARY VIEW
# -----------------------------
@st.cache_data(ttl=600)
def load_attendance_data(start_date, end_date):
    query = text("""
        SELECT
            Date,
            VNPF,
            EmployeeID,
            FullName,
            SectionName,
            Year,
            DayOfWeek,
            Month,
            Quarter,
            WeekNumber,
            FirstTimeIn,
            LastTimeOut,
            LastTimeIn,
            LateBy,
            TotalHours,
            TotalHours_str
        FROM AMPS_2010.dbo.vw_AttReport1
        WHERE Date BETWEEN :start_date AND :end_date
    """)

    engine = get_connection()

    with engine.connect() as conn:
        df = pd.read_sql(
            query,
            conn,
            params={
                "start_date": start_date,
                "end_date": end_date
            }
        )

    df["Date"] = pd.to_datetime(df["Date"])
    df["TotalHours"] = pd.to_numeric(df["TotalHours"], errors="coerce")

    return df


# -----------------------------
# LOAD EMPLOYEE MASTER FOR ABSENTEES
# -----------------------------
@st.cache_data(ttl=3600)
def load_employee_master():
    query = text("""
        SELECT
            e.EmployeeID,
            e.strEmployeeID AS VNPF,
            e.FirstName + ' ' + e.LastName AS FullName,
            d.DepartmentName AS SectionName
        FROM AMPS_2010.dbo.Employees e
        INNER JOIN AMPS_2010.dbo.Departments d
            ON d.DepartmentCode = e.DepartmentCode
        WHERE d.DepartmentName <> 'HIES Project Staff'
          AND e.FirstName + ' ' + e.LastName <> 'Roger Smithy'
    """)

    engine = get_connection()

    with engine.connect() as conn:
        df = pd.read_sql(query, conn)

    return df


# -----------------------------
# HELPER FUNCTIONS
# -----------------------------
def time_to_minutes(series):
    t = pd.to_datetime(series, format="%H:%M:%S", errors="coerce")
    return t.dt.hour * 60 + t.dt.minute


def minutes_to_hhmm(minutes):
    if pd.isna(minutes):
        return "N/A"
    return f"{int(minutes // 60):02d}:{int(minutes % 60):02d}"


def prepare_attendance(df):
    df = df.copy()

    df["FirstTimeIn_dt"] = pd.to_datetime(df["FirstTimeIn"], format="%H:%M:%S", errors="coerce")
    df["LastTimeOut_dt"] = pd.to_datetime(df["LastTimeOut"], format="%H:%M:%S", errors="coerce")

    df["IsLate"] = df["LateBy"].fillna("00:00:00") != "00:00:00"
    df["IsMissingClockOut"] = df["LastTimeOut"].isna() | (df["LastTimeOut"].astype(str).str.strip() == "")

    df["AttendanceLabel"] = df["IsLate"].map(lambda x: "Late" if x else "On Time")

    return df


# -----------------------------
# APP TITLE
# -----------------------------
st.title("📊 Staff Attendance Dashboard")

# -----------------------------
# SIDEBAR FILTERS
# -----------------------------
st.sidebar.header("Filters")

today = datetime.now().date()
start_date = st.sidebar.date_input("Start Date", today - timedelta(days=6))
end_date = st.sidebar.date_input("End Date", today)

if start_date > end_date:
    st.error("Start Date cannot be after End Date.")
    st.stop()

try:
    attendance_df = load_attendance_data(start_date, end_date)
    employee_master = load_employee_master()

except Exception as e:
    st.error("Could not connect to SQL Server or load the required data.")
    st.code(str(e))
    st.stop()

if attendance_df.empty:
    st.info("No attendance records found for the selected date range.")
    st.stop()

attendance_df = prepare_attendance(attendance_df)

# Sidebar section filter
sections = ["All"] + sorted(attendance_df["SectionName"].dropna().unique().tolist())
selected_section = st.sidebar.selectbox("Section", sections)

# Sidebar employee filter
names = ["All"] + sorted(attendance_df["FullName"].dropna().unique().tolist())
selected_name = st.sidebar.selectbox("Employee Name", names)

late_only = st.sidebar.checkbox("Show Late Staff Only")
missing_out_only = st.sidebar.checkbox("Show Missing Clock-Out Only")

filtered_df = attendance_df.copy()

if selected_section != "All":
    filtered_df = filtered_df[filtered_df["SectionName"] == selected_section]

if selected_name != "All":
    filtered_df = filtered_df[filtered_df["FullName"] == selected_name]

if late_only:
    filtered_df = filtered_df[filtered_df["IsLate"] == True]

if missing_out_only:
    filtered_df = filtered_df[filtered_df["IsMissingClockOut"] == True]

if filtered_df.empty:
    st.info("No data available for the selected filters.")
    st.stop()

latest_day = filtered_df["Date"].max()
today_df = filtered_df[filtered_df["Date"] == latest_day]

# -----------------------------
# ABSENTEE CALCULATION
# -----------------------------
present_ids_today = set(today_df["EmployeeID"].unique())

absent_today = employee_master[
    ~employee_master["EmployeeID"].isin(present_ids_today)
].copy()

if selected_section != "All":
    absent_today = absent_today[absent_today["SectionName"] == selected_section]

if selected_name != "All":
    absent_today = absent_today[absent_today["FullName"] == selected_name]


# -----------------------------
# KPI CARDS
# -----------------------------
st.subheader(f"Key Indicators for {latest_day.date()}")

kpi1, kpi2, kpi3, kpi4, kpi5, kpi6 = st.columns(6)

with kpi1:
    st.metric("Staff Present", today_df["EmployeeID"].nunique())

with kpi2:
    st.metric("Absentees", len(absent_today))

with kpi3:
    st.metric("Late Staff", int(today_df["IsLate"].sum()))

with kpi4:
    avg_arrival = time_to_minutes(today_df["FirstTimeIn"]).mean()
    st.metric("Avg Arrival", minutes_to_hhmm(avg_arrival))

with kpi5:
    avg_hours = today_df["TotalHours"].mean()
    st.metric("Avg Hours", f"{avg_hours:.1f}" if not pd.isna(avg_hours) else "N/A")

with kpi6:
    st.metric("Missing Clock-Out", int(today_df["IsMissingClockOut"].sum()))


# -----------------------------
# TABS
# -----------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Overview",
    "Staff Details",
    "Late Arrivals",
    "Absentees",
    "Missing Clock-Outs"
])


# -----------------------------
# OVERVIEW TAB
# -----------------------------
with tab1:
    st.subheader("Attendance Overview")

    c1, c2 = st.columns(2)

    with c1:
        trend_df = (
            filtered_df.groupby("Date")["EmployeeID"]
            .nunique()
            .reset_index(name="Staff Present")
        )

        fig_trend = px.line(
            trend_df,
            x="Date",
            y="Staff Present",
            markers=True,
            title="Daily Attendance Trend"
        )
        st.plotly_chart(fig_trend, use_container_width=True)

        late_section = (
            filtered_df[filtered_df["IsLate"]]
            .groupby("SectionName")
            .size()
            .reset_index(name="Late Count")
        )

        fig_late_section = px.bar(
            late_section,
            x="SectionName",
            y="Late Count",
            title="Late Arrivals by Section"
        )
        st.plotly_chart(fig_late_section, use_container_width=True)

    with c2:
        clock_dist = filtered_df.copy()
        clock_dist["ArrivalHour"] = pd.to_datetime(
            clock_dist["FirstTimeIn"],
            format="%H:%M:%S",
            errors="coerce"
        ).dt.hour

        clock_dist = (
            clock_dist.dropna(subset=["ArrivalHour"])
            .groupby("ArrivalHour")
            .size()
            .reset_index(name="Count")
        )

        fig_clock = px.bar(
            clock_dist,
            x="ArrivalHour",
            y="Count",
            title="Clock-In Distribution by Hour"
        )
        st.plotly_chart(fig_clock, use_container_width=True)

        avg_hours_staff = (
            filtered_df.groupby("FullName")["TotalHours"]
            .mean()
            .sort_values(ascending=False)
            .head(10)
            .reset_index()
        )

        fig_hours = px.bar(
            avg_hours_staff,
            x="FullName",
            y="TotalHours",
            title="Top 10 Average Hours Worked"
        )
        st.plotly_chart(fig_hours, use_container_width=True)

    st.markdown("---")

    r1, r2, r3 = st.columns(3)

    with r1:
        st.markdown("### Top 10 Late Comers")
        late_rank = (
            filtered_df[filtered_df["IsLate"]]
            .groupby("FullName")
            .size()
            .sort_values(ascending=False)
            .head(10)
            .reset_index(name="Late Days")
        )
        st.dataframe(late_rank, use_container_width=True, hide_index=True)

    with r2:
        st.markdown("### Top 10 Highest Attendance")
        high_att = (
            filtered_df.groupby("FullName")["Date"]
            .nunique()
            .sort_values(ascending=False)
            .head(10)
            .reset_index(name="Present Days")
        )
        st.dataframe(high_att, use_container_width=True, hide_index=True)

    with r3:
        st.markdown("### Top 10 Lowest Attendance")
        low_att = (
            filtered_df.groupby("FullName")["Date"]
            .nunique()
            .sort_values(ascending=True)
            .head(10)
            .reset_index(name="Present Days")
        )
        st.dataframe(low_att, use_container_width=True, hide_index=True)


# -----------------------------
# STAFF DETAILS TAB
# -----------------------------
with tab2:
    st.subheader("Staff Attendance Details")

    display_cols = [
        "Date",
        "VNPF",
        "EmployeeID",
        "FullName",
        "SectionName",
        "DayOfWeek",
        "FirstTimeIn",
        "LastTimeOut",
        "LastTimeIn",
        "LateBy",
        "TotalHours",
        "TotalHours_str"
    ]

    st.dataframe(
        filtered_df[display_cols].sort_values(["Date", "FullName"], ascending=[False, True]),
        use_container_width=True,
        hide_index=True
    )


# -----------------------------
# LATE ARRIVALS TAB
# -----------------------------
with tab3:
    st.subheader(f"Late Staff for {latest_day.date()}")

    late_today = today_df[today_df["IsLate"]][[
        "FullName",
        "SectionName",
        "FirstTimeIn",
        "LateBy"
    ]]

    st.dataframe(late_today, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("Historical Late Arrivals")

    late_history = filtered_df[filtered_df["IsLate"]][[
        "Date",
        "FullName",
        "SectionName",
        "FirstTimeIn",
        "LateBy"
    ]].sort_values(["Date", "LateBy"], ascending=[False, False])

    st.dataframe(late_history, use_container_width=True, hide_index=True)


# -----------------------------
# ABSENTEES TAB
# -----------------------------
with tab4:
    st.subheader(f"Absent Staff for {latest_day.date()}")

    st.dataframe(
        absent_today[["VNPF", "EmployeeID", "FullName", "SectionName"]],
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Absentees are calculated from the Employees and Departments tables, "
        "minus staff who appear in vw_AttReport1 for the selected date."
    )


# -----------------------------
# MISSING CLOCK-OUT TAB
# -----------------------------
with tab5:
    st.subheader(f"Missing Clock-Outs for {latest_day.date()}")

    missing_today = today_df[today_df["IsMissingClockOut"]][[
        "FullName",
        "SectionName",
        "FirstTimeIn",
        "LastTimeOut",
        "TotalHours"
    ]]

    st.dataframe(missing_today, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("Historical Missing Clock-Outs")

    missing_history = filtered_df[filtered_df["IsMissingClockOut"]][[
        "Date",
        "FullName",
        "SectionName",
        "FirstTimeIn",
        "LastTimeOut",
        "TotalHours"
    ]].sort_values(["Date", "FullName"], ascending=[False, True])

    st.dataframe(missing_history, use_container_width=True, hide_index=True)