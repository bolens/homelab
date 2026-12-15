FROM ghcr.io/manualdousuario/marreta:3.0.7@sha256:b20d125fc319f332be405ede16e8ea27c5dbdcafa8f60dc378820e9252ba7af5
COPY --chown=www-data:www-data patches/ /tmp/marreta-patch/
RUN php /tmp/marreta-patch/fix-head-option.php \
    && php /tmp/marreta-patch/test-head-request.php \
    && php /tmp/marreta-patch/fix-strategy-fallback.php \
    && php /tmp/marreta-patch/test-strategy-fallback.php \
    && rm -rf /tmp/marreta-patch
