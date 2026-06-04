from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk


SCRIPT_DIR = Path(__file__).resolve().parent
BUY_SCRIPT = SCRIPT_DIR / "buy_fry.py"
README = SCRIPT_DIR / "README.md"


class FryBuyerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Fantasy Aquarium 鱼苗购买器")
        self.geometry("860x660")
        self.minsize(780, 580)

        self.process: subprocess.Popen[str] | None = None
        self.output_queue: queue.Queue[tuple[str, object]] = queue.Queue()

        self.mode = tk.StringVar(value="amount")
        self.amount = tk.StringVar(value="50")
        self.bet_50 = tk.StringVar(value="0")
        self.bet_200 = tk.StringVar(value="0")
        self.bet_1000 = tk.StringVar(value="0")
        self.repeat = tk.StringVar(value="1")
        self.already_in_panel = tk.BooleanVar(value=False)
        self.clear_bets = tk.BooleanVar(value=True)
        self.clear_all_bets = tk.BooleanVar(value=False)
        self.close_after = tk.BooleanVar(value=False)
        self.dry_run = tk.BooleanVar(value=False)
        self.full_tank_check = tk.BooleanVar(value=True)
        self.stop_on_full_tank = tk.BooleanVar(value=True)
        self.window_title = tk.StringVar(value="Fantasy Aquarium")
        self.exe_name = tk.StringVar(value="Fantasy Aquarium.exe")
        self.click_delay = tk.StringVar(value="0.08")
        self.draw_wait = tk.StringVar(value="1.6")
        self.ticket_wait = tk.StringVar(value="1.0")
        self.reward_clicks = tk.StringVar(value="2")
        self.reward_click_delay = tk.StringVar(value="0.35")
        self.after_skip_delay = tk.StringVar(value="1.0")
        self.command_preview = tk.StringVar()

        self._configure_style()
        self._build_ui()
        self._wire_traces()
        self._update_command_preview()
        self.after(100, self._poll_output)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Accent.TButton", padding=(14, 7))
        style.configure("TButton", padding=(10, 6))
        style.configure("TLabelframe", padding=8)

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        root = ttk.Frame(self, padding=12)
        root.grid(row=0, column=0, sticky="nsew")
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(4, weight=1)

        bet_frame = ttk.LabelFrame(root, text="下注")
        bet_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 10))
        bet_frame.columnconfigure(1, weight=1)

        ttk.Radiobutton(
            bet_frame,
            text="按总金额",
            variable=self.mode,
            value="amount",
            command=self._sync_mode_state,
        ).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.amount_entry = ttk.Entry(bet_frame, textvariable=self.amount, width=16)
        self.amount_entry.grid(row=0, column=1, sticky="w", pady=4)

        ttk.Radiobutton(
            bet_frame,
            text="按每档注数",
            variable=self.mode,
            value="counts",
            command=self._sync_mode_state,
        ).grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)

        counts = ttk.Frame(bet_frame)
        counts.grid(row=1, column=1, sticky="w", pady=4)
        self.bet_50_spin = self._spinbox(counts, self.bet_50, 0, 10, 5)
        self.bet_200_spin = self._spinbox(counts, self.bet_200, 0, 10, 5)
        self.bet_1000_spin = self._spinbox(counts, self.bet_1000, 0, 10, 5)
        ttk.Label(counts, text="50").grid(row=0, column=0, padx=(0, 4))
        self.bet_50_spin.grid(row=0, column=1, padx=(0, 12))
        ttk.Label(counts, text="200").grid(row=0, column=2, padx=(0, 4))
        self.bet_200_spin.grid(row=0, column=3, padx=(0, 12))
        ttk.Label(counts, text="1000").grid(row=0, column=4, padx=(0, 4))
        self.bet_1000_spin.grid(row=0, column=5)

        flow_frame = ttk.LabelFrame(root, text="流程")
        flow_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 10))
        flow_frame.columnconfigure(1, weight=1)

        ttk.Label(flow_frame, text="购买次数").grid(row=0, column=0, sticky="w", pady=4)
        self._spinbox(flow_frame, self.repeat, 1, 999, 8).grid(row=0, column=1, sticky="w", pady=4)
        ttk.Checkbutton(flow_frame, text="当前已经在三档购买面板", variable=self.already_in_panel).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=3
        )
        ttk.Checkbutton(flow_frame, text="开始前清空旧下注", variable=self.clear_bets).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=3
        )
        ttk.Checkbutton(flow_frame, text="清空所有档位（更慢）", variable=self.clear_all_bets).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=3
        )
        ttk.Checkbutton(flow_frame, text="结束后关闭商店", variable=self.close_after).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=3
        )
        ttk.Checkbutton(flow_frame, text="干跑预览，不实际点击", variable=self.dry_run).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=3
        )
        ttk.Checkbutton(flow_frame, text="检测鱼箱已满弹窗", variable=self.full_tank_check).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=3
        )
        ttk.Checkbutton(flow_frame, text="满箱后停止后续购买", variable=self.stop_on_full_tank).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=3
        )

        advanced = ttk.LabelFrame(root, text="高级")
        advanced.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        for column in range(6):
            advanced.columnconfigure(column, weight=1)

        ttk.Label(advanced, text="窗口标题").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(advanced, textvariable=self.window_title).grid(
            row=0, column=1, columnspan=2, sticky="ew", padx=(6, 14), pady=4
        )
        ttk.Label(advanced, text="进程名").grid(row=0, column=3, sticky="w", pady=4)
        ttk.Entry(advanced, textvariable=self.exe_name).grid(
            row=0, column=4, columnspan=2, sticky="ew", padx=(6, 0), pady=4
        )

        self._delay_field(advanced, 1, 0, "点击间隔", self.click_delay)
        self._delay_field(advanced, 1, 2, "抽取等待", self.draw_wait)
        self._delay_field(advanced, 1, 4, "结果等待", self.ticket_wait)
        self._delay_field(advanced, 2, 0, "跳过等待", self.after_skip_delay)
        self._delay_field(advanced, 2, 2, "结果点击次数", self.reward_clicks)
        self._delay_field(advanced, 2, 4, "结果点击间隔", self.reward_click_delay)

        command_frame = ttk.LabelFrame(root, text="命令预览")
        command_frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        command_frame.columnconfigure(0, weight=1)
        self.command_entry = ttk.Entry(
            command_frame, textvariable=self.command_preview, state="readonly"
        )
        self.command_entry.grid(row=0, column=0, sticky="ew")

        buttons = ttk.Frame(root)
        buttons.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        buttons.columnconfigure(3, weight=1)
        self.start_button = ttk.Button(
            buttons, text="开始", style="Accent.TButton", command=self._start_process
        )
        self.start_button.grid(row=0, column=0, padx=(0, 8))
        self.stop_button = ttk.Button(buttons, text="停止", command=self._stop_process, state="disabled")
        self.stop_button.grid(row=0, column=1, padx=(0, 8))
        ttk.Button(buttons, text="打开说明", command=self._open_readme).grid(row=0, column=2)
        self.progress = ttk.Progressbar(buttons, mode="indeterminate")
        self.progress.grid(row=0, column=3, sticky="ew", padx=(12, 0))

        log_frame = ttk.LabelFrame(root, text="日志")
        log_frame.grid(row=4, column=0, columnspan=2, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log = scrolledtext.ScrolledText(log_frame, height=14, wrap="word", state="disabled")
        self.log.grid(row=0, column=0, sticky="nsew")

        self._sync_mode_state()

    def _wire_traces(self) -> None:
        variables = (
            self.mode,
            self.amount,
            self.bet_50,
            self.bet_200,
            self.bet_1000,
            self.repeat,
            self.already_in_panel,
            self.clear_bets,
            self.clear_all_bets,
            self.close_after,
            self.dry_run,
            self.full_tank_check,
            self.stop_on_full_tank,
            self.window_title,
            self.exe_name,
            self.click_delay,
            self.draw_wait,
            self.ticket_wait,
            self.reward_clicks,
            self.reward_click_delay,
            self.after_skip_delay,
        )
        for variable in variables:
            variable.trace_add("write", lambda *_args: self._update_command_preview())

    def _spinbox(
        self, parent: tk.Widget, variable: tk.StringVar, from_: int, to: int, width: int
    ) -> ttk.Spinbox:
        return ttk.Spinbox(parent, from_=from_, to=to, textvariable=variable, width=width)

    def _delay_field(
        self, parent: tk.Widget, row: int, column: int, label: str, variable: tk.StringVar
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", pady=4)
        ttk.Entry(parent, textvariable=variable, width=10).grid(
            row=row, column=column + 1, sticky="w", padx=(6, 14), pady=4
        )

    def _sync_mode_state(self) -> None:
        amount_state = "normal" if self.mode.get() == "amount" else "disabled"
        counts_state = "normal" if self.mode.get() == "counts" else "disabled"
        self.amount_entry.configure(state=amount_state)
        for widget in (self.bet_50_spin, self.bet_200_spin, self.bet_1000_spin):
            widget.configure(state=counts_state)
        self._update_command_preview()

    def _int_value(self, variable: tk.StringVar, label: str, minimum: int, maximum: int) -> int:
        text = variable.get().strip()
        try:
            value = int(text)
        except ValueError as exc:
            raise ValueError(f"{label} 必须是整数。") from exc
        if value < minimum or value > maximum:
            raise ValueError(f"{label} 必须在 {minimum} 到 {maximum} 之间。")
        return value

    def _float_value(self, variable: tk.StringVar, label: str) -> float:
        text = variable.get().strip()
        try:
            value = float(text)
        except ValueError as exc:
            raise ValueError(f"{label} 必须是数字。") from exc
        if value < 0:
            raise ValueError(f"{label} 不能小于 0。")
        return value

    def _python_executable(self) -> str:
        executable = Path(sys.executable)
        if executable.name.lower() == "pythonw.exe":
            python = executable.with_name("python.exe")
            if python.exists():
                return str(python)
        return str(executable)

    def _build_command(self) -> list[str]:
        command = [self._python_executable(), "-u", str(BUY_SCRIPT)]

        if self.mode.get() == "amount":
            amount = self._int_value(self.amount, "总金额", 1, 12500)
            command.extend(["--amount", str(amount)])
        else:
            bet_50 = self._int_value(self.bet_50, "50 注数", 0, 10)
            bet_200 = self._int_value(self.bet_200, "200 注数", 0, 10)
            bet_1000 = self._int_value(self.bet_1000, "1000 注数", 0, 10)
            if bet_50 + bet_200 + bet_1000 == 0:
                raise ValueError("至少需要下一注。")
            command.extend(
                [
                    "--bet-50",
                    str(bet_50),
                    "--bet-200",
                    str(bet_200),
                    "--bet-1000",
                    str(bet_1000),
                ]
            )

        repeat = self._int_value(self.repeat, "购买次数", 1, 999)
        command.extend(["--repeat", str(repeat)])

        if self.already_in_panel.get():
            command.append("--already-in-panel")
        if not self.clear_bets.get():
            command.append("--no-clear")
        elif self.clear_all_bets.get():
            command.append("--clear-all")
        if self.close_after.get():
            command.append("--close-after")
        if self.dry_run.get():
            command.append("--dry-run")
        if not self.full_tank_check.get():
            command.append("--no-full-tank-check")
        if not self.stop_on_full_tank.get():
            command.append("--continue-on-full-tank")

        window_title = self.window_title.get().strip()
        exe_name = self.exe_name.get().strip()
        if window_title:
            command.extend(["--window-title", window_title])
        if exe_name:
            command.extend(["--exe-name", exe_name])

        reward_clicks = self._int_value(self.reward_clicks, "结果点击次数", 1, 10)
        command.extend(["--reward-clicks", str(reward_clicks)])

        delays = (
            ("--click-delay", self.click_delay, "点击间隔"),
            ("--draw-wait", self.draw_wait, "抽取等待"),
            ("--reward-wait", self.ticket_wait, "结果等待"),
            ("--reward-click-delay", self.reward_click_delay, "结果点击间隔"),
            ("--after-skip-delay", self.after_skip_delay, "跳过等待"),
        )
        for option, variable, label in delays:
            value = self._float_value(variable, label)
            command.extend([option, str(value)])

        return command

    def _update_command_preview(self) -> None:
        try:
            command = self._build_command()
            self.command_preview.set(subprocess.list2cmdline(command))
        except ValueError as exc:
            self.command_preview.set(f"参数未完成：{exc}")

    def _start_process(self) -> None:
        if self.process is not None:
            return
        try:
            command = self._build_command()
        except ValueError as exc:
            messagebox.showerror("参数错误", str(exc), parent=self)
            return

        self._set_running(True)
        self._clear_log()
        self._append_log("$ " + subprocess.list2cmdline(command))

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONUTF8"] = "1"
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        try:
            self.process = subprocess.Popen(
                command,
                cwd=SCRIPT_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
                creationflags=creationflags,
            )
        except OSError as exc:
            self._set_running(False)
            messagebox.showerror("启动失败", str(exc), parent=self)
            return

        thread = threading.Thread(target=self._read_process_output, args=(self.process,), daemon=True)
        thread.start()

    def _read_process_output(self, process: subprocess.Popen[str]) -> None:
        try:
            if process.stdout is not None:
                for line in process.stdout:
                    self.output_queue.put(("line", line.rstrip("\r\n")))
            exit_code = process.wait()
            self.output_queue.put(("done", (process, exit_code)))
        except Exception as exc:
            self.output_queue.put(("error", str(exc)))

    def _stop_process(self) -> None:
        if self.process is None:
            return
        if self.process.poll() is None:
            self._append_log("正在停止...")
            self.process.terminate()
            threading.Thread(target=self._kill_if_needed, args=(self.process,), daemon=True).start()

    def _kill_if_needed(self, process: subprocess.Popen[str]) -> None:
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()

    def _poll_output(self) -> None:
        while True:
            try:
                kind, payload = self.output_queue.get_nowait()
            except queue.Empty:
                break

            if kind == "line":
                self._append_log(str(payload))
            elif kind == "error":
                self._append_log(f"读取输出失败：{payload}")
                self._set_running(False)
            elif kind == "done":
                process, exit_code = payload
                if process is self.process:
                    self.process = None
                    self._append_log(f"完成，退出码 {exit_code}")
                    self._set_running(False)

        self.after(100, self._poll_output)

    def _set_running(self, running: bool) -> None:
        self.start_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running else "disabled")
        if running:
            self.progress.start(12)
        else:
            self.progress.stop()

    def _append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _open_readme(self) -> None:
        if README.exists():
            os.startfile(README)
        else:
            messagebox.showinfo("说明", "README.md 不存在。", parent=self)

    def _on_close(self) -> None:
        if self.process is not None and self.process.poll() is None:
            if not messagebox.askyesno("退出", "购买流程还在运行，要停止并退出吗？", parent=self):
                return
            self._stop_process()
        self.destroy()


def main() -> int:
    app = FryBuyerApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
