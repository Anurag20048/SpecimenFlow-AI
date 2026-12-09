FROM python:3.12-slim
WORKDIR /app
ENV OMP_NUM_THREADS=2
COPY intelligence/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system models
COPY intelligence/app.py intelligence/train.py ./
RUN python train.py
USER models
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8091"]
