FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgomp1 libsndfile1 && apt-get clean
WORKDIR /app
COPY requirements-studio.txt .
RUN sed -i 's/^xgboost>/xgboost-cpu>/' requirements-studio.txt && pip install --no-cache-dir -r requirements-studio.txt
RUN useradd --create-home music && mkdir instance && chown music instance
COPY *.py Spotify_data.csv ./
COPY static static
COPY starter starter
COPY data data
USER music
EXPOSE 5050
CMD ["gunicorn","--bind","0.0.0.0:5050","--workers","1","--timeout","180","studio:app"]
