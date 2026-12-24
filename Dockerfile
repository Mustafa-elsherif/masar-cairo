FROM python:3.13-slim AS build
COPY . /src
RUN pip wheel --no-cache-dir --wheel-dir /wheels /src

FROM python:3.13-slim
COPY --from=build /wheels /wheels
COPY docs /page
RUN pip install --no-cache-dir --no-index --find-links /wheels masar-cairo && rm -rf /wheels \
    && useradd --system --uid 10001 masar && install -d -o 10001 /data
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1 NUMBA_CACHE_DIR=/data/numba
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --start-period=15m CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz')"]
ENTRYPOINT ["masar", "--folder", "/data"]
CMD ["serve", "--host", "0.0.0.0", "--page", "/page"]
