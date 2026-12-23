FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY empire ./empire
COPY examples ./examples
COPY main.py ./main.py

RUN groupadd --gid 10001 empire \
    && useradd --uid 10001 --gid empire --create-home --shell /usr/sbin/nologin empire \
    && chown -R empire:empire /app

USER 10001:10001
ENTRYPOINT ["python", "main.py"]
CMD ["--help"]
