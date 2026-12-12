FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

RUN python -m pip install --no-cache-dir Flask==3.1.3
COPY app.py __init__.py ./mock_server/

EXPOSE 9001
CMD ["python", "-m", "flask", "--app", "mock_server.app:create_app", "run", "--host=0.0.0.0", "--port=9001"]
