import sys
import tkinter as tk

try:
    if sys.platform == "darwin":
        from tkmacosx import Button as MacButton
    else:
        raise ImportError("tkmacosx is only used on macOS")
except ImportError:
    class MacButton(tk.Button):
        """Cross-platform fallback for tkmacosx.Button using standard tkinter.Button."""

        _MAC_ONLY_OPTS = (
            "borderless",
            "focusthickness",
            "focuscolor",
            "overbackground",
            "overforeground",
        )

        def __init__(self, master=None, **kwargs):
            kwargs = self._translate_kwargs(kwargs, is_init=True)
            super().__init__(master, **kwargs)

        def configure(self, cnf=None, **kw):
            kw = self._translate_kwargs(kw, is_init=False)
            return super().configure(cnf, **kw)

        config = configure

        @classmethod
        def _translate_kwargs(cls, kwargs, is_init=False):
            cleaned = dict(kwargs)
            for opt in cls._MAC_ONLY_OPTS:
                cleaned.pop(opt, None)

            # tkmacosx specifies width/height in pixels; standard tk.Button uses text units.
            px_w = cleaned.pop("width", None)
            px_h = cleaned.pop("height", None)
            if isinstance(px_w, int) and px_w > 40:
                cleaned["width"] = max(4, round(px_w / 9))
            elif px_w is not None:
                cleaned["width"] = px_w

            if isinstance(px_h, int) and px_h > 10:
                cleaned["height"] = 1
                cleaned.setdefault("pady", max(2, (px_h - 22) // 2))
            elif px_h is not None:
                cleaned["height"] = px_h

            if is_init:
                cleaned.setdefault("relief", tk.FLAT)
                cleaned.setdefault("bd", 0)
                cleaned.setdefault("cursor", "hand2")
            return cleaned


def open_camera_modal(
    master,
    title,
    on_frame,
    stop_button_text="Finish",
    show_progress=False,
    video_width=640,
    video_height=480,
):
    """Open a low-lag threaded Tkinter webcam preview modal.

    on_frame(bgr_frame) runs in a background worker thread and returns:
        (overlays, status_text, progress_pct, should_stop)
    where overlays is a list of (x, y, w, h, bgr_color, label) tuples.
    """
    import sys
    import threading
    import time
    import cv2
    from tkinter import ttk
    from PIL import Image, ImageTk

    def _open_capture():
        if sys.platform == "darwin" and hasattr(cv2, "CAP_AVFOUNDATION"):
            c = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)
            if c.isOpened():
                return c
            c.release()
        elif sys.platform == "win32" and hasattr(cv2, "CAP_DSHOW"):
            c = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if c.isOpened():
                return c
            c.release()
        return cv2.VideoCapture(0)

    dlg = tk.Toplevel(master)
    dlg.title(title)
    dlg.configure(bg="#111827")
    dlg.resizable(False, False)
    dlg.transient(master)

    status_var = tk.StringVar(value="Opening camera...")
    status_lbl = tk.Label(
        dlg,
        textvariable=status_var,
        fg="#f9fafb",
        bg="#1f2937",
        font=("Helvetica", 13, "bold"),
        pady=8,
    )
    status_lbl.pack(fill=tk.X)

    video_lbl = tk.Label(dlg, bg="#000000", width=video_width, height=video_height)
    video_lbl.pack(padx=10, pady=10)

    progress_bar = None
    if show_progress:
        progress_bar = ttk.Progressbar(dlg, length=video_width - 40, orient=tk.HORIZONTAL, mode="determinate")
        progress_bar.pack(pady=(0, 8))

    lock = threading.Lock()
    state = {
        "running": True,
        "photo": None,
        "cap": None,
        "camera_error": None,
        "frame_seq": 0,
        "latest_frame": None,
        "last_drawn_seq": -1,
        "overlays": [],
        "status_text": "Opening camera...",
        "pct": 0 if show_progress else None,
        "should_stop": False,
    }

    def capture_loop():
        cap = None
        try:
            cap = _open_capture()
            if not state["running"]:
                return
            if not cap.isOpened():
                with lock:
                    state["camera_error"] = "Unable to access webcam. Please check camera permissions."
                    state["should_stop"] = True
                return

            cap.set(cv2.CAP_PROP_FRAME_WIDTH, video_width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, video_height)
            cap.set(cv2.CAP_PROP_FPS, 30)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            while state["running"]:
                ret, raw = cap.read()
                if not ret or raw is None:
                    time.sleep(0.01)
                    continue
                flipped = cv2.flip(raw, 1)
                h, w = flipped.shape[:2]
                if w != video_width or h != video_height:
                    flipped = cv2.resize(flipped, (video_width, video_height), interpolation=cv2.INTER_LINEAR)
                with lock:
                    state["latest_frame"] = flipped
                    state["frame_seq"] += 1
        finally:
            if cap is not None and cap.isOpened():
                cap.release()

    def process_loop():
        last_seq = -1
        while state["running"]:
            with lock:
                seq = state["frame_seq"]
                frame = state["latest_frame"]
            if frame is None or seq == last_seq:
                time.sleep(0.005)
                continue
            last_seq = seq
            try:
                overlays, status_text, pct, should_stop = on_frame(frame.copy())
            except Exception as exc:
                overlays, status_text, pct, should_stop = [], f"Error: {exc}", None, False
            with lock:
                state["overlays"] = overlays
                state["status_text"] = status_text
                state["pct"] = pct
                state["should_stop"] = should_stop
            if should_stop:
                break

    cap_thread = threading.Thread(target=capture_loop, daemon=True)
    proc_thread = threading.Thread(target=process_loop, daemon=True)
    cap_thread.start()
    proc_thread.start()

    def close_modal(_event=None):
        if not state["running"]:
            return
        state["running"] = False
        cap_thread.join(timeout=2.0)
        proc_thread.join(timeout=1.0)
        if dlg.winfo_exists():
            dlg.destroy()

    stop_btn = MacButton(
        dlg,
        text=stop_button_text,
        command=close_modal,
        fg="#ffffff",
        bg="#b91c1c",
        activebackground="#991b1b",
        activeforeground="#ffffff",
        width=200,
        height=36,
        borderless=1,
        font=("Helvetica", 12, "bold"),
    )
    stop_btn.pack(pady=(0, 12))

    dlg.protocol("WM_DELETE_WINDOW", close_modal)
    dlg.bind("<Escape>", close_modal)
    dlg.bind("q", close_modal)
    dlg.bind("Q", close_modal)

    def tick():
        if not state["running"] or not dlg.winfo_exists():
            return
        with lock:
            seq = state["frame_seq"]
            frame = state["latest_frame"]
            overlays = list(state["overlays"])
            status_text = state["status_text"]
            pct = state["pct"]
            should_stop = state["should_stop"]

        status_var.set(status_text)
        if progress_bar is not None and pct is not None:
            progress_bar["value"] = pct

        if frame is not None and seq != state["last_drawn_seq"]:
            state["last_drawn_seq"] = seq
            display = frame.copy() if overlays else frame
            for (x, y, w, h, color, label) in overlays:
                cv2.rectangle(display, (x, y), (x + w, y + h), color, 2, cv2.LINE_AA)
                if label:
                    cv2.putText(
                        display,
                        label,
                        (x, max(22, y - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        color,
                        2,
                        cv2.LINE_AA,
                    )

            rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
            photo = ImageTk.PhotoImage(image=Image.fromarray(rgb))
            state["photo"] = photo
            video_lbl.configure(image=photo)

        if should_stop:
            dlg.after(200, close_modal)
            return
        dlg.after(16, tick)

    dlg.update_idletasks()
    dlg.lift()
    dlg.focus_force()
    dlg.grab_set()
    dlg.after(16, tick)
    master.wait_window(dlg)
    if state["camera_error"]:
        raise RuntimeError(state["camera_error"])
