#!/usr/bin/env python3
"""
Ultrasonic Drum Pad
Detects hand taps/strikes and plays drum sounds
Different distance zones = different drums
"""

import RPi.GPIO as GPIO
import time
import numpy as np
import pyaudio

# GPIO Pin Configuration
TRIG_PIN = 23
ECHO_PIN = 24

# Drum Zone Configuration (in cm)
KICK_ZONE = (5, 15)      # Closest - kick drum
SNARE_ZONE = (15, 30)    # Middle - snare drum
HIHAT_ZONE = (30, 50)    # Far - hi-hat

# Tap Detection Settings
VELOCITY_THRESHOLD = 15  # cm/s - how fast hand must move to trigger
COOLDOWN_TIME = 0.15     # seconds between hits (prevents double-triggering)

# Audio Configuration
SAMPLE_RATE = 44100

class DrumPad:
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
            output=True
        )
        
        # State tracking
        self.last_distance = None
        self.last_hit_time = 0
        self.running = True
        
        print("Ultrasonic Drum Pad")
        print("=" * 50)
        print(f"KICK:   {KICK_ZONE[0]}-{KICK_ZONE[1]}cm (close)")
        print(f"SNARE:  {SNARE_ZONE[0]}-{SNARE_ZONE[1]}cm (medium)")
        print(f"HI-HAT: {HIHAT_ZONE[0]}-{HIHAT_ZONE[1]}cm (far)")
        print("\nTap your hand down quickly to trigger drums!")
        print("Press Ctrl+C to exit\n")
        time.sleep(0.5)
    
    def get_distance(self):
        """Read distance from ultrasonic sensor in cm"""
        GPIO.output(TRIG_PIN, True)
        time.sleep(0.00001)
        GPIO.output(TRIG_PIN, False)
        
        timeout = time.time() + 0.03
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
        
        pulse_duration = pulse_end - pulse_start
        distance = pulse_duration * 17150
        return round(distance, 2)
    
    def generate_kick(self):
        """Generate kick drum sound - deep bass thump"""
        duration = 0.3  # seconds
        samples = int(SAMPLE_RATE * duration)
        t = np.linspace(0, duration, samples)
        
        # Frequency sweep from 150Hz down to 40Hz (punch)
        freq_sweep = 150 * np.exp(-8 * t) + 40
        phase = 2 * np.pi * np.cumsum(freq_sweep) / SAMPLE_RATE
        
        # Sine wave with exponential decay
        kick = np.sin(phase) * np.exp(-6 * t)
        
        # Add click at start for attack
        click = np.exp(-100 * t) * 0.3
        kick += click
        
        return (kick * 0.7).astype(np.float32)
    
    def generate_snare(self):
        """Generate snare drum sound - sharp crack with rattle"""
        duration = 0.2
        samples = int(SAMPLE_RATE * duration)
        t = np.linspace(0, duration, samples)
        
        # Tonal component (body)
        body_freq = 180
        body = np.sin(2 * np.pi * body_freq * t) * np.exp(-15 * t) * 0.4
        
        # Noise component (snare wires)
        noise = np.random.uniform(-1, 1, samples) * np.exp(-10 * t) * 0.6
        
        snare = body + noise
        return (snare * 0.6).astype(np.float32)
    
    def generate_hihat(self):
        """Generate hi-hat sound - short metallic click"""
        duration = 0.08
        samples = int(SAMPLE_RATE * duration)
        t = np.linspace(0, duration, samples)
        
        # High-frequency filtered noise
        noise = np.random.uniform(-1, 1, samples)
        
        # Simple high-pass by differencing
        hihat = np.diff(noise, prepend=0) * np.exp(-40 * t)
        
        return (hihat * 0.5).astype(np.float32)
    
    def play_sound(self, audio):
        """Play audio sample"""
        try:
            self.stream.write(audio.tobytes())
        except Exception as e:
            print(f"Audio error: {e}")
    
    def detect_drum_zone(self, distance):
        """Determine which drum should play based on distance"""
        if KICK_ZONE[0] <= distance <= KICK_ZONE[1]:
            return "KICK"
        elif SNARE_ZONE[0] <= distance <= SNARE_ZONE[1]:
            return "SNARE"
        elif HIHAT_ZONE[0] <= distance <= HIHAT_ZONE[1]:
            return "HI-HAT"
        return None
    
    def run(self):
        """Main loop - detect taps and trigger drums"""
        try:
            while self.running:
                distance = self.get_distance()
                current_time = time.time()
                
                if distance is not None:
                    # Calculate velocity (rate of distance change)
                    if self.last_distance is not None:
                        velocity = abs(distance - self.last_distance) / 0.005  # cm/s
                        
                        # Check for downward tap (distance decreasing rapidly)
                        is_moving_down = distance < self.last_distance
                        is_fast_enough = velocity > VELOCITY_THRESHOLD
                        cooldown_expired = (current_time - self.last_hit_time) > COOLDOWN_TIME
                        
                        if is_moving_down and is_fast_enough and cooldown_expired:
                            # Trigger drum based on zone
                            drum_type = self.detect_drum_zone(distance)
                            
                            if drum_type == "KICK":
                                print(f"💥 KICK    | Distance: {distance:5.1f}cm | Velocity: {velocity:5.1f}cm/s")
                                self.play_sound(self.generate_kick())
                                self.last_hit_time = current_time
                                
                            elif drum_type == "SNARE":
                                print(f"🥁 SNARE   | Distance: {distance:5.1f}cm | Velocity: {velocity:5.1f}cm/s")
                                self.play_sound(self.generate_snare())
                                self.last_hit_time = current_time
                                
                            elif drum_type == "HI-HAT":
                                print(f"🔔 HI-HAT  | Distance: {distance:5.1f}cm | Velocity: {velocity:5.1f}cm/s")
                                self.play_sound(self.generate_hihat())
                                self.last_hit_time = current_time
                    
                    self.last_distance = distance
                
                time.sleep(0.005)  # Fast polling
                
        except KeyboardInterrupt:
            print("\n\nShutting down...")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        self.running = False
        time.sleep(0.1)
        self.stream.stop_stream()
        self.stream.close()
        self.p.terminate()
        GPIO.cleanup()
        print("Drum pad stopped. Goodbye!")

def main():
    drum_pad = DrumPad()
    drum_pad.run()

if __name__ == "__main__":
    main()