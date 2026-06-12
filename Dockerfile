FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# code is bind-mounted at runtime (/workspace -> /app); COPY as fallback for standalone use
COPY patdl ./patdl
COPY static ./static
ENV PATDL_DATA=/app/out
EXPOSE 8100
CMD ["uvicorn", "patdl.web:app", "--host", "0.0.0.0", "--port", "8100"]
