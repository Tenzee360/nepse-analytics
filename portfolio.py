import os
import streamlit as st
import pandas as pd

def show_portfolio(df):
    st.subheader("💼 मेरो Portfolio Tracker")
    p_file = "my_portfolio.csv"
    if not os.path.exists(p_file):
        sample = [{"Symbol": "NABIL", "Quantity": 50, "Buy_Price": 510.0}]
        pd.DataFrame(sample).to_csv(p_file, index=False)

    port_df = pd.read_csv(p_file)
    edited_df = st.data_editor(port_df, num_rows="dynamic")

    if st.button("💾 Portfolio सेभ गर्नुहोस्"):
        edited_df.to_csv(p_file, index=False)
        st.success("पोर्टफोलियो सेभ भयो!")

    if not edited_df.empty and 'symbol' in df.columns:
        p_col = next((c for c in ['lastTradedPrice', 'ltp', 'closePrice'] if c in df.columns), None)
        if p_col:
            lp_df = df[['symbol', p_col]].copy()
            lp_df['symbol'] = lp_df['symbol'].str.upper()
            lp_df[p_col] = pd.to_numeric(lp_df[p_col], errors='coerce')

            calc = edited_df.dropna().copy()
            calc['Symbol'] = calc['Symbol'].astype(str).str.upper()
            calc = pd.merge(
                calc, lp_df,
                left_on='Symbol', right_on='symbol', how='left'
            )
            calc.rename(columns={p_col: 'Live_Price'}, inplace=True)
            live_p = calc['Live_Price'].fillna(calc['Buy_Price'])
            calc['Investment'] = calc['Quantity'] * calc['Buy_Price']
            calc['Current_Value'] = calc['Quantity'] * live_p
            calc['Profit_Loss'] = calc['Current_Value'] - calc['Investment']

            tot_inv = calc['Investment'].sum()
            tot_val = calc['Current_Value'].sum()
            tot_pl = tot_val - tot_inv
            pct = (tot_pl / tot_inv * 100) if tot_inv > 0 else 0

            k1, k2, k3 = st.columns(3)
            k1.metric("कुल लगानी", f"रु. {tot_inv:,.2f}")
            k2.metric("हालको मूल्य", f"रु. {tot_val:,.2f}")
            k3.metric("कुल नाफा/घाटा", f"रु. {tot_pl:,.2f}", f"{pct:.2f}%")
            st.dataframe(calc)
