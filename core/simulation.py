import threading
import time
import queue
from typing import Optional
from core.buffer import BoundedBuffer

class SimulationControl:
    """
    Thread-safe controller to track how many items have been produced and consumed overall.
    """
    def __init__(self, total_items: int) -> None:
        self.total_items = total_items
        self.produced_counter = 0
        self.consumed_counter = 0
        self.lock = threading.Lock()
        
    def should_produce(self) -> Optional[int]:
        with self.lock:
            if self.produced_counter < self.total_items:
                self.produced_counter += 1
                return self.produced_counter
            return None
            
    def should_consume(self) -> Optional[int]:
        with self.lock:
            if self.consumed_counter < self.total_items:
                self.consumed_counter += 1
                return self.consumed_counter
            return None

def skippable_sleep(duration_ms: int, run_event: threading.Event) -> None:
    """
    Sleeps for the given duration, but can be interrupted if run_event is cleared.
    """
    start = time.time()
    duration_s = duration_ms / 1000.0
    while time.time() - start < duration_s:
        if not run_event.is_set():
            break
        # Sleep in tiny increments to remain responsive
        run_event.wait(timeout=0.01)

def producer_worker(t_id: str, buffer: BoundedBuffer, sim_control: SimulationControl, 
                    p_delay: int, gui_queue: queue.Queue, run_event: threading.Event) -> None:
    """
    Worker function for Producer threads.
    """
    while run_event.is_set():
        item_num = sim_control.should_produce()
        if item_num is None:
            break
            
        gui_queue.put(('STATE', t_id, 'WAITING'))
        item = f"#{item_num}"
        
        buffer.put(item, t_id, run_event)
        
        if not run_event.is_set():
            break
            
        gui_queue.put(('LOG', f"{t_id} produced item {item}"))
        gui_queue.put(('STATE', t_id, 'RUNNING'))
        
        skippable_sleep(p_delay, run_event)
        
    gui_queue.put(('STATE', t_id, 'COMPLETED'))
    gui_queue.put(('CHECK_DONE',))

def consumer_worker(t_id: str, buffer: BoundedBuffer, sim_control: SimulationControl, 
                    c_delay: int, gui_queue: queue.Queue, run_event: threading.Event) -> None:
    """
    Worker function for Consumer threads.
    """
    while run_event.is_set():
        item_num = sim_control.should_consume()
        if item_num is None:
            break
            
        gui_queue.put(('STATE', t_id, 'WAITING'))
        
        item = buffer.get(t_id, run_event)
        if item is None: # Terminated mid-wait
            break
            
        if not run_event.is_set():
            break
            
        gui_queue.put(('LOG', f"{t_id} consumed item {item}"))
        gui_queue.put(('STATE', t_id, 'RUNNING'))
        
        skippable_sleep(c_delay, run_event)
        
    gui_queue.put(('STATE', t_id, 'COMPLETED'))
    gui_queue.put(('CHECK_DONE',))
