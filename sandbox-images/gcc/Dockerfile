FROM alpine:3.20

# 国内网络可传 --build-arg APK_MIRROR=mirrors.aliyun.com
ARG APK_MIRROR=""
RUN if [ -n "$APK_MIRROR" ]; then \
        sed -i "s|dl-cdn.alpinelinux.org|${APK_MIRROR}|g" /etc/apk/repositories; \
    fi \
    && apk add --no-cache gcc g++ make bash

RUN adduser -D -u 1000 sandbox \
    && mkdir -p /work \
    && chown sandbox:sandbox /work

USER sandbox
WORKDIR /work
ENV LANG=C.UTF-8
