"""Enhanced CLI User Interface with AI features."""

import time
from .colors import *


class CLIUI:
    """Professional CLI interface with animations and AI features."""

    @staticmethod
    def spinner(chars: list = None, delay: float = 0.1):
        """Yield spinner frames."""
        if chars is None:
            chars = ["⣾", "⣽", "⣻", "⢿", "⡻", "⠟", "⠗", "⠯"]
        while True:
            for c in chars:
                yield c
                time.sleep(delay)

    @staticmethod
    def animate_loading(message: str, duration: float = 2.0):
        """Show animated loading with message."""
        import threading
        import sys
        
        frames = CLIUI.spinner()
        end_time = time.time() + duration
        
        def animate():
            while time.time() < end_time:
                frame = next(frames)
                sys.stdout.write(f"\r{highlight(frame)} {message} ")
                sys.stdout.flush()
            sys.stdout.write(f"\r{' ' * 20}\r")
            sys.stdout.flush()
        
        t = threading.Thread(target=animate, daemon=True)
        t.start()
        return t

    @staticmethod
    def progress_bar(current: int, total: int, prefix: str = "", 
                     suffix: str = "", length: int = 40, fill: str = "█") -> str:
        """Create a progress bar string."""
        if total <= 0:
            raise ValueError("total must be greater than zero")
        if current < 0 or current > total:
            raise ValueError("current must be between zero and total")
        if length <= 0:
            raise ValueError("length must be greater than zero")
        percent = 100 * (current / float(total))
        filled_length = int(length * current // total)
        bar = fill * filled_length + "-" * (length - filled_length)
        return f"{prefix} |{bar}| {percent:.1f}% {suffix}"

    @staticmethod
    def section(title: str, underline_char: str = "=") -> None:
        """Print a section header."""
        width = terminal_width()
        print(f"\n{subheader(title)}")
        print(f"{highlight(underline_char * width)}")

    @staticmethod
    def terminal_width() -> int:
        """Get terminal width, default to 80."""
        import shutil
        try:
            return shutil.get_terminal_size((80, 20)).columns
        except OSError:
            return 80

    @staticmethod
    def table(headers: list, rows: list, alignments: list = None) -> str:
        """Create a formatted table."""
        if alignments is None:
            alignments = ["left"] * len(headers)
        
        col_widths = [max(len(str(row[i]) if i < len(row) else headers[i]) 
                         for row in [headers] + rows) for i in range(len(headers))]
        
        # Adjust for terminal width
        total_width = sum(col_widths) + len(headers) + 1
        if total_width > CLIUI.terminal_width() - 4:
            scale = (CLIUI.terminal_width() - 6) / total_width
            col_widths = [max(8, int(w * scale)) for w in col_widths]
        
        # Header row
        header_str = " | ".join(
            f"{str(headers[i]):<{col_widths[i]}}" for i in range(len(headers))
        )
        
        # Separator
        sep = "-".join("-" * w for w in col_widths)
        
        # Data rows
        data_rows = []
        for row in rows:
            cells = []
            for i, (val, align) in enumerate(zip(row, alignments)):
                cell = str(val) if i < len(row) else ""
                if align == "center":
                    cells.append(f"{cell:^{col_widths[i]}}")
                elif align == "right":
                    cells.append(f"{cell:>{col_widths[i]}}")
                else:
                    cells.append(f"{cell:<{col_widths[i]}}")
            data_rows.append(" | ".join(cells))
        
        return "\n".join([header_str, sep] + data_rows)

    @staticmethod
    def step_progress(current: int, total: int, step_name: str = "Processing") -> None:
        """Show step progress."""
        bar = CLIUI.progress_bar(current, total, length=30)
        print(f"\r{info(f'{step_name}: {bar}')}")

    @staticmethod
    def section_access(title: str) -> None:
        """Print section access indicator."""
        print(f"\n{header('=' * CLIUI.terminal_width())}")
        print(f"{header(title)}")
        print(f"{header('=' * CLIUI.terminal_width())}")


# Quick access functions
def s(text: str) -> str:
    """Shortcut for success."""
    return success(text)


def e(text: str) -> str:
    """Shortcut for error."""
    return error(text)

def w(text: str) -> str:
    """Shortcut for warning."""
    return warning(text)

def i(text: str) -> str:
    """Shortcut for info."""
    return info(text)
