FROM itzcrazykns1337/vane:latest@sha256:a8555014a50eb23712ff3e49653872deb7517b44a72801440f136481eb436951 AS patched

COPY patch-openai-stream.cjs test-openai-stream.cjs /tmp/vane-patch/
RUN node /tmp/vane-patch/test-openai-stream.cjs /home/vane \
    && node /tmp/vane-patch/patch-openai-stream.cjs /home/vane

FROM itzcrazykns1337/vane:latest@sha256:a8555014a50eb23712ff3e49653872deb7517b44a72801440f136481eb436951
COPY --from=patched /home/vane/.next/server/chunks/136.js /home/vane/.next/server/chunks/136.js
