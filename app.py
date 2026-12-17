import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date, timedelta
from nepse_data_api import Nepse
from portfolio import show_portfolio

st.set_page_config(page_title="मेरो NEPSE Ultimate एप", layout="wide")
st.title("📈 मेरो व्यक्तिगत NEPSE Ultimate एनालिटिक्स")

def calc_ema(s, span=10):
    return s.ewm(span=span, adjust=False).mean()

def calc_rsi(s, period=14):
    d = s.diff()
    g = d.clip(lower=0).rolling(period).mean()
    l = (-d.clip(upper=0)).rolling(period).mean()
    return 100 - (100 / (1 + (g / l)))

def get_col(df_in, names):
    for n in names:
        if n in df_in.columns:
            return n
    return None

def is_valid_df(d):
    return isinstance(d, pd.DataFrame) and not d.empty and 'symbol' in d.columns and len(d) > 10

@st.cache_data(ttl=300)
def load_live_data():
    nepse = Nepse()
    try:
        status = nepse.get_market_status()
    except Exception:
        status = {'isOpen': 'CLOSED'}

    try:
        df_now = pd.DataFrame(nepse.get_stocks())
        if is_valid_df(df_now):
            return status, df_now
    except Exception:
        pass

    for i in range(0, 10):
        try:
            d_str = (date.today() - timedelta(days=i)).strftime("%Y-%m-%d")
            df_past = pd.DataFrame(nepse.get_stocks(date=d_str))
            if is_valid_df(df_past):
                return status, df_past
        except Exception:
            continue
    return status, pd.DataFrame()

@st.cache_data(ttl=3600)
def load_history(num_days=25):
    nepse = Nepse()
    all_days = []
    for i in range(num_days):
        try:
            d_str = (date.today() - timedelta(days=i)).strftime("%Y-%m-%d")
            t_df = pd.DataFrame(nepse.get_stocks(date=d_str))
            if is_valid_df(t_df):
                if 'businessDate' not in t_df.columns:
                    t_df['businessDate'] = d_str
                all_days.append(t_df)
        except Exception:
            continue
    return pd.concat(all_days, ignore_index=True) if all_days else pd.DataFrame()

if st.sidebar.button("🔄 Refresh All Data"):
    st.cache_data.clear()

with st.spinner("नेप्सेबाट डाटा तान्दैछ..."):
    status, df = load_live_data()

is_open = "🟢 खुला (OPEN)" if isinstance(status, dict) and status.get('isOpen') == 'OPEN' else "🔴 बन्द (CLOSED)"
st.sidebar.success(f"बजार अवस्था: {is_open}")

if not is_valid_df(df):
    st.warning("⚠️ नेप्सेको सर्भर अहिले अपडेट हुँदैछ। कृपया केही बेरमा बायाँ मेनुबाट Refresh थिच्नुहोला।")
