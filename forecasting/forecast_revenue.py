"""90-day revenue forecast with Prophet.

    python forecasting/forecast_revenue.py            # read fct_payouts in BigQuery, write the forecast back
    python forecasting/forecast_revenue.py --offline  # read data/raw/payouts.json, write data/revenue_forecast_90d.csv
"""
import argparse
import json
import os
import sys

import pandas as pd
from prophet import Prophet

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "your-gcp-project-id")
RAW_DIR = "data/raw"


def _client():
    from google.cloud import bigquery
    return bigquery.Client(project=PROJECT_ID)


def extract_offline_revenue(path=os.path.join(RAW_DIR, "payouts.json")):
    """Same aggregation as the BigQuery query, on the generated payouts file."""
    with open(path) as f:
        df = pd.DataFrame(json.load(f))
    df = df[df["status"] == "paid"]
    df["ds"] = pd.to_datetime(df["payout_date"]).dt.normalize()
    return df.groupby("ds", as_index=False)["amount"].sum().rename(columns={"amount": "y"})


def extract_historical_revenue():
    # We aggregate revenue by day to feed into Prophet
    query = f"""
    SELECT 
        cast(payout_date as date) as ds, 
        sum(amount) as y
    FROM `{PROJECT_ID}.podcast_ad_analytics.fct_payouts`
    WHERE status = 'paid'
    GROUP BY 1
    ORDER BY 1
    """
    df = _client().query(query).to_dataframe()
    return df

def generate_forecast(df):
    print("Training Prophet model on historical revenue...")
    m = Prophet(daily_seasonality=True, yearly_seasonality=False)
    m.fit(df)
    
    # Predict next 90 days
    future = m.make_future_dataframe(periods=90)
    forecast = m.predict(future)
    
    # Filter for only future dates
    future_forecast = forecast[forecast['ds'] > df['ds'].max()][['ds', 'yhat', 'yhat_lower', 'yhat_upper']]
    future_forecast.columns = ['forecast_date', 'predicted_revenue', 'lower_bound', 'upper_bound']
    
    return future_forecast

def load_forecast_to_bq(forecast_df):
    from google.cloud import bigquery
    client = _client()
    table_id = f"{PROJECT_ID}.podcast_raw.revenue_forecast_90d"
    
    job_config = bigquery.LoadJobConfig(
        write_disposition="WRITE_TRUNCATE",
    )
    
    job = client.load_table_from_dataframe(
        forecast_df, table_id, job_config=job_config
    )
    job.result()
    print(f"Loaded {job.output_rows} forecasted rows to {table_id}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="use data/raw/payouts.json, no BigQuery")
    args = ap.parse_args()

    hist_df = extract_offline_revenue() if args.offline else extract_historical_revenue()
    if hist_df.empty:
        print("No historical data found. Skipping forecast.")
        sys.exit(0)
    forecast_df = generate_forecast(hist_df)
    if args.offline:
        out = "data/revenue_forecast_90d.csv"
        forecast_df.to_csv(out, index=False)
        print(f"Wrote {len(forecast_df)} forecast rows to {out}")
    else:
        # Errors are no longer swallowed: a failed forecast fails the workflow run.
        load_forecast_to_bq(forecast_df)
