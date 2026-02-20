# Copyright 2026 The Ronny Voice Foundation

import sounddevice as sd
import numpy as np
import queue
import soundfile as sf
from typing import Any, cast # For casting the sounddevice's input devices to a dict
import time as timeButDifferentNameAA
import pvcobra # i love you picovoice

is_recording = False
probably_talked = False
q = queue.Queue() # Create a queue for the queue to queue to (yes i know)
time_since_last_zero_volume_norm = timeButDifferentNameAA.time() # For the alexa-like "answer when done asking question"
starting_time = timeButDifferentNameAA.time()

# Settings
sample_rate = 16000 # Cobra mandates 16000Hz. Why? idk man :(
channels = 1
file_name = 'temp_recording.wav' # Make sure to include .wav!
audio_sensitivity = 15
finished_speaking_time = 2 # For the alexa-like "answer when done asking question"
not_talking_time = 5 # Add a better feel if you haven't started to talk yet
max_recording_length = 15 # After __ seconds, just submit with what's there. Otherwise, it could go forever!

def callback(indata, frames, time, status):
    global is_recording
    global time_since_last_zero_volume_norm
    global probably_talked
    global starting_time
    global handle

    """This is called for every audio block"""

    # 1. Convert float32 (sounddevice) to int16 (Picovoice requirement)
    pcm = (indata.flatten() * 32767).astype(np.int16)
    
    # 2. Get the probability of voice (0.0 to 1.0)
    voice_probability = handle.process(pcm)
    
    current_time = timeButDifferentNameAA.time()
    
    if voice_probability > 0.8:
        time_since_last_zero_volume_norm = current_time
        probably_talked = True

    time_difference = current_time - time_since_last_zero_volume_norm
    if (probably_talked and time_difference > finished_speaking_time) or (not probably_talked and time_difference > not_talking_time):
        is_recording = False

    time_difference = current_time - starting_time
    if (probably_talked and time_difference > max_recording_length):
        is_recording = False

    try:
        q.put(indata.copy()) # Save to a queue as it's more reliable than an array or something off the main thread.
    except Exception as e:
        print(f"Callback error: {e}")

def setup(PICOVOICE_KEY):
    global sample_rate
    global handle
    global cobra_frames

    handle = pvcobra.create(PICOVOICE_KEY)
    cobra_frames = handle.frame_length

def start_recording():
    global is_recording
    global time_since_last_zero_volume_norm
    global probably_talked
    global starting_time
    global cobra_frames
    
    """
    Start recording with all the fun auto-turn-off and more features
    """

    from pathlib import Path
    BASE_DIR = Path(__file__).resolve().parent.parent
    listening_sfx = BASE_DIR / "sfx" / "start_listening.wav"
    if listening_sfx.exists():
        data, fs = sf.read(str(listening_sfx))
        sd.play(data, fs)
        sd.wait()
    else:
        print(f"Listening sfx not found! Skipping..: {listening_sfx.parent}")

    recorded_chunks = []
    q.queue.clear()
    time_since_last_zero_volume_norm = timeButDifferentNameAA.time() # For the alexa-like "answer when done asking question"
    starting_time = time_since_last_zero_volume_norm # Don't record forever! Max length out at __ seconds

    with sf.SoundFile(file_name, mode='w', samplerate=sample_rate, channels=channels) as file: # This is to save the audio as a file,
        with sd.InputStream(samplerate=sample_rate, channels=channels, blocksize=cobra_frames, callback=callback): # And this is to actually record the input in general.
            is_recording = True
            probably_talked = False
            while is_recording:
                try:
                    data = q.get(timeout=1) # Get the data from the queue!
                    # file.write(data)
                    recorded_chunks.append(data)
                except queue.Empty:
                    continue # If there's no queue just don't really do anything
                except KeyboardInterrupt:
                    is_recording = False # Ctrl+C to close otherwise it'l be recording forever!

    if recorded_chunks and probably_talked:
        print("Finished recording!")

        listening_sfx = BASE_DIR / "sfx" / "end_listening.wav"
        if listening_sfx.exists():
            data, fs = sf.read(str(listening_sfx))
            sd.play(data, fs)
            sd.wait()
        else:
            print(f"Listening sfx not found! Skipping..: {listening_sfx.parent}")
            
        return np.concatenate(recorded_chunks, axis=0)
    else:
        print("No recording data found!")
        return None