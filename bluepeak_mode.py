import msvcrt

from pathlib import Path
from threading import Lock


LOCK_FILE = Path(__file__).resolve().parent / ".bluepeak-mode.lock"

lock_handle = None

current_mode = None

lock_guard = Lock()


def claim_mode(mode: str):

    global lock_handle, current_mode

    with lock_guard:

        if current_mode == mode:
            return

        if current_mode is not None:
            raise RuntimeError(
                "Chat and maintenance cannot run together."
            )

        handle = open(LOCK_FILE, "a+b")

        try:

            handle.seek(0)

            msvcrt.locking(
                handle.fileno(),
                msvcrt.LK_NBLCK,
                1
            )

        except OSError:

            handle.close()

            raise RuntimeError(
                f"Cannot start {mode}. "
                "Stop the running chatbot or maintenance "
                "application first."
            ) from None

        lock_handle = handle

        current_mode = mode

        print(f"BluePeak {mode} mode activated.")