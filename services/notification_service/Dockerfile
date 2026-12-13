FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY libs/ /app/libs/
COPY services/notification_service/requirements.txt /app/services/notification_service/requirements.txt
RUN pip install --no-cache-dir -r /app/services/notification_service/requirements.txt
COPY services/notification_service/ /app/services/notification_service/
COPY scripts/ /app/scripts/
WORKDIR /app/services/notification_service
EXPOSE 8004
CMD ["bash", "./run.sh", "--from-env"]
