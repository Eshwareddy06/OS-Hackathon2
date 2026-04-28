import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import time
import queue
import collections
from typing import List, Dict, Any, Deque, Tuple, Optional

from core.buffer import BoundedBuffer
from core.simulation import SimulationControl, producer_worker, consumer_worker

class MultiThreadVisualizerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Thread Synchronization Visualizer | Producer-Consumer")
        self.geometry("1100x750")
        self.configure(bg="#1e1e1e")
        self.minsize(900, 600)
        
        # State variables
        self.gui_queue: queue.Queue = queue.Queue()
        self.run_event = threading.Event()
        self.run_event.set()
        
        self.buffer: Optional[BoundedBuffer] = None
        self.sim_control: Optional[SimulationControl] = None
        self.threads: List[threading.Thread] = []
        self.start_time: Optional[float] = None
        
        self.buffer_history: Deque[int] = collections.deque([0]*50, maxlen=50)
        self.thread_labels: Dict[str, Tuple[tk.Frame, tk.Label]] = {}
        
        self._setup_style()
        self._build_ui()
        
        # Handle graceful close
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        
        self.after(50, self._process_gui_queue)
        
    def _on_close(self) -> None:
        self.run_event.clear()
        self.destroy()
        
    def _setup_style(self) -> None:
        self.style = ttk.Style(self)
        self.style.theme_use('clam')
        
        bg_col = "#252526"
        fg_col = "#ffffff"
        accent_col = "#007acc"
        
        self.style.configure('.', background="#1e1e1e", foreground=fg_col)
        self.style.configure('TFrame', background="#1e1e1e")
        self.style.configure('Panel.TFrame', background=bg_col)
        self.style.configure('TLabel', background="#1e1e1e", font=("Segoe UI", 10))
        self.style.configure('Header.TLabel', font=("Segoe UI", 16, "bold"), foreground="#00BCD4")
        self.style.configure('TLabelframe', background=bg_col, foreground="#00BCD4")
        self.style.configure('TLabelframe.Label', background=bg_col, foreground="#00BCD4", font=("Segoe UI", 11, "bold"))
        self.style.configure('TButton', background=accent_col, foreground=fg_col, font=("Segoe UI", 10, "bold"), padding=5)
        self.style.map('TButton', background=[('active', '#005f9e'), ('disabled', '#555555')])
        self.style.configure('TCombobox', fieldbackground="#3c3c3c", foreground=fg_col)
        
    def _build_ui(self) -> None:
        main_frame = ttk.Frame(self)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Header
        header = ttk.Label(main_frame, text="Thread Synchronization Visualizer", style="Header.TLabel")
        header.pack(anchor=tk.W, pady=(0, 10))
        
        # Content Grid
        content = ttk.Frame(main_frame)
        content.pack(fill=tk.BOTH, expand=True)
        content.columnconfigure(1, weight=3)
        content.columnconfigure(2, weight=1)
        
        # --- LEFT PANEL (Controls) ---
        control_panel = ttk.LabelFrame(content, text="Configuration")
        control_panel.grid(row=0, column=0, sticky="nswe", padx=(0, 10))
        
        self.p_count_var = tk.IntVar(value=3)
        self.c_count_var = tk.IntVar(value=3)
        self.buf_size_var = tk.IntVar(value=10)
        self.tot_items_var = tk.IntVar(value=20)
        self.p_delay_var = tk.IntVar(value=500)
        self.c_delay_var = tk.IntVar(value=600)
        self.sync_mode_var = tk.StringVar(value="Semaphore")
        
        controls = [
            ("Producers Count:", self.p_count_var, 1, 20),
            ("Consumers Count:", self.c_count_var, 1, 20),
            ("Buffer Size:", self.buf_size_var, 1, 30),
            ("Total Items:", self.tot_items_var, 1, 1000)
        ]
        
        for i, (label, var, min_v, max_v) in enumerate(controls):
            ttk.Label(control_panel, text=label).grid(row=i*2, column=0, sticky="w", padx=10, pady=(10,0))
            ttk.Spinbox(control_panel, from_=min_v, to=max_v, textvariable=var, width=15).grid(row=i*2+1, column=0, padx=10, pady=(0, 5), sticky="w")
            
        ttk.Label(control_panel, text="Producer Delay (ms):").grid(row=8, column=0, sticky="w", padx=10, pady=(10,0))
        ttk.Scale(control_panel, from_=0, to=2000, variable=self.p_delay_var, orient=tk.HORIZONTAL).grid(row=9, column=0, padx=10, sticky="we")
        
        ttk.Label(control_panel, text="Consumer Delay (ms):").grid(row=10, column=0, sticky="w", padx=10, pady=(10,0))
        ttk.Scale(control_panel, from_=0, to=2000, variable=self.c_delay_var, orient=tk.HORIZONTAL).grid(row=11, column=0, padx=10, sticky="we")
        
        ttk.Label(control_panel, text="Synchronization Mode:").grid(row=12, column=0, sticky="w", padx=10, pady=(10,0))
        cb = ttk.Combobox(control_panel, textvariable=self.sync_mode_var, values=["Mutex", "Semaphore", "Condition Variable"], state="readonly")
        cb.grid(row=13, column=0, padx=10, pady=(0, 20), sticky="we")
        
        self.btn_start = ttk.Button(control_panel, text="▶ Start Simulation", command=self.start_sim)
        self.btn_start.grid(row=14, column=0, padx=10, pady=5, sticky="we")
        
        self.btn_pause = ttk.Button(control_panel, text="⏸ Pause", command=self.pause_sim, state=tk.DISABLED)
        self.btn_pause.grid(row=15, column=0, padx=10, pady=5, sticky="we")
        
        ttk.Button(control_panel, text="⏹ Reset", command=self.reset_sim).grid(row=16, column=0, padx=10, pady=5, sticky="we")
        ttk.Button(control_panel, text="💾 Export Logs", command=self.export_logs).grid(row=17, column=0, padx=10, pady=5, sticky="we")
        
        # --- MIDDLE PANEL (Visuals & Logs) ---
        middle_panel = ttk.Frame(content)
        middle_panel.grid(row=0, column=1, sticky="nswe", padx=(0, 10))
        middle_panel.rowconfigure(2, weight=1)
        
        # Buffer View
        buffer_frame = ttk.LabelFrame(middle_panel, text="Shared Bounded Buffer")
        buffer_frame.grid(row=0, column=0, sticky="nswe", pady=(0, 10))
        self.canvas_buf = tk.Canvas(buffer_frame, height=120, bg="#1e1e1e", highlightthickness=0)
        self.canvas_buf.pack(fill=tk.X, padx=10, pady=10)
        
        # Graph View
        graph_frame = ttk.LabelFrame(middle_panel, text="Buffer Usage Analytics")
        graph_frame.grid(row=1, column=0, sticky="nswe", pady=(0, 10))
        self.canvas_graph = tk.Canvas(graph_frame, height=100, bg="#1e1e1e", highlightthickness=0)
        self.canvas_graph.pack(fill=tk.X, padx=10, pady=10)
        
        # Logs
        log_frame = ttk.LabelFrame(middle_panel, text="Live Action Log")
        log_frame.grid(row=2, column=0, sticky="nswe")
        self.log_text = scrolledtext.ScrolledText(log_frame, bg="#252526", fg="#cccccc", font=("Consolas", 10), borderwidth=0)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # --- RIGHT PANEL (Thread Monitor & Metrics) ---
        right_panel = ttk.Frame(content)
        right_panel.grid(row=0, column=2, sticky="nswe")
        right_panel.rowconfigure(0, weight=1)
        
        mon_frame = ttk.LabelFrame(right_panel, text="Thread Monitor")
        mon_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Scrollable frame for threads
        self.thread_canvas = tk.Canvas(mon_frame, bg="#1e1e1e", highlightthickness=0)
        scrollbar = ttk.Scrollbar(mon_frame, orient="vertical", command=self.thread_canvas.yview)
        self.scrollable_frame = tk.Frame(self.thread_canvas, bg="#1e1e1e")
        self.scrollable_frame.bind("<Configure>", lambda e: self.thread_canvas.configure(scrollregion=self.thread_canvas.bbox("all")))
        self.thread_canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.thread_canvas.configure(yscrollcommand=scrollbar.set)
        
        self.thread_canvas.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        scrollbar.pack(side="right", fill="y")
        
        # Legend
        legend_frame = tk.Frame(mon_frame, bg="#1e1e1e")
        legend_frame.pack(side="bottom", fill="x", pady=5)
        colors = {"Run": "#4CAF50", "Wait": "#FFEB3B", "Block": "#F44336", "Done": "#9E9E9E"}
        for k, v in colors.items():
            l = tk.Label(legend_frame, text=k, bg=v, fg="black", padx=5, font=("Segoe UI", 8))
            l.pack(side="left", padx=2)
            
        met_frame = ttk.LabelFrame(right_panel, text="Performance Metrics")
        met_frame.pack(fill=tk.X)
        self.lbl_met_prod = ttk.Label(met_frame, text="Produced: 0")
        self.lbl_met_prod.pack(anchor="w", padx=10, pady=2)
        self.lbl_met_cons = ttk.Label(met_frame, text="Consumed: 0")
        self.lbl_met_cons.pack(anchor="w", padx=10, pady=2)
        self.lbl_met_wait = ttk.Label(met_frame, text="Avg Wait: 0.00s")
        self.lbl_met_wait.pack(anchor="w", padx=10, pady=2)
        self.lbl_met_thru = ttk.Label(met_frame, text="Throughput: 0.00 /s")
        self.lbl_met_thru.pack(anchor="w", padx=10, pady=2)
        self.lbl_met_time = ttk.Label(met_frame, text="Time: 0.0s")
        self.lbl_met_time.pack(anchor="w", padx=10, pady=(2, 10))

    def start_sim(self) -> None:
        self.reset_sim()
        self.btn_start.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, "--- Simulation Started ---\n")
        self.start_time = time.time()
        
        # Init structures
        buf_size = self.buf_size_var.get()
        tot_items = self.tot_items_var.get()
        p_count = self.p_count_var.get()
        c_count = self.c_count_var.get()
        mode = self.sync_mode_var.get()
        
        self.buffer = BoundedBuffer(buf_size, mode, self.gui_queue)
        self.sim_control = SimulationControl(tot_items)
        
        # Build Thread UI
        self.thread_labels = {}
        for i in range(p_count):
            t_id = f"Prod-{i+1}"
            self.create_thread_label(t_id)
            t = threading.Thread(target=producer_worker, args=(t_id, self.buffer, self.sim_control, self.p_delay_var.get(), self.gui_queue, self.run_event), daemon=True)
            self.threads.append(t)
            
        for i in range(c_count):
            t_id = f"Cons-{i+1}"
            self.create_thread_label(t_id)
            t = threading.Thread(target=consumer_worker, args=(t_id, self.buffer, self.sim_control, self.c_delay_var.get(), self.gui_queue, self.run_event), daemon=True)
            self.threads.append(t)
            
        self.draw_buffer([])
        self.update_graph_view([])
            
        for t in self.threads:
            t.start()
            
    def create_thread_label(self, t_id: str) -> None:
        frame = tk.Frame(self.scrollable_frame, bg="#333333", pady=5, padx=5)
        frame.pack(fill=tk.X, pady=2)
        lbl = tk.Label(frame, text=f"{t_id}: STARTING", bg="#333333", fg="white", font=("Segoe UI", 9, "bold"))
        lbl.pack(anchor="w")
        self.thread_labels[t_id] = (frame, lbl)

    def pause_sim(self) -> None:
        if self.run_event.is_set():
            self.run_event.clear()
            self.btn_pause.config(text="▶ Resume")
            self.log_text.insert(tk.END, "--- Simulation Paused ---\n")
        else:
            self.run_event.set()
            self.btn_pause.config(text="⏸ Pause")
            self.log_text.insert(tk.END, "--- Simulation Resumed ---\n")
        self.log_text.see(tk.END)

    def reset_sim(self) -> None:
        self.run_event.clear()
        
        # Allow running threads to clear out
        time.sleep(0.1)
        
        self.threads = []
        self.buffer_history = collections.deque([0]*50, maxlen=50)
        self.run_event.set()
        
        self.btn_start.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED, text="⏸ Pause")
        
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.thread_labels = {}
        
        self.canvas_buf.delete("all")
        self.canvas_graph.delete("all")
        self.log_text.delete(1.0, tk.END)
        self._update_metrics(0,0,0,0,0)
        
    def export_logs(self) -> None:
        f = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt")])
        if f:
            with open(f, 'w') as file:
                file.write(self.log_text.get(1.0, tk.END))
            messagebox.showinfo("Export Successful", f"Logs exported to {f}")

    def draw_buffer(self, items: List[Any]) -> None:
        self.canvas_buf.delete("all")
        cap = self.buf_size_var.get()
        
        c_width = self.canvas_buf.winfo_width()
        if c_width <= 1: c_width = 700 
        
        box_w = min(50, (c_width - 40) / cap if cap > 0 else 50)
        box_h = 50
        start_x = 20
        start_y = 35
        
        for i in range(cap):
            x0 = start_x + i * box_w
            x1 = x0 + box_w
            y0 = start_y
            y1 = start_y + box_h
            
            if i < len(items):
                self.canvas_buf.create_rectangle(x0, y0, x1, y1, fill="#4CAF50", outline="#252526", width=2)
                self.canvas_buf.create_text(x0 + box_w/2, y0 + box_h/2, text=str(items[i])[:5], fill="white", font=("Segoe UI", 8, "bold"))
            else:
                self.canvas_buf.create_rectangle(x0, y0, x1, y1, fill="#333333", outline="#555", width=1)
                
        # Queue count
        self.canvas_buf.create_text(c_width/2, start_y - 15, text=f"Buffer Usage: {len(items)} / {cap}", fill="#00BCD4", font=("Segoe UI", 10, "bold"))

    def update_graph_view(self, items: List[Any]) -> None:
        self.buffer_history.append(len(items))
        self.canvas_graph.delete("all")
        
        w = self.canvas_graph.winfo_width()
        h = self.canvas_graph.winfo_height()
        if w <= 1: w = 700
        if h <= 1: h = 100
        
        max_val = self.buf_size_var.get() or 1
        dx = w / len(self.buffer_history)
        
        points = []
        for i, val in enumerate(self.buffer_history):
            x = i * dx
            y = h - (val / max_val * (h - 20)) - 10
            points.append(x)
            points.append(y)
            
        if len(points) >= 4:
            self.canvas_graph.create_line(*points, fill="#FF4081", width=2, smooth=True)

    def _update_metrics(self, prod: int, cons: int, wait_times: List[float], elapsed: float) -> None:
        self.lbl_met_prod.config(text=f"Produced: {prod}")
        self.lbl_met_cons.config(text=f"Consumed: {cons}")
        
        avg_wait = sum(wait_times)/len(wait_times) if wait_times else 0
        self.lbl_met_wait.config(text=f"Avg Wait: {avg_wait:.3f}s")
        
        thru = prod / elapsed if elapsed > 0 else 0
        self.lbl_met_thru.config(text=f"Throughput: {thru:.1f} i /s")
        
        self.lbl_met_time.config(text=f"Time: {elapsed:.1f}s")
        
    def _process_gui_queue(self) -> None:
        updates_processed = 0
        while not self.gui_queue.empty() and updates_processed < 50:
            try:
                msg = self.gui_queue.get_nowait()
            except queue.Empty:
                break
                
            msg_type = msg[0]
            
            if msg_type == 'LOG':
                self.log_text.insert(tk.END, msg[1] + "\n")
                self.log_text.see(tk.END)
                
            elif msg_type == 'BUFFER':
                items = msg[1]
                self.draw_buffer(items)
                self.update_graph_view(items)
                
            elif msg_type == 'STATE':
                t_id, state = msg[1], msg[2]
                if t_id in self.thread_labels:
                    f, l = self.thread_labels[t_id]
                    colors = {"RUNNING": ("#4CAF50","black"), "WAITING": ("#FFEB3B","black"), 
                              "BLOCKED": ("#F44336","white"), "COMPLETED": ("#9E9E9E","black")}
                    bg, fg = colors.get(state, ("#333333", "white"))
                    f.config(bg=bg)
                    l.config(text=f"{t_id}: {state}", bg=bg, fg=fg)
                    
            elif msg_type == 'CHECK_DONE':
                # Check if all threads completed
                all_done = True
                for t_id, (f, l) in self.thread_labels.items():
                    if "COMPLETED" not in l.cget("text"):
                        all_done = False
                        break
                if all_done:
                    self.btn_start.config(state=tk.NORMAL)
                    self.btn_pause.config(state=tk.DISABLED)
                    self.log_text.insert(tk.END, "--- Simulation Completed! ---\n")
                    self.log_text.see(tk.END)

            updates_processed += 1
            
        if self.start_time and self.buffer and self.run_event.is_set():
            elapsed = time.time() - self.start_time
            self._update_metrics(self.buffer.items_produced, self.buffer.items_consumed, 
                                 self.buffer.wait_times, elapsed)
            
        self.after(50, self._process_gui_queue)
