import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="Renewal Risk Intelligence", layout="wide")

st.title("🚀 Renewal Risk Intelligence Dashboard")
st.markdown("### AI-Powered Customer Renewal Risk Analysis")

# Load the results
if Path("outputs/renewal_risk_report.csv").exists():
    df = pd.read_csv("outputs/renewal_risk_report.csv", index_col=0)
    
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Accounts", len(df))
    col2.metric("High Risk", len(df[df['risk_tier'] == 'High']), delta="🚨 Immediate action")
    col3.metric("Medium Risk", len(df[df['risk_tier'] == 'Medium']), delta="⚠️ Monitor")
    col4.metric("Low Risk", len(df[df['risk_tier'] == 'Low']), delta="✅ On track")
    
    # Risk distribution pie chart
    fig = px.pie(df, names='risk_tier', title='Risk Distribution',
                 color='risk_tier', color_discrete_map={'High':'red','Medium':'orange','Low':'green'})
    st.plotly_chart(fig, use_container_width=True)
    
    # High risk accounts table
    st.subheader("🔴 High Risk Accounts - Immediate Intervention Required")
    high_risk = df[df['risk_tier'] == 'High'].sort_values('risk_score', ascending=False)
    st.dataframe(high_risk[['account_name', 'risk_score', 'contract_end', 'arr', 'csm', 'explanation']])
    
    # Action items for CSMs
    st.subheader("📋 Action Items for Customer Success Managers")
    for idx, row in high_risk.iterrows():
        with st.expander(f"🎯 {row['account_name']} - Risk Score: {row['risk_score']}/100"):
            st.write(f"**CSM:** {row['csm']}")
            st.write(f"**Contract Ends:** {row['contract_end']}")
            st.write(f"**ARR:** ${row['arr']:,.0f}")
            st.write(f"**Risk Factors:** {row['explanation']}")
            st.warning("**Recommended Actions:** Schedule executive business review, review SDK upgrade path, prepare retention offer")
    
    # Download button
    csv = df.to_csv()
    st.download_button("📥 Download Full Report (CSV)", csv, "renewal_risk_report.csv", "text/csv")
    
else:
    st.error("Run renewal_risk_tool.py first to generate the report!")
    st.code("python renewal_risk_tool.py")