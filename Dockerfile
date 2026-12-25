FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir .
EXPOSE 9010
CMD ["python", "-m", "headline_detective.server", "detective", "--host", "0.0.0.0", "--port", "9010"]
