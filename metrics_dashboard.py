import marimo

__generated_with = "0.9.0"
app = marimo.App(width="full")


@app.cell
def _():
    import sqlite3
    from datetime import datetime

    import marimo as mo
    import pandas as pd
    import plotly.express as px

    return datetime, mo, pd, px, sqlite3


@app.cell
def _(mo, sqlite3):
    from pathlib import Path

    from console.metricsdb import is_valid_slug, resolve_metrics_db

    # ?tenant=<slug> selects a tenant's DB (console-embedded mode); absent or
    # invalid falls back to the working-directory DB (standalone mode).
    slug = (mo.query_params().get("tenant") or "").strip()
    DB_PATH = resolve_metrics_db(slug)
    if not Path(DB_PATH).exists():
        mo.stop(True, mo.md(f"No metrics database yet — looked for `{DB_PATH}`."))
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    refresh_btn = mo.ui.run_button(label="🔄 Refresh Data")

    tenant_nav_md = ""
    if is_valid_slug(slug):
        tenant_nav_md = (
            f'<a href="/tenants/{slug}/files" target="_top">📁 Extract Files</a>'
            f" · "
            f'<a href="/tenants/{slug}" target="_top">⚙️ Tenant settings</a>'
        )
        # Read-only: the run watcher owns writing the row-count manifest, so a
        # missing or stale manifest simply hides the line instead of re-parsing
        # large exports on every dashboard refresh.
        export_counts = None
        try:
            from console import config as _console_config
            from console import extractfiles as _extractfiles
            from console.appsettings import load_settings as _load_settings

            try:
                extracts_root = _load_settings(
                    _console_config.SETTINGS_FILE
                ).extracts_root
            except Exception:
                extracts_root = _console_config.REPO_ROOT / "console" / "extracts"
            export_counts = _extractfiles.read_row_counts(
                _extractfiles.extract_tables_dir(extracts_root, slug)
            )
        except Exception:
            export_counts = None
        if export_counts:
            tenant_nav_md += (
                f'<br><small>📦 {export_counts["total_rows"]:,} rows in current export</small>'
            )
    tenant_nav = mo.md(tenant_nav_md) if tenant_nav_md else mo.md("")

    mo.hstack(
        [mo.md("# 📊 `dlt` Pipeline Observability Dashboard"), tenant_nav, refresh_btn],
        justify="space-between",
        align="center",
    )
    return DB_PATH, conn, refresh_btn, tenant_nav


@app.cell
def _(conn, datetime, mo, refresh_btn):
    _ = refresh_btn.value
    last_refreshed = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    meta_df = mo.sql(
        "SELECT DISTINCT pipeline_name, stage_name FROM job_metrics",
        engine=conn,
        output=False,
    )

    pipeline_options = ["All"] + sorted(
        meta_df["pipeline_name"].dropna().unique().tolist()
    )
    stage_options = ["All"] + sorted(meta_df["stage_name"].dropna().unique().tolist())

    pipeline_filter = mo.ui.dropdown(
        options=pipeline_options, value="All", label="Pipeline"
    )
    stage_filter = mo.ui.dropdown(options=stage_options, value="All", label="Stage")
    status_filter = mo.ui.dropdown(
        options=["All Runs", "Failures Only", "Successes Only"],
        value="All Runs",
        label="Status",
    )

    mo.hstack(
        [
            mo.hstack(
                [pipeline_filter, stage_filter, status_filter], justify="start", gap=1.5
            ),
            mo.md(f"*Last refreshed: `{last_refreshed}`*"),
        ],
        justify="space-between",
        align="end",
    )
    return (
        last_refreshed,
        meta_df,
        pipeline_filter,
        pipeline_options,
        stage_filter,
        stage_options,
        status_filter,
    )


@app.cell
def _(conn, mo, pipeline_filter, refresh_btn, stage_filter, status_filter):
    _ = refresh_btn.value

    where_clauses = ["1=1"]
    if pipeline_filter.value != "All":
        where_clauses.append(f"pipeline_name = '{pipeline_filter.value}'")
    if stage_filter.value != "All":
        where_clauses.append(f"stage_name = '{stage_filter.value}'")
    if status_filter.value == "Failures Only":
        where_clauses.append("has_exception = 1")
    elif status_filter.value == "Successes Only":
        where_clauses.append("has_exception = 0")

    where_sql = " AND ".join(where_clauses)

    df = mo.sql(
        f"""
        SELECT
            id,
            recorded_at,
            pipeline_name,
            COALESCE(stage_name, 'unassigned') AS stage_name,
            load_id,
            step,
            started_at,
            finished_at,
            duration_sec,
            has_exception,
            exception,
            total_rows,
            job_count,
            job_id,
            job_state,
            file_size_bytes
        FROM job_metrics
        WHERE {where_sql}
        ORDER BY recorded_at DESC
        """,
        engine=conn,
        output=False,
    )
    return df, where_clauses, where_sql


