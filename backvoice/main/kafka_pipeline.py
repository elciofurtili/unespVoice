"""
Unified queue / Apache Kafka event streaming helper (Section 3.4 & 4.2).

Uses a single unified Kafka topic (`KAFKA_TOPIC`, default `unespvoice.events`)
for high-throughput, deduplicated ingestion and inter-institutional sync.
When KAFKA_ENABLED=False (or broker unavailable), events are still recorded
in SyncEventLog so the platform remains operational without a broker.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from django.conf import settings

from .models import SyncEventLog

logger = logging.getLogger(__name__)


def publish_event(event_type: str, entity: str, entity_id: Any, payload: dict[str, Any] | None = None) -> SyncEventLog:
    """Publish a domain event to the unified Kafka topic and persist a SyncEventLog entry."""
    body = payload or {}
    topic = getattr(settings, "KAFKA_TOPIC", "unespvoice.events")
    status = "local"

    if getattr(settings, "KAFKA_ENABLED", False):
        try:
            from kafka import KafkaProducer  # lazy import so optional in minimal test setups

            producer = KafkaProducer(
                bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                request_timeout_ms=3000,
                retries=2,
            )
            message = {
                "event_type": event_type,
                "entity": entity,
                "entity_id": str(entity_id),
                "payload": body,
            }
            producer.send(topic, value=message)
            producer.flush(timeout=3)
            producer.close()
            status = "published"
        except Exception as exc:  # pragma: no cover - network/broker fallback
            logger.warning("Kafka publish failed (%s); falling back to DB log.", exc)
            status = "fallback"

    return SyncEventLog.objects.create(
        topic=topic,
        event_type=event_type,
        entity=entity,
        entity_id=str(entity_id),
        status=status,
        payload=body,
    )
