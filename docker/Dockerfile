# Test environment: NIST SP 800-22 (official C code, sts 2.1.2) and TestU01.
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends tzdata && apt-get update && apt-get install -y --no-install-recommends \
      build-essential curl unzip ca-certificates libtestu01-0-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt
RUN curl -fsSL -o sts.zip https://csrc.nist.gov/CSRC/media/Projects/Random-Bit-Generation/documents/sts-2_1_2.zip \
    && sha256sum sts.zip > sts.zip.sha256 && unzip -q sts.zip && rm sts.zip \
    && cd sts-2.1.2/sts-2.1.2 && make -s
COPY testu01_run.c /opt/testu01_run.c
RUN gcc -O2 -o /usr/local/bin/testu01_run /opt/testu01_run.c -I/usr/include/testu01 -ltestu01 -ltestu01probdist -ltestu01mylib -lm
WORKDIR /work
