FROM python:3.11-slim
WORKDIR /service
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY app app
COPY policy.json .
COPY .local .local
ENV MODEL_VERSION=v2 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
USER 10001
EXPOSE 8000
CMD ["uvicorn","app.main:create_app","--factory","--host","0.0.0.0","--no-access-log"]
