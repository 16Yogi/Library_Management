from app.core.database import SessionLocal
from app.services.circulation import accrue_open_overdues, expire_reservations, remind_due_soon
from app.celery_app import celery_app


@celery_app.task(name="app.tasks.jobs.daily_overdue", autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def daily_overdue() -> int:
    db = SessionLocal()
    try:
        return accrue_open_overdues(db)
    finally:
        db.close()


@celery_app.task(name="app.tasks.jobs.due_reminders", autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def due_reminders() -> int:
    db = SessionLocal()
    try:
        return remind_due_soon(db)
    finally:
        db.close()


@celery_app.task(name="app.tasks.jobs.expire_holds", autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def expire_holds() -> int:
    db = SessionLocal()
    try:
        return expire_reservations(db)
    finally:
        db.close()
