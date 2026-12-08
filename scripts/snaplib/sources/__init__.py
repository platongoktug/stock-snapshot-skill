"""Data source adapters. Each adapter raises http.FetchError (or returns None) on failure;
the orchestrator records the outcome in `sources_status` and carries on."""
