{% snapshot creator_rate_cards_snapshot %}

{{
    config(
      target_schema='podcast_snapshots',
      unique_key='creator_id',
      strategy='check',
      check_cols=['cpm_rate_preference']
    )
}}

-- Stand-in for a creator rate-card source. The rate is a fixed 25.0 for every
-- creator, so the snapshot records no changes until a real rate source replaces it.
select
    {{ dbt_utils.generate_surrogate_key(['creator_name']) }} as creator_id,
    creator_name,
    25.0 as cpm_rate_preference
from {{ source('podcast_raw', 'podcasts') }}
group by 1, 2

{% endsnapshot %}
