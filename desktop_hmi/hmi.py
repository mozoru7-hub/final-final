import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

# Allows this file to run both from the project root and from desktop_hmi/ directly.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from backend.weight_device_line import WeightDeviceProductionLine
from telemetry.producer import TelemetryClient


class WeightDeviceHMI:
    def __init__(self, root):
        self.root = root
        self.root.title("Weight Device Production Line - HMI")
        self.root.geometry("1360x860")
        self.root.minsize(1180, 760)
        self.root.configure(bg="#0f172a")

        self.line = WeightDeviceProductionLine(target=20)
        self.telemetry = TelemetryClient()
        self.is_running = False
        self.worker_thread = None
        self.alarm_acknowledged = False
        self.cooling_on = False

        self.stage_boxes = {}
        self.bin_texts = {}
        self.flow_arrows = []

        self._build_ui()
        self._update_display(self.line.snapshot())

    def _card(self, parent, title, value_var, color):
        frame = tk.Frame(parent, bg="#334155", padx=10, pady=8)
        tk.Label(frame, text=title, bg="#334155", fg="#e2e8f0", font=("Consolas", 10, "bold")).pack(anchor="w")
        tk.Label(frame, textvariable=value_var, bg="#334155", fg=color, font=("Consolas", 24, "bold")).pack(anchor="center")
        return frame

    def _build_ui(self):
        tk.Label(
            self.root,
            text="WEIGHT DEVICE PRODUCTION LINE - HMI",
            fg="#22d3ee",
            bg="#0f172a",
            font=("Consolas", 24, "bold"),
        ).pack(pady=(14, 8))

        top = tk.Frame(self.root, bg="#0f172a")
        top.pack(fill="x", padx=30)

        self.produced_var = tk.StringVar(value="0")
        self.rejected_var = tk.StringVar(value="0")
        self.status_var = tk.StringVar(value="● Standby")
        self.target_var = tk.StringVar(value="Auto stop: 20 weight devices")

        self._card(top, "Completed Weight Devices", self.produced_var, "#86efac").grid(row=0, column=0, padx=8, sticky="n")
        self._card(top, "Total Rejects", self.rejected_var, "#f87171").grid(row=0, column=1, padx=8, sticky="n")

        controls = tk.Frame(top, bg="#0f172a")
        controls.grid(row=0, column=2, padx=30, sticky="n")
        tk.Button(controls, text="▶  START", width=18, height=2, bg="#22c55e", fg="#0f172a", font=("Consolas", 13, "bold"), command=self.start).pack(pady=4)
        tk.Button(controls, text="■  STOP", width=18, height=2, bg="#f43f5e", fg="#0f172a", font=("Consolas", 13, "bold"), command=self.stop).pack(pady=4)
        tk.Button(controls, text="↻  RESET", width=18, height=2, bg="#38bdf8", fg="#0f172a", font=("Consolas", 13, "bold"), command=self.reset).pack(pady=4)

        status = tk.Frame(top, bg="#0f172a")
        status.grid(row=0, column=3, padx=25, sticky="nw")
        self.status_label = tk.Label(status, textvariable=self.status_var, bg="#0f172a", fg="#86efac", font=("Consolas", 13, "bold"))
        self.status_label.pack(anchor="w", pady=(6, 18))
        tk.Label(status, textvariable=self.target_var, bg="#0f172a", fg="#22d3ee", font=("Consolas", 12, "bold")).pack(anchor="w")

        temp_frame = tk.LabelFrame(self.root, text=" SENSOR TEMPERATURE CONTROL  (PID SIMULATION) ", bg="#0f172a", fg="#e2e8f0", font=("Consolas", 11, "bold"), padx=14, pady=8)
        temp_frame.pack(fill="x", padx=30, pady=(14, 8))

        self.temp_var = tk.StringVar(value="-- °C")
        self.cooling_var = tk.StringVar(value="0%")
        self.controller_var = tk.StringVar(value="IDLE")
        self.alarm_var = tk.StringVar(value="● NORMAL")

        self._card(temp_frame, "SENSOR TEMP", self.temp_var, "#e2e8f0").grid(row=0, column=0, padx=8)
        self._card(temp_frame, "COOLING OUTPUT", self.cooling_var, "#e2e8f0").grid(row=0, column=1, padx=8)
        self._card(temp_frame, "CONTROLLER", self.controller_var, "#e2e8f0").grid(row=0, column=2, padx=8)

        manual = tk.Frame(temp_frame, bg="#0f172a")
        manual.grid(row=0, column=3, padx=30, sticky="w")
        tk.Label(manual, text="MANUAL CONTROL", bg="#0f172a", fg="#e2e8f0", font=("Consolas", 10, "bold")).pack(anchor="w")
        self.cooling_btn = tk.Button(manual, text="●  COOLING ON", bg="#22c55e", fg="#0f172a", width=16, command=self.toggle_cooling, font=("Consolas", 11, "bold"))
        self.cooling_btn.pack(pady=6)

        alarm_bar = tk.Frame(self.root, bg="#334155", height=36)
        alarm_bar.pack(fill="x", padx=30, pady=(0, 10))
        self.alarm_label = tk.Label(alarm_bar, textvariable=self.alarm_var, bg="#334155", fg="#86efac", font=("Consolas", 12, "bold"))
        self.alarm_label.pack(side="left", padx=12)
        tk.Button(alarm_bar, text="RESET ALARM", bg="#fde047", fg="#0f172a", command=self.reset_alarm, font=("Consolas", 10, "bold")).pack(side="right", padx=12, pady=4)

        body = tk.Frame(self.root, bg="#0f172a")
        body.pack(fill="both", expand=True, padx=30, pady=4)

        left = tk.Frame(body, bg="#0f172a")
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(body, bg="#0f172a", width=365)
        right.pack(side="right", fill="y", padx=(18, 0))

        tk.Label(left, text="PRODUCTION PIPELINE", fg="#e2e8f0", bg="#0f172a", font=("Consolas", 12, "bold")).pack(anchor="w")
        self.canvas = tk.Canvas(left, width=930, height=420, bg="#1e293b", highlightthickness=0)
        self.canvas.pack(fill="both", expand=False, pady=5)
        self._draw_pipeline()

        tk.Label(right, text="REJECTION LOG", fg="#e2e8f0", bg="#0f172a", font=("Consolas", 12, "bold")).pack(anchor="w")
        self.error_box = tk.Text(right, height=17, width=43, bg="#020617", fg="#fca5a5", insertbackground="white", font=("Consolas", 9), relief="flat")
        self.error_box.pack(fill="x", pady=5)

        tk.Label(right, text="COMPONENT BINS", fg="#e2e8f0", bg="#0f172a", font=("Consolas", 12, "bold")).pack(anchor="w", pady=(12, 2))
        self.bin_var = tk.StringVar(value="")
        tk.Label(right, textvariable=self.bin_var, fg="#bfdbfe", bg="#0f172a", font=("Consolas", 11), justify="left").pack(anchor="w")

    def _draw_box(self, key, x, y, text, w=105, h=44):
        rect = self.canvas.create_rectangle(x, y, x + w, y + h, fill="#1e293b", outline="#cbd5e1", width=2)
        label = self.canvas.create_text(x + w / 2, y + h / 2, text=text, fill="#e2e8f0", font=("Consolas", 9, "bold"), justify="center")
        self.stage_boxes[key] = (rect, label)
        return rect

    def _arrow(self, x1, y1, x2, y2):
        self.flow_arrows.append(self.canvas.create_line(x1, y1, x2, y2, fill="#cbd5e1", width=2, arrow=tk.LAST))

    def _draw_pipeline(self):
        rows = [
            ("platform", "MAKE\nPLATFORM", "QC\nPLATFORM", "BIN\nPLATFORM"),
            ("load_cell", "MAKE\nLOAD CELL", "QC\nLOAD CELL", "BIN\nLOAD CELL"),
            ("amplifier", "MAKE\nAMP", "QC\nAMP", "BIN\nAMP"),
            ("controller", "MAKE\nCONTROL", "QC\nCONTROL", "BIN\nCONTROL"),
            ("display", "MAKE\nDISPLAY", "QC\nDISPLAY", "BIN\nDISPLAY"),
            ("enclosure", "MAKE\nENCLOSE", "QC\nENCLOSE", "BIN\nENCLOSE"),
        ]
        y0, row_gap = 18, 56
        make_x, qc_x, bin_x = 28, 162, 296
        for i, (name, make, qc, bin_label) in enumerate(rows):
            y = y0 + i * row_gap
            title = name.replace("_", " ").title()
            self._draw_box(f"Make {title}", make_x, y, make)
            self._draw_box(f"QC {title}", qc_x, y, qc)
            self._draw_box(f"{title} Bin", bin_x, y, bin_label)
            self._arrow(make_x + 105, y + 22, qc_x, y + 22)
            self._arrow(qc_x + 105, y + 22, bin_x, y + 22)
            self.bin_texts[name] = self.canvas.create_text(bin_x + 124, y + 22, text="0", fill="#22d3ee", font=("Consolas", 10, "bold"))
            self._arrow(bin_x + 105, y + 22, 474, 190)

        self._draw_box("Assembly", 500, 165, "DEVICE\nASSEMBLY", w=120, h=56)
        self._draw_box("Calibration", 640, 165, "CALIBRATE", w=110, h=56)
        self._draw_box("Final QC", 770, 165, "FINAL\nQC", w=110, h=56)
        self._draw_box("Packaging", 770, 260, "PACK", w=90, h=56)
        self._draw_box("Shipping", 770, 350, "SHIP", w=90, h=56)
        self._arrow(620, 193, 640, 193)
        self._arrow(750, 193, 770, 193)
        self._arrow(825, 221, 825, 260)
        self._arrow(815, 316, 815, 350)

    def start(self):
        if self.is_running:
            return
        self.is_running = True
        self.line.running = True
        self.worker_thread = threading.Thread(target=self._run_loop, daemon=True)
        self.worker_thread.start()

    def stop(self):
        self.is_running = False
        self.line.stop()
        self._update_display(self.line.snapshot())

    def reset(self):
        self.is_running = False
        self.line.reset()
        self.alarm_acknowledged = False
        self._update_display(self.line.snapshot())

    def reset_alarm(self):
        self.alarm_acknowledged = True
        self.line.last_error = ""
        self._update_display(self.line.snapshot())

    def toggle_cooling(self):
        self.cooling_on = not self.cooling_on
        self.cooling_btn.config(
            text="●  COOLING ON" if self.cooling_on else "○  COOLING OFF",
            bg="#22c55e" if self.cooling_on else "#64748b",
        )

    def _run_loop(self):
        while self.is_running:
            snapshot = self.line.tick()
            self.telemetry.write_snapshot(snapshot)
            self.root.after(0, self._update_display, snapshot)
            if snapshot["state"] in ("Faulted", "Target reached"):
                self.is_running = False
                break
            time.sleep(0.42)

    def _set_box_state(self, key, state="neutral"):
        if key not in self.stage_boxes:
            return
        rect, label = self.stage_boxes[key]
        styles = {
            "neutral": ("#1e293b", "#cbd5e1", "#e2e8f0"),
            "active": ("#22c55e", "#bbf7d0", "#0f172a"),
            "success": ("#14532d", "#22c55e", "#dcfce7"),
            "bad": ("#7f1d1d", "#ef4444", "#fee2e2"),
        }
        fill, outline, fg = styles[state]
        self.canvas.itemconfig(rect, fill=fill, outline=outline, width=3 if state != "neutral" else 2)
        self.canvas.itemconfig(label, fill=fg)

    def _update_pipeline_colors(self, snapshot, bad_now):
        current = snapshot["current_step"]
        for key in self.stage_boxes:
            self._set_box_state(key, "neutral")

        for step in snapshot["steps"]:
            if step == current:
                break
            self._set_box_state(step, "success")
        if current in self.stage_boxes:
            self._set_box_state(current, "bad" if bad_now else "active")

        if snapshot["state"] == "Faulted":
            for key in self.stage_boxes:
                if key == current or current == "Safety stop":
                    self._set_box_state(key, "bad")

        for name, text_id in self.bin_texts.items():
            count = snapshot["bins"].get(name, 0)
            self.canvas.itemconfig(text_id, text=str(count), fill="#22d3ee" if count > 0 else "#f87171")

    def _update_display(self, snapshot):
        total_rejected = snapshot["total_rejected"]
        last_error = snapshot.get("last_error", "")
        has_alarm = bool(last_error) and not self.alarm_acknowledged
        temp = float(snapshot["sensor_temperature"])
        temp_alarm = temp >= float(snapshot.get("safe_sensor_temp_limit", 42.0))
        bad_now = has_alarm or temp_alarm or snapshot["state"] == "Faulted"

        self.produced_var.set(str(snapshot["parts_produced"]))
        self.rejected_var.set(str(total_rejected))
        self.temp_var.set(f"{temp:.1f} °C")

        if self.cooling_on or temp > 34:
            cooling = min(100, max(10, int((temp - 33) * 25)))
            self.cooling_var.set(f"{cooling}%")
            self.controller_var.set("COOLING")
        else:
            self.cooling_var.set("0%")
            self.controller_var.set("IDLE")

        if snapshot["state"] == "Productive":
            self.status_var.set("● Productive")
            self.status_label.config(fg="#86efac")
        elif snapshot["state"] == "Faulted":
            self.status_var.set("● Faulted")
            self.status_label.config(fg="#f87171")
        else:
            self.status_var.set(f"● {snapshot['state']}")
            self.status_label.config(fg="#e2e8f0")

        if bad_now:
            msg = last_error or "Sensor temperature too high"
            self.alarm_var.set(f"■ MACHINE / SENSOR: ALARM - {msg}")
            self.alarm_label.config(fg="#f87171")
        else:
            self.alarm_var.set("● NORMAL - SUCCESSFUL PRODUCTION")
            self.alarm_label.config(fg="#86efac")
            self.alarm_acknowledged = False

        self._update_pipeline_colors(snapshot, bad_now)

        self.error_box.delete("1.0", tk.END)
        if not snapshot["reject_events"]:
            self.error_box.insert(tk.END, "No rejects yet. Successful parts light green. Bad/faulted parts light red.\n")
        else:
            self.error_box.insert(tk.END, f"{'ITEM':<18} | {'STATION':<14} | REASON\n")
            self.error_box.insert(tk.END, "-" * 72 + "\n")
            for event in reversed(snapshot["reject_events"]):
                self.error_box.insert(tk.END, f"{event['item'][:18]:<18} | {event['station'][:14]:<14} | {event['reason']}\n")

        self.bin_var.set("\n".join(f"{name.replace('_', ' ').title():<12}: {count}" for name, count in snapshot["bins"].items()))


def main():
    root = tk.Tk()
    WeightDeviceHMI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
