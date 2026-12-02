
# Use an official Python "environment"
FROM python:3.10-slim

# Set the "home directory" inside the container
WORKDIR /app

# Install system tools needed for AI models
RUN apt-get update && apt-get install -y build-essential && rm -rf /var/lib/apt/lists/*

# Copy and install your Python libraries
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- CRITICAL STEP: Pre-download the local ML model ---
# This ensures the model is baked into the image
RUN python -c "from transformers import pipeline; pipeline('text-classification', model='j-hartmann/emotion-english-distilroberta-base')"

# Copy the rest of your backend code
COPY . .

# Expose the port FastAPI runs on
EXPOSE 8000

# Start the server
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]