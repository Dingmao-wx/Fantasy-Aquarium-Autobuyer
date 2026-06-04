from __future__ import annotations

import argparse
import ctypes
import os
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass


BASE_WIDTH = 1283
BASE_HEIGHT = 751


@dataclass(frozen=True)
class Point:
    x: int
    y: int


POINTS = {
    "shop": Point(956, 58),
    "npc": Point(285, 430),
    "bet_50": Point(519, 447),
    "bet_200": Point(642, 447),
    "bet_1000": Point(760, 447),
    "confirm_coin": Point(903, 463),
    "result_reward": Point(735, 470),
    "result_reward_alt": Point(720, 477),
    "skip": Point(643, 570),
    "full_tank_confirm": Point(538, 439),
    "full_tank_close": Point(742, 439),
    "full_tank_panel": Point(642, 350),
    "close_shop": Point(1128, 199),
}


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

try:
    dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
except OSError:
    dwmapi = None

gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)


PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SW_RESTORE = 9
DWMWA_EXTENDED_FRAME_BOUNDS = 9

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


@dataclass
class GameContext:
    hwnd: int
    window_title: str
    exe_name: str
    rect: RECT | None = None


EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.mouse_event.argtypes = [
    ctypes.c_uint,
    ctypes.c_uint,
    ctypes.c_uint,
    ctypes.c_uint,
    ctypes.POINTER(ctypes.c_ulong),
]
user32.mouse_event.restype = None

gdi32.GetPixel.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.GetPixel.restype = wintypes.DWORD

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL


def set_dpi_aware() -> None:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass


def get_window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def get_process_path(hwnd: int) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""

    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(4096)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def list_candidate_windows(title: str, exe_name: str) -> list[tuple[int, str, str]]:
    candidates: list[tuple[int, str, str]] = []
    title_lower = title.lower()
    exe_lower = exe_name.lower()

    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        window_title = get_window_title(hwnd)
        if not window_title:
            return True
        process_path = get_process_path(hwnd)
        process_name = os.path.basename(process_path).lower()
        exact_title = window_title.lower() == title_lower
        lowered_title = window_title.lower()
        title_match = (
            title_lower in lowered_title
            and "property" not in lowered_title
            and "\u5c5e\u6027" not in window_title
        )
        exe_match = process_name == exe_lower
        if exe_match or exact_title or title_match:
            candidates.append((hwnd, window_title, process_path))
        return True

    if not user32.EnumWindows(EnumWindowsProc(callback), 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return candidates


def find_game_window(title: str, exe_name: str) -> int:
    candidates = list_candidate_windows(title, exe_name)
    if not candidates:
        raise RuntimeError(
            f"Could not find a visible '{title}' window. Start the game first, "
            f"or pass --window-title/--exe-name."
        )

    exe_matches = [
        item for item in candidates if os.path.basename(item[2]).lower() == exe_name.lower()
    ]
    exact_title_matches = [item for item in candidates if item[1].lower() == title.lower()]
    chosen = (exe_matches or exact_title_matches or candidates)[0]
    return chosen[0]


def is_target_window(hwnd: int, title: str, exe_name: str) -> bool:
    if not hwnd or not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        return False

    window_title = get_window_title(hwnd)
    if not window_title:
        return False

    lowered_title = window_title.lower()
    title_lower = title.lower()
    process_name = os.path.basename(get_process_path(hwnd)).lower()
    exact_title = lowered_title == title_lower
    title_match = (
        title_lower in lowered_title
        and "property" not in lowered_title
        and "\u5c5e\u6027" not in window_title
    )
    exe_match = process_name == exe_name.lower()
    return exe_match or exact_title or title_match


def get_window_rect(hwnd: int) -> RECT:
    rect = RECT()
    if dwmapi is not None:
        result = dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
            ctypes.byref(rect),
            ctypes.sizeof(rect),
        )
        if result == 0 and rect.width > 0 and rect.height > 0:
            return rect

    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    return rect


def ensure_game_window(context: GameContext) -> int:
    if not is_target_window(context.hwnd, context.window_title, context.exe_name):
        context.hwnd = find_game_window(context.window_title, context.exe_name)
    return context.hwnd


