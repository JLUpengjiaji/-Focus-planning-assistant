import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import json
import os
import csv
from datetime import datetime, date, timedelta
from threading import Thread
import time

try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    from matplotlib import font_manager
    import platform
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False


def setup_matplotlib_chinese_font():
    if not MATPLOTLIB_AVAILABLE:
        return
    
    system = platform.system()
    font_path = None
    
    if system == "Windows":
        font_candidates = [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
        ]
        for candidate in font_candidates:
            if os.path.exists(candidate):
                font_path = candidate
                break
    elif system == "Darwin":
        font_candidates = [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
        ]
        for candidate in font_candidates:
            if os.path.exists(candidate):
                font_path = candidate
                break
    else:
        font_candidates = [
            "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
        for candidate in font_candidates:
            if os.path.exists(candidate):
                font_path = candidate
                break
    
    if font_path:
        try:
            font_prop = font_manager.FontProperties(fname=font_path)
            plt.rcParams['font.family'] = font_prop.get_name()
            plt.rcParams['axes.unicode_minus'] = False
            return font_prop
        except:
            pass
    
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    return None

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
        self.history_stats_file = os.path.join(self.data_dir, "history_stats.json")
        self.timer_file = os.path.join(self.data_dir, "timer_state.json")
        
        self.history_stats = {}
        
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
        self.font_prop = setup_matplotlib_chinese_font()
        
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
                        old_date = saved_stats.get("date")
                        if old_date and old_date != str(date.today()):
                            self.save_daily_stats_to_history(old_date, saved_stats)
                        
                        self.stats["date"] = str(date.today())
                        self.stats["focus_sessions"] = 0
                        self.stats["total_focus_minutes"] = 0
                        self.stats["completed_tasks_today"] = 0
                        self.stats["total_tasks_today"] = 0
            except:
                pass
        
        if os.path.exists(self.history_stats_file):
            try:
                with open(self.history_stats_file, "r", encoding="utf-8") as f:
                    self.history_stats = json.load(f)
            except:
                self.history_stats = {}
        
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
    
    def save_daily_stats_to_history(self, date_str, daily_stats):
        if date_str not in self.history_stats:
            self.history_stats[date_str] = {
                "date": date_str,
                "focus_sessions": 0,
                "total_focus_minutes": 0,
                "completed_tasks": 0,
                "total_tasks": 0,
                "tasks_by_priority": {"高": 0, "中": 0, "低": 0},
                "completed_by_priority": {"高": 0, "中": 0, "低": 0}
            }
        
        self.history_stats[date_str]["focus_sessions"] = daily_stats.get("focus_sessions", 0)
        self.history_stats[date_str]["total_focus_minutes"] = daily_stats.get("total_focus_minutes", 0)
        self.history_stats[date_str]["completed_tasks"] = daily_stats.get("completed_tasks_today", 0)
        self.history_stats[date_str]["total_tasks"] = daily_stats.get("total_tasks_today", 0)
        
        self.update_tasks_stats_for_date(date_str)
        
        with open(self.history_stats_file, "w", encoding="utf-8") as f:
            json.dump(self.history_stats, f, ensure_ascii=False, indent=2)
    
    def update_tasks_stats_for_date(self, date_str):
        if date_str not in self.history_stats:
            self.history_stats[date_str] = {
                "date": date_str,
                "focus_sessions": 0,
                "total_focus_minutes": 0,
                "completed_tasks": 0,
                "total_tasks": 0,
                "tasks_by_priority": {"高": 0, "中": 0, "低": 0},
                "completed_by_priority": {"高": 0, "中": 0, "低": 0}
            }
        
        tasks_on_date = [t for t in self.tasks if t.get("created_at", "").startswith(date_str)]
        completed_on_date = [t for t in tasks_on_date if t.get("completed") and t.get("completed_at", "").startswith(date_str)]
        
        self.history_stats[date_str]["total_tasks"] = len(tasks_on_date)
        self.history_stats[date_str]["completed_tasks"] = len(completed_on_date)
        
        for priority in ["高", "中", "低"]:
            self.history_stats[date_str]["tasks_by_priority"][priority] = len(
                [t for t in tasks_on_date if t.get("priority") == priority]
            )
            self.history_stats[date_str]["completed_by_priority"][priority] = len(
                [t for t in completed_on_date if t.get("priority") == priority]
            )
    
    def save_data(self):
        self.ensure_data_dir()
        
        with open(self.tasks_file, "w", encoding="utf-8") as f:
            json.dump(self.tasks, f, ensure_ascii=False, indent=2)
        
        with open(self.settings_file, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, ensure_ascii=False, indent=2)
        
        with open(self.stats_file, "w", encoding="utf-8") as f:
            json.dump(self.stats, f, ensure_ascii=False, indent=2)
        
        self.save_daily_stats_to_history(str(date.today()), self.stats)
        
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
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=10, pady=10)
        
        main_tab = ttk.Frame(self.notebook)
        main_tab.columnconfigure(0, weight=3)
        main_tab.columnconfigure(1, weight=1)
        main_tab.rowconfigure(0, weight=1)
        self.notebook.add(main_tab, text="主页")
        
        left_frame = ttk.Frame(main_tab)
        left_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        left_frame.columnconfigure(0, weight=1)
        left_frame.rowconfigure(0, weight=1)
        
        self.create_task_section(left_frame)
        
        right_frame = ttk.Frame(main_tab)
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
        
        report_tab = ttk.Frame(self.notebook)
        report_tab.columnconfigure(0, weight=1)
        report_tab.rowconfigure(1, weight=1)
        self.notebook.add(report_tab, text="数据分析与周报")
        
        self.create_report_section(report_tab)
    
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
    
    def create_report_section(self, parent):
        self.report_priority_var = tk.StringVar(value="全部")
        self.chart_canvas = None
        self.chart2_canvas = None
        
        filter_frame = ttk.LabelFrame(parent, text="筛选条件", padding="10")
        filter_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        filter_frame.columnconfigure(3, weight=1)
        
        ttk.Label(filter_frame, text="优先级:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        
        priority_combo = ttk.Combobox(filter_frame, textvariable=self.report_priority_var, 
                                        values=["全部", "高", "中", "低"], state="readonly", width=10)
        priority_combo.grid(row=0, column=1, sticky=tk.W, padx=(0, 10))
        priority_combo.bind("<<ComboboxSelected>>", self.on_priority_filter_change)
        
        self.refresh_report_btn = ttk.Button(filter_frame, text="刷新数据", command=self.refresh_report)
        self.refresh_report_btn.grid(row=0, column=2, sticky=tk.W, padx=(0, 10))
        
        self.export_csv_btn = ttk.Button(filter_frame, text="导出CSV报告", command=self.export_report_csv)
        self.export_csv_btn.grid(row=0, column=3, sticky=tk.W, padx=(0, 10))
        
        summary_frame = ttk.LabelFrame(parent, text="本周汇总", padding="10")
        summary_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        summary_frame.columnconfigure(0, weight=1)
        summary_frame.columnconfigure(1, weight=1)
        summary_frame.columnconfigure(2, weight=1)
        summary_frame.columnconfigure(3, weight=1)
        
        self.week_total_sessions_label = ttk.Label(summary_frame, text="总专注次数: 0", font=("Arial", 12, "bold"))
        self.week_total_sessions_label.grid(row=0, column=0, sticky=tk.W, pady=5, padx=10)
        
        self.week_total_minutes_label = ttk.Label(summary_frame, text="总专注时长: 0分钟", font=("Arial", 12, "bold"))
        self.week_total_minutes_label.grid(row=0, column=1, sticky=tk.W, pady=5, padx=10)
        
        self.week_total_completed_label = ttk.Label(summary_frame, text="总完成任务: 0", font=("Arial", 12, "bold"))
        self.week_total_completed_label.grid(row=0, column=2, sticky=tk.W, pady=5, padx=10)
        
        self.week_completion_rate_label = ttk.Label(summary_frame, text="整体完成率: 0%", font=("Arial", 12, "bold"))
        self.week_completion_rate_label.grid(row=0, column=3, sticky=tk.W, pady=5, padx=10)
        
        charts_frame = ttk.Frame(parent)
        charts_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        charts_frame.columnconfigure(0, weight=1)
        charts_frame.columnconfigure(1, weight=1)
        charts_frame.rowconfigure(0, weight=1)
        
        chart1_frame = ttk.LabelFrame(charts_frame, text="专注时长趋势（折线图）", padding="10")
        chart1_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        chart1_frame.columnconfigure(0, weight=1)
        chart1_frame.rowconfigure(0, weight=1)
        self.chart1_container = chart1_frame
        
        chart2_frame = ttk.LabelFrame(charts_frame, text="任务完成统计（柱状图）", padding="10")
        chart2_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        chart2_frame.columnconfigure(0, weight=1)
        chart2_frame.rowconfigure(0, weight=1)
        self.chart2_container = chart2_frame
        
        detail_frame = ttk.LabelFrame(parent, text="每日详情", padding="10")
        detail_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        detail_frame.columnconfigure(0, weight=1)
        detail_frame.rowconfigure(1, weight=1)
        
        columns = ("date", "focus_sessions", "focus_minutes", "completed_tasks", "total_tasks", "completion_rate")
        self.report_tree = ttk.Treeview(detail_frame, columns=columns, show="headings", height=7)
        
        self.report_tree.heading("date", text="日期")
        self.report_tree.heading("focus_sessions", text="专注次数")
        self.report_tree.heading("focus_minutes", text="专注时长(分钟)")
        self.report_tree.heading("completed_tasks", text="完成任务数")
        self.report_tree.heading("total_tasks", text="总任务数")
        self.report_tree.heading("completion_rate", text="完成率(%)")
        
        self.report_tree.column("date", width=100, anchor=tk.CENTER)
        self.report_tree.column("focus_sessions", width=80, anchor=tk.CENTER)
        self.report_tree.column("focus_minutes", width=120, anchor=tk.CENTER)
        self.report_tree.column("completed_tasks", width=100, anchor=tk.CENTER)
        self.report_tree.column("total_tasks", width=80, anchor=tk.CENTER)
        self.report_tree.column("completion_rate", width=100, anchor=tk.CENTER)
        
        scrollbar = ttk.Scrollbar(detail_frame, orient=tk.VERTICAL, command=self.report_tree.yview)
        self.report_tree.configure(yscrollcommand=scrollbar.set)
        
        self.report_tree.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=1, column=1, sticky=(tk.N, tk.S))
        
        self.refresh_report()
    
    def on_priority_filter_change(self, event=None):
        self.refresh_report()
    
    def get_priority_filter(self):
        priority = self.report_priority_var.get()
        if priority == "全部":
            return None
        return priority
    
    def refresh_report(self):
        priority_filter = self.get_priority_filter()
        summary = self.get_week_summary(priority_filter)
        
        self.week_total_sessions_label.config(text=f"总专注次数: {summary['total_focus_sessions']}")
        self.week_total_minutes_label.config(text=f"总专注时长: {summary['total_focus_minutes']}分钟")
        self.week_total_completed_label.config(text=f"总完成任务: {summary['total_completed_tasks']}")
        self.week_completion_rate_label.config(text=f"整体完成率: {summary['overall_completion_rate']:.1f}%")
        
        for item in self.report_tree.get_children():
            self.report_tree.delete(item)
        
        for day_stat in summary["daily_stats"]:
            self.report_tree.insert("", tk.END, values=(
                day_stat["date"],
                day_stat["focus_sessions"],
                day_stat["total_focus_minutes"],
                day_stat["completed_tasks"],
                day_stat["total_tasks"],
                f"{day_stat['completion_rate']:.1f}"
            ))
        
        self.update_charts(summary)
    
    def update_charts(self, summary):
        if not MATPLOTLIB_AVAILABLE:
            return
        
        try:
            if self.chart_canvas:
                self.chart_canvas.get_tk_widget().destroy()
            if self.chart2_canvas:
                self.chart2_canvas.get_tk_widget().destroy()
            
            dates = [s["date"][5:] for s in summary["daily_stats"]]
            focus_minutes = [s["total_focus_minutes"] for s in summary["daily_stats"]]
            focus_sessions = [s["focus_sessions"] for s in summary["daily_stats"]]
            completed_tasks = [s["completed_tasks"] for s in summary["daily_stats"]]
            total_tasks = [s["total_tasks"] for s in summary["daily_stats"]]
            
            font_kwargs = {}
            if self.font_prop:
                font_kwargs = {"fontproperties": self.font_prop}
            
            fig1 = Figure(figsize=(5, 3.5), dpi=100)
            ax1 = fig1.add_subplot(111)
            
            ax1.plot(dates, focus_minutes, 'b-o', linewidth=2, markersize=6)
            ax1.plot(dates, [s * 10 for s in focus_sessions], 'g--s', linewidth=2, markersize=6)
            ax1.set_xlabel('日期', **font_kwargs)
            ax1.set_ylabel('数值', **font_kwargs)
            ax1.set_title('最近7天专注趋势', **font_kwargs)
            ax1.legend(['专注时长(分钟)', '专注次数(x10)'], prop=self.font_prop)
            ax1.grid(True, alpha=0.3)
            plt.setp(ax1.get_xticklabels(), rotation=45)
            fig1.tight_layout()
            
            self.chart_canvas = FigureCanvasTkAgg(fig1, master=self.chart1_container)
            self.chart_canvas.draw()
            self.chart_canvas.get_tk_widget().grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            
            fig2 = Figure(figsize=(5, 3.5), dpi=100)
            ax2 = fig2.add_subplot(111)
            
            x = range(len(dates))
            width = 0.35
            
            ax2.bar([i - width/2 for i in x], completed_tasks, width, color='#2ecc71')
            ax2.bar([i + width/2 for i in x], total_tasks, width, color='#3498db', alpha=0.7)
            ax2.set_xlabel('日期', **font_kwargs)
            ax2.set_ylabel('任务数', **font_kwargs)
            ax2.set_title('最近7天任务完成情况', **font_kwargs)
            ax2.set_xticks(x)
            ax2.set_xticklabels(dates)
            ax2.legend(['完成任务数', '总任务数'], prop=self.font_prop)
            ax2.grid(True, alpha=0.3, axis='y')
            plt.setp(ax2.get_xticklabels(), rotation=45)
            fig2.tight_layout()
            
            self.chart2_canvas = FigureCanvasTkAgg(fig2, master=self.chart2_container)
            self.chart2_canvas.draw()
            self.chart2_canvas.get_tk_widget().grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
            
        except Exception as e:
            print(f"图表绘制错误: {e}")
    
    def export_report_csv(self):
        default_filename = f"focus_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile=default_filename,
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            title="保存报告"
        )
        
        if file_path:
            try:
                priority_filter = self.get_priority_filter()
                self.export_to_csv(file_path, priority_filter)
                messagebox.showinfo("成功", f"报告已成功导出到:\n{file_path}")
            except Exception as e:
                messagebox.showerror("错误", f"导出失败: {str(e)}")
    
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
    
    def get_last_7_days_dates(self):
        dates = []
        today = date.today()
        for i in range(6, -1, -1):
            day = today - timedelta(days=i)
            dates.append(str(day))
        return dates
    
    def get_7_days_stats(self, priority_filter=None):
        dates = self.get_last_7_days_dates()
        stats_data = []
        
        for day_str in dates:
            day_stats = {
                "date": day_str,
                "focus_sessions": 0,
                "total_focus_minutes": 0,
                "completed_tasks": 0,
                "total_tasks": 0,
                "completion_rate": 0.0
            }
            
            if day_str == str(date.today()):
                day_stats["focus_sessions"] = self.stats.get("focus_sessions", 0)
                day_stats["total_focus_minutes"] = self.stats.get("total_focus_minutes", 0)
                
                if priority_filter:
                    tasks_today = [t for t in self.tasks 
                                   if t.get("created_at", "").startswith(day_str) 
                                   and t.get("priority") == priority_filter]
                    completed_today = [t for t in tasks_today 
                                      if t.get("completed") and t.get("completed_at", "").startswith(day_str)]
                    day_stats["total_tasks"] = len(tasks_today)
                    day_stats["completed_tasks"] = len(completed_today)
                else:
                    day_stats["total_tasks"] = self.stats.get("total_tasks_today", 0)
                    day_stats["completed_tasks"] = self.stats.get("completed_tasks_today", 0)
            elif day_str in self.history_stats:
                history = self.history_stats[day_str]
                day_stats["focus_sessions"] = history.get("focus_sessions", 0)
                day_stats["total_focus_minutes"] = history.get("total_focus_minutes", 0)
                
                if priority_filter:
                    tasks_by_prio = history.get("tasks_by_priority", {}).get(priority_filter, 0)
                    completed_by_prio = history.get("completed_by_priority", {}).get(priority_filter, 0)
                    day_stats["total_tasks"] = tasks_by_prio
                    day_stats["completed_tasks"] = completed_by_prio
                else:
                    day_stats["total_tasks"] = history.get("total_tasks", 0)
                    day_stats["completed_tasks"] = history.get("completed_tasks", 0)
            
            if day_stats["total_tasks"] > 0:
                day_stats["completion_rate"] = (day_stats["completed_tasks"] / day_stats["total_tasks"]) * 100
            else:
                day_stats["completion_rate"] = 0.0
            
            stats_data.append(day_stats)
        
        return stats_data
    
    def get_week_summary(self, priority_filter=None):
        stats_data = self.get_7_days_stats(priority_filter)
        
        summary = {
            "total_focus_sessions": sum(s["focus_sessions"] for s in stats_data),
            "total_focus_minutes": sum(s["total_focus_minutes"] for s in stats_data),
            "total_completed_tasks": sum(s["completed_tasks"] for s in stats_data),
            "total_tasks": sum(s["total_tasks"] for s in stats_data),
            "daily_stats": stats_data
        }
        
        if summary["total_tasks"] > 0:
            summary["overall_completion_rate"] = (summary["total_completed_tasks"] / summary["total_tasks"]) * 100
        else:
            summary["overall_completion_rate"] = 0.0
        
        return summary
    
    def export_to_csv(self, file_path, priority_filter=None):
        summary = self.get_week_summary(priority_filter)
        
        with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            
            writer.writerow(["专注计划助手 - 本周专注报告"])
            writer.writerow(["生成时间", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
            if priority_filter:
                writer.writerow(["优先级筛选", priority_filter])
            writer.writerow([])
            
            writer.writerow(["本周汇总"])
            writer.writerow(["总专注次数", summary["total_focus_sessions"]])
            writer.writerow(["总专注时长(分钟)", summary["total_focus_minutes"]])
            writer.writerow(["总完成任务数", summary["total_completed_tasks"]])
            writer.writerow(["总任务数", summary["total_tasks"]])
            writer.writerow(["整体完成率", f"{summary['overall_completion_rate']:.1f}%"])
            writer.writerow([])
            
            writer.writerow(["每日详情"])
            writer.writerow(["日期", "专注次数", "专注时长(分钟)", "完成任务数", "总任务数", "完成率(%)"])
            
            for day_stat in summary["daily_stats"]:
                writer.writerow([
                    day_stat["date"],
                    day_stat["focus_sessions"],
                    day_stat["total_focus_minutes"],
                    day_stat["completed_tasks"],
                    day_stat["total_tasks"],
                    f"{day_stat['completion_rate']:.1f}"
                ])
        
        return True
    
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