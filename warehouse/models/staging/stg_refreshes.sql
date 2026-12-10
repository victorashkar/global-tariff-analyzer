-- The date each snapshotted dataset was last refreshed, from data/manifest.json.
-- A heading's status rests on data/programs.json and the stored Federal Register documents as well as the
-- schedule, so its date is the later of the two retrievals.
{{ config(materialized='table') }}

{{ refresh_dates_sql(source('stored', 'manifest')) }}