def capture_game_window(context: GameContext) -> RECT:
    ensure_game_window(context)
    rect = get_window_rect(context.hwnd)
    if rect.width <= 0 or rect.height <= 0 or rect.left <= -30000 or rect.top <= -30000:
        raise RuntimeError("Target game window was found, but its capture bounds are invalid.")
    context.rect = rect
    return rect


def scaled_point(rect: RECT, point: Point) -> tuple[int, int]:
    x = rect.left + round(point.x * rect.width / BASE_WIDTH)
    y = rect.top + round(point.y * rect.height / BASE_HEIGHT)
    return x, y


def click_at(
    context: GameContext,
    point_name: str,
    button: str,
    pause: float,
    dry_run: bool,
) -> None:
    if not dry_run:
        ensure_game_window(context)
        focus_window(context.hwnd, 0.05, dry_run)
    rect = capture_game_window(context)
    point = POINTS[point_name]
    x, y = scaled_point(rect, point)
    print(f"{button:>5} click {point_name:<13} at ({x}, {y})")
    if dry_run:
        time.sleep(min(pause, 0.05))
        return

    user32.SetCursorPos(x, y)
    time.sleep(0.03)
    if button == "right":
        user32.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, None)
        time.sleep(0.03)
        user32.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, None)
    else:
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, None)
        time.sleep(0.03)
        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, None)
    time.sleep(pause)


def colorref_to_rgb(color: int) -> tuple[int, int, int]:
    return color & 0xFF, (color >> 8) & 0xFF, (color >> 16) & 0xFF


def count_color_hits(
    rect: RECT,
    point_name: str,
    predicate,
    sample_offsets: tuple[int, ...] = (-24, -12, 0, 12, 24),
) -> int:
    hdc = user32.GetDC(0)
    if not hdc:
        return 0
    try:
        hits = 0
        base_point = POINTS[point_name]
        for offset_x in sample_offsets:
            for offset_y in sample_offsets:
                sample_point = Point(base_point.x + offset_x, base_point.y + offset_y)
                x, y = scaled_point(rect, sample_point)
                color = gdi32.GetPixel(hdc, x, y)
                if color == 0xFFFFFFFF:
                    continue
                if predicate(*colorref_to_rgb(color)):
                    hits += 1
        return hits
    finally:
        user32.ReleaseDC(0, hdc)


def is_red_button_color(red: int, green: int, blue: int) -> bool:
    return red >= 175 and green <= 120 and blue <= 150


def is_yellow_button_color(red: int, green: int, blue: int) -> bool:
    return red >= 185 and green >= 140 and blue <= 135


def is_teal_panel_color(red: int, green: int, blue: int) -> bool:
    return 75 <= red <= 175 and 150 <= green <= 240 and 150 <= blue <= 245


def detect_full_tank_popup(context: GameContext) -> bool:
    rect = capture_game_window(context)
    red_hits = count_color_hits(rect, "full_tank_confirm", is_red_button_color)
    yellow_hits = count_color_hits(rect, "full_tank_close", is_yellow_button_color)
    panel_hits = count_color_hits(rect, "full_tank_panel", is_teal_panel_color)
    return red_hits >= 3 and yellow_hits >= 3 and panel_hits >= 8


def handle_full_tank_popup(context: GameContext, args: argparse.Namespace, stage: str) -> bool:
    if not args.full_tank_check:
        return False
    if not detect_full_tank_popup(context):
        return False

    print(f"Full tank popup detected after {stage}; closing it.")
    click_at(context, "full_tank_close", "left", args.full_tank_dismiss_wait, args.dry_run)
    return True


def focus_window(hwnd: int, pause: float, dry_run: bool) -> None:
    if dry_run:
        return
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    time.sleep(pause)
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError(
            "Target game window was captured but could not be focused; refusing to click."
        )


