import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import threading
import queue
from PIL import Image, ImageTk
from ultralytics import YOLO

import config
from database import Database
from zones import ZoneManager
from rule_engine import RuleEngine
from qwen import QwenVerifier
from alerts import AlertSystem

# --- Industrial HMI Theme Colors ---
BG_SIDEBAR = "#090909"      # Deep machine black
BG_CONTENT = "#121212"      # Dark control panel
BG_CARD = "#1E1E1E"         # Module background
TEXT_MAIN = "#E0E0E0"       # High contrast white
TEXT_DIM = "#757575"        # Dimmed technical text
ACCENT = "#00FF41"          # Phosphor/Surveillance Green
ACCENT_HOVER = "#00B32D"    # Darker Green
ACCENT_TEXT = "#000000"     # Black text for warning labels/buttons
DANGER = "#FF0033"          # Alarm Red
WARNING = "#FF9900"         # Warning Orange
SUCCESS = "#00FF41"         # Safe Green

# --- Industrial Typography ---
FONT_MAIN = ("Arial", 11, "bold")
FONT_TITLE = ("Arial", 16, "bold")
FONT_BTN = ("Arial", 11, "bold")
FONT_MONO = ("Courier", 11) # Terminal/Log style

class OneEyeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EYE")
        self.root.geometry("1100x750")
        self.root.configure(bg=BG_CONTENT)
        
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self._configure_ttk_styles()

        # Core Components
        self.db = Database()
        self.zone_mgr = ZoneManager()
        self.rule_engine = RuleEngine()
        self.vlm = QwenVerifier()
        self.alerts = AlertSystem()
        
        try:
            self.yolo = YOLO(config.YOLO_MODEL)
        except Exception as e:
            messagebox.showerror("SYSTEM ERROR", f"Failed to load YOLO model: {e}")
            self.root.destroy()
            return

        # Threading Queues
        self.frame_queue = queue.Queue(maxsize=2)
        self.vlm_queue = queue.Queue()

        # State
        self.running = True
        self.latest_alert = "SYSTEM NOMINAL. NO VIOLATIONS."
        self.latest_severity = "ADVISORY"
        self.temp_zone_coords = []
        self.current_frame = None

        self.setup_ui()
        self.start_threads()
        self.update_ui_loop()

    def _configure_ttk_styles(self):
        # Combobox
        self.style.configure("TCombobox", fieldbackground=BG_CARD, background=BG_CARD, foreground=TEXT_MAIN, borderwidth=1, bordercolor=TEXT_DIM, arrowcolor=ACCENT)
        # Treeview (Event Logs) - Monospaced for data look
        self.style.configure("Treeview", background=BG_CARD, foreground=TEXT_MAIN, fieldbackground=BG_CARD, borderwidth=0, font=FONT_MONO, rowheight=30)
        self.style.map('Treeview', background=[('selected', ACCENT)], foreground=[('selected', ACCENT_TEXT)])
        self.style.configure("Treeview.Heading", background=BG_SIDEBAR, foreground=ACCENT, font=FONT_BTN, borderwidth=1, bordercolor=BG_CONTENT)

    def setup_ui(self):
        # --- Left Sidebar (Control Panel) ---
        self.sidebar = tk.Frame(self.root, bg=BG_SIDEBAR, width=240, highlightbackground=ACCENT, highlightthickness=1)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)

        # Title
        tk.Label(self.sidebar, text="[ EYE ]", bg=BG_SIDEBAR, fg=ACCENT, font=("Arial", 22, "bold"), justify="left").pack(pady=30, anchor="w", padx=20)

        # Navigation Buttons
        self.nav_buttons = {}
        self.create_nav_button("LIVE SURVEILLANCE", self._show_monitor)
        self.create_nav_button("RULE CONFIG", self._show_rules)
        self.create_nav_button("ZONE MAPPING", self._show_zones)
        self.create_nav_button("EVENT LOGS", self._show_logs)

        # Status Indicator at bottom of sidebar
        status_frame = tk.Frame(self.sidebar, bg=BG_SIDEBAR)
        status_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=20, padx=20)
        tk.Label(status_frame, text="YOLO: ONLINE", bg=BG_SIDEBAR, fg=SUCCESS, font=FONT_MONO, anchor="w").pack(fill=tk.X)
        tk.Label(status_frame, text="QWEN: STANDBY", bg=BG_SIDEBAR, fg=WARNING, font=FONT_MONO, anchor="w").pack(fill=tk.X)

        # --- Main Content Area ---
        self.content_area = tk.Frame(self.root, bg=BG_CONTENT)
        self.content_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.content_area.grid_rowconfigure(0, weight=1)
        self.content_area.grid_columnconfigure(0, weight=1)

        self.frames = {}
        self.frames["monitor"] = tk.Frame(self.content_area, bg=BG_CONTENT)
        self.frames["rules"] = tk.Frame(self.content_area, bg=BG_CONTENT)
        self.frames["zones"] = tk.Frame(self.content_area, bg=BG_CONTENT)
        self.frames["logs"] = tk.Frame(self.content_area, bg=BG_CONTENT)

        for frame in self.frames.values():
            frame.grid(row=0, column=0, sticky="nsew")

        self._build_monitor_tab()
        self._build_rules_tab()
        self._build_zones_tab()
        self._build_logs_tab()

        self._show_monitor()

    def create_nav_button(self, text, command):
        btn = tk.Button(
            self.sidebar, text=f"> {text}", bg=BG_SIDEBAR, fg=TEXT_DIM,
            font=FONT_BTN, relief="flat", activebackground=ACCENT, activeforeground=ACCENT_TEXT,
            anchor="w", padx=20, cursor="hand2", command=lambda t=text, c=command: self._handle_nav(t, c)
        )
        btn.pack(fill=tk.X, pady=5)
        
        btn.bind("<Enter>", lambda e, b=btn: self._on_hover(b, True))
        btn.bind("<Leave>", lambda e, b=btn: self._on_hover(b, False))
        self.nav_buttons[text] = btn

    def _on_hover(self, btn, hovering):
        if btn["bg"] != ACCENT:
            btn.configure(fg=TEXT_MAIN if hovering else TEXT_DIM)

    def _handle_nav(self, text, command):
        for name, btn in self.nav_buttons.items():
            btn.configure(bg=BG_SIDEBAR, fg=TEXT_DIM)
        self.nav_buttons[text].configure(bg=ACCENT, fg=ACCENT_TEXT)
        command()

    # --- Frame Switching ---
    def _show_monitor(self): self.frames["monitor"].tkraise()
    def _show_rules(self): self.frames["rules"].tkraise()
    def _show_zones(self): self.frames["zones"].tkraise()
    def _show_logs(self): 
        self.refresh_logs()
        self.frames["logs"].tkraise()

    # --- UI Builders ---
    def _create_header(self, parent, title):
        header_frame = tk.Frame(parent, bg=BG_CONTENT)
        header_frame.pack(fill=tk.X, padx=30, pady=(30, 10))
        tk.Label(header_frame, text=title, bg=BG_CONTENT, fg=TEXT_MAIN, font=FONT_TITLE).pack(side=tk.LEFT)
        tk.Frame(header_frame, bg=ACCENT, height=3).pack(side=tk.BOTTOM, fill=tk.X, pady=(5,0))

    def _create_styled_button(self, parent, text, command, bg_color=ACCENT, hover_color=ACCENT_HOVER, fg_color=ACCENT_TEXT):
        btn = tk.Button(parent, text=text, bg=bg_color, fg=fg_color, font=FONT_BTN, relief="flat", cursor="hand2", command=command, padx=20, pady=8)
        btn.bind("<Enter>", lambda e: btn.configure(bg=hover_color))
        btn.bind("<Leave>", lambda e: btn.configure(bg=bg_color))
        return btn

    def _build_monitor_tab(self):
        f = self.frames["monitor"]
        self._create_header(f, "LIVE SURVEILLANCE FEED")
        
        # Alert Banner (Top)
        self.lbl_alert_banner = tk.Frame(f, bg=SUCCESS, pady=15)
        self.lbl_alert_banner.pack(fill=tk.X, padx=30, pady=10)
        self.lbl_alert_text = tk.Label(self.lbl_alert_banner, text=self.latest_alert, bg=SUCCESS, fg=ACCENT_TEXT, font=FONT_TITLE)
        self.lbl_alert_text.pack()
        
        # Video Container
        vid_frame = tk.Frame(f, bg=BG_CARD, padx=10, pady=10, highlightbackground=TEXT_DIM, highlightthickness=1)
        vid_frame.pack(pady=10)
        self.lbl_video = tk.Label(vid_frame, bg="black", width=640, height=480)
        self.lbl_video.pack()

    def _build_rules_tab(self):
        f = self.frames["rules"]
        self._create_header(f, "SAFETY RULE CONFIGURATION")

        form_frame = tk.Frame(f, bg=BG_CARD, padx=20, pady=20, highlightbackground=TEXT_DIM, highlightthickness=1)
        form_frame.pack(fill=tk.X, padx=30, pady=10)

        # Form Inputs
        tk.Label(form_frame, text="RULE IDENTIFIER", bg=BG_CARD, fg=TEXT_DIM, font=FONT_MAIN).grid(row=0, column=0, sticky="w", pady=5)
        self.ent_rule_name = tk.Entry(form_frame, font=FONT_MONO, bg=BG_CONTENT, fg=TEXT_MAIN, relief="flat", insertbackground=TEXT_MAIN, width=25)
        self.ent_rule_name.grid(row=1, column=0, padx=(0, 20), ipady=5)

        tk.Label(form_frame, text="TARGET OBJECT", bg=BG_CARD, fg=TEXT_DIM, font=FONT_MAIN).grid(row=0, column=1, sticky="w", pady=5)
        self.ent_rule_obj = tk.Entry(form_frame, font=FONT_MONO, bg=BG_CONTENT, fg=TEXT_MAIN, relief="flat", insertbackground=TEXT_MAIN, width=25)
        self.ent_rule_obj.insert(0, "person")
        self.ent_rule_obj.grid(row=1, column=1, padx=(0, 20), ipady=5)

        tk.Label(form_frame, text="TARGET ZONE", bg=BG_CARD, fg=TEXT_DIM, font=FONT_MAIN).grid(row=2, column=0, sticky="w", pady=(15,5))
        self.cb_zones = ttk.Combobox(form_frame, values=list(self.zone_mgr.get_zones().keys()), font=FONT_MONO, state="readonly", width=23)
        self.cb_zones.grid(row=3, column=0, padx=(0, 20), ipady=5)

        tk.Label(form_frame, text="SEVERITY LEVEL", bg=BG_CARD, fg=TEXT_DIM, font=FONT_MAIN).grid(row=2, column=1, sticky="w", pady=(15,5))
        self.cb_sev = ttk.Combobox(form_frame, values=["ADVISORY", "HIGH_RISK", "CRITICAL"], font=FONT_MONO, state="readonly", width=23)
        self.cb_sev.current(1)
        self.cb_sev.grid(row=3, column=1, padx=(0, 20), ipady=5)

        self._create_styled_button(form_frame, "DEPLOY RULE", self.add_rule).grid(row=3, column=2, padx=10, sticky="s")

        # Rules List
        tk.Label(f, text="ACTIVE MODULES", bg=BG_CONTENT, fg=ACCENT, font=FONT_TITLE).pack(anchor="w", padx=30, pady=(20, 10))
        self.list_rules = tk.Listbox(f, font=FONT_MONO, bg=BG_CARD, fg=TEXT_MAIN, relief="flat", selectbackground=ACCENT, selectforeground=ACCENT_TEXT, borderwidth=1, highlightthickness=0)
        self.list_rules.pack(fill=tk.BOTH, expand=True, padx=30, pady=(0,10))
        self._create_styled_button(f, "TERMINATE SELECTED", self.delete_rule, bg_color=DANGER, hover_color="#B71C1C", fg_color=TEXT_MAIN).pack(anchor="e", padx=30, pady=10)
        self.refresh_rules_list()

    def _build_zones_tab(self):
        f = self.frames["zones"]
        self._create_header(f, "RESTRICTED ZONE MAPPING")

        ctrl_frame = tk.Frame(f, bg=BG_CONTENT)
        ctrl_frame.pack(fill=tk.X, padx=30)
        
        self._create_styled_button(ctrl_frame, "[  CAPTURE SENSOR FRAME  ]", self.capture_zone_frame).pack(side="left", pady=10)
        
        tk.Label(ctrl_frame, text="ZONE ID:", bg=BG_CONTENT, fg=TEXT_DIM, font=FONT_MAIN).pack(side="left", padx=(30,10))
        self.ent_zone_name = tk.Entry(ctrl_frame, font=FONT_MONO, bg=BG_CARD, fg=TEXT_MAIN, relief="flat", insertbackground=TEXT_MAIN)
        self.ent_zone_name.pack(side="left", ipady=5)
        
        self._create_styled_button(ctrl_frame, "COMMIT ZONE", self.save_zone).pack(side="left", padx=15)

        # Canvas for drawing
        canvas_container = tk.Frame(f, bg=BG_CARD, padx=10, pady=10, highlightbackground=TEXT_DIM, highlightthickness=1)
        canvas_container.pack(pady=10)
        self.canvas_zone = tk.Canvas(canvas_container, width=640, height=480, bg="black", highlightthickness=0)
        self.canvas_zone.pack()
        self.canvas_zone.bind("<ButtonPress-1>", self.on_zone_click)
        self.canvas_zone.bind("<B1-Motion>", self.on_zone_drag)

        # Zones list below
        bottom_frame = tk.Frame(f, bg=BG_CONTENT)
        bottom_frame.pack(fill=tk.X, padx=30, pady=10)
        
        self.list_zones = tk.Listbox(bottom_frame, font=FONT_MONO, bg=BG_CARD, fg=TEXT_MAIN, relief="flat", height=4, selectbackground=ACCENT, selectforeground=ACCENT_TEXT, borderwidth=1, highlightthickness=0)
        self.list_zones.pack(side="left", fill=tk.BOTH, expand=True, padx=(0,15))
        self._create_styled_button(bottom_frame, "PURGE ZONE", self.delete_zone, bg_color=DANGER, hover_color="#B71C1C", fg_color=TEXT_MAIN).pack(side="right")
        self.refresh_zones_list()

    def _build_logs_tab(self):
        f = self.frames["logs"]
        self._create_header(f, "SYSTEM EVENT LOGS")

        cols = ('ID', 'TIMESTAMP', 'RULE', 'SEVERITY', 'OBJECT', 'ZONE', 'VLM VERDICT')
        self.tree_logs = ttk.Treeview(f, columns=cols, show='headings')
        
        widths = [50, 160, 150, 100, 80, 100, 300]
        for i, c in enumerate(cols):
            self.tree_logs.heading(c, text=c)
            self.tree_logs.column(c, width=widths[i], anchor="w")
            
        self.tree_logs.pack(fill='both', expand=True, padx=30, pady=(0, 15))
        self._create_styled_button(f, "POLL LATEST", self.refresh_logs).pack(anchor="e", padx=30, pady=10)

    # --- Threading & Logic (Unchanged core functionality) ---
    def start_threads(self):
        threading.Thread(target=self.camera_yolo_loop, daemon=True).start()
        threading.Thread(target=self.vlm_worker, daemon=True).start()

    def camera_yolo_loop(self):
        cap = cv2.VideoCapture(config.CAMERA_INDEX)
        while self.running:
            ret, frame = cap.read()
            if not ret: continue

            frame = cv2.resize(frame, (640, 480))
            self.current_frame = frame.copy()

            results = self.yolo(frame, stream=False, verbose=False)[0]
            detections = []
            
            for box in results.boxes:
                conf = float(box.conf[0])
                if conf < config.CONFIDENCE_THRESHOLD: continue
                label = self.yolo.names[int(box.cls[0])]
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                detections.append({"label": label, "conf": conf, "box": (x1, y1, x2, y2)})
                
                # Draw sharp industrial boxes
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 153, 255), 2)
                cv2.putText(frame, f"[{label.upper()}]", (x1, y1-8), cv2.FONT_HERSHEY_PLAIN, 1.2, (0, 153, 255), 2)

            zones = self.zone_mgr.get_zones()
            for z_name, z in zones.items():
                # Draw Zones in Danger Red
                cv2.rectangle(frame, (z["x1"], z["y1"]), (z["x2"], z["y2"]), (0, 0, 255), 2)
                cv2.putText(frame, f"// {z_name.upper()}", (z["x1"], z["y1"]-8), cv2.FONT_HERSHEY_PLAIN, 1.2, (0,0,255), 2)

            triggered_rules = self.rule_engine.check_violations(detections, zones, config.COOLDOWN_SECONDS)
            for rule in triggered_rules:
                self.vlm_queue.put((frame.copy(), rule))

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            if not self.frame_queue.full():
                self.frame_queue.put(Image.fromarray(rgb_frame))
        cap.release()

    def vlm_worker(self):
        while self.running:
            try:
                frame, rule = self.vlm_queue.get(timeout=1)
                result = self.vlm.verify_violation(frame, rule)
                
                if result.get("violation") is True:
                    sev = result.get("severity", rule["severity"])
                    msg = result.get("message", "Violation detected.")
                    
                    self.db.log_violation(rule["name"], sev, rule["object"], rule["zone"], result.get("reason", ""), msg)
                    self.alerts.trigger_alert(sev, msg)
                    
                    self.latest_alert = f"[{sev}] :: {msg.upper()}"
                    self.root.after(0, self._update_alert_ui, sev)
            except queue.Empty:
                continue

    def update_ui_loop(self):
        try:
            img = self.frame_queue.get_nowait()
            imgtk = ImageTk.PhotoImage(image=img)
            self.lbl_video.imgtk = imgtk
            self.lbl_video.configure(image=imgtk)
        except queue.Empty:
            pass
        self.root.after(30, self.update_ui_loop)

    def _update_alert_ui(self, severity):
        self.lbl_alert_text.config(text=self.latest_alert)
        if severity == "CRITICAL":
            self.lbl_alert_banner.config(bg=DANGER)
            self.lbl_alert_text.config(bg=DANGER, fg=TEXT_MAIN)
        elif severity == "HIGH_RISK":
            self.lbl_alert_banner.config(bg=WARNING)
            self.lbl_alert_text.config(bg=WARNING, fg=ACCENT_TEXT)
        else:
            self.lbl_alert_banner.config(bg=ACCENT)
            self.lbl_alert_text.config(bg=ACCENT, fg=ACCENT_TEXT)
            
        self.refresh_logs()
        self.root.after(5000, self._reset_alert_ui)

    def _reset_alert_ui(self):
        self.lbl_alert_banner.config(bg=SUCCESS)
        self.lbl_alert_text.config(text="SYSTEM NOMINAL. NO VIOLATIONS.", bg=SUCCESS, fg=ACCENT_TEXT)

    # --- Data Management wrappers ---
    def add_rule(self):
        name = self.ent_rule_name.get()
        if name and self.cb_zones.get():
            self.rule_engine.add_rule(name, self.ent_rule_obj.get(), self.cb_zones.get(), self.cb_sev.get())
            self.ent_rule_name.delete(0, tk.END)
            self.refresh_rules_list()

    def delete_rule(self):
        sel = self.list_rules.curselection()
        if sel:
            self.rule_engine.delete_rule(sel[0])
            self.refresh_rules_list()

    def refresh_rules_list(self):
        self.list_rules.delete(0, tk.END)
        for r in self.rule_engine.rules:
            self.list_rules.insert(tk.END, f" {r['name'].upper():<20} | TGT: {r['object'].upper():<10} | ZN: {r['zone'].upper():<10} | LVL: {r['severity']}")

    def capture_zone_frame(self):
        if self.current_frame is not None:
            rgb = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
            self.zone_img = ImageTk.PhotoImage(image=Image.fromarray(rgb))
            self.canvas_zone.create_image(0, 0, anchor=tk.NW, image=self.zone_img)

    def on_zone_click(self, event):
        self.temp_zone_coords = [event.x, event.y, event.x, event.y]
        self.rect_id = self.canvas_zone.create_rectangle(event.x, event.y, event.x, event.y, outline=DANGER, width=2, dash=(4, 4))

    def on_zone_drag(self, event):
        self.temp_zone_coords[2], self.temp_zone_coords[3] = event.x, event.y
        self.canvas_zone.coords(self.rect_id, *self.temp_zone_coords)

    def save_zone(self):
        name = self.ent_zone_name.get()
        if name and len(self.temp_zone_coords) == 4:
            x1, y1, x2, y2 = self.temp_zone_coords
            rx1, ry1, rx2, ry2 = min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)
            self.zone_mgr.add_zone(name, rx1, ry1, rx2, ry2)
            self.ent_zone_name.delete(0, tk.END)
            self.refresh_zones_list()
            self.cb_zones['values'] = list(self.zone_mgr.get_zones().keys())
            messagebox.showinfo("SYS-MSG", f"Zone '{name.upper()}' committed to memory.")

    def delete_zone(self):
        sel = self.list_zones.curselection()
        if sel:
            name = self.list_zones.get(sel[0]).split(" ")[0].strip()
            self.zone_mgr.delete_zone(name)
            self.refresh_zones_list()
            self.cb_zones['values'] = list(self.zone_mgr.get_zones().keys())

    def refresh_zones_list(self):
        self.list_zones.delete(0, tk.END)
        for k, v in self.zone_mgr.get_zones().items():
            self.list_zones.insert(tk.END, f" {k.upper():<15} [ COORDS: {v['x1']},{v['y1']} -> {v['x2']},{v['y2']} ]")

    def refresh_logs(self):
        for item in self.tree_logs.get_children():
            self.tree_logs.delete(item)
        for row in self.db.get_recent_violations():
            self.tree_logs.insert('', 'end', values=(row[0], row[1], row[2].upper(), row[3], row[4].upper(), row[5].upper(), row[7]))

    def on_closing(self):
        self.running = False
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = OneEyeApp(root)
    # Highlight initial active nav button
    app.nav_buttons["LIVE SURVEILLANCE"].configure(bg=ACCENT, fg=ACCENT_TEXT)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()