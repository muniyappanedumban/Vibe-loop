# VibeLoop API image. Build from the repo root:  docker build -f deploy/Dockerfile -t vibeloop-api .
FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /src
# requirements.lock = exact versions + SHA-256 hashes (pip-compile --generate-hashes from requirements.txt); a
# tampered or substituted package fails the build.
COPY backend/requirements.lock .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --require-hashes --no-deps -r requirements.lock

# whisper.cpp (MIT): the speech-to-text program behind captions, voice typing and dubbing (app/captions.py, WHISPER_BIN finds
# whisper-cli on the PATH). Built from source at a pinned tag whose commit is checked, for any x86-64 host (GGML_NATIVE=OFF).
# No model file is fetched here: the owner puts ggml-small.bin under /srv/loopvib/models on the host (compose mounts it read-only).
FROM python:3.12-slim AS whisper
ARG WHISPER_TAG=v1.9.6
ARG WHISPER_COMMIT=96ec4d9823e9d0211944172da35f9f29134af990
RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git clone --depth 1 --branch "$WHISPER_TAG" https://github.com/ggml-org/whisper.cpp.git . \
 && test "$(git rev-parse HEAD)" = "$WHISPER_COMMIT" \
 && cmake -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_SERVER=OFF \
 && cmake --build build --config Release -j"$(nproc)" --target whisper-cli \
 && strip build/bin/whisper-cli

FROM python:3.12-slim
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    ENV=prod MEDIA_DIR=/var/lib/vibeloop/media WEB_CONCURRENCY=4
# ffmpeg: the render worker (trim/speed, faststart H.264, poster frames) shells out to it
# tesseract: the free text reader (app/read_text.py); without it people type it themselves
# libgomp1: what whisper-cli needs at run time (OpenMP)
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg tesseract-ocr tesseract-ocr-eng tesseract-ocr-tam tesseract-ocr-hin libgomp1 && rm -rf /var/lib/apt/lists/*
RUN groupadd -r -g 10001 app && useradd -r -u 10001 -g app -d /app -s /usr/sbin/nologin app \
 && mkdir -p /var/lib/vibeloop/media /var/lib/vibeloop/trust /srv/loopvib/models && chown -R app:app /var/lib/vibeloop
COPY --from=build /opt/venv /opt/venv
COPY --from=whisper /src/build/bin/whisper-cli /usr/local/bin/whisper-cli
WORKDIR /app
COPY --chown=app:app backend/app ./app
COPY --chown=app:app backend/migrations ./migrations
COPY --chown=app:app backend/alembic.ini ./alembic.ini
COPY --chown=app:app deploy/gunicorn.conf.py ./gunicorn.conf.py
USER 10001:10001
EXPOSE 8000
# Liveness only (no DB) — orchestrators use /health/ready for routing.
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/live',timeout=2).status==200 else 1)"
CMD ["gunicorn", "app.main:app", "-c", "gunicorn.conf.py"]
