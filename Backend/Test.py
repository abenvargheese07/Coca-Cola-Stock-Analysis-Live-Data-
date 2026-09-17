from worker import process_song_task

result = process_song_task.delay('/Users/abenvargheese/Documents/Projects/Audio Splitter/Jiya Jale | AR Rahman | KS Harisankar | Pragathi Band ft Rajhesh Vaidhya | Dil se.mp3')

print(result.status)

print(result.get(timeout=300))