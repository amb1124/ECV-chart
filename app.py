import streamlit as st
import pandas as pd
import altair as alt
from io import BytesIO

st.set_page_config(page_title="Battery Data Dashboard", layout="wide")
st.title("🔋 Battery Data Dashboard")

uploaded_file = st.file_uploader("📤 Upload Excel/CSV File", type=["xlsx", "csv"])

if uploaded_file:
    
    # Load Excel
    if uploaded_file.name.endswith(".xlsx"):
        xls = pd.ExcelFile(uploaded_file)
        sheet_names = xls.sheet_names
    else:
        st.error("❌ Only .xlsx supported right now.")
        st.stop()

    # Containers
    st.info(f"📄 File Loaded: **{uploaded_file.name}**")

    result = []

    # ------------------ LN Sheets Processing ------------------
    ln_sheets = [s for s in sheet_names if "LN" in s.upper()]

    for sheet in ln_sheets:
        df = pd.read_excel(uploaded_file, sheet_name=sheet)
        family = sheet.upper()
        acid_qty = len(df)

        # Auto-detect 2nd discharge column
        discharge_col = None
        for col in df.columns:
            if "2nd" in col.lower() and "discharge" in col.lower():
                discharge_col = col
                break

        if discharge_col:
            ecv_failure = df[df[discharge_col] <= 10.5].shape[0]
        else:
            st.warning(f"⚠️ '2nd discharge' column missing in {sheet}, counted as 0.")
            ecv_failure = 0

        failure_percent = (ecv_failure / acid_qty) * 100 if acid_qty > 0 else 0
        result.append([family, acid_qty, ecv_failure, failure_percent])

    # LN Summary Table
    ln_table = pd.DataFrame(result, columns=[
        "Family", "Acid Filling Qty", "Rej/ECV failure", "ECV failure %"
    ])

    # ------------------ HRD SECTION ------------------
    hrd_sheet = [s for s in sheet_names if "HRD" in s.upper()]

    sap_col = None
    test_col = None

    if hrd_sheet:
        hrd = pd.read_excel(uploaded_file, sheet_name=hrd_sheet[0])

        # Auto-detect SAP Code column
        for col in hrd.columns:
            if "sap" in col.lower() and "code" in col.lower():
                sap_col = col
                break

        # Auto-detect TestResult column
        for col in hrd.columns:
            if "test" in col.lower() and "result" in col.lower():
                test_col = col
                break

        if sap_col and test_col:
            # Family mapping based on SAP Codes
            def map_family(code):
                code = str(code)
                if "DIN50" in code: return "LN1"
                if "DIN60" in code: return "LN2"
                if "DIN70" in code: return "LN3"
                if "DIN80" in code: return "LN4"
                if "DIN95" in code: return "LN5"
                return "OTHERS"

            hrd["Family"] = hrd[sap_col].apply(map_family)
            pdi_qty = hrd.groupby("Family").size()
            pdi_ok = hrd[hrd[test_col].astype(str).str.upper() == "PASS"].groupby("Family").size()

            ln_table["PDI Qty"] = ln_table["Family"].map(pdi_qty).fillna(0).astype(int)
            ln_table["PDI OK"] = ln_table["Family"].map(pdi_ok).fillna(0).astype(int)
        else:
            st.error("❌ HRD sheet found but SAP Code / TestResult column missing. Check names.")

    # ---------------- Display Tables ----------------
    st.subheader("📄 Final LN Summary Table")
    st.dataframe(ln_table, use_container_width=True)

    # Raw LN Sheet Viewer
    with st.expander("📂 View RAW LN Sheet Data"):
        for sheet in ln_sheets:
            df_raw = pd.read_excel(uploaded_file, sheet_name=sheet)
            st.markdown(f"### 🔍 Sheet: **{sheet}**")
            st.dataframe(df_raw, use_container_width=True)

    # ---------------- Chart Section ----------------
    st.subheader("📊 Family Performance Chart")
    chart = alt.Chart(ln_table).transform_fold(
        ["Acid Filling Qty", "PDI Qty", "PDI OK"],
        as_=["Category", "Value"]
    ).mark_bar().encode(
        x="Family:N",
        y="Value:Q",
        color="Category:N"
    ).properties(width=800, height=400)

    st.altair_chart(chart, use_container_width=True)

    # ---------------- Excel Download Button ----------------
    st.subheader("📥 Download Final Report (Excel)")

    def to_excel(df):
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Final_Report")
        return output.getvalue()

    excel_data = to_excel(ln_table)

    st.download_button(
        label="⬇️ Download Final_Report.xlsx",
        data=excel_data,
        file_name="Final_Report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

else:
    st.warning("📌 Upload a file to start processing...")

