import pandas as pd
import streamlit as st

def portfolio(pairs,df):
    st.subheader('Private session portfolio')
    st.caption('Spot only. Holdings stay in this browser session; export locally before closing. No orders are placed.')
    capital=st.number_input('Starting capital (INR)',min_value=1.0,value=500000.0)
    target=st.number_input('Target (INR)',min_value=1.0,value=10000000.0)
    fx=st.number_input('INR per USDT (enter current rate)',min_value=0.0,value=0.0)
    cash=st.number_input('Cash reserve (INR)',min_value=0.0,value=0.0)
    holdings=st.data_editor(pd.DataFrame(columns=['Pair','Quantity','Average USDT']),num_rows='dynamic',key='private_holdings',column_config={'Pair':st.column_config.SelectboxColumn(options=pairs),'Quantity':st.column_config.NumberColumn(min_value=0),'Average USDT':st.column_config.NumberColumn(min_value=0)})
    h=holdings.dropna().copy()
    prices=df.set_index('Pair')['Daily close'] if 'Daily close' in df else pd.Series(dtype=float)
    h['Last daily close']=h.Pair.map(prices)
    h['Cost USDT']=h.Quantity*h['Average USDT']
    h['Value USDT']=h.Quantity*h['Last daily close']
    h['Unrealized USDT']=h['Value USDT']-h['Cost USDT']
    st.dataframe(h,hide_index=True)
    if fx>0 and len(h) and h['Value USDT'].notna().all():
        value=float(h['Value USDT'].sum())*fx+cash
        st.metric('Estimated portfolio INR',f'{value:,.0f}')
        st.metric('Target completion',f'{100*value/target:.2f}%')
        st.metric('Return vs starting capital',f'{100*(value/capital-1):.2f}%')
    else: st.info('Enter holdings and conversion rate; all holdings need available prices for total valuation.')
    st.download_button('Export private holdings',h.to_csv(index=False),'portfolio.csv')

def alerts(df):
    st.subheader('Technical notification center')
    st.caption('Current snapshot alerts, not a persistent event history or external push service.')
    chosen=st.multiselect('Filter assets',df.Pair.tolist(),key='alert_assets')
    out=df[df.Signal.isin(['RALLY WATCH','REVERSAL WATCH','EXIT REVIEW'])].copy()
    if chosen: out=out[out.Pair.isin(chosen)]
    cols=[c for c in ['Pair','Market condition','Potential action','Evidence','Data source'] if c in out]
    st.dataframe(out[cols],hide_index=True)
    st.download_button('Export alerts',out[cols].to_csv(index=False),'alerts.csv')

def research_desk(df):
    st.subheader('Evidence-based research desk')
    st.caption('Deterministic snapshot queries, not a connected generative AI model.')
    question=st.selectbox('Research question',['Early rally candidates','Potential reversals','Support breakdowns','Missing market data'])
    signal={'Early rally candidates':'RALLY WATCH','Potential reversals':'REVERSAL WATCH','Support breakdowns':'EXIT REVIEW','Missing market data':'NO DATA'}[question]
    out=df[df.Signal.eq(signal)]
    cols=[c for c in ['Pair','Score','Market condition','Evidence','Data source'] if c in out]
    st.metric('Matching assets',len(out))
    st.dataframe(out[cols],hide_index=True)
    st.info('Technical screening only. Fundamental, unlock and identity verification remain required.')

def health(df):
    st.subheader('Data health')
    st.metric('Market coverage',f"{df.Signal.ne('NO DATA').sum()}/{len(df)}")
    if 'Data source' in df: st.dataframe(df['Data source'].fillna('Unavailable').value_counts().rename('Assets'))
    cols=[c for c in ['Pair','Data status','Evidence','Module warnings'] if c in df]
    st.dataframe(df[df.Signal.eq('NO DATA')][cols],hide_index=True)
    st.caption('Ticker matching is not verified token identity. Missing data is not a bearish signal.')
