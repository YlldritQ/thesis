# ADR-0006 — Airflow as the scheduled orchestrator

**Status** Accepted and implemented

Airflow owns the daily procurement data workflow. One DAG checks the OCP
mirror and captures current KRPP releases on independent branches. An OCP
change runs Bronze, Silver, Gold and review publication as separate tasks.
Airflow records the state, logs and retry history for each task.

The DAG calls the existing project commands through a separate, lockfile-based
Python environment. Local CLI runs remain available for reproducibility and
debugging. Model selection and refitting are study runs on fixed input versions.
The Streamlit demo reads the pinned results and uses the same review policy as
the daily processing workflow.

The local Compose profile is a single-machine Airflow setup. A shared
installation can deploy the DAG in its existing Airflow environment with a
writable evidence directory and the project's Python environment. Parquet
keeps the normalized tables portable as compute needs change.

[Run the pipeline](../operations.md#airflow-and-docker)