@app.cell
def _(df, mo):
    from console.extractfiles import format_bytes

    if df.empty:
        mo.stop(
            True,
            mo.callout("No metrics found matching the selected filters.", kind="warn"),
        )

    step_df = df[~df["step"].str.startswith("load_job:", na=False)].copy()
    job_df = df[df["step"].str.startswith("load_job:", na=False)].copy()

    total_loads = df["load_id"].nunique()
    total_rows_processed = int(
        step_df[step_df["step"] == "extract"]["total_rows"].sum()
    )
    total_bytes = job_df["file_size_bytes"].sum()
    failed_count = int(df["has_exception"].sum())

    mo.hstack(
        [
            mo.stat(value=f"{total_loads:,}", label="Total Load Runs", bordered=True),
            mo.stat(
                value=f"{total_rows_processed:,}",
                label="Total Extracted Rows",
                bordered=True,
            ),
            mo.stat(
                value=format_bytes(total_bytes), label="Total Loaded Volume", bordered=True
            ),
            mo.stat(
                value=f"{failed_count:,}",
                label="Recorded Exceptions",
                caption="Steps or jobs with errors",
                bordered=True,
            ),
        ],
        widths="equal",
        gap=1,
    )
    return (
        failed_count,
        format_bytes,
        job_df,
        step_df,
        total_bytes,
        total_loads,
        total_rows_processed,
    )


@app.cell
def _(df, job_df, mo, px, step_df):
    run_durations = (
        step_df.groupby(["stage_name", "load_id"], as_index=False)["duration_sec"]
        .sum()
        .groupby("stage_name", as_index=False)
        .agg(
            runs=("load_id", "nunique"),
            avg_total_sec=("duration_sec", "mean"),
            max_total_sec=("duration_sec", "max"),
        )
    )

    stage_rows = (
        step_df[step_df["step"] == "extract"]
        .groupby("stage_name", as_index=False)["total_rows"]
        .sum()
        .rename(columns={"total_rows": "extracted_rows"})
    )

    stage_volume = (
        job_df.groupby("stage_name", as_index=False)["file_size_bytes"]
        .sum()
        .assign(volume_mb=lambda d: (d["file_size_bytes"] / (1024 * 1024)).round(2))[
            ["stage_name", "volume_mb"]
        ]
    )

    stage_errors = (
        df.groupby("stage_name", as_index=False)["has_exception"]
        .sum()
        .rename(columns={"has_exception": "exceptions"})
    )

    stage_summary = (
        run_durations.merge(stage_rows, on="stage_name", how="left")
        .merge(stage_volume, on="stage_name", how="left")
        .merge(stage_errors, on="stage_name", how="left")
        .fillna({"extracted_rows": 0, "volume_mb": 0.0, "exceptions": 0})
        .sort_values("avg_total_sec", ascending=False)
    )
    stage_summary["avg_total_sec"] = stage_summary["avg_total_sec"].round(2)
    stage_summary["max_total_sec"] = stage_summary["max_total_sec"].round(2)
    stage_summary["extracted_rows"] = stage_summary["extracted_rows"].astype(int)
    stage_summary["exceptions"] = stage_summary["exceptions"].astype(int)

    avg_step_by_stage = (
        step_df.groupby(["stage_name", "step"], as_index=False)["duration_sec"]
        .mean()
        .rename(columns={"duration_sec": "avg_duration_sec"})
    )

    fig_stage_steps = px.bar(
        avg_step_by_stage,
        x="stage_name",
        y="avg_duration_sec",
        color="step",
        title="Average Step Duration by Stage (sec)",
        labels={
            "stage_name": "Stage",
            "avg_duration_sec": "Avg Duration (sec)",
            "step": "Pipeline Step",
        },
        barmode="stack",
    )

    mo.vstack(
        [
            mo.md("### ⚡ Stage-Level Performance Breakdown"),
            mo.hstack(
                [
                    mo.ui.plotly(fig_stage_steps),
                    mo.ui.table(stage_summary, selection=None),
                ],
                widths="equal",
                gap=1,
            ),
        ]
    )
    return (
        avg_step_by_stage,
        fig_stage_steps,
        run_durations,
        stage_errors,
        stage_rows,
        stage_summary,
        stage_volume,
    )


