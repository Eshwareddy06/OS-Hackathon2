# Thread Synchronization Visualizer

A production-quality interactive desktop application using Python and Tkinter to visualize the classic Producer-Consumer problem. It demonstrates thread synchronization concepts including Mutex, Semaphores, and Condition Variables.

## Features

- **Real-Time Visualization**: Watch as producers add items and consumers remove them from a shared bounded buffer.
- **Multiple Synchronization Modes**:
  - **Mutex**: Demonstrates lock-based synchronization (with a simulated backoff loop).
  - **Semaphore**: Demonstrates classical empty/full semaphore counting.
  - **Condition Variable**: Demonstrates proper `wait()` and `notify_all()` event handling.
- **Thread Monitor**: Live status tracking of every thread (Running, Waiting, Blocked, Completed).
- **Performance Metrics**: View live throughput, average wait times, and total processed items.
- **Robustness**: Proper termination of threads upon closing the application and a clean object-oriented architecture with type hints.

## Architecture

The project has been refactored into a clean modular architecture:
- `thread_visualizer.py`: The main entry point.
- `core/buffer.py`: Contains the `BoundedBuffer` thread-safe queue implementation.
- `core/simulation.py`: Contains the simulation controller and worker thread functions.
- `gui/app.py`: Contains the `MultiThreadVisualizerApp` Tkinter interface.

## Requirements

- Python 3.7+
- Tkinter (usually comes pre-installed with standard Python distributions)

## Usage

Run the application:

```bash
python thread_visualizer.py
```

1. **Configuration**: Use the left panel to configure the number of producers, consumers, buffer size, and delays.
2. **Synchronization Mode**: Select Mutex, Semaphore, or Condition Variable from the dropdown.
3. **Start**: Click `▶ Start Simulation`.
4. **Pause/Reset**: You can pause the simulation or reset it to run a new configuration.
5. **Export Logs**: Save the action log to a text file for further review.
