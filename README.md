# Podcast Ad Marketplace Analytics

A data pipeline and dimensional model for a podcast ad marketplace, the kind of business where advertisers buy impressions on shows and the platform splits revenue with creators.

It pulls real podcast metadata from the iTunes Search API, generates synthetic campaign, impression and payout events, models them in BigQuery with dbt into facts, dimensions and marts (funnel, marketplace, revenue reporting), and forecasts revenue.

<!-- Visuals to add:
     1. docs/images/dbt_lineage.png - dbt docs lineage graph
     2. docs/images/forecast.png    - revenue forecast chart from forecasting/forecast_revenue.py
-->

> **Note**: The ad campaign events, impressions, and payouts in this dataset are *synthetic*. They were generated using Python (`Faker` and `NumPy`) for demonstration purposes.

## Architecture

1. **Ingestion Layer (Python)**: Fetches real podcast data from the iTunes Search API and generates synthetic events.
2. **Data Warehouse (BigQuery)**: Stores raw, staging, and modeled data.
3. **Transformation Layer (dbt)**: Cleans, tests, and models the data into dimension, fact, and mart tables.
4. **Forecasting (Prophet)**: Forecasts revenue from the payout history.
5. **Orchestration (GitHub Actions)**: A daily scheduled run and dbt checks on pull requests. Without GCP secrets the daily run works in offline mode: it generates the events, parses the dbt project and trains the forecast, but skips BigQuery.

## Setup Instructions

### 1. Prerequisites
- A Google Cloud Platform (GCP) account.
- A BigQuery project (free tier is sufficient).
- A service account with the BigQuery Data Editor and BigQuery Job User roles. Download the JSON key.

### 2. Local Setup
1. Clone this repository.
2. Set your environment variables:
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/service-account.json"
   export GCP_PROJECT_ID="your-gcp-project-id"
   ```
3. Run the ingestion scripts:
   ```bash
   pip install -r ingestion/requirements.txt
   python ingestion/extract_itunes.py
   SEED=42 python ingestion/generate_events.py   # SEED is optional; set it to get the same data each run
   python ingestion/load_to_bq.py
   ```
4. Run dbt:
   ```bash
   cd dbt_project
   dbt deps
   dbt build
   dbt snapshot
   ```
5. (Optional) Run the forecaster:
   ```bash
   cd ../forecasting
   pip install -r requirements.txt
   python forecast_revenue.py
   ```

### 3. CI/CD setup
To enable GitHub actions, add the following secrets to your GitHub repository:
- `GCP_PROJECT_ID`: Your GCP project ID.
- `GCP_CREDENTIALS`: The raw JSON content of your service account key.

## Data Quality & Testing
The event generator plants problems on purpose (duplicate downloads, missing listener IDs). Generic dbt tests catch those, and two singular tests check that impressions never exceed downloads (`assert_impressions_less_than_downloads.sql`) and that payouts stay within campaign budget (`assert_payouts_within_budget.sql`).
