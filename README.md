# Staff Attendance Dashboard

A modern Streamlit-based dashboard for monitoring staff attendance, connecting directly to a SQL Server database.

## Features
- **Live Connection**: Reads directly from `AMPS_2010.dbo.vw_Timedata`.
- **Automatic Summaries**: Calculates First In, Last Out, Hours Worked, Late Status, and Missing Clock-outs.
- **Absentee Tracking**: Cross-references attendance with an employee master list to identify absentees.
- **Interactive Visuals**: Plotly charts for trends, distributions, and rankings.
- **Detailed Filters**: Filter by Date Range, Section, Employee Name, and Attendance Status.
- **Executive KPI Cards**: Real-time stats for the latest available date.

## Prerequisites
- Python 3.8+
- SQL Server access (AMPS_2010 database)
- ODBC Driver for SQL Server (e.g., [ODBC Driver 17](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server))

## Setup Instructions

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd staff-attendance-dashboard
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Secrets**:
   Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in your database credentials:
   ```bash
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```

4. **Run the Dashboard**:
   ```bash
   streamlit run app.py
   ```

## Security & Deployment
- **Credentials**: Never commit `secrets.toml` to version control.
- **Network Access**: If the SQL Server is inside an office network, ensure the hosting environment (e.g., Streamlit Cloud) has access via VPN, firewall rules, or a public IP restricted to specific sources.
- **Employee Master Table**: The `load_employee_master` function in `app.py` currently uses placeholder data. Update the SQL query inside this function to point to your actual employee table.

## Data Source Requirements
The dashboard expects a view named `AMPS_2010.dbo.vw_Timedata` with the following fields:
- `EmployeeID`
- `Date`
- `Timedata` (Datetime)
- `InOut` (In/Out indicator)
