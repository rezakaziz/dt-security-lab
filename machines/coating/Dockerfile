
FROM python:3.12-slim

WORKDIR /app

RUN pip install paho-mqtt

COPY simulator.py .

CMD ["python", "simulator.py"]

