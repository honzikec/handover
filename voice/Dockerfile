FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake
WORKDIR /src
COPY assets/whisper.tar.gz .
RUN echo 'b26f30e52c095ccb75da40b168437736605eb280de57381887bf9e2b65f31e66  whisper.tar.gz' | sha256sum -c - && \
    mkdir engine && tar -C engine -xzf whisper.tar.gz --strip-components=1
COPY CMakeLists.txt transcribe.cpp ./
RUN cmake -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --target transcribe -j2

FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgomp1 && \
    rm -rf /var/lib/apt/lists/*
WORKDIR /voice
COPY assets/base.bin .
RUN echo '422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898  base.bin' | sha256sum -c - && chmod 0444 base.bin
COPY --from=build /src/build/transcribe ./
COPY --chown=10001:10001 worker.py .
USER 10001:10001
CMD ["python", "-BI", "/voice/worker.py"]
