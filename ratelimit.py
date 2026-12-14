"""按时间段限速的小工具（白天/夜间两档）。"""
from datetime import datetime, time


def parse_hhmm(text: str):
    try:
        h, m = str(text).strip().split(":")[:2]
        h, m = int(h), int(m)
        if 0 <= h <= 23 and 0 <= m <= 59:
            return time(h, m)
    except (ValueError, AttributeError):
        pass
    return None


def in_window(now: time, start: time, end: time) -> bool:
    """支持跨午夜的窗口，例如 23:00-08:00。"""
    if start == end:
        return False
    if start < end:
        return start <= now < end
    return now >= start or now < end


def effective_rate_mbps(cfg, now: datetime = None) -> int:
    """当前应使用的限速（MB/s），0 表示不限。"""
    day = max(0, int(getattr(cfg, "rate_limit_mbps", 0) or 0))
    night = max(0, int(getattr(cfg, "rate_night_mbps", 0) or 0))
    if not night:
        return day
    start = parse_hhmm(getattr(cfg, "rate_night_start", "23:00"))
    end = parse_hhmm(getattr(cfg, "rate_night_end", "08:00"))
    if not start or not end:
        return day
    now = now or datetime.now()
    return night if in_window(now.time(), start, end) else day
