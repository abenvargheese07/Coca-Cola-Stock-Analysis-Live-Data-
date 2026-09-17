"""
Demucs Audio Separator - Celery Worker (The Kitchen)
Version: Fast Speed + Vocal Polish (Gate & HPF)
"""

from celery import Celery
import os
import subprocess
import shutil
from pathlib import Path
import boto3
from dotenv import load_dotenv

# Import demucs components
try:
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    import torch
    import torchaudio
except ImportError as e:
    print(f"Error importing demucs dependencies: {e}")
    print("Please install demucs: pip install demucs")
    exit(1)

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
        
    print(f"S3 client initialized. Bucket: {S3_BUCKET_NAME}")
    
except Exception as e:
    print(f"Error initializing S3 client: {e}")
    print("Please check your .env file and AWS credentials")

app = Celery('tasks', broker='redis://localhost:6379/0')

app.conf.update(
    result_backend='redis://localhost:6379/0',
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
)


@app.task(name='process_song_task')
def process_song_task(s3_filename):
    print(f"Processing S3 file: {s3_filename}")
    
    temp_dir = Path("temp_downloads")
    temp_dir.mkdir(exist_ok=True)
    local_input_path = temp_dir / "local_input.mp3"
    
    try:
        # STEP 1: DOWNLOAD
        print(f"Downloading {s3_filename} from S3...")
        s3_client.download_file(S3_BUCKET_NAME, s3_filename, str(local_input_path))
        print(f"Download complete: {local_input_path}")
        
        # STEP 2: PROCESS (Fast Speed Settings)
        print("Loading audio file...")
        waveform, sample_rate = torchaudio.load(str(local_input_path))
        
        print("Loading htdemucs_ft model...")
        model = get_model(name='htdemucs_ft')
        model.eval()

        # GPU Detection
        if torch.backends.mps.is_available():
            device = "mps"
            print("🚀 SUCCESS: Using Apple M3 GPU (MPS) for acceleration!")
        elif torch.cuda.is_available():
            device = "cuda"
            print("🚀 SUCCESS: Using NVIDIA GPU (CUDA) for acceleration!")
        else:
            device = "cpu"
            print("⚠️ WARNING: Running on CPU. This will be slow.")
        
        print(f"Separating audio tracks on {device} (Fast Speed: 1 Shift)...")
        
        if waveform.shape[0] == 1:
            waveform = waveform.repeat(2, 1)
        elif waveform.shape[0] > 2:
            waveform = waveform[:2]
        
        waveform = waveform.unsqueeze(0)
        
        # --- SPEED SETTINGS ---
        with torch.no_grad():
            sources = apply_model(
                model, 
                waveform, 
                device=device,
                shifts=2,      # FASTEST (Standard Quality)
                overlap=0.25   # FASTEST (Standard Overlap)
            )
        
        print("Saving separated tracks...")
        output_dir = temp_dir / "separated" / "htdemucs_ft" / Path(s3_filename).stem
        output_dir.mkdir(parents=True, exist_ok=True)
        
        source_names = ['drums', 'bass', 'other', 'vocals']
        
        for i, name in enumerate(source_names):
            output_path = output_dir / f"{name}.wav"
            torchaudio.save(str(output_path), sources[0, i], sample_rate)
        
        # --- STEP 3: CONVERT + AUDIO POLISH (Gate & HPF) ---
        print("Converting to MP3 with Audio Polish...")
        wav_files = list(output_dir.glob("*.wav"))
        
        for wav_file in wav_files:
            mp3_file = wav_file.with_suffix('.mp3')
            
            # Base command
            cmd = ['ffmpeg', '-i', str(wav_file)]

            # Apply filters ONLY to vocals
            if wav_file.stem == 'vocals':
                print(f"🎤 Polishing {wav_file.name}: HPF @ 130Hz + Gate...")
                # 1. highpass=f=130: Removes rumble below 130Hz
                # 2. agate: 
                #    threshold=0.04 (Mutes sounds quieter than -34dB)
                #    release=150 (150ms fade out to avoid clicks)
                cmd.extend(['-af', 'highpass=f=130, agate=threshold=0.04:ratio=9000:release=150'])
            
            # Standard MP3 encoding
            cmd.extend(['-ab', '320k', '-y', str(mp3_file)])

            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                os.remove(wav_file)
                print(f"Finished: {mp3_file.name}")
            else:
                print(f"Warning: Conversion failed for {wav_file.name}")
        
        # STEP 4: UPLOAD
        print("Uploading stems to S3...")
        song_name = Path(s3_filename).stem
        mp3_files = list(output_dir.glob("*.mp3"))
        s3_paths = {}
        
        for mp3_file in mp3_files:
            stem_name = mp3_file.stem
            s3_key = f"separated/{song_name}/{stem_name}.mp3"
            
            with open(mp3_file, 'rb') as f:
                s3_client.upload_fileobj(f, S3_BUCKET_NAME, s3_key, ExtraArgs={'ContentType': 'audio/mpeg'})
            
            s3_paths[stem_name] = s3_key
            print(f"Uploaded: {s3_key}")
        
        # STEP 5: CLEANUP
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
            print("Cleanup complete.")
        
        return {
            "status": "complete",
            "message": f"Successfully processed {s3_filename}",
            "stems": s3_paths
        }
        
    except Exception as e:
        print(f"Error: {e}")
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
        return {"status": "error", "message": str(e)}

if __name__ == '__main__':
    print("Worker running (Fast Speed + Vocal Gate).")
    print("Command: celery -A worker.app worker --loglevel=info --pool=solo")