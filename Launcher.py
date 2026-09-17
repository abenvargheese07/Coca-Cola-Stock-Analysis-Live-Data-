import subprocess
import time
import os
import sys

# --- CONFIGURATION ---
# Get the absolute path to the folder where this script lives
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "Backend")
FRONTEND_DIR = os.path.join(ROOT_DIR, "Frontend")

# --- DIRECT BINARY PATHS ---
# We point directly to the executables inside the venv
VENV_BIN = os.path.join(BACKEND_DIR, "venv", "bin")
PYTHON_EXEC = os.path.join(VENV_BIN, "python")
CELERY_EXEC = os.path.join(VENV_BIN, "celery")
UVICORN_EXEC = os.path.join(VENV_BIN, "uvicorn")

def start_terminal_window(name, command_string):
    """
    Opens a new Terminal window and runs the exact command string.
    We add a 'read' command at the end so the window stays open if there is an error.
    """
    print(f"🚀 Launching {name}...")
    
    # 1. Construct the full shell command
    # We combine the command with a "pause" so you can read errors
    full_cmd = f"{command_string}; echo '\n--- PROCESS FINISHED ---'; read -p 'Press Enter to close...'"
    
    # 2. Escape quotes for AppleScript safety
    safe_cmd = full_cmd.replace('"', '\\"')
    
    # 3. The AppleScript to launch it
    apple_script = f'''
    tell application "Terminal"
        do script "{safe_cmd}"
        activate
    end tell
    '''
    subprocess.run(["osascript", "-e", apple_script])

def main():
    print(f"\n📂 Project Root: {ROOT_DIR}")
    print(f"🐍 Python Target: {PYTHON_EXEC}")
    
    # --- CHECK 1: DOES THE BRAIN EXIST? ---
    if not os.path.exists(UVICORN_EXEC):
        print(f"\n❌ CRITICAL ERROR: Could not find uvicorn at: {UVICORN_EXEC}")
        print("   Did you delete the venv? Try running: cd backend && python3 -m venv venv && pip install ...")
        sys.exit(1)

    # --- CHECK 2: START REDIS ---
    try:
        # Check if running
        subprocess.check_call(["pgrep", "redis-server"], stdout=subprocess.DEVNULL)
        print("✅ Redis is already running.")
    except subprocess.CalledProcessError:
        print("🔵 Starting Redis...")
        subprocess.Popen(["redis-server"])

    # --- CHECK 3: LAUNCH WORKER ---
    # Command: cd backend && .../celery -A worker.app worker ...
    worker_cmd = f"cd '{BACKEND_DIR}' && '{CELERY_EXEC}' -A worker.app worker --loglevel=info --pool=solo"
    start_terminal_window("Celery Worker", worker_cmd)

    # --- CHECK 4: LAUNCH API (Updated for Main_Api) ---
    # Command: cd backend && .../uvicorn Main_Api:app --reload
    api_cmd = f"cd '{BACKEND_DIR}' && '{UVICORN_EXEC}' Main_Api:app --reload"
    start_terminal_window("FastAPI Server", api_cmd)

    # --- CHECK 5: LAUNCH FRONTEND ---
    # Command: cd frontend && npm run dev
    frontend_cmd = f"cd '{FRONTEND_DIR}' && npm run dev"
    start_terminal_window("React Frontend", frontend_cmd)

    print("\n✨ All systems go! Opening browser in 5s...")
    time.sleep(5)
    subprocess.run(["open", "http://localhost:5173"])

if __name__ == "__main__":
    main()