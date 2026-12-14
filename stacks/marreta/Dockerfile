FROM ghcr.io/manualdousuario/marreta:3.0.5@sha256:30f2a34567b79b66da794b4b9423751bbbcd07ceff600d9f6a2d219e7e439362
COPY --chown=www-data:www-data patches/ /tmp/marreta-patch/
RUN php /tmp/marreta-patch/fix-head-option.php \
    && php /tmp/marreta-patch/test-head-request.php \
    && php /tmp/marreta-patch/fix-strategy-fallback.php \
    && php /tmp/marreta-patch/test-strategy-fallback.php \
    && rm -rf /tmp/marreta-patch