@app.cell
def _(job_df, mo, px, step_df):
    fig_steps = px.bar(
        step_df.sort_values("recorded_at"),
        x="load_id",
        y="duration_sec",
        color="step",
        hover_data=["stage_name", "recorded_at"],
        title="Step Duration by Load ID",
        labels={
            "duration_sec": "Duration (sec)",
            "load_id": "Load ID",
            "step": "Pipeline Step",
        },
        barmode="stack",
    )
    fig_steps.update_xaxes(showticklabels=False)

    if not job_df.empty:
        job_plot_df = job_df.copy()
        job_plot_df["table_name"] = job_plot_df["step"].str.replace(
            "load_job:", "", regex=False
        )
        job_plot_df["file_size_mb"] = job_plot_df["file_size_bytes"] / (1024 * 1024)

        fig_jobs = px.bar(
            job_plot_df.sort_values("recorded_at"),
            x="recorded_at",
            y="file_size_mb",
            color="table_name",
            title="Load Job File Sizes Over Time (MB)",
            labels={
                "file_size_mb": "File Size (MB)",
                "recorded_at": "Recorded At",
                "table_name": "Table",
            },
        )
    else:
        fig_jobs = px.scatter(title="No load_job rows recorded yet")

    mo.vstack(
        [
            mo.md("### 📈 Run & Volume Trends"),
            mo.hstack(
                [mo.ui.plotly(fig_steps), mo.ui.plotly(fig_jobs)], widths="equal", gap=1
            ),
        ]
    )
    return fig_jobs, fig_steps


@app.cell
def _(df, mo):
    failures = df[df["has_exception"] == 1][
        ["recorded_at", "pipeline_name", "stage_name", "load_id", "step", "exception"]
    ]

    if not failures.empty:
        mo.vstack(
            [
                mo.md("### 🚨 Recent Exceptions"),
                mo.ui.table(failures, selection=None),
            ]
        )
    return (failures,)


@app.cell
def _(df, mo, pd):
    _stage = df[~df["step"].str.startswith("load_job:", na=False)].copy()
    _jobs = df[df["step"].str.startswith("load_job:", na=False)].copy()

    # Derived, retroactive rollups. Job records use a different load_id (the
    # runner's epoch stamp) than stage records (dlt's hex id), so the two
    # cannot join on load_id — but the epoch lands within milliseconds of its
    # run's started_at, which makes the run match unambiguous. normalize rows
    # carry the only true row counts, so run totals derive from them.
    _run_rows = _stage.loc[_stage["step"] == "run", ["load_id", "started_at"]]
    _run_starts = [
        (_lid, pd.Timestamp(_st).value)
        for _lid, _st in zip(_run_rows["load_id"], _run_rows["started_at"])
        if pd.notna(_st)
    ]

    def _run_of(_load_id):
        try:
            _ns = pd.Timestamp(float(_load_id), unit="s", tz="UTC").value
        except (TypeError, ValueError):
            return None
        _best, _best_lid = None, None
        for _lid, _start_ns in _run_starts:
            _d = abs(_start_ns - _ns)
            if _best is None or _d < _best:
                _best, _best_lid = _d, _lid
        return _best_lid if _best is not None and _best <= 5_000_000_000 else None

    _jobs["run_load_id"] = _jobs["load_id"].map(_run_of)
    _rows_by_load = _stage.loc[_stage["step"] == "normalize"].groupby("load_id")["total_rows"].sum()
    _jobs_by_load = _jobs.groupby("run_load_id")["job_id"].count()
    _bytes_by_load = _jobs.groupby("run_load_id")["file_size_bytes"].sum()

    _stage["rows_loaded"] = _stage["load_id"].map(_rows_by_load).fillna(0).astype("int64")
    _stage["jobs_loaded"] = _stage["load_id"].map(_jobs_by_load).fillna(0).astype("int64")
    _stage["bytes_loaded"] = _stage["load_id"].map(_bytes_by_load).fillna(0).astype("int64")

    _stage_cols = ["recorded_at", "pipeline_name", "stage_name", "step", "load_id",
                   "started_at", "finished_at", "duration_sec", "total_rows",
                   "rows_loaded", "jobs_loaded", "bytes_loaded", "has_exception",
                   "exception"]
    _job_cols = ["recorded_at", "pipeline_name", "stage_name", "run_load_id",
                 "job_id", "job_state", "file_size_bytes", "duration_sec"]
    _stage_view = _stage[_stage_cols]
    _stage_view = _stage_view.astype(object).where(_stage_view.notna(), "")
    _job_view = _jobs[_job_cols]
    _job_view = _job_view.astype(object).where(_job_view.notna(), "")

    mo.vstack(
        [
            mo.md("### 📋 Raw Metrics Explorer"),
            mo.md(
                "Stage steps. `rows_loaded` / `jobs_loaded` / `bytes_loaded` are "
                "derived per run — row counts from the normalize step, job and "
                "byte counts from the load-job records — so they stay complete "
                "even for runs that already finished. Blank cells mean the "
                "value does not apply to that record kind, not missing data."
            ),
            mo.ui.table(_stage_view, pagination=True, page_size=15),
            mo.md(
                "Load jobs — one row per CSV written to the destination. Row "
                "counts are not measured per job, so these records carry no "
                "total_rows instead of a misleading zero."
            ),
            mo.ui.table(_job_view, pagination=True, page_size=15),
        ]
    )


if __name__ == "__main__":
    app.run()
