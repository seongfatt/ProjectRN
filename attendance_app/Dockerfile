FROM python:3.11-slim

# 1. Install system dependencies for OpenCV and Face Recognition
RUN apt-get update && apt-get install -y \
    build-essential \
    cmake \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 2. Copy and install standard requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 3. THE MAGIC FIX: Install pre-built dlib and face-recognition separately
RUN pip install --no-cache-dir dlib-bin==19.24.2
RUN pip install --no-cache-dir face-recognition==1.3.0 --no-deps
# Install face-recognition's sub-dependencies manually
RUN pip install --no-cache-dir Click numpy Pillow face-recognition-models

# 4. Copy the rest of the application
COPY . .

# 5. Run Streamlit on the port Render expects
EXPOSE 10000
CMD ["streamlit", "run", "app.py", "--server.port=10000", "--server.address=0.0.0.0"]