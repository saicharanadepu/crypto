"""TradingView Lightweight Charts frontend; local strategy data only."""
import json
import streamlit.components.v1 as components

def render_chart(frame, levels, asset, tf):
    candles=[dict(time=int(r.timestamp),open=float(r.open),high=float(r.high),low=float(r.low),close=float(r.close)) for r in frame.itertuples()]
    payload=json.dumps({"candles":candles,"levels":levels,"title":asset+"USD · "+tf},allow_nan=False).replace("<","\\u003c")
    html="""<!doctype html><html><head><script src="https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"></script><style>
    body{margin:0;background:white;color:#131722;font:13px system-ui,-apple-system,"Segoe UI",sans-serif}#wrap{display:flex;height:560px;border:1px solid #e0e3eb;border-radius:6px;overflow:hidden}#tools{width:42px;display:flex;flex-direction:column;gap:5px;padding:5px;border-right:1px solid #e0e3eb}button,select{font:inherit}button{background:white;border:1px solid #e0e3eb;border-radius:4px;padding:7px;cursor:pointer;color:#334155}button:hover,button.active{background:#e8efff;color:#2962ff}#main{flex:1;min-width:0;position:relative}#head{height:34px;display:flex;align-items:center;gap:8px;padding:0 8px}#chart{height:calc(100% - 34px)}#error{padding:12px;color:#b91c1c}</style></head><body><div id="wrap"><div id="tools"><button title="Crosshair / pan" data-mode="pan">↖</button><button title="Trend line" data-mode="trend">╱</button><button title="Horizontal line" data-mode="horizontal">━</button><button title="Remove last drawing" id="undo">⌫</button><button title="Clear all user drawings" id="clear">×</button></div><div id="main"><div id="head"><b id="title"></b><span id="ohlc"></span><select id="drawing"><option value="">Select drawing</option></select><button id="edit">Edit</button><button id="delete">Delete</button><button id="fit">Fit</button><button id="log">Log</button></div><div id="chart"></div></div></div><script>
    const data=PAYLOAD;
    document.getElementById('title').textContent=data.title;
    if(!window.LightweightCharts){document.getElementById('chart').innerHTML='<div id="error">Chart library unavailable. Use the fallback chart below.</div>';}else{
    const el=document.getElementById('chart'), chart=LightweightCharts.createChart(el,{width:el.clientWidth,height:el.clientHeight,layout:{background:{color:'#ffffff'},textColor:'#334155'},grid:{vertLines:{color:'#f0f3fa'},horzLines:{color:'#f0f3fa'}},rightPriceScale:{borderColor:'#e0e3eb',scaleMargins:{top:.12,bottom:.12}},timeScale:{borderColor:'#e0e3eb',timeVisible:true,secondsVisible:false,rightOffset:12},crosshair:{mode:0},handleScale:true,handleScroll:true});
    const series=chart.addCandlestickSeries({upColor:'#089981',downColor:'#f23645',borderVisible:false,wickUpColor:'#089981',wickDownColor:'#f23645',priceFormat:{type:'price',precision:2,minMove:.01}});series.setData(data.candles);
    for(const p of data.levels)series.createPriceLine({price:p.level,color:p.side==='BSL'?'#b45309':'#0369a1',lineWidth:1,lineStyle:2,axisLabelVisible:true,title:p.side});
    chart.timeScale().fitContent();new ResizeObserver(()=>chart.resize(el.clientWidth,el.clientHeight)).observe(el);
    let mode='pan',start=null,drawings=[],log=false,editing=null,seq=0;
    const picker=document.getElementById('drawing');
    function refresh(){picker.replaceChildren(new Option('Select drawing',''));for(const d of drawings)picker.add(new Option(d.kind+' '+d.id,String(d.id)));}
    function remove(d){if(d.line)series.removePriceLine(d.line);else chart.removeSeries(d.series);drawings=drawings.filter(x=>x!==d);refresh();}
    function add(kind,points){const d={id:++seq,kind,points};if(kind==='horizontal')d.line=series.createPriceLine({price:points[0].value,color:'#2962ff',lineWidth:2,axisLabelVisible:true,title:''});else{d.series=chart.addLineSeries({color:'#2962ff',lineWidth:2,priceLineVisible:false,lastValueVisible:false});d.series.setData(points.slice().sort((a,b)=>a.time-b.time));}drawings.push(d);refresh();picker.value=String(d.id);}
    function finish(kind,points){if(editing){remove(editing);editing=null;}add(kind,points);mode='pan';start=null;}
    document.getElementById('edit').onclick=()=>{editing=drawings.find(d=>String(d.id)===picker.value)||null;if(editing){mode=editing.kind;start=null;document.getElementById('edit').textContent='Click new point(s)';}};
    document.getElementById('delete').onclick=()=>{const d=drawings.find(d=>String(d.id)===picker.value);if(d)remove(d);editing=null;mode='pan';};
    document.getElementById('clear').onclick=()=>{for(const d of drawings.slice())remove(d);editing=null;mode='pan';};
    document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;start=null;editing=null;document.getElementById('edit').textContent='Edit';document.querySelectorAll('[data-mode]').forEach(x=>x.classList.toggle('active',x===b));});
    chart.subscribeCrosshairMove(p=>{const c=p.seriesData.get(series);if(c)document.getElementById('ohlc').textContent='O '+c.open.toFixed(2)+' H '+c.high.toFixed(2)+' L '+c.low.toFixed(2)+' C '+c.close.toFixed(2);});
    chart.subscribeClick(p=>{if(!p.point||!p.time||mode==='pan')return;const price=series.coordinateToPrice(p.point.y);if(price===null)return;if(mode==='horizontal'){finish('horizontal',[{time:p.time,value:price}]);document.getElementById('edit').textContent='Edit';}else if(!start){start={time:p.time,value:price};}else{if(start.time!==p.time){finish('trend',[start,{time:p.time,value:price}]);document.getElementById('edit').textContent='Edit';}start=null;}});
    document.getElementById('undo').onclick=()=>{const d=drawings[drawings.length-1];if(d)remove(d);editing=null;mode='pan';};
    document.getElementById('fit').onclick=()=>{chart.timeScale().fitContent();chart.priceScale('right').applyOptions({autoScale:true});};
    document.getElementById('log').onclick=()=>{log=!log;chart.priceScale('right').applyOptions({mode:log?1:0});};
    }</script></body></html>""".replace("PAYLOAD",payload)
    components.html(html,height=565)
