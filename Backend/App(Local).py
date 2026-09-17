"""
Demucs GUI Audio Separator v2.0
A simple macOS desktop application for separating audio tracks using demucs.
Uses tkinter for GUI and threading to prevent freezing during processing.

v2.0 Features:
- High-quality htdemucs_ft model (4-stem separation)
- Automatic MP3 conversion (320kbps)
- Automatic WAV cleanup
"""

import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import queue
import os
import subprocess
from pathlib import Path

# Import demucs components
try:
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    import torch
    import torchaudio
except ImportError as e:
    print(f"Error importing dependencies: {e}")
    print("Please install demucs: pip install demucs")
    exit(1)


class DemucsGUI:
    """Main GUI application class for Demucs audio separation."""
    
    def __init__(self, root):
        """Initialize the GUI application.
        
        Args:
            root: The tkinter root window
        """
        self.root = root
        self.root.title("Demucs Audio Separator v2.0")
        self.root.geometry("600x150")
        
        # Queue for thread-safe communication between worker and GUI
        self.update_queue = queue.Queue()
        
        # Variable to store selected file path
        self.file_path = tk.StringVar()
        
        # Setup the GUI layout
        self._create_widgets()
        
        # Start checking the queue for updates from worker thread
        self._check_queue()
    
    def _create_widgets(self):
        """Create and layout all GUI widgets."""
        
        # ROW 1: File selection
        # Label for "Audio File:"
        file_label = tk.Label(self.root, text="Audio File:")
        file_label.grid(row=0, column=0, padx=10, pady=10, sticky="w")
        
        # Entry box (read-only) to display selected file path
        self.file_entry = tk.Entry(
            self.root, 
            textvariable=self.file_path, 
            state="readonly",
            width=50
        )
        self.file_entry.grid(row=0, column=1, padx=10, pady=10, sticky="ew")
        
        # Browse button to open file dialog
        browse_btn = tk.Button(
            self.root, 
            text="Browse", 
            command=self._browse_file,
            width=10
        )
        browse_btn.grid(row=0, column=2, padx=10, pady=10)
        
        # ROW 2: Start separation button
        self.start_btn = tk.Button(
            self.root,
            text="Start Separation",
            command=self._start_separation,
            width=20,
            bg="#4CAF50",
            fg="white"
        )
        self.start_btn.grid(row=1, column=0, columnspan=3, pady=10)
        
        # ROW 3: Status bar label
        self.status_label = tk.Label(
            self.root,
            text="Ready. (Using htdemucs_ft - High Quality Model)",
            relief=tk.SUNKEN,
            anchor="w"
        )
        self.status_label.grid(row=2, column=0, columnspan=3, sticky="ew", padx=5, pady=5)
        
        # Configure grid weights for responsive layout
        self.root.grid_columnconfigure(1, weight=1)
    
    def _browse_file(self):
        """Open file dialog to select an audio file.
        
        Updates the file_path Entry box with the selected file.
        """
        filetypes = (
            ("Audio files", "*.mp3 *.wav *.flac *.m4a *.ogg"),
            ("MP3 files", "*.mp3"),
            ("WAV files", "*.wav"),
            ("All files", "*.*")
        )
        
        filename = filedialog.askopenfilename(
            title="Select Audio File",
            filetypes=filetypes
        )
        
        if filename:
            self.file_path.set(filename)
    
    def _start_separation(self):
        """Start the audio separation process in a separate thread.
        
        This prevents the GUI from freezing during processing.
        """
        # Validate that a file has been selected
        if not self.file_path.get():
            messagebox.showwarning("No File", "Please select an audio file first.")
            return
        
        # Check if file exists
        if not os.path.exists(self.file_path.get()):
            messagebox.showerror("File Not Found", "The selected file does not exist.")
            return
        
        # Disable the start button to prevent multiple clicks
        self.start_btn.config(state="disabled")
        
        # Update status to show processing has started
        self.status_label.config(text="Processing... This may take several minutes.")
        
        # Create and start the worker thread
        worker_thread = threading.Thread(
            target=self._separation_worker,
            daemon=True  # Thread will exit when main program exits
        )
        worker_thread.start()
    
    def _separation_worker(self):
        """Worker function that runs in a separate thread.
        
        This function performs the actual demucs separation and
        communicates results back to the GUI via a queue.
        """
        try:
            file_path = self.file_path.get()
            
            # Load the audio file
            self._queue_update("Loading audio file...")
            waveform, sample_rate = torchaudio.load(file_path)
            
            # Load the pretrained demucs model - UPGRADED to htdemucs_ft (fine-tuned)
            self._queue_update("Loading htdemucs_ft model (high-quality)...")
            model = get_model(name='htdemucs_ft')
            model.eval()
            
            # Apply the separation model
            self._queue_update("Separating audio tracks... (this may take a while)")
            
            # Prepare the audio for processing
            # Ensure stereo (2 channels)
            if waveform.shape[0] == 1:
                waveform = waveform.repeat(2, 1)
            elif waveform.shape[0] > 2:
                waveform = waveform[:2]
            
            # Add batch dimension
            waveform = waveform.unsqueeze(0)
            
            # Apply the model
            with torch.no_grad():
                sources = apply_model(model, waveform, device='cpu')
            
            # Save the separated tracks
            self._queue_update("Saving separated tracks as WAV files...")
            output_dir = Path("separated") / "htdemucs_ft" / Path(file_path).stem
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # The model separates into 4 stems: drums, bass, other, vocals
            source_names = ['drums', 'bass', 'other', 'vocals']
            
            wav_files = []
            for i, name in enumerate(source_names):
                output_path = output_dir / f"{name}.wav"
                # Remove batch dimension and save
                torchaudio.save(
                    str(output_path),
                    sources[0, i],
                    sample_rate
                )
                wav_files.append(output_path)
            
            # NEW FEATURE: Convert WAV files to MP3 (320kbps)
            self._queue_update("Converting to MP3 format (320kbps)...")
            
            # Find all WAV files in the output directory
            wav_files_in_dir = list(output_dir.glob("*.wav"))
            
            for wav_file in wav_files_in_dir:
                # Create MP3 filename (same name, different extension)
                mp3_file = wav_file.with_suffix('.mp3')
                
                # Update status for current file
                self._queue_update(f"Converting {wav_file.name} to MP3...")
                
                # Run ffmpeg to convert WAV to MP3 at 320kbps
                # -i: input file
                # -ab 320k: audio bitrate 320 kbps (high quality)
                # -y: overwrite output file if it exists
                result = subprocess.run(
                    [
                        'ffmpeg',
                        '-i', str(wav_file),
                        '-ab', '320k',
                        '-y',  # Overwrite without asking
                        str(mp3_file)
                    ],
                    capture_output=True,
                    text=True
                )
                
                # Check if ffmpeg conversion was successful
                if result.returncode == 0:
                    # Delete the original WAV file to save space
                    os.remove(wav_file)
                    self._queue_update(f"✓ Converted and cleaned up {wav_file.name}")
                else:
                    # If conversion failed, keep the WAV and report error
                    error_msg = result.stderr if result.stderr else "Unknown error"
                    self._queue_update(f"Warning: Could not convert {wav_file.name}: {error_msg}")
            
            # Signal completion with success
            self._queue_update(
                f"Done! MP3 files (320kbps) saved to: {output_dir}", 
                done=True
            )
            
        except FileNotFoundError as e:
            if 'ffmpeg' in str(e):
                self._queue_update(
                    "Error: ffmpeg not found. Please install: brew install ffmpeg",
                    done=True,
                    error=True
                )
            else:
                self._queue_update(f"Error: {str(e)}", done=True, error=True)
        except Exception as e:
            # Signal completion with error
            self._queue_update(f"Error: {str(e)}", done=True, error=True)
    
    def _queue_update(self, message, done=False, error=False):
        """Send an update message to the GUI thread via queue.
        
        Args:
            message: Status message to display
            done: Whether processing is complete
            error: Whether an error occurred
        """
        self.update_queue.put({
            'message': message,
            'done': done,
            'error': error
        })
    
    def _check_queue(self):
        """Check the queue for updates from the worker thread.
        
        This method is called periodically by tkinter's event loop
        to safely update the GUI from the worker thread.
        """
        try:
            # Check if there are any messages in the queue (non-blocking)
            while True:
                update = self.update_queue.get_nowait()
                
                # Update the status label
                self.status_label.config(text=update['message'])
                
                # If processing is done, re-enable the button
                if update['done']:
                    self.start_btn.config(state="normal")
                    
                    if update['error']:
                        messagebox.showerror("Error", update['message'])
                    else:
                        messagebox.showinfo("Success", update['message'])
                
        except queue.Empty:
            # No messages in queue, which is normal
            pass
        
        # Schedule this method to run again after 100ms
        # This creates a loop that continuously checks the queue
        self.root.after(100, self._check_queue)


def main():
    """Main entry point for the application."""
    # Create the root window
    root = tk.Tk()
    
    # Create the application
    app = DemucsGUI(root)
    
    # Start the GUI event loop
    root.mainloop()


if __name__ == "__main__":
    main()