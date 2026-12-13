FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY libs/ /app/libs/
COPY services/booking_service/requirements.txt /app/services/booking_service/requirements.txt
RUN pip install --no-cache-dir -r /app/services/booking_service/requirements.txt
COPY services/booking_service/ /app/services/booking_service/
COPY scripts/ /app/scripts/
WORKDIR /app/services/booking_service
EXPOSE 8003
CMD ["bash", "./run.sh", "--from-env"]
