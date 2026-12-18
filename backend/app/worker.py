import logging

from redis import Redis
from rq import Queue, Worker
from rq.serializers import JSONSerializer

from app.config.settings import settings
from app.services.document_jobs import mark_failed_document_job


def main() -> None:
    connection = Redis.from_url(settings.REDIS_URL)
    queue = Queue(
        settings.RQ_QUEUE_NAME,
        connection=connection,
        serializer=JSONSerializer,
    )
    Worker(
        [queue],
        connection=connection,
        serializer=JSONSerializer,
        exception_handlers=[mark_failed_document_job],
    ).work(with_scheduler=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
