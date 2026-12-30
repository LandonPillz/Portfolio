"""Reproducible decision analysis and leakage-aware one-day demand backtests."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
MARTS = ROOT / "data" / "marts"
REPORTS = ROOT / "reports"

def metrics(actual, predicted):
    actual, predicted = np.asarray(actual), np.asarray(predicted)
    return {"mae":float(np.mean(np.abs(actual-predicted))),
            "wape":float(np.abs(actual-predicted).sum()/actual.sum()),
            "rmse":float(np.sqrt(np.mean((actual-predicted)**2))),
            "bias_pct":float((predicted-actual).sum()/actual.sum())}

def feature_frame(daily):
    """Every outcome-derived feature is shifted to use only earlier days."""
    y = daily['trips']
    frame = pd.DataFrame(index=daily.index)
    for lag in [1,7,14,21,28]: frame[f'lag_{lag}']=y.shift(lag)
    for window in [7,28]: frame[f'prior_{window}d_mean']=y.shift(1).rolling(window).mean()
    for day in range(7): frame[f'day_{day}']=(daily.index.dayofweek==day).astype(int)
    frame['annual_sin']=np.sin(2*np.pi*daily.index.dayofyear/365.25)
    frame['annual_cos']=np.cos(2*np.pi*daily.index.dayofyear/365.25)
    frame['time_index']=np.arange(len(daily))
    return frame

def walk_forward(daily):
    features=feature_frame(daily)
    available=features.notna().all(axis=1)
    predictions=[]
    models={}
    target_dates=daily.index[daily.index>=pd.Timestamp('2025-09-01')]
    for index, current in enumerate(target_dates):
        train_mask=(daily.index<current)&available
        # Refit weekly with expanding history; scoring remains one day ahead.
        if index%7==0:
            xtrain=features.loc[train_mask]
            ytrain=daily.loc[train_mask,'trips']
            models={
                'Ridge':make_pipeline(StandardScaler(),Ridge(alpha=25)),
                'Gradient boosting':HistGradientBoostingRegressor(max_iter=150,max_leaf_nodes=8,
                    learning_rate=.05,l2_regularization=10,min_samples_leaf=15,random_state=42)
            }
            for model in models.values(): model.fit(xtrain,ytrain)
        row={'date':current.strftime('%Y-%m-%d'),'actual':int(daily.loc[current,'trips']),
             'Seasonal naive':float(features.loc[current,'lag_7']),
             'Weekday average':float(features.loc[current,['lag_7','lag_14','lag_21','lag_28']].mean()),
             'split':'Validation' if current.month==9 else 'Test'}
        for name,model in models.items(): row[name]=max(0,float(model.predict(features.loc[[current]])[0]))
        predictions.append(row)
    result=pd.DataFrame(predictions)
    names=['Seasonal naive','Weekday average','Ridge','Gradient boosting']
    validation=result[result['split']=='Validation']
    test=result[result['split']=='Test']
    val_metrics={name:metrics(validation.actual,validation[name]) for name in names}
    selected=min(names,key=lambda name:val_metrics[name]['wape'])
    test_metrics={name:metrics(test.actual,test[name]) for name in names}
    # Empirical intervals are calibrated on validation residuals, never the test set.
    radius=float(np.quantile(np.abs(validation.actual-validation[selected]),.8,method='higher'))
    test=test.copy()
    test['selected_prediction']=test[selected]
    test['lower_80']=np.maximum(0,test[selected]-radius)
    test['upper_80']=test[selected]+radius
    coverage=float(((test.actual>=test.lower_80)&(test.actual<=test.upper_80)).mean())
    test.to_csv(MARTS/'forecast_backtest.csv',index=False)
    result.to_csv(REPORTS/'all_model_predictions.csv',index=False)
    summary={'target':'Eligible daily yellow-taxi trips, citywide',
        'horizon':'One day ahead; observed prior-day outcomes available',
        'training':'Expanding history starting January 2025; first 28 days create lags',
        'model_selection':'September 2025 WAPE; fixed before the October–December test',
        'refit':'Every seven forecast dates using only earlier observed outcomes',
        'selected_model':selected,'validation':val_metrics,'test':test_metrics,
        'test_days':len(test),'interval_nominal_coverage':.8,'interval_actual_coverage':coverage,
        'interval_radius_trips':radius,
        'selected_vs_naive_wape_improvement':1-test_metrics[selected]['wape']/test_metrics['Seasonal naive']['wape']}
    (REPORTS/'forecast_evaluation.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary,test

def segment_comparison():
    segments=pd.read_csv(MARTS/'fact_daily_segment.csv',parse_dates=['pickup_date'])
    piv=segments.pivot(index='pickup_date',columns='service_segment',values=['fare_amount','occupied_minutes']).sort_index()
    a_f=piv['fare_amount']['Airport pickup'].to_numpy()
    a_m=piv['occupied_minutes']['Airport pickup'].to_numpy()
    o_f=piv['fare_amount']['Other pickup'].to_numpy()
    o_m=piv['occupied_minutes']['Other pickup'].to_numpy()
    rng=np.random.default_rng(42)
    differences=[]
    # Paired circular weekly blocks preserve short-range day-to-day structure.
    for _ in range(2000):
        starts=rng.integers(0,len(piv),size=int(np.ceil(len(piv)/7)))
        indices=((starts[:,None]+np.arange(7))%len(piv)).ravel()[:len(piv)]
        differences.append(60*a_f[indices].sum()/a_m[indices].sum()-60*o_f[indices].sum()/o_m[indices].sum())
    total=segments.groupby('service_segment')[['trips','fare_amount','occupied_minutes']].sum().reset_index()
    total['fare_per_trip']=total.fare_amount/total.trips
    total['minutes_per_trip']=total.occupied_minutes/total.trips
    total['fare_per_occupied_hour']=60*total.fare_amount/total.occupied_minutes
    total.to_csv(MARTS/'segment_economics.csv',index=False)
    return {'airport_minus_other_fare_per_occupied_hour':float(60*a_f.sum()/a_m.sum()-60*o_f.sum()/o_m.sum()),
            'bootstrap_95_interval':[float(x) for x in np.quantile(differences,[.025,.975])],
            'method':'2,000 paired circular seven-day block resamples; seed 42',
            'interpretation':'Descriptive stability over the observed year; not a causal effect or a profit estimate'},total

def records(frame):
    return json.loads(frame.to_json(orient='records',date_format='iso',double_precision=4))

def main():
    REPORTS.mkdir(exist_ok=True)
    daily=pd.read_csv(MARTS/'daily_demand.csv',parse_dates=['pickup_date']).set_index('pickup_date').sort_index()
    assert daily.index.is_unique and len(daily)==365 and daily['trips'].gt(0).all()
    forecast,backtest=walk_forward(daily)
    comparison,segments=segment_comparison()
    monthly=pd.read_csv(MARTS/'monthly_performance.csv')
    zones=pd.read_csv(MARTS/'zone_opportunities.csv')
    explorer=pd.read_csv(MARTS/'fact_explorer.csv')
    zone_summary=pd.read_csv(MARTS/'fact_zone_summary.csv')
    qa=json.loads((REPORTS/'quality_report.json').read_text(encoding='utf-8'))
    quality=pd.read_csv(MARTS/'data_quality.csv')
    routes=pd.read_csv(MARTS/'route_economics.csv')
    sensitivity=pd.read_csv(MARTS/'rule_sensitivity.csv')
    totals=monthly[['trips','fare_amount','occupied_minutes','distance_miles','passenger_charges']].sum()
    hour=explorer.groupby('pickup_hour')['trips'].sum()
    airport=segments.set_index('service_segment').loc['Airport pickup']
    scope={
      'period':'January–December 2025','raw_records':qa['raw_records'],'eligible_trips':qa['eligible_trips'],
      'retention_rate':qa['retention_rate'],'metered_fares_usd':float(totals.fare_amount),
      'fare_per_trip':float(totals.fare_amount/totals.trips),
      'fare_per_occupied_hour':float(60*totals.fare_amount/totals.occupied_minutes),
      'minutes_per_trip':float(totals.occupied_minutes/totals.trips),
      'top_10_zone_share':float(zones.head(10).trips.sum()/totals.trips),
      'airport_trip_share':float(airport.trips/totals.trips),
      'airport_fare_share':float(airport.fare_amount/totals.fare_amount),
      'peak_hour':int(hour.idxmax()),'peak_hour_share':float(hour.max()/totals.trips),
      'busiest_month':str(monthly.loc[monthly.trips.idxmax(),'source_month']),
      'relaxed_rule_additional_trips':int(sensitivity.relaxed_trips.sum()-sensitivity.strict_trips.sum()),
      'segment_comparison':comparison,'forecast':forecast}
    (REPORTS/'findings.json').write_text(json.dumps(scope,indent=2)+'\n',encoding='utf-8')
    # A compact browser artifact contains aggregates only, never individual trips.
    cols=['source_month','pickup_borough','day_type','weekday_id','pickup_hour','service_segment','trips','fare_amount','occupied_minutes','distance_miles']
    zone_cols=['source_month','zone_id','pickup_borough','pickup_zone','day_type','trips','fare_amount','occupied_minutes']
    payload={'meta':scope,'quality':qa,'explorerColumns':cols,'explorer':explorer[cols].round(2).values.tolist(),
        'zoneColumns':zone_cols,'zones':zone_summary[zone_cols].round(2).values.tolist(),
        'monthly':records(monthly),'daily':records(daily.reset_index()),'segments':records(segments),
        'routes':records(routes.head(40)), 'dispositions':records(quality.groupby('eligibility',as_index=False)['records'].sum()),
        'backtest':records(backtest),'source':'https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page'}
    docs=ROOT/'docs';docs.mkdir(exist_ok=True)
    (docs/'data.js').write_text('window.TAXI_DATA='+json.dumps(payload,separators=(',',':'),allow_nan=False)+';\n',encoding='utf-8')
    # Typed intermediate for the editable Excel workbook builder.
    workbook_data={'monthly':records(monthly),'segments':records(segments),'zones':records(zones.head(20)),
        'routes':records(routes.head(15)),'quality':qa,'dispositions':payload['dispositions'],
        'forecast':forecast,'backtest':records(backtest),'scope':scope}
    (REPORTS/'workbook_data.json').write_text(json.dumps(workbook_data,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(scope,indent=2))

if __name__=='__main__': main()
