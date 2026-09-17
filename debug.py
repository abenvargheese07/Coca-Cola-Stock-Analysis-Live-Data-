import subprocess
import os
import time

# Get paths
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "Backend")
FRONTEND_DIR = os.path.join(ROOT_DIR, "Frontend")

def open_terminal(title, command):
    print(f"🚀 Launching {title}...")
    
    # This command creates a "Trap":
    # 1. It runs your command.
    # 2. If it crashes (||), it prints the error and waits for you to press Enter.
    # 3. If it succeeds (&&), it also waits so you can see it worked.
    safe_command = f"""
    echo '--- STARTING {title.upper()} ---';
    cd '{BACKEND_DIR}' || echo '❌ ERROR: Could not find backend folder';
    echo '📂 CWD: ' $PWD;
    echo '🐍 Activating Venv...';
    source venv/bin/activate || echo '❌ ERROR: Could not activate venv';
    echo '⚡ Running Command...';
    {command} || echo '❌ CRASHED! See error above.';
    echo '--------------------------------';
    read -p 'Press Enter to close this window...'
    """
    
    subprocess.run([
        "osascript", "-e",
        f'tell application "Terminal" to do script "{safe_command}"'
    ])

def main():
    print("--- DEBUG MODE INITIATED ---")
    
    # 1. API SERVER (The likely culprit)
    # Checks for Main_Api.py vs main_api.py
    if os.path.exists(os.path.join(BACKEND_DIR, "Main_Api.py")):
        print("✅ Found Main_Api.py")
        api_cmd = "uvicorn Main_Api:app --reload"
    elif os.path.exists(os.path.join(BACKEND_DIR, "main_api.py")):
        print("✅ Found main_api.py")
        api_cmd = "uvicorn main_api:app --reload"
    else:
        print("❌ ERROR: Could not find Main_Api.py or main_api.py in backend/")
        api_cmd = "echo 'FILE NOT FOUND'"

    open_terminal("FastAPI Server", api_cmd)

    # 2. CELERY WORKER
    worker_cmd = "celery -A worker.app worker --loglevel=info --pool=solo"
    open_terminal("Celery Worker", worker_cmd)

    # 3. FRONTEND
    subprocess.run([
        "osascript", "-e",
        f'tell application "Terminal" to do script "cd \'{FRONTEND_DIR}\' && npm run dev || read -p \'Error... \'"'
    ])

if __name__ == "__main__":
    main()