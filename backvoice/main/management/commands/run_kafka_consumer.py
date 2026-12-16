"""Management command to run the unified Apache Kafka event consumer."""

from __future__ import annotations

import json
import logging

from django.conf import settings
from django.core.management.base import BaseCommand

from main.models import SyncEventLog

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Consume unified unespVoice Kafka events and record consumption status."

    def handle(self, *args, **options):
        if not getattr(settings, "KAFKA_ENABLED", False):
            self.stdout.write(self.style.WARNING("KAFKA_ENABLED is False; consumer idle."))
            return

        from kafka import KafkaConsumer

        topic = getattr(settings, "KAFKA_TOPIC", "unespvoice.events")
        consumer = KafkaConsumer(
            topic,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id="unespvoice-backend-workers",
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            auto_offset_reset="earliest",
        )
        self.stdout.write(self.style.SUCCESS(f"Listening on Kafka topic '{topic}'..."))
        for msg in consumer:
            data = msg.value or {}
            SyncEventLog.objects.create(
                topic=topic,
                event_type=data.get("event_type", "unknown"),
                entity=data.get("entity", "unknown"),
                entity_id=str(data.get("entity_id", "")),
                status="consumed",
                payload=data.get("payload", {}),
            )
            logger.info("Consumed event %s for %s:%s", data.get("event_type"), data.get("entity"), data.get("entity_id"))
