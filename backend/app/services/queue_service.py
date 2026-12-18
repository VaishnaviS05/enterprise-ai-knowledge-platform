from uuid import UUID

from redis import Redis
from redis.exceptions import RedisError
from rq import Queue, Retry
from rq.serializers import JSONSerializer

from app.config.settings import settings


class QueueUnavailable(RuntimeError):
    pass


def enqueue_document_processing(document_id: UUID) -> str:
    try:
        queue = Queue(
            settings.RQ_QUEUE_NAME,
            connection=Redis.from_url(settings.REDIS_URL),
            default_timeout=900,
            serializer=JSONSerializer,
        )
        job = queue.enqueue(
            "app.services.document_jobs.process_document_job",
            str(document_id),
            retry=Retry(max=3, interval=[30, 120, 300]),
            result_ttl=24 * 60 * 60,
            failure_ttl=7 * 24 * 60 * 60,
        )
        return job.id
    except RedisError as error:
        raise QueueUnavailable("Redis is unavailable for document processing.") from error
