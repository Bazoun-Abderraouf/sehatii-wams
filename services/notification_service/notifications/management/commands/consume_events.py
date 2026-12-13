"""The RabbitMQ worker: ``python manage.py consume_events``."""
import json
import logging
import time

import pika
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import DatabaseError

from notifications.handlers import MalformedEvent, handle_event
from sehatii_common.events import BINDING_KEY, EXCHANGE, QUEUE, connect, declare_queue

log = logging.getLogger("sehatii.worker")


def process_message(channel, method, properties, body):
    """Callback: handle one message, then ack / nack (manual acknowledgement)."""
    try:
        payload = json.loads(body.decode("utf-8"))
        created = handle_event(payload)
    except (ValueError, MalformedEvent) as exc:  # bad JSON or bad content: drop it
        log.error("malformed message dropped: %s", exc)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        return "dropped"
    except DatabaseError as exc:  # transient: put it back in the queue
        log.error("database error, message requeued: %s", exc)
        time.sleep(2)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return "requeued"
    channel.basic_ack(delivery_tag=method.delivery_tag)
    log.info("event %s %s -> %d notifications", payload.get("event_id"), method.routing_key, created)
    return "acked"


class Command(BaseCommand):
    help = "Consume appointment events from RabbitMQ and create notifications."

    def handle(self, *args, **options):
        while True:
            try:
                connection = connect(settings.RABBITMQ_URL)
                channel = connection.channel()
                declare_queue(channel)
                channel.basic_qos(prefetch_count=1)
                channel.basic_consume(queue=QUEUE, on_message_callback=process_message, auto_ack=False)
                self.stdout.write(
                    f"worker ready: queue {QUEUE} bound to {EXCHANGE} with {BINDING_KEY}; waiting for events"
                )
                channel.start_consuming()
            except KeyboardInterrupt:
                self.stdout.write("worker stopped")
                return
            except pika.exceptions.AMQPError as exc:
                self.stderr.write(f"RabbitMQ not reachable ({exc.__class__.__name__}: {exc}); retrying in 5 s")
                time.sleep(5)
