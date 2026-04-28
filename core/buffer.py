import threading
import time
import queue
from typing import List, Any, Optional

class BoundedBuffer:
    """
    A thread-safe bounded buffer that supports Mutex, Semaphore, and Condition Variable synchronization.
    """
    def __init__(self, capacity: int, sync_mode: str, gui_queue: queue.Queue) -> None:
        self.capacity = capacity
        self.buffer: List[Any] = []
        self.sync_mode = sync_mode
        self.gui_queue = gui_queue
        
        # Thread synchronization primitives
        self.mutex = threading.Lock()
        self.sem_empty = threading.Semaphore(capacity)
        self.sem_full = threading.Semaphore(0)
        self.condition = threading.Condition(self.mutex)
        
        # Metrics
        self.items_produced = 0
        self.items_consumed = 0
        self.wait_times: List[float] = []
        
    def get_state(self) -> List[Any]:
        return list(self.buffer)
        
    def _update_gui(self) -> None:
        self.gui_queue.put(('BUFFER', self.get_state()))
        
    def put(self, item: Any, thread_id: str, run_event: threading.Event) -> None:
        start_wait = time.time()
        if self.sync_mode == 'Mutex':
            self._put_mutex(item, thread_id, run_event)
        elif self.sync_mode == 'Semaphore':
            self._put_semaphore(item, thread_id, run_event)
        elif self.sync_mode == 'Condition Variable':
            self._put_condition(item, thread_id, run_event)
        self.wait_times.append(time.time() - start_wait)
            
    def get(self, thread_id: str, run_event: threading.Event) -> Optional[Any]:
        start_wait = time.time()
        item = None
        if self.sync_mode == 'Mutex':
            item = self._get_mutex(thread_id, run_event)
        elif self.sync_mode == 'Semaphore':
            item = self._get_semaphore(thread_id, run_event)
        elif self.sync_mode == 'Condition Variable':
            item = self._get_condition(thread_id, run_event)
        
        if item is not None:
            self.wait_times.append(time.time() - start_wait)
        return item

    def _put_mutex(self, item: Any, thread_id: str, run_event: threading.Event) -> None:
        # Implementation using Busy Wait pattern (commonly taught for basic mutex logic)
        while True:
            if not run_event.wait(timeout=0.1):
                return
            self.mutex.acquire()
            if len(self.buffer) < self.capacity:
                self.buffer.append(item)
                self.items_produced += 1
                self._update_gui()
                self.mutex.release()
                return
            else:
                self.mutex.release()
                self.gui_queue.put(('STATE', thread_id, 'BLOCKED'))
                time.sleep(0.05) # Backoff busy wait

    def _get_mutex(self, thread_id: str, run_event: threading.Event) -> Optional[Any]:
        while True:
            if not run_event.wait(timeout=0.1):
                return None
            self.mutex.acquire()
            if len(self.buffer) > 0:
                item = self.buffer.pop(0)
                self.items_consumed += 1
                self._update_gui()
                self.mutex.release()
                return item
            else:
                self.mutex.release()
                self.gui_queue.put(('STATE', thread_id, 'BLOCKED'))
                time.sleep(0.05)

    def _put_semaphore(self, item: Any, thread_id: str, run_event: threading.Event) -> None:
        # empty slots --
        while not self.sem_empty.acquire(blocking=False):
            self.gui_queue.put(('STATE', thread_id, 'BLOCKED'))
            # Wait with timeout to allow graceful shutdown checking
            if self.sem_empty.acquire(timeout=0.1):
                break
            if not run_event.is_set():
                return
            
        if not run_event.wait(timeout=0.1):
            # Rollback if terminating
            self.sem_empty.release()
            return

        self.mutex.acquire()
        self.buffer.append(item)
        self.items_produced += 1
        self._update_gui()
        self.mutex.release()
        
        # full slots ++
        self.sem_full.release()

    def _get_semaphore(self, thread_id: str, run_event: threading.Event) -> Optional[Any]:
        # full slots --
        while not self.sem_full.acquire(blocking=False):
            self.gui_queue.put(('STATE', thread_id, 'BLOCKED'))
            if self.sem_full.acquire(timeout=0.1):
                break
            if not run_event.is_set():
                return None
            
        if not run_event.wait(timeout=0.1):
            # Rollback if terminating
            self.sem_full.release()
            return None

        self.mutex.acquire()
        item = self.buffer.pop(0)
        self.items_consumed += 1
        self._update_gui()
        self.mutex.release()
        
        # empty slots ++
        self.sem_empty.release()
        return item

    def _put_condition(self, item: Any, thread_id: str, run_event: threading.Event) -> None:
        with self.condition:
            while len(self.buffer) >= self.capacity:
                self.gui_queue.put(('STATE', thread_id, 'BLOCKED'))
                # Wait with timeout to check run_event frequently
                self.condition.wait(timeout=0.1)
                if not run_event.is_set():
                    return
            
            self.buffer.append(item)
            self.items_produced += 1
            self._update_gui()
            self.condition.notify_all()

    def _get_condition(self, thread_id: str, run_event: threading.Event) -> Optional[Any]:
        with self.condition:
            while len(self.buffer) == 0:
                self.gui_queue.put(('STATE', thread_id, 'BLOCKED'))
                self.condition.wait(timeout=0.1)
                if not run_event.is_set():
                    return None
            
            item = self.buffer.pop(0)
            self.items_consumed += 1
            self._update_gui()
            self.condition.notify_all()
            return item
