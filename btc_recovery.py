"""Historical recovery study: causal signals, retrospective cycle labels."""
import numpy as np
import pandas as pd
import streamlit as st

def study(d):
    c=d.close; low=d.low; high=d.high
    dd=1-c/high.cummax()
    ma=c.rolling(200).mean()
    w=c.resample("W-SUN").last()
    w=w[w.index<=c.index[-1]]
    w50=w.rolling(50).mean()
    reclaim=(w>w50)&(w.shift(1)<=w50.shift(1))
    weekly=reclaim.reindex(c.index).fillna(False).astype(bool)
    support=low.shift(1).rolling(30).min()
    resistance=high.shift(1).rolling(30).max()
    sweep=(low<support)&(c>support)
    recent=sweep.rolling(45).max().fillna(0).astype(bool)
    deep=dd.rolling(180).max()>=.50
    breakout=(c>resistance)&(c.shift(1)<=resistance.shift(1))
    above=c>ma
    rules=pd.DataFrame({
        "30D breakout after deep drawdown":deep&breakout,
        "Sweep then 30D breakout":deep&recent&breakout,
        "200D reclaim":deep&above&~above.shift(1).fillna(False),
        "50W reclaim":deep&weekly,
        "200D sustained 10 days":deep&above.rolling(10).sum().eq(10)&~above.rolling(10).sum().shift(1).eq(10),
        "Breakout + 200D trend":deep&breakout&above,
    })
    # Retrospective labels are used ONLY for case studies, never signal generation.
    windows=[("2015","2014-01-01","2015-12-31"),("2018","2018-01-01","2019-12-31"),("2020 shock","2020-02-01","2020-04-30"),("2022","2022-01-01","2023-12-31")]
    cases=[]
    def result(i):
        if i+1>=len(d): return {}
        entry=float(d.open.iloc[i+1]); out={"Entry date":str(d.index[i+1].date()),"Entry":entry}
        for h in (30,90,180,365):
            if i+h<len(d):
                out[f"{h}D return %"]=100*(c.iloc[i+h]/entry-1)
                out[f"{h}D worst excursion %"]=100*(low.iloc[i+1:i+h+1].min()/entry-1)
        return out
    for label,start,end in windows:
        part=c.loc[start:end]
        if not len(part) or d.index.min()>pd.Timestamp(start) or d.index.max()<pd.Timestamp(end): continue
        bottom=part.idxmin()
        for name in rules:
            signals=rules.loc[bottom:bottom+pd.Timedelta(days=365),name]
            hits=signals[signals]
            row={"Cycle":label,"Retrospective low date":str(bottom.date()),"Low close":float(c.loc[bottom]),"Model":name}
            if len(hits):
                t=hits.index[0]; i=d.index.get_loc(t)
                row.update({"Signal date":str(t.date()),"Days after low":(t-bottom).days,"Signal close":float(c.loc[t]),**result(i)})
            cases.append(row)
    tests=[]
    for name in rules:
        for h in (30,90,180,365):
            vals=[]; adverse=[]; last=-h
            for i in range(int(len(d)*.7),len(d)-h):
                if rules[name].iloc[i] and i-last>=h:
                    entry=d.open.iloc[i+1]; vals.append(c.iloc[i+h]/entry-1); adverse.append(low.iloc[i+1:i+h+1].min()/entry-1); last=i
            tests.append({"Model":name,"Days":h,"Holdout N":len(vals),"Positive return %":100*np.mean(np.array(vals)>0) if len(vals)>=10 else np.nan,"Median return %":100*np.median(vals) if len(vals)>=10 else np.nan,"Worst excursion %":100*min(adverse) if adverse else np.nan})
    return rules,pd.DataFrame(cases),pd.DataFrame(tests)

def render(d):
    st.subheader("Historical Bottom & Recovery Lab")
    st.caption("Daily close signals; next daily open entry assumption. Retrospective bottom labels are not live signals.")
    rules,cases,tests=study(d)
    st.write("Historical cycle lows and first subsequent signal for each model")
    st.dataframe(cases,hide_index=True)
    st.caption("Case studies select signals after known lows and therefore cannot establish predictive accuracy. Returns are gross, without fees or slippage.")
    st.write("Chronological holdout including false recoveries")
    st.dataframe(tests,hide_index=True)
    st.caption("Final 30% of history, nonoverlapping outcomes per model/horizon. Rates withheld below ten observations. No model optimization or independent validation.")
    st.write("Latest closed daily candle")
    st.dataframe(pd.DataFrame({"Model":rules.columns,"Status":["SIGNAL" if x else "WAIT" for x in rules.iloc[-1]]}),hide_index=True)
    st.download_button("Download historical bottom cases",cases.to_csv(index=False),"btc_bottom_cases.csv","text/csv")
    st.download_button("Download recovery holdout",tests.to_csv(index=False),"btc_recovery_holdout.csv","text/csv")
