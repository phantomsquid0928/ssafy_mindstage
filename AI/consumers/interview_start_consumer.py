"""
Kafka consumer that listens for INTERVIEW_START events and invokes the internal
FastAPI business logic (s1) without going through HTTP.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import uuid
from typing import TYPE_CHECKING, Any, Dict, Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from pydantic import ValidationError

if TYPE_CHECKING:  # pragma: no cover
    from test_updated import InterviewResponse

logger = logging.getLogger("ai.interview.consumer")


KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_START_TOPIC = os.getenv("KAFKA_START_TOPIC", "ai.interview.start.request")
KAFKA_CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP", "ai-interview-start-consumer")
KAFKA_AUTO_OFFSET_RESET = os.getenv("KAFKA_AUTO_OFFSET_RESET", "earliest")
KAFKA_START_RESULT_TOPIC = os.getenv("KAFKA_START_RESULT_TOPIC", "ai.interview.start.result")


def _sanitize_payload(raw_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Adjust payload values before validating with InterviewInput."""
    payload = dict(raw_payload)
    # Empty string should be treated as None for optional fields
    if not payload.get("latest_wav_file_url"):
        payload["latest_wav_file_url"] = None
    interview_id = payload.get("interview_id")
    if interview_id is not None:
        payload["interview_id"] = str(interview_id)
    return payload


async def handle_interview_start(payload: Dict[str, Any]) -> "InterviewResponse":
    """Validate payload and invoke the internal s1 logic."""
    from test_updated import InterviewInput, s1  # 로컬 임포트로 순환 참조 방지
    from models.prompt_version import use_prompt_version

    sanitized = _sanitize_payload(payload)
    try:
        interview_input = InterviewInput(**sanitized)
    except ValidationError as exc:
        logger.error("Invalid payload for InterviewInput: %s", exc)
        raise

    with use_prompt_version("v2"):
        response = await s1(interview_input)
    logger.info(
        "Interview start processed successfully (status=%s, talkers=%s)",
        response.status,
        response.talker,
    )
    return response


def _build_result_message(
    *,
    original_message: Dict[str, Any],
    response: "InterviewResponse",
    interview_id: Optional[Any],
) -> Dict[str, Any]:
    """Create outgoing message for result topic."""
    return {
        "messageId": str(uuid.uuid4()),
        "type": "INTERVIEW_START_RESULT",
        "interviewId": interview_id,
        "requestAt": original_message.get("requestAt"),
        "status": response.status,
        "result": response.model_dump(),
    }


async def consume_start_events(stop_event: asyncio.Event) -> None:
    """Main consumer loop."""
    consumer = AIOKafkaConsumer(
        KAFKA_START_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
        group_id=KAFKA_CONSUMER_GROUP,
        enable_auto_commit=True,
        auto_offset_reset=KAFKA_AUTO_OFFSET_RESET,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )
    producer = AIOKafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS.split(","),
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )

    await consumer.start()
    await producer.start()
    logger.info(
        "Interview start consumer listening on topic=%s, bootstrap=%s",
        KAFKA_START_TOPIC,
        KAFKA_BOOTSTRAP_SERVERS,
    )
    try:
        async for msg in consumer:
            if stop_event.is_set():
                break
            message = msg.value
            payload: Optional[Dict[str, Any]] = message.get("payload")
            if not payload:
                logger.warning("Skipping message without payload: %s", message)
                continue
            interview_id = message.get("interviewId") or payload.get("interview_id")
            if interview_id and isinstance(payload, dict):
                payload.setdefault("interview_id", interview_id)
            try:
                response = await handle_interview_start(payload)
                result_msg = _build_result_message(
                    original_message=message,
                    response=response,
                    interview_id=interview_id,
                )
                await producer.send_and_wait(KAFKA_START_RESULT_TOPIC, result_msg)
                logger.info(
                    "Processed interviewId=%s offset=%s -> result topic=%s",
                    interview_id,
                    msg.offset,
                    KAFKA_START_RESULT_TOPIC,
                )
            except Exception as exc:
                logger.exception(
                    "Failed to process interviewId=%s offset=%s: %s",
                    interview_id,
                    msg.offset,
                    exc,
                )
                # TODO: publish to error topic when design is finalized.
    finally:
        await consumer.stop()
        await producer.stop()
        logger.info("Interview start consumer stopped.")


async def main() -> None:
    logging.basicConfig(
        level=os.getenv("CONSUMER_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    stop_event = asyncio.Event()

    def _graceful_shutdown(*_: Any) -> None:
        logger.info("Shutdown signal received. Stopping consumer...")
        stop_event.set()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _graceful_shutdown)

    await consume_start_events(stop_event)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Consumer interrupted by user.")

