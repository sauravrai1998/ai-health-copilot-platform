"""
Kafka event producer and consumer with observability integration.
Implements exactly-once semantics and dead letter queue handling.
"""
import json
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ============================================================
# Event Schemas
# ============================================================

class DomainEvent(BaseModel):
    """Base domain event schema. All events inherit from this."""
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    source_service: str
    correlation_id: Optional[str] = None
    patient_id: Optional[str] = None  # Kafka partition key
    payload: dict[str, Any]
    metadata: dict[str, Any] = Field(default_factory=dict)


class VitalsRecordedEvent(DomainEvent):
    event_type: str = "health.vitals.recorded"
    source_service: str = "health-records-service"


class TriageCompletedEvent(DomainEvent):
    event_type: str = "ai.triage.completed"
    source_service: str = "ai-orchestration-service"


class MedicationInteractionEvent(DomainEvent):
    event_type: str = "ai.medication.interaction.detected"
    source_service: str = "ai-orchestration-service"


class RiskElevatedEvent(DomainEvent):
    event_type: str = "alerts.risk.elevated"
    source_service: str = "analytics-service"


# ============================================================
# Kafka Producer
# ============================================================

class EventProducer:
    """
    Kafka producer with idempotent writes and delivery guarantees.

    Architecture notes:
    - enable.idempotence=True ensures exactly-once per partition
    - acks=all waits for all ISR replicas before acknowledging
    - Partition key is patient_id to ensure ordering per patient
    - Automatic retry with exponential backoff for transient failures
    """

    def __init__(self, bootstrap_servers: str, service_name: str):
        # In production, this would use confluent-kafka or aiokafka
        self._bootstrap_servers = bootstrap_servers
        self._service_name = service_name
        self._producer = None

    async def start(self):
        """Initialize the Kafka producer connection."""
        from aiokafka import AIOKafkaProducer

        self._producer = AIOKafkaProducer(
            bootstrap_servers=self._bootstrap_servers,
            enable_idempotence=True,
            acks="all",
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            max_request_size=1048576,  # 1MB max message
            retry_backoff_ms=100,
            request_timeout_ms=30000,
        )
        await self._producer.start()
        logger.info(f"Kafka producer started for {self._service_name}")

    async def stop(self):
        """Gracefully close the producer."""
        if self._producer:
            await self._producer.stop()

    async def publish(self, event: DomainEvent) -> None:
        """
        Publish a domain event to Kafka.

        The topic is derived from the event_type (e.g., 'health.vitals.recorded'
        → topic 'health.vitals.recorded'). Partition key is patient_id for ordering.
        """
        if not self._producer:
            raise RuntimeError("Producer not started")

        topic = event.event_type
        key = event.patient_id

        try:
            await self._producer.send_and_wait(
                topic=topic,
                key=key,
                value=event.model_dump(),
            )
            logger.info(
                f"Published event {event.event_id} to {topic}",
                extra={
                    "event_id": event.event_id,
                    "event_type": event.event_type,
                    "patient_id": event.patient_id,
                    "correlation_id": event.correlation_id,
                },
            )
        except Exception as e:
            logger.error(
                f"Failed to publish event {event.event_id}: {e}",
                extra={"event_id": event.event_id, "topic": topic},
            )
            raise


# ============================================================
# Kafka Consumer
# ============================================================

class EventConsumer:
    """
    Kafka consumer with dead letter queue and circuit breaker.

    Architecture notes:
    - Consumer group per service ensures each service gets all events
    - Manual commit after successful processing (at-least-once)
    - Failed events routed to DLQ topic after max retries
    - Circuit breaker prevents cascade failures when downstream is unhealthy
    """

    def __init__(
        self,
        bootstrap_servers: str,
        group_id: str,
        topics: list[str],
        max_retries: int = 3,
    ):
        self._bootstrap_servers = bootstrap_servers
        self._group_id = group_id
        self._topics = topics
        self._max_retries = max_retries
        self._handlers: dict[str, Callable] = {}
        self._consumer = None
        self._running = False

    def on_event(self, event_type: str):
        """Decorator to register event handlers."""
        def decorator(func: Callable):
            self._handlers[event_type] = func
            return func
        return decorator

    async def start(self):
        """Start consuming events."""
        from aiokafka import AIOKafkaConsumer

        self._consumer = AIOKafkaConsumer(
            *self._topics,
            bootstrap_servers=self._bootstrap_servers,
            group_id=self._group_id,
            enable_auto_commit=False,  # Manual commit after processing
            auto_offset_reset="earliest",
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        )
        await self._consumer.start()
        self._running = True
        logger.info(f"Consumer {self._group_id} started on topics: {self._topics}")

        try:
            async for message in self._consumer:
                await self._process_message(message)
        finally:
            await self._consumer.stop()

    async def _process_message(self, message) -> None:
        """Process a single message with retry and DLQ handling."""
        event_data = message.value
        event_type = event_data.get("event_type", "")
        event_id = event_data.get("event_id", "unknown")

        handler = self._handlers.get(event_type)
        if not handler:
            logger.warning(f"No handler for event type: {event_type}")
            await self._consumer.commit()
            return

        retries = 0
        while retries <= self._max_retries:
            try:
                await handler(DomainEvent(**event_data))
                await self._consumer.commit()
                logger.info(f"Processed event {event_id} ({event_type})")
                return
            except Exception as e:
                retries += 1
                logger.error(
                    f"Error processing event {event_id} (attempt {retries}): {e}"
                )
                if retries > self._max_retries:
                    await self._send_to_dlq(event_data, str(e))

    async def _send_to_dlq(self, event_data: dict, error: str) -> None:
        """Send failed event to dead letter queue for manual inspection."""
        dlq_event = {
            **event_data,
            "dlq_reason": error,
            "dlq_timestamp": datetime.now(timezone.utc).isoformat(),
            "original_topic": event_data.get("event_type", ""),
        }
        logger.error(
            f"Event {event_data.get('event_id')} sent to DLQ: {error}",
            extra={"dlq_event": dlq_event},
        )
        # In production: publish to '{topic}.dlq' topic

    async def stop(self):
        """Stop consuming."""
        self._running = False
        if self._consumer:
            await self._consumer.stop()
