# Packaging, not isolation: compose runs this as the host uid with network_mode: host and
# $HERMES_HOME mounted read-only (see README). stdlib only, so no pip step.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 XDG_STATE_HOME=/state
COPY --chmod=755 oko-tail.py /app/oko-tail.py
COPY --chmod=644 web/* /app/web/
# Shared copies land in /state/oko-tail/shares (mode 700, made on the first share). The run uid is the host's,
# not known here, so the volume root is world-writable with the sticky bit, like /tmp.
RUN mkdir -p -m 1777 /state/oko-tail
VOLUME /state/oko-tail
ENTRYPOINT ["python3", "/app/oko-tail.py"]
CMD ["--serve", "9120"]
