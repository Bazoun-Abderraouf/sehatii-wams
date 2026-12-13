FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY libs/ /app/libs/
COPY services/auth_service/requirements.txt /app/services/auth_service/requirements.txt
RUN pip install --no-cache-dir -r /app/services/auth_service/requirements.txt
COPY services/auth_service/ /app/services/auth_service/
COPY scripts/ /app/scripts/
WORKDIR /app/services/auth_service
EXPOSE 8001
CMD ["bash", "./run.sh", "--from-env"]
