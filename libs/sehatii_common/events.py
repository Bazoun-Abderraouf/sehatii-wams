"""RabbitMQ helpers (Pika): the publisher and the consumer set-up.

* exchange ``sehatii.events``, type topic, durable
* queue ``notifications.appointments``, durable, bound with ``appointment.*``
* persistent messages (``delivery_mode=2``), publisher confirms
"""
import json
import logging

import pika

log = logging.getLogger("sehatii.events")

EXCHANGE = "sehatii.events"
QUEUE = "notifications.appointments"
BINDING_KEY = "appointment.*"


def connection_parameters(url):
    params = pika.URLParameters(url)
    params.connection_attempts = 1
    params.socket_timeout = 3
    params.stack_timeout = 5
    params.blocked_connection_timeout = 5
    params.heartbeat = 60
    return params


def connect(url):
    return pika.BlockingConnection(connection_parameters(url))


def declare_exchange(channel):
    channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)


def declare_queue(channel):
    declare_exchange(channel)
    channel.queue_declare(queue=QUEUE, durable=True)
    channel.queue_bind(queue=QUEUE, exchange=EXCHANGE, routing_key=BINDING_KEY)


def publish_many(url, events):
    """Publish ``[(event_id, routing_key, payload_dict), ...]`` on one connection.

    Returns the list of event ids the broker confirmed. Raises on connection
    errors, so the caller can leave the events pending in its outbox.
    """
    confirmed = []
    connection = connect(url)
    try:
        channel = connection.channel()
        channel.confirm_delivery()
        declare_exchange(channel)
        for event_id, routing_key, payload in events:
            channel.basic_publish(
                exchange=EXCHANGE,
                routing_key=routing_key,
                body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                    message_id=str(event_id),
                ),
            )
            confirmed.append(str(event_id))
    finally:
        try:
            connection.close()
        except Exception:
            pass
    return confirmed
