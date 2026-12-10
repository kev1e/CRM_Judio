from celery import shared_task

from crm.sales import services


@shared_task(name="sales.sync")
def sync() -> str:
    """D062: copy the sales sheet into the CRM. Idempotent; scheduled every 10 minutes."""
    return services.sync().error
