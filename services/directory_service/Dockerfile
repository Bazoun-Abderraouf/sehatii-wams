FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY libs/ /app/libs/
COPY services/directory_service/requirements.txt /app/services/directory_service/requirements.txt
RUN pip install --no-cache-dir -r /app/services/directory_service/requirements.txt
COPY services/directory_service/ /app/services/directory_service/
COPY scripts/ /app/scripts/
WORKDIR /app/services/directory_service
EXPOSE 8002
CMD ["bash", "./run.sh", "--from-env"]
