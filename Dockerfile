FROM python:3.12-slim-bookworm AS builder
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends g++
COPY tagger_native.cpp .
RUN g++ -std=c++17 -O2 -fPIC -shared -ffp-contract=off -o libReelNameCrf.so tagger_native.cpp
COPY requirements.txt .
RUN python -m pip install --target /deps --no-cache-dir --only-binary=:all: --no-deps --require-hashes -r requirements.txt
COPY ReelName.1.3.2.nupkg cli.py build_linux.py ./
RUN python -B build_linux.py

FROM python:3.12-slim-bookworm
LABEL org.opencontainers.image.title="ReelName" org.opencontainers.image.version="1.3.2"
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 libgomp1
COPY --from=builder /deps/ /usr/local/lib/python3.12/site-packages/
COPY --from=builder /opt/reelname/ /opt/reelname/
WORKDIR /opt/reelname
USER 65532:65532
EXPOSE 8776
ENTRYPOINT ["python","-I","-B","-u","-X","utf8","/opt/reelname/cli.py"]
CMD ["--serve","--host","0.0.0.0","--port","8776"]