def decompose_amount(amount: int) -> dict[int, int]:
    if amount <= 0:
        raise ValueError("--amount must be greater than zero.")
    if amount % 50 != 0:
        raise ValueError("--amount must be a multiple of 50.")

    best: tuple[int, int, int, int] | None = None
    for count_1000 in range(11):
        for count_200 in range(11):
            for count_50 in range(11):
                total = count_1000 * 1000 + count_200 * 200 + count_50 * 50
                if total != amount:
                    continue
                clicks = count_1000 + count_200 + count_50
                candidate = (clicks, -count_1000, -count_200, -count_50)
                if best is None or candidate < best:
                    best = candidate

    if best is None:
        raise ValueError(
            "--amount cannot be represented with 0-10 bets each of 50, 200, and 1000. "
            "Valid range is 50 through 12500, in representable combinations."
        )

    _clicks, neg_1000, neg_200, neg_50 = best
    return {1000: -neg_1000, 200: -neg_200, 50: -neg_50}


def counts_from_args(args: argparse.Namespace) -> dict[int, int]:
    direct_counts = {
        50: args.bet_50,
        200: args.bet_200,
        1000: args.bet_1000,
    }
    has_direct_counts = any(value is not None for value in direct_counts.values())

    if has_direct_counts and args.amount is not None:
        raise ValueError("Use either --amount or --bet-50/--bet-200/--bet-1000, not both.")

    if has_direct_counts:
        counts = {denom: value or 0 for denom, value in direct_counts.items()}
    else:
        counts = decompose_amount(args.amount if args.amount is not None else 50)

    for denom, count in counts.items():
        if count < 0 or count > 10:
            raise ValueError(f"--bet-{denom} must be between 0 and 10.")
    if sum(counts.values()) <= 0:
        raise ValueError("At least one bet is required.")
    return counts


def clear_bets(
    context: GameContext,
    counts: dict[int, int],
    pause: float,
    dry_run: bool,
    clear_all: bool,
) -> None:
    targets = ((50, "bet_50"), (200, "bet_200"), (1000, "bet_1000"))
    if not clear_all:
        targets = tuple((denom, point_name) for denom, point_name in targets if counts[denom] > 0)

    if not targets:
        print("Skipping clear because no target bet slots are selected.")
        return

    for _denom, point_name in targets:
        for _ in range(10):
            click_at(context, point_name, "right", pause, dry_run)


def place_bets(context: GameContext, counts: dict[int, int], pause: float, dry_run: bool) -> None:
    for denom, point_name in ((1000, "bet_1000"), (200, "bet_200"), (50, "bet_50")):
        for _ in range(counts[denom]):
            click_at(context, point_name, "left", pause, dry_run)


def collect_result_reward(context: GameContext, args: argparse.Namespace) -> None:
    reward_points = ("result_reward", "result_reward_alt")
    for index in range(args.reward_clicks):
        point_name = reward_points[index % len(reward_points)]
        pause = args.reward_click_delay if index < args.reward_clicks - 1 else args.reward_wait
        click_at(context, point_name, "left", pause, args.dry_run)


def open_purchase_panel(context: GameContext, args: argparse.Namespace) -> None:
    click_at(context, "shop", "left", args.open_delay, args.dry_run)
    click_at(context, "npc", "left", args.panel_delay, args.dry_run)


