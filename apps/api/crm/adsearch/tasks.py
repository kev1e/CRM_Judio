from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from crm.adsearch import flood, scan
from crm.adsearch.models import AdScanJob, JobStatus

# No sign of life for this long: the worker dropped the search.
STALE_AFTER = timedelta(minutes=3)


@shared_task(name="adsearch.run_job")
def run_job(job_id: str) -> str:
    """Do one piece of a search (D069) and, if it is not over, queue the next.
    Safe to deliver twice: only a queued or waiting search is taken."""
    pk = UUID(job_id)
    status = scan.run_piece(pk)
    if status == JobStatus.QUEUED:
        run_job.apply_async(args=(job_id,))
    elif status == JobStatus.WAITING_RATE_LIMIT:
        # Telegram's wait is obeyed in full; the search goes on when it is over.
        run_job.apply_async(args=(job_id,), countdown=max(flood.remaining(), 1))
    return status


def _again(job_id: str) -> Callable[[], None]:
    def queue() -> None:
        run_job.apply_async(args=(job_id,))

    return queue


@shared_task(name="adsearch.watchdog")
def watchdog() -> int:
    """Pick up searches the worker dropped (a restart in the middle of a page):
    they go on from the last saved place. A pause or a cancellation asked for
    meanwhile is carried out. Idempotent; scheduled every minute."""
    revived = 0
    for job in scan.stale_jobs(STALE_AFTER):
        with transaction.atomic():
            fresh = AdScanJob.objects.select_for_update().get(pk=job.pk)
            edge = timezone.now() - STALE_AFTER
            if fresh.heartbeat_at is not None and fresh.heartbeat_at >= edge:
                continue
            if fresh.status == JobStatus.RUNNING:
                fresh.status = JobStatus.QUEUED
                fresh.save(update_fields=["status"])
                transaction.on_commit(_again(str(fresh.pk)))
                revived += 1
            elif fresh.status == JobStatus.PAUSE_REQUESTED:
                fresh.status = JobStatus.PAUSED
                fresh.save(update_fields=["status"])
            elif fresh.status == JobStatus.CANCEL_REQUESTED:
                fresh.status = JobStatus.CANCELLED
                fresh.finished_at = timezone.now()
                fresh.current_channel = ""
                fresh.save(update_fields=["status", "finished_at", "current_channel"])
    return revived
