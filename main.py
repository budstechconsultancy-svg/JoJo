"""
Main Launcher for Jojo AI Voice Assistant.
Initializes the Tkinter window loop and coordinates safe system exit.
"""

import sys
import tkinter as tk
from gui import JojoGUI

def main():
    try:
        # Create Tkinter root frame
        root = tk.Tk()
        
        # Instantiate clean premium GUI
        app = JojoGUI(root)
        
        # Start main layout loops
        root.mainloop()
        
    except KeyboardInterrupt:
        print("\n[!] Keyboard interrupt received. Safely stopping Jojo.")
        # Ensure camera cache is cleared even on keyboard interrupts
        try:
            app.camera.stop_recording()
        except Exception:
            pass
        sys.exit(0)

if __name__ == "__main__":
    main()