def run_purchase(hwnd: int, args: argparse.Namespace, counts: dict[int, int]) -> None:
    context = GameContext(hwnd=hwnd, window_title=args.window_title, exe_name=args.exe_name)
    ensure_game_window(context)
    focus_window(context.hwnd, args.focus_delay, args.dry_run)
    rect = capture_game_window(context)
    print(f"Using window rect: {rect.left}, {rect.top}, {rect.width}x{rect.height}")
    print(
        "Bets: "
        f"50 x {counts[50]}, 200 x {counts[200]}, 1000 x {counts[1000]} "
        f"(total {counts[50] * 50 + counts[200] * 200 + counts[1000] * 1000})"
    )

    if not args.already_in_panel:
        open_purchase_panel(context, args)

    stopped_due_full_tank = False

    for index in range(1, args.repeat + 1):
        print(f"\nPurchase {index}/{args.repeat}")
        if args.clear:
            clear_bets(context, counts, args.click_delay, args.dry_run, args.clear_all)
        place_bets(context, counts, args.click_delay, args.dry_run)
        click_at(context, "confirm_coin", "left", args.draw_wait, args.dry_run)
        collect_result_reward(context, args)
        if handle_full_tank_popup(context, args, "collecting the result reward"):
            if args.stop_on_full_tank:
                print("Stopping because the fish tank is full.")
                stopped_due_full_tank = True
                break
            print("Continuing after full tank popup; reopening the purchase panel.")
            open_purchase_panel(context, args)
            continue
        click_at(context, "skip", "left", args.after_skip_delay, args.dry_run)
        if handle_full_tank_popup(context, args, "pressing skip"):
            if args.stop_on_full_tank:
                print("Stopping because the fish tank is full.")
                stopped_due_full_tank = True
                break
            print("Continuing after full tank popup; reopening the purchase panel.")
            open_purchase_panel(context, args)
            continue

    if args.close_after and not stopped_due_full_tank:
        click_at(context, "close_shop", "left", args.click_delay, args.dry_run)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Automate Fantasy Aquarium fry purchases through the shop UI."
    )
    parser.add_argument(
        "--amount",
        type=int,
        default=None,
        help="Total amount to invest in one purchase. Uses 50/200/1000 bets, max 10 each. Defaults to 50.",
    )
    parser.add_argument("--bet-50", type=int, default=None, help="Number of 50 bets, 0-10.")
    parser.add_argument("--bet-200", type=int, default=None, help="Number of 200 bets, 0-10.")
    parser.add_argument("--bet-1000", type=int, default=None, help="Number of 1000 bets, 0-10.")
    parser.add_argument("--repeat", type=int, default=1, help="Number of purchases to run.")
    parser.add_argument(
        "--already-in-panel",
        action="store_true",
        help="Skip opening shop/NPC and assume the three-bet purchase panel is already visible.",
    )
    parser.add_argument(
        "--no-clear",
        dest="clear",
        action="store_false",
        help="Do not right-click the three bet slots to clear existing bets first.",
    )
    parser.set_defaults(clear=True)
    parser.add_argument(
        "--clear-all",
        action="store_true",
        help="Clear all three bet slots before betting. Slower, but safer after manual leftover bets.",
    )
    parser.add_argument("--close-after", action="store_true", help="Close the shop panel at the end.")
    parser.add_argument("--dry-run", action="store_true", help="Print clicks without sending input.")
    parser.add_argument("--window-title", default="Fantasy Aquarium", help="Target window title.")
    parser.add_argument("--exe-name", default="Fantasy Aquarium.exe", help="Target process exe name.")
    parser.add_argument("--focus-delay", type=float, default=0.5)
    parser.add_argument("--open-delay", type=float, default=0.8)
    parser.add_argument("--panel-delay", type=float, default=0.8)
    parser.add_argument("--click-delay", type=float, default=0.08)
    parser.add_argument("--draw-wait", type=float, default=1.6)
    parser.add_argument(
        "--reward-wait",
        "--ticket-wait",
        dest="reward_wait",
        type=float,
        default=1.0,
        help="Delay after collecting the result reward. --ticket-wait is kept as an alias.",
    )
    parser.add_argument(
        "--reward-clicks",
        type=int,
        default=2,
        help="Clicks on the result reward area before pressing skip. Covers ticket and money rewards.",
    )
    parser.add_argument("--reward-click-delay", type=float, default=0.35)
    parser.add_argument("--after-skip-delay", type=float, default=1.0)
    parser.add_argument(
        "--no-full-tank-check",
        dest="full_tank_check",
        action="store_false",
        help="Disable detection of the full fish tank popup.",
    )
    parser.set_defaults(full_tank_check=True)
    parser.add_argument(
        "--continue-on-full-tank",
        dest="stop_on_full_tank",
        action="store_false",
        help="Close the full tank popup but continue remaining repeats.",
    )
    parser.set_defaults(stop_on_full_tank=True)
    parser.add_argument("--full-tank-dismiss-wait", type=float, default=0.8)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.repeat < 1:
        parser.error("--repeat must be at least 1.")
    if args.reward_clicks < 1:
        parser.error("--reward-clicks must be at least 1.")
    if args.full_tank_dismiss_wait < 0:
        parser.error("--full-tank-dismiss-wait cannot be negative.")

    try:
        set_dpi_aware()
        counts = counts_from_args(args)
        hwnd = find_game_window(args.window_title, args.exe_name)
        run_purchase(hwnd, args, counts)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
