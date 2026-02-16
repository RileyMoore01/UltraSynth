#!/usr/bin/env python3
"""
Improved Ultrasonic Theremin with Continuous Audio
Smooth, responsive pitch changes based on hand distance
"""

import RPi.GPIO as GPIO
import time
import numpy as np
import pyaudio
import threading

# GPIO Pin Configuration
TRIG_PIN = 23
ECHO_PIN = 24

# Distance to Frequency Mapping
MIN_DISTANCE = 5    # cm - closest distance
MAX_DISTANCE = 60   # cm - farthest distance (increased for easier use)
MIN_FREQ = 110      # Hz - lowest pitch (closer hand) - deeper, more bass
MAX_FREQ = 880      # Hz - highest pitch (farther hand) - musical A note

# Audio Configuration
SAMPLE_RATE = 44100
CHUNK_SIZE = 512    # Smaller chunks = faster response (reduced from 1024)

class ContinuousTheremin:
    def __init__(self):
        # Setup GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(TRIG_PIN, GPIO.OUT)
        GPIO.setup(ECHO_PIN, GPIO.IN)
        GPIO.output(TRIG_PIN, False)
        
        # Audio setup
        self.p = pyaudio.PyAudio()
        self.stream = self.p.open(
            format=pyaudio.paFloat32,
            channels=1,
            rate=SAMPLE_RATE,
            output=True,
            frames_per_buffer=CHUNK_SIZE
        )
        
        # State variables
        self.current_freq = MIN_FREQ
        self.target_freq = MIN_FREQ
        self.running = True
        self.phase = 0  # For continuous wave generation
        
        # Smoothing parameters
        self.smoothing_factor = 0.5  # How fast frequency changes (0-1) - much faster response!
        
        print("Continuous Ultrasonic Theremin")
        print("=" * 50)
        print(f"Move your hand between {MIN_DISTANCE}-{MAX_DISTANCE}cm")
        print("Closer = Lower pitch | Farther = Higher pitch")
        print("Press Ctrl+C to exit\n")
        time.sleep(0.5)
    
    def get_distance(self):
        """Read distance from ultrasonic sensor in cm"""
        # Send trigger pulse
        GPIO.output(TRIG_PIN, True)
        time.sleep(0.00001)  # 10 microseconds
        GPIO.output(TRIG_PIN, False)
        
        # Wait for echo with timeout
        timeout = time.time() + 0.03  # 30ms timeout (faster)
        pulse_start = time.time()
        
        while GPIO.input(ECHO_PIN) == 0:
            pulse_start = time.time()
            if pulse_start > timeout:
                return None
        
        pulse_end = time.time()
        while GPIO.input(ECHO_PIN) == 1:
            pulse_end = time.time()
            if pulse_end > timeout:
                return None
        
        # Calculate distance
        pulse_duration = pulse_end - pulse_start
        distance = pulse_duration * 17150
        return round(distance, 2)
    
    def distance_to_frequency(self, distance):
        """Map distance to frequency"""
        if distance < MIN_DISTANCE:
            distance = MIN_DISTANCE
        elif distance > MAX_DISTANCE:
            distance = MAX_DISTANCE
        
        freq = MIN_FREQ + (distance - MIN_DISTANCE) * (MAX_FREQ - MIN_FREQ) / (MAX_DISTANCE - MIN_DISTANCE)
        return freq
    
    def generate_audio_chunk(self):
        """Generate one chunk of continuous audio with richer harmonics"""
        # Smoothly interpolate current frequency toward target
        self.current_freq += (self.target_freq - self.current_freq) * self.smoothing_factor
        
        # Generate samples for this chunk
        samples = np.arange(CHUNK_SIZE)
        
        # Calculate phase-continuous wave
        phase_increment = 2 * np.pi * self.current_freq / SAMPLE_RATE
        phases = self.phase + phase_increment * samples
        
        # Generate waveform with harmonics for deeper, warmer musical sound
        # Fundamental frequency (main tone) - stronger for depth
        audio = np.sin(phases) * 0.6
        
        # Add harmonics optimized for warm, musical tone
        audio += np.sin(2 * phases) * 0.20  # 2nd harmonic (octave) - warmth
        audio += np.sin(3 * phases) * 0.12  # 3rd harmonic - richness
        audio += np.sin(4 * phases) * 0.05  # 4th harmonic - subtle brightness
        
        # Optional: Add sub-harmonic for extra depth (octave below)
        audio += np.sin(0.5 * phases) * 0.15  # Sub-octave for bass
        
        # Normalize and apply volume
        audio = audio.astype(np.float32) * 0.28  # Overall volume control
        
        # Update phase for next chunk (modulo 2π to prevent overflow)
        self.phase = (phases[-1] + phase_increment) % (2 * np.pi)
        
        return audio.tobytes()
    
    def audio_thread(self):
        """Continuously generate and play audio"""
        try:
            while self.running:
                audio_chunk = self.generate_audio_chunk()
                self.stream.write(audio_chunk)
        except Exception as e:
            print(f"Audio error: {e}")
    
    def sensor_thread(self):
        """Continuously read sensor and update target frequency"""
        last_valid_distance = (MIN_DISTANCE + MAX_DISTANCE) / 2
        
        try:
            while self.running:
                distance = self.get_distance()
                
                if distance is not None and MIN_DISTANCE <= distance <= MAX_DISTANCE:
                    last_valid_distance = distance
                    self.target_freq = self.distance_to_frequency(distance)
                    status = f"Distance: {distance:6.2f} cm | Frequency: {int(self.current_freq):4d} Hz | Active  "
                else:
                    # Keep playing last valid frequency if hand moves out of range
                    status = f"Distance: Out of range | Frequency: {int(self.current_freq):4d} Hz | Holding "
                
                print(status, end='\r')
                time.sleep(0.005)  # Read sensor very fast - 200 times per second!
                
        except KeyboardInterrupt:
            pass
    
    def run(self):
        """Start both audio and sensor threads"""
        # Start audio thread
        audio_t = threading.Thread(target=self.audio_thread, daemon=True)
        audio_t.start()
        
        # Run sensor in main thread so we can catch Ctrl+C
        try:
            self.sensor_thread()
        except KeyboardInterrupt:
            print("\n\nShutting down...")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        self.running = False
        time.sleep(0.1)
        
        # Close audio
        self.stream.stop_stream()
        self.stream.close()
        self.p.terminate()
        
        # Clean up GPIO
        GPIO.cleanup()
        print("Theremin stopped. Goodbye!")

def main():
    theremin = ContinuousTheremin()
    theremin.run()

if __name__ == "__main__":
    main()