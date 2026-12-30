(() => {
  'use strict';
  const data = window.TAXI_DATA;
  if (!data) return;
  const $ = id => document.getElementById(id);
  const esc = value => String(value).replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
  const number = value => Number(value).toLocaleString('en-US', {maximumFractionDigits:0});
  const compact = value => Number(value).toLocaleString('en-US', {notation:'compact', maximumFractionDigits:2});
  const money = value => Number.isFinite(value) ? '$' + value.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}) : 'n.a.';
  const percent = value => (100 * value).toFixed(1) + '%';
  const ratio = (a,b) => b ? a/b : NaN;
  const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const weekdays = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
  const state = {view:'overview',month:'all',borough:'all',daytype:'all'};
  const unpack = (columns, rows) => rows.map(row => Object.fromEntries(columns.map((column,index) => [column,row[index]])));
  const rows = unpack(data.explorerColumns,data.explorer);
  const zoneRows = unpack(data.zoneColumns,data.zones);
  const totals = records => records.reduce((sum,row) => {
    for (const key of ['trips','fare_amount','occupied_minutes','distance_miles']) sum[key] += Number(row[key] || 0);
    return sum;
  },{trips:0,fare_amount:0,occupied_minutes:0,distance_miles:0});
  const matches = (row, ignoreMonth = false) => (ignoreMonth || state.month==='all' || row.source_month===state.month)
    && (state.borough==='all' || row.pickup_borough===state.borough)
    && (state.daytype==='all' || row.day_type===state.daytype);
  function group(records,key){const result=new Map();for(const row of records){if(!result.has(row[key]))result.set(row[key],[]);result.get(row[key]).push(row);}return [...result].map(([label,items])=>({label,...totals(items)}));}
  const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`;
  function kpi(label,value,sub,index=0){return `<article class="kpi"><span class="label">${esc(label)}</span><strong>${esc(value)}</strong><span class="sub">${esc(sub)}</span><svg class="kpi-icon" aria-hidden="true"><use href="#${['grid','trend','plane','check'][index%4]}"/></svg></article>`;}
  function svgRoot(width,height,title,body){return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(title)}"><title>${esc(title)}</title>${body}</svg>`;}
  function lineChart(element,series,labels,options={}){
    const width=Math.max(280,element.clientWidth),height=options.height||225;
    const left=46,right=15,top=18,bottom=35,plotW=width-left-right,plotH=height-top-bottom;
    const all=series.flatMap(s=>s.values).filter(Number.isFinite);
    const ceiling=Math.max(1,...all)*1.12;
    const x=index=>left+index*plotW/Math.max(1,labels.length-1), y=value=>top+plotH-value/ceiling*plotH;
    let body='';
    for(let tick=0;tick<=4;tick++){const value=ceiling*tick/4, yy=y(value);body+=`<line x1="${left}" x2="${width-right}" y1="${yy}" y2="${yy}" stroke="#e9efed"/><text x="${left-10}" y="${yy+3}" text-anchor="end">${esc(compact(value))}</text>`;}
    const step=labels.length>20?Math.ceil(labels.length/(width<500?3:5)):(width<450?3:1);
    labels.forEach((label,index)=>{if(index%step===0 && (index===0 || index<=labels.length-1-step*.6) || index===labels.length-1)body+=`<text x="${x(index)}" y="${height-10}" text-anchor="middle">${esc(label)}</text>`;});
    series.forEach((s,seriesIndex)=>{
      const points=s.values.map((value,index)=>`${x(index)},${y(value)}`);
      if(options.area && seriesIndex===0)body+=`<path d="M${x(0)},${y(0)} L${points.join(' L')} L${x(labels.length-1)},${y(0)} Z" fill="#e5f0ea" stroke="none"/>`;
      body+=`<polyline points="${points.join(' ')}" fill="none" stroke="${s.color}" stroke-width="${seriesIndex?1.8:2.3}" ${seriesIndex?'stroke-dasharray="5 3"':''}/>`;
      s.values.forEach((value,index)=>{
        const selected=options.selected===index, radius=labels.length>20?2:3.6;
        body+=`<circle class="chart-point" cx="${x(index)}" cy="${y(value)}" r="${selected?6:radius}" fill="${s.color}" stroke="white" stroke-width="1.5" data-tip="${esc(s.name+' · '+(options.fullLabels?.[index]||labels[index])+'\n'+number(value)+' trips')}"><title>${esc(s.name+' '+labels[index]+': '+number(value)+' trips')}</title></circle>`;
      });
    });
    element.innerHTML=svgRoot(width,height,options.title||'Trips over time',body);
  }
  function hourChart(records){
    const element=$('hour-chart'),width=Math.max(280,element.clientWidth),height=242,left=39,right=9,top=20,bottom=32;
    const grouped=new Map(group(records,'pickup_hour').map(row=>[Number(row.label),row.trips]));
    const values=Array.from({length:24},(_,i)=>grouped.get(i)||0),max=Math.max(1,...values)*1.12;
    const step=(width-left-right)/24,barWidth=step*.6;
    let body='';
    for(let n=0;n<=4;n++){const val=max*n/4,yy=height-bottom-(height-top-bottom)*n/4;body+=`<line x1="${left}" x2="${width-right}" y1="${yy}" y2="${yy}" stroke="#e9efed"/><text x="${left-7}" y="${yy+3}" text-anchor="end">${compact(val)}</text>`;}
    values.forEach((value,hour)=>{const h=value/max*(height-top-bottom),x=left+hour*step+step*.2;body+=`<rect class="hour-bar" x="${x}" y="${height-bottom-h}" width="${barWidth}" height="${Math.max(0,h)}" rx="2" fill="${value===Math.max(...values)?'#28654f':'#98b9ad'}" data-tip="${String(hour).padStart(2,'0')}:00–${String(hour+1).padStart(2,'0')}:00\n${number(value)} trips"/>`;if(hour%4===0)body+=`<text x="${x+barWidth/2}" y="${height-11}" text-anchor="middle">${String(hour).padStart(2,'0')}</text>`;});
    element.innerHTML=svgRoot(width,height,'Eligible trips by pickup hour, from midnight to 11 pm',body);
  }
  function aggregateZones(){const groups=new Map();for(const row of zoneRows.filter(r=>matches(r))){if(!groups.has(row.zone_id))groups.set(row.zone_id,{...row,trips:0,fare_amount:0,occupied_minutes:0});const current=groups.get(row.zone_id);current.trips+=row.trips;current.fare_amount+=row.fare_amount;current.occupied_minutes+=row.occupied_minutes;}return [...groups.values()].sort((a,b)=>b.trips-a.trips);}
  function renderOverview(selected){
    const sum=totals(selected);
    $('overview-kpis').innerHTML=[kpi('Eligible trips',compact(sum.trips),'Recorded paid trips',0),kpi('Recorded fares','$'+compact(sum.fare_amount),'Before tips and surcharges',1),kpi('Average fare / trip',money(ratio(sum.fare_amount,sum.trips)),'Weighted by trip count',2),kpi('Fare / occupied hour',money(ratio(60*sum.fare_amount,sum.occupied_minutes)),'Excludes all idle time and costs',3)].join('');
    const monthly=group(rows.filter(r=>matches(r,true)),'source_month');const monthlyMap=new Map(monthly.map(r=>[r.label,r.trips]));
    const monthKeys=Array.from({length:12},(_,i)=>`2025-${String(i+1).padStart(2,'0')}`);
    $('trend-context').textContent=`${state.borough==='all'?'All pickup boroughs':state.borough} · ${state.daytype==='all'?'all days':state.daytype.toLowerCase()} · full-year context`;
    lineChart($('monthly-chart'),[{name:'Eligible',color:'#22745c',values:monthKeys.map(m=>monthlyMap.get(m)||0)}],months,{area:true,selected:monthKeys.indexOf(state.month),title:'Monthly eligible trips, full-year context'});
    const zones=aggregateZones().slice(0,8),largest=Math.max(1,...zones.map(r=>r.trips));
    $('zone-bars').innerHTML=zones.length?zones.map(row=>`<div class="zone-row"><span class="zone-name" title="${esc(row.pickup_zone)}">${esc(row.pickup_zone)}</span><div class="zone-bar-track"><i style="width:${row.trips/largest*100}%"></i></div><strong>${compact(row.trips)}</strong></div>`).join(''):'<p class="empty-state">No eligible trips for this selection.</p>';
    hourChart(selected);
    $('scope-note').textContent=`${compact(data.meta.eligible_trips)} of ${compact(data.meta.raw_records)} source records meet the documented rules (${percent(data.meta.retention_rate)}).`;
  }
  function renderDemand(selected){
    const occurrences=Array(7).fill(0);for(let month=0;month<12;month++){if(state.month!=='all'&&state.month!==`2025-${String(month+1).padStart(2,'0')}`)continue;const days=new Date(Date.UTC(2025,month+1,0)).getUTCDate();for(let day=1;day<=days;day++){const weekday=(new Date(Date.UTC(2025,month,day)).getUTCDay()+6)%7;occurrences[weekday]++;}}
    const matrix=Array.from({length:7},()=>Array(24).fill(0));for(const row of selected)matrix[row.weekday_id-1][row.pickup_hour]+=row.trips;
    const averages=matrix.map((row,day)=>row.map(n=>n/occurrences[day])),maximum=Math.max(1,...averages.flat());
    let html='<div class="heat-grid"><span></span>'+Array.from({length:24},(_,h)=>`<span class="hour">${String(h).padStart(2,'0')}</span>`).join('');
    averages.forEach((row,day)=>{html+=`<span class="day">${weekdays[day]}</span>`;row.forEach((value,hour)=>{const inactive=(state.daytype==='Weekday'&&day>=5)||(state.daytype==='Weekend'&&day<5),intensity=inactive?0:value/maximum;const light=96-intensity*67;const tip=inactive?'Excluded by day-type filter':`${weekdays[day]} ${String(hour).padStart(2,'0')}:00\n${number(value)} average trips per ${weekdays[day]}`;html+=`<button class="heat-cell" style="background:${inactive?'#f1f3f3':`hsl(153 30% ${light}%)`}" data-tip="${esc(tip)}" aria-label="${esc(tip)}" ${inactive?'disabled':''}></button>`;});});
    $('heatmap').innerHTML=html+'</div>';
    const total=totals(selected).trips;
    $('zone-table').innerHTML=aggregateZones().slice(0,15).map(row=>`<tr><td>${esc(row.pickup_zone)}</td><td>${esc(row.pickup_borough)}</td><td>${number(row.trips)}</td><td>${percent(row.trips/total)}</td><td>${money(row.fare_amount/row.trips)}</td><td>${money(60*row.fare_amount/row.occupied_minutes)}</td></tr>`).join('');
  }
  function renderAirports(){
    const airport=data.segments.find(s=>s.service_segment==='Airport pickup'),other=data.segments.find(s=>s.service_segment==='Other pickup');
    $('airport-kpis').innerHTML=[kpi('Airport pickups',compact(airport.trips),percent(data.meta.airport_trip_share)+' of eligible trips',0),kpi('Airport fare / trip',money(airport.fare_per_trip),'Other pickups: '+money(other.fare_per_trip),1),kpi('Airport trip duration',airport.minutes_per_trip.toFixed(1)+' min','Other pickups: '+other.minutes_per_trip.toFixed(1)+' min',2),kpi('Share of recorded fares',percent(data.meta.airport_fare_share),'JFK and LaGuardia pickups',3)].join('');
    const maximum=Math.max(...data.segments.map(s=>s.fare_per_occupied_hour))*1.1;
    $('segment-bars').innerHTML=data.segments.map(s=>`<div class="segment-row"><div><span>${esc(s.service_segment)}</span><strong>${money(s.fare_per_occupied_hour)}</strong></div><div class="segment-track"><i style="width:${s.fare_per_occupied_hour/maximum*100}%"></i></div></div>`).join('');
    const comp=data.meta.segment_comparison;
    $('bootstrap-note').textContent=`Observed airport premium: ${money(comp.airport_minus_other_fare_per_occupied_hour)} per occupied hour. A paired weekly block bootstrap gives a 95% interval of ${money(comp.bootstrap_95_interval[0])}–${money(comp.bootstrap_95_interval[1])}. This is descriptive, not causal.`;
    $('route-table').innerHTML=data.routes.slice(0,12).map(r=>`<tr><td>${esc(r.pickup_zone)}</td><td>${esc(r.dropoff_zone)}</td><td>${number(r.trips)}</td><td>${money(r.fare_per_trip)}</td><td>${r.minutes_per_trip.toFixed(1)}</td><td>${money(r.fare_per_occupied_hour)}</td></tr>`).join('');
    renderScenario();
  }
  function renderScenario(){
    const idle=Number($('idle').value),airport=data.segments.find(s=>s.service_segment==='Airport pickup'),other=data.segments.find(s=>s.service_segment==='Other pickup');
    const adjusted=60*airport.fare_per_trip/(airport.minutes_per_trip+idle),breakeven=60*airport.fare_per_trip/other.fare_per_occupied_hour-airport.minutes_per_trip;
    $('idle-value').value=String(idle);$('airport-adjusted').textContent=money(adjusted);$('other-reference').textContent=money(other.fare_per_occupied_hour);
    $('scenario-note').textContent=`About ${breakeven.toFixed(1)} additional minutes per airport trip would erase the observed advantage against the other-pickup occupied-only reference. At ${idle} minutes, the airport figure is ${adjusted>=other.fare_per_occupied_hour?'above':'below'} that reference.`;
  }
  function renderQuality(){
    const forecast=data.meta.forecast,selected=forecast.test[forecast.selected_model],naive=forecast.test['Seasonal naive'];
    $('forecast-kpis').innerHTML=[kpi('Selected model',forecast.selected_model,'Chosen on September WAPE',0),kpi('Held-out WAPE',percent(selected.wape),'Oct–Dec 2025 · 92 target dates',1),kpi('Error reduction',percent(forecast.selected_vs_naive_wape_improvement),'Against same-day-last-week baseline',2),kpi('Eligible record rate',percent(data.meta.retention_rate),compact(data.meta.raw_records)+' original records',3)].join('');
    lineChart($('forecast-chart'),[{name:'Actual',color:'#21765d',values:data.backtest.map(r=>r.actual)},{name:'Ridge forecast',color:'#c57939',values:data.backtest.map(r=>r.selected_prediction)}],data.backtest.map(r=>new Date(r.date+'T00:00:00Z').toLocaleDateString('en-US',{month:'short',day:'numeric',timeZone:'UTC'})),{title:'Actual daily trips and one-day-ahead Ridge forecasts, October to December 2025',height:255,fullLabels:data.backtest.map(r=>r.date)});
    $('model-table').innerHTML=Object.entries(forecast.test).map(([name,stats])=>`<tr class="${name===forecast.selected_model?'selected-model':''}"><td>${esc(name)}${name===forecast.selected_model?' *':''}</td><td class="numeric">${percent(forecast.validation[name].wape)}</td><td>${percent(stats.wape)}</td><td>${number(stats.mae)}</td></tr>`).join('');
    $('interval-note').textContent=`* Selected before the test period. Empirical 80% intervals, calibrated on September residuals, cover ${percent(forecast.interval_actual_coverage)} of test outcomes. No holiday, weather, or external demand features are used.`;
    $('quality-funnel').innerHTML=[['Official source records',data.meta.raw_records],['Eligible paid trips',data.meta.eligible_trips],['Excluded under defined rules',data.quality.excluded_records]].map(([label,value])=>`<div class="funnel-row"><span>${esc(label)}</span><strong>${compact(value)}</strong></div>`).join('');
    $('quality-table').innerHTML=data.dispositions.map(row=>`<tr><td>${esc(row.eligibility)}</td><td class="numeric">${number(row.records)}</td><td>${percent(row.records/data.meta.raw_records)}</td></tr>`).join('');
    $('check-count').textContent=`${data.quality.checks.filter(c=>c.passed).length} / ${data.quality.checks.length} pipeline checks passed`;
    $('sensitivity-note').textContent=`Widening duration to 0.5–240 minutes and maximum implied speed to 100 mph adds ${number(data.meta.relaxed_rule_additional_trips)} trips (${percent(data.meta.relaxed_rule_additional_trips/data.meta.eligible_trips)} of the primary population), holding other rules fixed. See the repository for the exact SQL rules and source-file checksums.`;
  }
  function render(){
    const filtered=rows.filter(row=>matches(row));const isFiltered=['overview','demand'].includes(state.view);
    $('filters').hidden=!isFiltered;
    $('filter-status').textContent=isFiltered?`${state.month==='all'?'Full year':months[Number(state.month.slice(-2))-1]+' 2025'} / ${state.borough==='all'?'All boroughs':state.borough} / ${state.daytype==='all'?'All days':state.daytype} — ${number(totals(filtered).trips)} eligible trips`:'Full-year analysis · filters do not apply to this section';
    if(state.view==='overview')renderOverview(filtered);
    if(state.view==='demand')renderDemand(filtered);
    if(state.view==='airports')renderAirports();
    if(state.view==='quality')renderQuality();
  }
  function activate(view,focus=false){
    if(!['overview','demand','airports','quality'].includes(view))view='overview';
    state.view=view;
    document.querySelectorAll('.view').forEach(panel=>panel.hidden=panel.id!==view);
    document.querySelectorAll('[role="tab"]').forEach(tab=>{const active=tab.dataset.view===view;tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1;if(active&&focus)tab.focus();});
    $('page-subtitle').textContent={overview:'Explore when and where paid taxi trips began.',demand:'The geography and timing behind 43 million eligible trips.',airports:'Higher fares. Longer trips. A decision that depends on idle time.',quality:'Reproducible data rules and an honest forecast evaluation.'}[view];
    try{history.replaceState(null,'','#view-'+view);}catch{}
    render();
  }
  for(let i=0;i<12;i++)$('month').add(new Option(months[i]+' 2025',`2025-${String(i+1).padStart(2,'0')}`));
  [...new Set(rows.map(r=>r.pickup_borough))].sort().forEach(borough=>$('borough').add(new Option(borough,borough)));
  for(const id of ['month','borough','daytype'])$(id).addEventListener('change',()=>{state[id]=$(id).value;render();});
  $('reset').addEventListener('click',()=>{for(const id of ['month','borough','daytype']){state[id]='all';$(id).value='all';}render();});
  $('idle').addEventListener('input',renderScenario);
  document.querySelectorAll('[data-view]').forEach(tab=>tab.addEventListener('click',()=>activate(tab.dataset.view)));
  document.querySelectorAll('[data-go]').forEach(button=>button.addEventListener('click',()=>{activate(button.dataset.go);window.scrollTo({top:0,behavior:'instant'});$('tab-'+button.dataset.go).focus();}));
  document.querySelector('.identity').addEventListener('click',event=>{event.preventDefault();activate('overview');});
  document.querySelector('[role="tablist"]').addEventListener('keydown',event=>{
    const tabs=[...document.querySelectorAll('[role="tab"]')],index=tabs.indexOf(document.activeElement);if(index<0)return;
    const next={ArrowDown:(index+1)%4,ArrowRight:(index+1)%4,ArrowUp:(index+3)%4,ArrowLeft:(index+3)%4,Home:0,End:3}[event.key];
    if(next!==undefined){event.preventDefault();activate(tabs[next].dataset.view,true);}
  });
  $('export').addEventListener('click',()=>{
    const exportRows=rows.filter(row=>matches(row)),headers=data.explorerColumns;
    const quote=value=>'"'+String(value).replace(/"/g,'""')+'"';
    const csv=[headers.map(quote).join(','),...exportRows.map(row=>headers.map(column=>quote(row[column])).join(','))].join('\r\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download=`nyc-taxi-${state.month==='all'?'2025':state.month}-${state.borough==='all'?'all':state.borough}.csv`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
  const tooltip=$('tooltip');
  function showTip(target,x,y){tooltip.textContent=target.dataset.tip;tooltip.hidden=false;const rect=tooltip.getBoundingClientRect();tooltip.style.left=Math.max(8,Math.min(x+12,innerWidth-rect.width-10))+'px';tooltip.style.top=Math.max(8,Math.min(y+12,innerHeight-rect.height-10))+'px';}
  document.addEventListener('pointermove',event=>{const target=event.target.closest('[data-tip]');if(target)showTip(target,event.clientX,event.clientY);else tooltip.hidden=true;});
  document.addEventListener('focusin',event=>{const target=event.target.closest('[data-tip]');if(target){const rect=target.getBoundingClientRect();showTip(target,rect.left,rect.bottom);}else tooltip.hidden=true;});
  document.addEventListener('keydown',event=>{if(event.key==='Escape')tooltip.hidden=true;});
  document.addEventListener('scroll',()=>tooltip.hidden=true,{passive:true});
  let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(render,120);});
  document.querySelectorAll('svg:not([role="img"])').forEach(svg=>svg.setAttribute('aria-hidden','true'));
  activate(location.hash.replace('#view-','')||'overview');
})();
