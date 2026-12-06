"""Benchmark execution, history retrieval, and CSV export API endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Response

from app.core.config import Settings, get_settings
from app.models.benchmarks import (
    BenchmarkBatchResponse,
    BenchmarkHistoryResponse,
    BenchmarkRunRequest,
)
from app.services.benchmark_service import (
    delete_benchmark_history,
    export_benchmarks_csv,
    get_benchmark_history,
    run_benchmark_experiment,
)

router = APIRouter(prefix="/benchmarks", tags=["Evaluation & Benchmarks"])


@router.post(
    "/run",
    response_model=BenchmarkBatchResponse,
    summary="Execute a reproducible benchmark comparing LRU, LFU, and Proposed Utility Scheduler",
)
async def post_run_benchmark(
    payload: BenchmarkRunRequest,
    settings: Settings = Depends(get_settings),
) -> BenchmarkBatchResponse:
    """Run benchmark workload, persist metrics + config in SQLite, and return results."""
    return await run_benchmark_experiment(settings, payload)


@router.get(
    "/results",
    response_model=BenchmarkHistoryResponse,
    summary="List saved benchmark runs and experiment configurations",
)
def get_benchmark_results(
    scenario: Optional[str] = Query(default=None),
    experiment_group_id: Optional[str] = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> BenchmarkHistoryResponse:
    """Return saved benchmark experiments ordered newest first."""
    return get_benchmark_history(
        settings,
        scenario=scenario,
        experiment_group_id=experiment_group_id,
    )


@router.get(
    "/export",
    summary="Export saved benchmark results as CSV",
)
def get_benchmark_csv_export(
    settings: Settings = Depends(get_settings),
) -> Response:
    """Export all SQLite benchmark runs and configurations as a downloadable CSV."""
    csv_text = export_benchmarks_csv(settings)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="kv_cache_benchmarks.csv"'
        },
    )


@router.delete(
    "/results",
    summary="Clear all saved benchmark runs",
)
def delete_results(settings: Settings = Depends(get_settings)) -> dict[str, int]:
    """Delete all benchmark runs from SQLite."""
    deleted = delete_benchmark_history(settings)
    return {"deleted_runs": deleted}
