FROM python:3.12-slim

WORKDIR /app

RUN pip install paho-mqtt requests

COPY attacker.py .

CMD ["python", "attacker.py"]