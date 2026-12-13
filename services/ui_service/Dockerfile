FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY libs/ /app/libs/
COPY services/ui_service/requirements.txt /app/services/ui_service/requirements.txt
RUN pip install --no-cache-dir -r /app/services/ui_service/requirements.txt
COPY services/ui_service/ /app/services/ui_service/
COPY scripts/ /app/scripts/
WORKDIR /app/services/ui_service
EXPOSE 8000
CMD ["bash", "./run.sh", "--from-env"]