else:
    t1, t2, t3, t4, t5, t6 = st.tabs([
        "📊 Market", "🚀 Gainers/Losers", "⚡ Tech Scanner",
        "🕵️ Broker/Floorsheet", "🕯️ Pro Chart", "💼 My Portfolio"
    ])

    with t1:
        st.subheader(f"बजार विवरण ({len(df)} कम्पनीहरू)")
        q = st.text_input("Symbol खोज्नुहोस्:")
        st.dataframe(df[df['symbol'].str.contains(q.upper(), na=False)] if q else df, use_container_width=True)

    with t2:
        c1, c2 = st.columns(2)
        p_col = get_col(df, ['ltp', 'closePrice', 'lastTradedPrice'])
        v_col = get_col(df, ['totalTradeQuantity', 'totalTradedQuantity', 'volume', 'shareTraded'])
        chg_col = get_col(df, ['percentageChange', 'percentChange', 'changePercent'])
        prev_col = get_col(df, ['previousClose', 'previousDayClosePrice'])
        if not chg_col and p_col and prev_col:
            df[p_col] = pd.to_numeric(df[p_col], errors='coerce')
            df[prev_col] = pd.to_numeric(df[prev_col], errors='coerce')
            df['Change_%'] = ((df[p_col] - df[prev_col]) / df[prev_col] * 100).round(2)
            chg_col = 'Change_%'
        if chg_col and p_col:
            df[chg_col] = pd.to_numeric(df[chg_col], errors='coerce')
            cols = [c for c in ['symbol', p_col, chg_col, v_col] if c]
            c1.success("🟢 Top 10 Gainers")
            c1.dataframe(df.sort_values(by=chg_col, ascending=False).head(10)[cols])
            c2.error("🔴 Top 10 Losers")
            c2.dataframe(df.sort_values(by=chg_col, ascending=True).head(10)[cols])

    with t3:
        st.subheader("⚡ All-Stock Technical Scanner")
        s1, s2, s3 = st.columns(3)
        max_rsi = s1.slider("अधिकतम RSI:", 20, 80, 45)
        above_ema = s2.checkbox("10 EMA भन्दा माथि मात्र", False)
        vol_spike = s3.checkbox("Volume Spike (1.5x+) मात्र", False)
        if st.button("🚀 सबै कम्पनी स्क्यान गर्नुहोस्"):
            h_all = load_history(25)
            rows = []
            if is_valid_df(h_all):
                v_c = get_col(h_all, ['totalTradeQuantity', 'totalTradedQuantity', 'volume', 'shareTraded'])
                for sym, g in h_all.groupby('symbol'):
                    g = g.drop_duplicates(subset=['businessDate']).sort_values(by='businessDate')
                    if len(g) >= 15:
                        cc = get_col(g, ['closePrice', 'ltp', 'lastTradedPrice'])
                        if cc:
                            g[cc] = pd.to_numeric(g[cc], errors='coerce')
                            ema10, rsi14 = calc_ema(g[cc], 10).iloc[-1], calc_rsi(g[cc], 14).iloc[-1]
                            lp = g[cc].iloc[-1]
                            vr = 0
                            if v_c:
                                g[v_c] = pd.to_numeric(g[v_c], errors='coerce')
                                av, lv = g[v_c].iloc[:-1].mean(), g[v_c].iloc[-1]
                                vr = round(lv / av, 2) if (pd.notna(av) and av > 0) else 0
                            if pd.notna(rsi14) and pd.notna(ema10):
                                rows.append({'Symbol': sym, 'Close': round(lp, 2), '10_EMA': round(ema10, 2), 'RSI_14': round(rsi14, 2), 'Above_EMA': lp > ema10, 'Vol_Ratio': vr})
            rdf = pd.DataFrame(rows)
            if not rdf.empty:
                rdf = rdf[rdf['RSI_14'] <= max_rsi]
                if above_ema: rdf = rdf[rdf['Above_EMA'] == True]
                if vol_spike: rdf = rdf[rdf['Vol_Ratio'] >= 1.5]
                st.success(f"सर्त मिलेका कम्पनीहरू: **{len(rdf)}**")
                st.dataframe(rdf.sort_values(by='RSI_14'), use_container_width=True)

    with t4:
        st.subheader("🕵️ Broker Accumulation / Distribution")
        syms = sorted(df['symbol'].dropna().unique().tolist())
        sym_fs = st.selectbox("कम्पनी छान्नुहोस्:", syms, index=syms.index("NABIL") if "NABIL" in syms else 0)
        if st.button("📥 Floorsheet तान्नुहोस्"):
            fs_df = pd.DataFrame(Nepse().get_floorsheet(symbol=sym_fs))
            if not fs_df.empty:
                b_col = next((c for c in fs_df.columns if 'buyer' in c.lower()), None)
                s_col = next((c for c in fs_df.columns if 'seller' in c.lower()), None)
                q_col = next((c for c in fs_df.columns if 'quantity' in c.lower() or 'traded' in c.lower()), None)
                if b_col and s_col and q_col:
                    net = pd.DataFrame({'Buy': fs_df.groupby(b_col)[q_col].sum(), 'Sell': fs_df.groupby(s_col)[q_col].sum()}).fillna(0)
                    net['Net'] = net['Buy'] - net['Sell']
                    c1, c2 = st.columns(2)
                    c1.success("🟢 Top Accumulators"); c1.dataframe(net.sort_values(by='Net', ascending=False).head(10))
                    c2.error("🔴 Top Distributors"); c2.dataframe(net.sort_values(by='Net', ascending=True).head(10))
                st.dataframe(fs_df.head(50))
            else:
                st.warning("अहिले Floorsheet डाटा उपलब्ध छैन।")

    with t5:
        st.subheader("🕯️ Candlestick, EMA, Bollinger, RSI, Pivot र Fibonacci")
        syms_c = sorted(df['symbol'].dropna().unique().tolist())
        sym_c = st.selectbox("चार्ट हेर्न कम्पनी छान्नुहोस्:", syms_c, index=syms_c.index("NABIL") if "NABIL" in syms_c else 0, key="c_sym")
        days = st.slider("दिन संख्या:", 20, 60, 40)
        if st.button("📊 चार्ट देखाउनुहोस्"):
            fh = load_history(days)
            if is_valid_df(fh):
                h = fh[fh['symbol'] == sym_c].drop_duplicates(subset=['businessDate']).sort_values(by='businessDate').copy()
                for c in ['openPrice', 'highPrice', 'lowPrice', 'closePrice', 'ltp']:
                    if c in h.columns: h[c] = pd.to_numeric(h[c], errors='coerce')
                cc = get_col(h, ['closePrice', 'ltp'])
                if cc and not h.empty:
                    h['EMA10'], h['RSI14'] = calc_ema(h[cc], 10), calc_rsi(h[cc], 14)
                    sma14, std14 = h[cc].rolling(14).mean(), h[cc].rolling(14).std()
                    fig = go.Figure()
                    fig.add_trace(go.Candlestick(x=h['businessDate'], open=h['openPrice'], high=h['highPrice'], low=h['lowPrice'], close=h[cc], name="Price"))
                    fig.add_trace(go.Scatter(x=h['businessDate'], y=h['EMA10'], line=dict(color='orange', width=2), name="10 EMA"))
                    fig.add_trace(go.Scatter(x=h['businessDate'], y=sma14 + 2*std14, line=dict(color='blue', dash='dot'), name="BB Upper"))
                    fig.add_trace(go.Scatter(x=h['businessDate'], y=sma14 - 2*std14, line=dict(color='blue', dash='dot'), name="BB Lower"))
                    fig.update_layout(title=f"{sym_c} Technical Chart", xaxis_rangeslider_visible=False, height=450)
                    st.plotly_chart(fig, use_container_width=True)
                    last = h.iloc[-1]
                    piv = (last['highPrice'] + last['lowPrice'] + last[cc]) / 3
                    r1, s1 = (2 * piv) - last['lowPrice'], (2 * piv) - last['highPrice']
                    hmax, lmin = h['highPrice'].max(), h['lowPrice'].min()
                    diff = hmax - lmin
                    m1, m2, m3 = st.columns(3)
                    m1.info(f"**RSI (14):** {last['RSI14']:.2f}" if pd.notna(last['RSI14']) else "**RSI (14):** N/A")
                    m2.success(f"**Pivot:** R1: {r1:.2f} | P: {piv:.2f} | S1: {s1:.2f}")
                    m3.warning(f"**Fib:** 38.2%: {hmax - 0.382*diff:.2f} | 50%: {hmax - 0.5*diff:.2f} | 61.8%: {hmax - 0.618*diff:.2f}")

    with t6:
                        show_portfolio(df)

