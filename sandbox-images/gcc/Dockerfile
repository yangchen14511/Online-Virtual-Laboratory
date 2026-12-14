FROM alpine:3.20

RUN sed -i 's/dl-cdn.alpinelinux.org/mirrors.aliyun.com/g' /etc/apk/repositories \
    && apk add --no-cache gcc g++ make bash

RUN adduser -D -u 1000 sandbox \
    && mkdir -p /work \
    && chown sandbox:sandbox /work

USER sandbox
WORKDIR /work
ENV LANG=C.UTF-8
