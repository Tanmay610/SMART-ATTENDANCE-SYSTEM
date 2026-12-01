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
