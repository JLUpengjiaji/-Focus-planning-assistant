import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import json
import os
from datetime import datetime, date, timedelta
from threading import Thread
import time

class FocusPlannerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("专注计划助手")
        self.root.geometry("1200x800")
        self.root.resizable(True, True)
        
        self.data_dir = os.path.join(os.path.dirname(__file__), "data")
        self.tasks_file = os.path.join(self.data_dir, "tasks.json")
        self.settings_file = os.path.join(self.data_dir, "settings.json")
        self.stats_file = os.path.join(self.data_dir, "stats.json")
        self.timer_file = os.path.join(self.data_dir, "timer_state.json")
        
        self.ensure_data_dir()
        
        self.tasks = []
        self.settings = {
            "focus_duration": 25,
            "short_break_duration": 5,
            "long_break_duration": 15,
            "sessions_before_long_break": 4
        }
        self.stats = {
            "date": str(date.today()),
            "focus_sessions": 0,
            "total_focus_minutes": 0,
            "completed_tasks_today": 0,
            "total_tasks_today": 0
        }
        
        self.current_mode = "focus"
        self.timer_running = False
        self.timer_paused = False
        self.current_seconds = self.settings["focus_duration"] * 60
        self.original_seconds = self.current_seconds
        self.timer_thread = None
        self.sessions_completed = 0
        self.timer_was_paused = False
        
        self.load_data()
        
        self.selected_task_id = None
        self.editing_task = None
        
        self.setup_ui()
        
        if self.timer_was_paused:
            self.mode_var.set(self.current_mode)
            self.start_btn.config(state=tk.NORMAL)
            self.pause_btn.config(state=tk.NORMAL, text="继续")
        else:
            self.mode_var.set(self.current_mode)
        
        self.update_timer_display()
        self.refresh_task_list()
        self.update_stats_display()
        self.session_info.config(text=f"已完成专注: {self.sessions_completed}/{self.settings['sessions_before_long_break']}")
        
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
    
    def ensure_data_dir(self):
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
    
    def load_data(self):
        if os.path.exists(self.tasks_file):
            try:
                with open(self.tasks_file, "r", encoding="utf-8") as f:
                    self.tasks = json.load(f)
            except:
                self.tasks = []
        
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    self.settings.update(json.load(f))
            except:
                pass
        
        if os.path.exists(self.stats_file):
            try:
                with open(self.stats_file, "r", encoding="utf-8") as f:
                    saved_stats = json.load(f)
                    if saved_stats.get("date") == str(date.today()):
                        self.stats = saved_stats
                    else:
                        self.stats["date"] = str(date.today())
                        self.stats["focus_sessions"] = 0
                        self.stats["total_focus_minutes"] = 0
                        self.stats["completed_tasks_today"] = 0
                        self.stats["total_tasks_today"] = 0
            except:
                pass
        
        if os.path.exists(self.timer_file):
            try:
                with open(self.timer_file, "r", encoding="utf-8") as f:
                    timer_state = json.load(f)
                    
                    saved_date = timer_state.get("date")
                    if saved_date == str(date.today()):
                        self.current_mode = timer_state.get("current_mode", "focus")
                        self.current_seconds = timer_state.get("current_seconds", self.settings["focus_duration"] * 60)
                        self.original_seconds = timer_state.get("original_seconds", self.current_seconds)
                        self.sessions_completed = timer_state.get("sessions_completed", 0)
                        
                        was_running = timer_state.get("timer_running", False)
                        was_paused = timer_state.get("timer_paused", False)
                        
                        if was_running or was_paused:
                            self.timer_was_paused = True
                            self.timer_paused = True
                            self.timer_running = False
            except:
                pass
    
    def save_data(self):
        self.ensure_data_dir()
        
        with open(self.tasks_file, "w", encoding="utf-8") as f:
            json.dump(self.tasks, f, ensure_ascii=False, indent=2)
        
        with open(self.settings_file, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, ensure_ascii=False, indent=2)
        
        with open(self.stats_file, "w", encoding="utf-8") as f:
            json.dump(self.stats, f, ensure_ascii=False, indent=2)
        
        timer_state = {
            "date": str(date.today()),
            "current_mode": self.current_mode,
            "current_seconds": self.current_seconds,
            "original_seconds": self.original_seconds,
            "sessions_completed": self.sessions_completed,
            "timer_running": self.timer_running,
            "timer_paused": self.timer_paused
        }
        
        with open(self.timer_file, "w", encoding="utf-8") as f:
            json.dump(timer_state, f, ensure_ascii=False, indent=2)
    
    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=3)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(0, weight=1)
        
        left_frame = ttk.Frame(main_frame)
        left_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        left_frame.columnconfigure(0, weight=1)
        left_frame.rowconfigure(0, weight=1)
        
        self.create_task_section(left_frame)
        
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        right_frame.columnconfigure(0, weight=1)
        
        timer_frame = ttk.LabelFrame(right_frame, text="计时器", padding="10")
        timer_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        timer_frame.columnconfigure(0, weight=1)
        self.create_timer_section(timer_frame)
        
        stats_frame = ttk.LabelFrame(right_frame, text="今日统计", padding="10")
        stats_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        stats_frame.columnconfigure(0, weight=1)
        self.create_stats_section(stats_frame)
        
        settings_frame = ttk.LabelFrame(right_frame, text="时间设置（分钟）", padding="10")
        settings_frame.grid(row=2, column=0, sticky=(tk.W, tk.E))
        settings_frame.columnconfigure(0, weight=1)
        self.create_settings_section(settings_frame)
    
    def create_task_section(self, parent):
        task_frame = ttk.LabelFrame(parent, text="任务管理", padding="10")
        task_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        task_frame.columnconfigure(0, weight=1)
        task_frame.rowconfigure(1, weight=1)
        
        input_frame = ttk.Frame(task_frame)
        input_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        input_frame.columnconfigure(1, weight=1)
        
        ttk.Label(input_frame, text="任务名称:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.task_name_var = tk.StringVar()
        self.task_name_entry = ttk.Entry(input_frame, textvariable=self.task_name_var)
        self.task_name_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=2)
        
        ttk.Label(input_frame, text="优先级:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=2)
        priority_frame = ttk.Frame(input_frame)
        priority_frame.grid(row=1, column=1, sticky=tk.W, pady=2)
        self.priority_var = tk.StringVar(value="中")
        ttk.Radiobutton(priority_frame, text="高", variable=self.priority_var, value="高").pack(side=tk.LEFT, padx=2)
        ttk.Radiobutton(priority_frame, text="中", variable=self.priority_var, value="中").pack(side=tk.LEFT, padx=2)
        ttk.Radiobutton(priority_frame, text="低", variable=self.priority_var, value="低").pack(side=tk.LEFT, padx=2)
        
        ttk.Label(input_frame, text="备注:").grid(row=2, column=0, sticky=tk.NW, padx=(0, 5), pady=2)
        self.task_note_text = scrolledtext.ScrolledText(input_frame, width=40, height=3, wrap=tk.WORD)
        self.task_note_text.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=2)
        
        button_frame = ttk.Frame(input_frame)
        button_frame.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=5)
        
        self.add_task_btn = ttk.Button(button_frame, text="添加任务", command=self.add_task)
        self.add_task_btn.pack(side=tk.LEFT, padx=2)
        
        self.edit_task_btn = ttk.Button(button_frame, text="修改任务", command=self.update_task, state=tk.DISABLED)
        self.edit_task_btn.pack(side=tk.LEFT, padx=2)
        
        self.delete_task_btn = ttk.Button(button_frame, text="删除任务", command=self.delete_task, state=tk.DISABLED)
        self.delete_task_btn.pack(side=tk.LEFT, padx=2)
        
        self.clear_form_btn = ttk.Button(button_frame, text="清空表单", command=self.clear_task_form)
        self.clear_form_btn.pack(side=tk.LEFT, padx=2)
        
        list_frame = ttk.Frame(task_frame)
        list_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        columns = ("id", "name", "priority", "completed", "created_at")
        self.task_tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        
        self.task_tree.heading("id", text="ID")
        self.task_tree.heading("name", text="任务名称")
        self.task_tree.heading("priority", text="优先级")
        self.task_tree.heading("completed", text="状态")
        self.task_tree.heading("created_at", text="创建时间")
        
        self.task_tree.column("id", width=40, stretch=tk.NO)
        self.task_tree.column("name", width=250, stretch=tk.YES)
        self.task_tree.column("priority", width=60, stretch=tk.NO)
        self.task_tree.column("completed", width=80, stretch=tk.NO)
        self.task_tree.column("created_at", width=150, stretch=tk.NO)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.task_tree.yview)
        self.task_tree.configure(yscrollcommand=scrollbar.set)
        
        self.task_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        self.task_tree.bind("<<TreeviewSelect>>", self.on_task_select)
        self.task_tree.bind("<Double-1>", self.on_task_double_click)
        
        task_action_frame = ttk.Frame(task_frame)
        task_action_frame.grid(row=2, column=0, sticky=tk.W, pady=5)
        
        self.toggle_complete_btn = ttk.Button(task_action_frame, text="标记为已完成/未完成", command=self.toggle_task_completion, state=tk.DISABLED)
        self.toggle_complete_btn.pack(side=tk.LEFT, padx=2)
    
    def create_timer_section(self, parent):
        parent.columnconfigure(0, weight=1)
        
        mode_frame = ttk.Frame(parent)
        mode_frame.grid(row=0, column=0, pady=5)
        
        self.mode_var = tk.StringVar(value="focus")
        ttk.Radiobutton(mode_frame, text="专注", variable=self.mode_var, value="focus", command=self.on_mode_change).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(mode_frame, text="短休息", variable=self.mode_var, value="short_break", command=self.on_mode_change).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(mode_frame, text="长休息", variable=self.mode_var, value="long_break", command=self.on_mode_change).pack(side=tk.LEFT, padx=5)
        
        self.timer_display = ttk.Label(parent, text="25:00", font=("Arial", 48, "bold"))
        self.timer_display.grid(row=1, column=0, pady=20)
        
        self.session_info = ttk.Label(parent, text=f"已完成专注: 0/{self.settings['sessions_before_long_break']}")
        self.session_info.grid(row=2, column=0, pady=5)
        
        timer_btn_frame = ttk.Frame(parent)
        timer_btn_frame.grid(row=3, column=0, pady=10)
        
        self.start_btn = ttk.Button(timer_btn_frame, text="开始", command=self.start_timer)
        self.start_btn.pack(side=tk.LEFT, padx=5)
        
        self.pause_btn = ttk.Button(timer_btn_frame, text="暂停", command=self.pause_timer, state=tk.DISABLED)
        self.pause_btn.pack(side=tk.LEFT, padx=5)
        
        self.reset_btn = ttk.Button(timer_btn_frame, text="重置", command=self.reset_timer)
        self.reset_btn.pack(side=tk.LEFT, padx=5)
    
    def create_stats_section(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.columnconfigure(1, weight=1)
        
        self.focus_sessions_label = ttk.Label(parent, text="专注次数: 0", font=("Arial", 12))
        self.focus_sessions_label.grid(row=0, column=0, sticky=tk.W, pady=5, padx=5)
        
        self.total_minutes_label = ttk.Label(parent, text="累计时长: 0分钟", font=("Arial", 12))
        self.total_minutes_label.grid(row=0, column=1, sticky=tk.W, pady=5, padx=5)
        
        self.completed_tasks_label = ttk.Label(parent, text="已完成任务: 0", font=("Arial", 12))
        self.completed_tasks_label.grid(row=1, column=0, sticky=tk.W, pady=5, padx=5)
        
        self.task_ratio_label = ttk.Label(parent, text="完成比例: 0%", font=("Arial", 12))
        self.task_ratio_label.grid(row=1, column=1, sticky=tk.W, pady=5, padx=5)
    
    def create_settings_section(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.columnconfigure(1, weight=1)
        
        ttk.Label(parent, text="专注时长:").grid(row=0, column=0, sticky=tk.W, pady=3, padx=5)
        self.focus_var = tk.StringVar(value=str(self.settings["focus_duration"]))
        self.focus_spin = ttk.Spinbox(parent, from_=1, to=60, textvariable=self.focus_var, width=10)
        self.focus_spin.grid(row=0, column=1, sticky=tk.W, pady=3, padx=5)
        
        ttk.Label(parent, text="短休息时长:").grid(row=1, column=0, sticky=tk.W, pady=3, padx=5)
        self.short_break_var = tk.StringVar(value=str(self.settings["short_break_duration"]))
        self.short_break_spin = ttk.Spinbox(parent, from_=1, to=30, textvariable=self.short_break_var, width=10)
        self.short_break_spin.grid(row=1, column=1, sticky=tk.W, pady=3, padx=5)
        
        ttk.Label(parent, text="长休息时长:").grid(row=2, column=0, sticky=tk.W, pady=3, padx=5)
        self.long_break_var = tk.StringVar(value=str(self.settings["long_break_duration"]))
        self.long_break_spin = ttk.Spinbox(parent, from_=1, to=60, textvariable=self.long_break_var, width=10)
        self.long_break_spin.grid(row=2, column=1, sticky=tk.W, pady=3, padx=5)
        
        ttk.Label(parent, text="专注次数后长休息:").grid(row=3, column=0, sticky=tk.W, pady=3, padx=5)
        self.sessions_var = tk.StringVar(value=str(self.settings["sessions_before_long_break"]))
        self.sessions_spin = ttk.Spinbox(parent, from_=1, to=10, textvariable=self.sessions_var, width=10)
        self.sessions_spin.grid(row=3, column=1, sticky=tk.W, pady=3, padx=5)
        
        ttk.Button(parent, text="应用设置", command=self.apply_settings).grid(row=4, column=0, columnspan=2, pady=10)
    
    def add_task(self):
        task_name = self.task_name_var.get().strip()
        if not task_name:
            messagebox.showwarning("警告", "请输入任务名称！")
            return
        
        priority = self.priority_var.get()
        note = self.task_note_text.get("1.0", tk.END).strip()
        
        task_id = 1
        if self.tasks:
            task_id = max(t["id"] for t in self.tasks) + 1
        
        task = {
            "id": task_id,
            "name": task_name,
            "priority": priority,
            "note": note,
            "completed": False,
            "completed_at": None,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        self.tasks.append(task)
        self.stats["total_tasks_today"] += 1
        self.save_data()
        self.refresh_task_list()
        self.update_stats_display()
        self.clear_task_form()
        messagebox.showinfo("成功", "任务添加成功！")
    
    def on_task_select(self, event):
        selected_items = self.task_tree.selection()
        if not selected_items:
            self.selected_task_id = None
            self.edit_task_btn.config(state=tk.DISABLED)
            self.delete_task_btn.config(state=tk.DISABLED)
            self.toggle_complete_btn.config(state=tk.DISABLED)
            return
        
        item = selected_items[0]
        values = self.task_tree.item(item, "values")
        if values:
            self.selected_task_id = int(values[0])
            self.edit_task_btn.config(state=tk.NORMAL)
            self.delete_task_btn.config(state=tk.NORMAL)
            self.toggle_complete_btn.config(state=tk.NORMAL)
    
    def on_task_double_click(self, event):
        selected_items = self.task_tree.selection()
        if not selected_items:
            return
        
        item = selected_items[0]
        values = self.task_tree.item(item, "values")
        if values:
            task_id = int(values[0])
            task = next((t for t in self.tasks if t["id"] == task_id), None)
            if task:
                self.editing_task = task
                self.task_name_var.set(task["name"])
                self.priority_var.set(task["priority"])
                self.task_note_text.delete("1.0", tk.END)
                self.task_note_text.insert(tk.END, task.get("note", ""))
    
    def update_task(self):
        if not self.editing_task:
            selected_items = self.task_tree.selection()
            if not selected_items:
                messagebox.showwarning("警告", "请先选择要修改的任务！")
                return
            
            item = selected_items[0]
            values = self.task_tree.item(item, "values")
            if values:
                task_id = int(values[0])
                self.editing_task = next((t for t in self.tasks if t["id"] == task_id), None)
        
        if not self.editing_task:
            return
        
        task_name = self.task_name_var.get().strip()
        if not task_name:
            messagebox.showwarning("警告", "请输入任务名称！")
            return
        
        self.editing_task["name"] = task_name
        self.editing_task["priority"] = self.priority_var.get()
        self.editing_task["note"] = self.task_note_text.get("1.0", tk.END).strip()
        
        self.save_data()
        self.refresh_task_list()
        self.clear_task_form()
        self.editing_task = None
        messagebox.showinfo("成功", "任务修改成功！")
    
    def delete_task(self):
        if not self.selected_task_id:
            messagebox.showwarning("警告", "请先选择要删除的任务！")
            return
        
        if messagebox.askyesno("确认", "确定要删除这个任务吗？"):
            task = next((t for t in self.tasks if t["id"] == self.selected_task_id), None)
            if task:
                self.tasks.remove(task)
                if task.get("created_at", "").startswith(str(date.today())):
                    self.stats["total_tasks_today"] = max(0, self.stats["total_tasks_today"] - 1)
                    if task.get("completed") and task.get("completed_at", "").startswith(str(date.today())):
                        self.stats["completed_tasks_today"] = max(0, self.stats["completed_tasks_today"] - 1)
                
                self.save_data()
                self.refresh_task_list()
                self.update_stats_display()
                self.clear_task_form()
                self.selected_task_id = None
    
    def toggle_task_completion(self):
        if not self.selected_task_id:
            messagebox.showwarning("警告", "请先选择任务！")
            return
        
        task = next((t for t in self.tasks if t["id"] == self.selected_task_id), None)
        if task:
            task["completed"] = not task["completed"]
            if task["completed"]:
                task["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if task.get("created_at", "").startswith(str(date.today())):
                    self.stats["completed_tasks_today"] += 1
            else:
                task["completed_at"] = None
                if task.get("created_at", "").startswith(str(date.today())):
                    self.stats["completed_tasks_today"] = max(0, self.stats["completed_tasks_today"] - 1)
            
            self.save_data()
            self.refresh_task_list()
            self.update_stats_display()
    
    def clear_task_form(self):
        self.task_name_var.set("")
        self.priority_var.set("中")
        self.task_note_text.delete("1.0", tk.END)
        self.editing_task = None
    
    def refresh_task_list(self):
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)
        
        sorted_tasks = sorted(self.tasks, key=lambda x: (
            0 if x["priority"] == "高" else (1 if x["priority"] == "中" else 2),
            not x["completed"],
            x["created_at"]
        ))
        
        for task in sorted_tasks:
            status = "已完成" if task["completed"] else "未完成"
            self.task_tree.insert("", tk.END, values=(
                task["id"],
                task["name"],
                task["priority"],
                status,
                task["created_at"]
            ))
    
    def update_timer_display(self):
        minutes = self.current_seconds // 60
        seconds = self.current_seconds % 60
        self.timer_display.config(text=f"{minutes:02d}:{seconds:02d}")
    
    def on_mode_change(self):
        if self.timer_running:
            if not messagebox.askyesno("确认", "计时器正在运行，切换模式将重置计时器，是否继续？"):
                self.mode_var.set(self.current_mode)
                return
        
        self.current_mode = self.mode_var.get()
        self.reset_timer()
    
    def get_duration_for_mode(self, mode):
        if mode == "focus":
            return self.settings["focus_duration"] * 60
        elif mode == "short_break":
            return self.settings["short_break_duration"] * 60
        elif mode == "long_break":
            return self.settings["long_break_duration"] * 60
        return 25 * 60
    
    def start_timer(self):
        if self.timer_running and not self.timer_paused:
            return
        
        if not self.timer_running:
            self.original_seconds = self.current_seconds
        
        self.timer_running = True
        self.timer_paused = False
        self.start_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)
        
        self.timer_thread = Thread(target=self.run_timer, daemon=True)
        self.timer_thread.start()
    
    def run_timer(self):
        while self.timer_running and self.current_seconds > 0 and not self.timer_paused:
            time.sleep(1)
            if not self.timer_paused and self.timer_running:
                self.current_seconds -= 1
                self.root.after(0, self.update_timer_display)
        
        if self.current_seconds <= 0 and self.timer_running:
            self.root.after(0, self.on_timer_complete)
    
    def pause_timer(self):
        if not self.timer_running:
            return
        
        self.timer_paused = not self.timer_paused
        
        if self.timer_paused:
            self.pause_btn.config(text="继续")
            self.start_btn.config(state=tk.NORMAL)
            self.save_data()
        else:
            self.pause_btn.config(text="暂停")
            self.start_btn.config(state=tk.DISABLED)
            self.timer_thread = Thread(target=self.run_timer, daemon=True)
            self.timer_thread.start()
    
    def reset_timer(self):
        self.timer_running = False
        self.timer_paused = False
        self.current_seconds = self.get_duration_for_mode(self.current_mode)
        self.original_seconds = self.current_seconds
        
        self.update_timer_display()
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED, text="暂停")
        self.save_data()
    
    def on_timer_complete(self):
        self.timer_running = False
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED, text="暂停")
        
        if self.current_mode == "focus":
            self.stats["focus_sessions"] += 1
            self.stats["total_focus_minutes"] += self.settings["focus_duration"]
            self.sessions_completed += 1
            self.update_stats_display()
            self.save_data()
            
            self.session_info.config(text=f"已完成专注: {self.sessions_completed}/{self.settings['sessions_before_long_break']}")
            
            if self.sessions_completed >= self.settings["sessions_before_long_break"]:
                messagebox.showinfo("专注完成", f"太棒了！已完成 {self.sessions_completed} 个专注时段！\n现在进入长休息时间。")
                self.current_mode = "long_break"
                self.mode_var.set("long_break")
                self.sessions_completed = 0
            else:
                messagebox.showinfo("专注完成", f"专注完成！已完成 {self.sessions_completed}/{self.settings['sessions_before_long_break']} 个专注时段。\n现在进入短休息时间。")
                self.current_mode = "short_break"
                self.mode_var.set("short_break")
        else:
            if self.current_mode == "short_break":
                messagebox.showinfo("休息结束", "短休息结束！准备开始下一个专注时段。")
            else:
                messagebox.showinfo("休息结束", "长休息结束！准备开始新的专注循环。")
            
            self.current_mode = "focus"
            self.mode_var.set("focus")
        
        self.reset_timer()
    
    def update_stats_display(self):
        self.focus_sessions_label.config(text=f"专注次数: {self.stats['focus_sessions']}")
        self.total_minutes_label.config(text=f"累计时长: {self.stats['total_focus_minutes']}分钟")
        
        self.completed_tasks_label.config(text=f"已完成任务: {self.stats['completed_tasks_today']}")
        
        if self.stats['total_tasks_today'] > 0:
            ratio = (self.stats['completed_tasks_today'] / self.stats['total_tasks_today']) * 100
            self.task_ratio_label.config(text=f"完成比例: {ratio:.1f}%")
        else:
            self.task_ratio_label.config(text=f"完成比例: 0%")
    
    def apply_settings(self):
        try:
            focus = int(self.focus_var.get())
            short_break = int(self.short_break_var.get())
            long_break = int(self.long_break_var.get())
            sessions = int(self.sessions_var.get())
            
            if focus <= 0 or short_break <= 0 or long_break <= 0 or sessions <= 0:
                raise ValueError("所有时间值必须大于0")
            
            self.settings["focus_duration"] = focus
            self.settings["short_break_duration"] = short_break
            self.settings["long_break_duration"] = long_break
            self.settings["sessions_before_long_break"] = sessions
            
            self.save_data()
            self.reset_timer()
            self.session_info.config(text=f"已完成专注: {self.sessions_completed}/{sessions}")
            
            messagebox.showinfo("成功", "设置已应用！")
        except ValueError as e:
            messagebox.showerror("错误", f"请输入有效的数字！{e}")
    
    def on_closing(self):
        self.save_data()
        self.timer_running = False
        self.root.destroy()


def main():
    root = tk.Tk()
    
    style = ttk.Style()
    style.theme_use('clam')
    
    app = FocusPlannerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()