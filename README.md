# Podcast Ad Marketplace Analytics

A data pipeline and dimensional model for a podcast ad marketplace, the kind of business where advertisers buy impressions on shows and the platform splits revenue with creators.

It pulls real podcast metadata from the iTunes Search API, generates synthetic campaign, impression and payout events, models them in BigQuery with dbt into facts, dimensions and marts (funnel, marketplace, revenue reporting), and forecasts revenue.

## What is real and what is synthetic

- **Real:** podcast and show metadata from the iTunes Search API.
- **Synthetic:** episodes, advertisers, campaigns, downloads, impressions and payouts, generated with Faker and NumPy in `ingestion/`. The generator plants problems on purpose: about 5% of downloads have no listener ID and about 1% are duplicated.
- Payout amounts are drawn at random and are not tied to impressions or CPM, so the revenue marts show how the model fits together rather than a believable revenue picture. The revenue-share model splits each campaign's budget 70/30 between creators and the marketplace.

## Model

```mermaid
flowchart LR
    itunes[("iTunes Search API")] --> ext["extract_itunes.py"]
    ext --> gen["generate_events.py"]
    ext & gen --> load["load_to_bq.py"] --> raw[("BigQuery<br/>podcast_raw")]
    raw --> stg["stg_* (7 models)"]
    stg --> dim["dim_advertisers, dim_creators,<br/>dim_podcasts"]
    stg --> fct["fct_downloads, fct_ad_impressions,<br/>fct_payouts"]
    stg --> rs["int_revenue_share<br/>30% marketplace cut"]
    fct --> mf["mart_funnel"]
    fct --> mm["mart_marketplace"]
    dim & fct & rs --> mr["mart_revenue_reporting"]
    rs --> mf
    fct --> fc["forecast_revenue.py<br/>Prophet, 90 days"]
```

Besides the generic dbt tests, two singular tests check that impressions never exceed downloads and that payouts stay within campaign budget.

The generator has its own tests (`pip install faker numpy pytest && pytest tests`), which check that the planted problems appear and that every impression falls inside its campaign's dates.

## Running it on a schedule

A daily GitHub Actions job runs the whole chain. Without GCP secrets it runs offline: it generates the events, parses the dbt project and trains the forecast on the local payouts file, skipping BigQuery. Pull requests that touch `dbt_project/` also get a dbt build when the secrets are set.

## Running it yourself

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
