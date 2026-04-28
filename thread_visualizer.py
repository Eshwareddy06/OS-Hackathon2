import sys
import os

# Ensure the project root is in the Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from gui.app import MultiThreadVisualizerApp

def run_app() -> None:
    app = MultiThreadVisualizerApp()
    app.mainloop()

if __name__ == "__main__":
    run_app()
