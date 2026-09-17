"""
Demucs Audio Separator - Backend API (Phase 3)
A FastAPI server that handles file uploads to S3 and sends processing jobs to Celery.

This is the "Manager" that:
1. Receives file uploads from users
2. Uploads files to S3
3. Sends processing jobs to the "Kitchen" (Celery worker)
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
import boto3
import uuid
import os
from dotenv import load_dotenv

# Import the Celery task and result backend
from worker import process_song_task
from celery.result import AsyncResult
from worker import app as celery_app

# Load environment variables from .env file
load_dotenv()

# Initialize boto3 S3 client
try:
    s3_client = boto3.client(
        's3',
        aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
        region_name=os.getenv('AWS_REGION', 'us-east-1')
    )
    S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME')
    
    if not S3_BUCKET_NAME:
        raise ValueError("S3_BUCKET_NAME not found in environment variables")
        
except Exception as e:
    print(f"Error initializing S3 client: {e}")
    print("Please check your .env file and AWS credentials")

# Create the FastAPI application instance
app = FastAPI(
    title="Demucs Audio Separator API",
    description="Backend API for audio source separation using demucs with S3 storage",
    version="3.0"
)

# CORS middleware - allows React frontend to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint - API health check.
    
    Returns:
        dict: Basic API information
    """
    return {
        "name": "Demucs Audio Separator API",
        "version": "3.0",
        "status": "running",
        "features": ["S3 Upload", "Celery Processing"]
    }


@app.post("/upload")
def upload_file(file: UploadFile = File(...)):
    """Upload an audio file to S3 and queue it for processing.
    
    This endpoint:
    1. Receives an audio file from the user
    2. Generates a unique filename using UUID
    3. Uploads the file to S3
    4. Sends a processing job to the Celery worker
    
    Args:
        file: The uploaded audio file
        
    Returns:
        dict: Upload confirmation with job ID
    """
    try:
        # Step 1: Generate a unique filename to prevent overwrites
        # Format: {uuid}-{original_filename}
        file_extension = os.path.splitext(file.filename)[1]
        unique_id = str(uuid.uuid4())[:8]  # Use first 8 chars of UUID
        s3_filename = f"{unique_id}-{file.filename}"
        
        print(f"Uploading file: {file.filename} as {s3_filename}")
        
        # Step 2: Upload the file to S3
        # upload_fileobj streams the file directly without saving to disk
        s3_client.upload_fileobj(
            file.file,
            S3_BUCKET_NAME,
            s3_filename,
            ExtraArgs={
                'ContentType': file.content_type or 'audio/mpeg'
            }
        )
        
        print(f"File uploaded successfully to S3: {s3_filename}")
        
        # Step 3: Send the processing job to the Celery worker
        # Pass the S3 filename so the worker can download and process it
        task = process_song_task.delay(s3_filename)
        
        print(f"Processing job sent to worker. Task ID: {task.id}")
        
        # Step 4: Return success response
        return {
            "message": "Upload successful",
            "job_id": s3_filename,
            "task_id": task.id,
            "status": "processing"
        }
        
    except Exception as e:
        print(f"Error during upload: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Upload failed: {str(e)}"
        )


@app.get("/result/{task_id}")
async def get_result(task_id: str):
    """Check the status of a Celery processing task.
    
    Args:
        task_id: The Celery task ID returned from /upload
        
    Returns:
        dict: Task status and result if complete
    """
    task = AsyncResult(task_id, app=celery_app)
    
    if task.state == 'PENDING':
        return {"status": "pending", "message": "Task is waiting to be processed"}
    elif task.state == 'STARTED':
        return {"status": "processing", "message": "Task is currently being processed"}
    elif task.state == 'SUCCESS':
        return {"status": "complete", "result": task.result}
    elif task.state == 'FAILURE':
        return {"status": "error", "message": str(task.result)}
    else:
        return {"status": task.state, "message": "Unknown state"}


@app.get("/health")
async def health_check():
    """Health check endpoint to verify S3 connection.
    
    Returns:
        dict: Health status of API and S3 connection
    """
    try:
        # Try to list buckets to verify S3 connection
        s3_client.list_buckets()
        s3_status = "connected"
    except Exception as e:
        s3_status = f"error: {str(e)}"
    
    return {
        "api": "running",
        "s3": s3_status,
        "bucket": S3_BUCKET_NAME
    }


# Standard uvicorn main block to run the server
if __name__ == "__main__":
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000
    )