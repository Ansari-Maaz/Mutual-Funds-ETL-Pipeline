# Hosted FundFlow (free PostgreSQL)

The public deployment uses the restored personal dataset. The normal daily GitHub workflow uses the stable hosted `DATABASE_URL` secret, verifies the schema and stored records, and requests only recent observations from eligible connectors. `ETL_DB_MAX_BYTES=3500000000` leaves headroom below the 5 GB plan limit. A connector stops before/after a batch if the database is over the guard; physical storage may grow even when a transaction rolls back, so this is a conservative safety guard, not a guarantee of unlimited data growth. It does not delete or prune data.

The full historical ETL and the monthly/quarterly SEC bulk workflows can generate tens of millions of holdings. They do not use the free hosted secret. To run those jobs on a suitably sized separate database, configure `BULK_DATABASE_URL` and set repository variable `FUNDFLOW_BULK_ENABLED=true`. The full ETL workflow is manual. Keep the original backup intact.

Use the daily workflow's **verify_only** option to check the hosted connection, schema and counts without ingesting. A schema mismatch requires applying reviewed migrations over the provider's direct PostgreSQL connection before restarting automated ingestion. The frontend reads live stored data; the records themselves are only as current as their source observations.

The free database sleeps when idle and may archive after extended inactivity. Do not use artificial keepalive traffic to defeat this policy. Restore it through the provider dashboard if archived.
