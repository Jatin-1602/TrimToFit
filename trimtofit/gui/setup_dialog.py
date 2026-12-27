"""'Finish setting up TrimToFit' dialog: shows missing tools and installs them with one click."""
import customtkinter as ctk

from trimtofit.utils import deps

STATUS_TEXT = {"missing": "Missing", "broken": "Not working"}


class SetupDialog(ctk.CTkToplevel):
    """Lists the given components, installs the ticked ones, then calls on_done(installed_ok)."""

    def __init__(self, master, names, status=None, on_done=None):
        super().__init__(master)
        from trimtofit.gui.views import run_in_background
        self._run = run_in_background
        self.names, self.on_done = list(names), on_done
        status = status or {}
        self.title("Finish setting up TrimToFit")
        self.geometry("560x330")
        self.resizable(False, False)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self.later)
        self.grid_columnconfigure(0, weight=1)
        self._cancel = None
        self.ok = False

        ctk.CTkLabel(self, text="A few parts need to be installed", font=("Roboto", 18, "bold")
                     ).grid(row=0, column=0, padx=22, pady=(20, 4), sticky="w")
        ctk.CTkLabel(self, text="TrimToFit can download and install them for you. "
                                "Nothing else on your PC is changed.",
                     text_color="gray", wraplength=500, justify="left"
                     ).grid(row=1, column=0, padx=22, pady=(0, 10), sticky="w")

        self.checks = {}
        box = ctk.CTkFrame(self)
        box.grid(row=2, column=0, padx=20, pady=4, sticky="ew")
        box.grid_columnconfigure(0, weight=1)
        for i, name in enumerate(self.names):
            spec = deps.TOOLS[name]
            var = ctk.BooleanVar(value=True)
            size = spec["size"] / 1048576
            text = f"{spec['label']} {spec['version']} — {spec['purpose']} ({size:.0f} MB download)"
            cb = ctk.CTkCheckBox(box, text=text, variable=var)
            cb.grid(row=i, column=0, padx=12, pady=8, sticky="w")
            if spec["required"]:
                cb.configure(state="disabled")
            ctk.CTkLabel(box, text=STATUS_TEXT.get(status.get(name), ""), text_color="#e0645c"
                         ).grid(row=i, column=1, padx=12)
            self.checks[name] = (var, cb)

        self.progress = ctk.CTkProgressBar(self)
        self.progress.grid(row=3, column=0, padx=20, pady=(14, 4), sticky="ew")
        self.progress.set(0)
        self.status = ctk.CTkLabel(self, text="", text_color="gray")
        self.status.grid(row=4, column=0, padx=20, pady=(0, 6))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.grid(row=5, column=0, padx=20, pady=(4, 16), sticky="e")
        self.later_btn = ctk.CTkButton(buttons, text="Later", width=110, fg_color="gray35",
                                       hover_color="gray30", command=self.later)
        self.later_btn.pack(side="left", padx=6)
        self.install_btn = ctk.CTkButton(buttons, text="Install now", width=140,
                                         command=self.install)
        self.install_btn.pack(side="left", padx=6)
        self.after(50, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.lift()
            self.focus_force()
        except Exception:
            pass

    def selected(self):
        return [n for n, (var, _) in self.checks.items() if var.get()]

    def install(self):
        names = self.selected()
        if not names:
            return self.later()
        for _, cb in self.checks.values():
            cb.configure(state="disabled")
        self.install_btn.configure(state="disabled")
        self.later_btn.configure(text="Cancel", command=self.cancel)

        def work(progress, cancel):
            for i, name in enumerate(names):
                # run_in_background passes one value per progress event, so send a tuple
                deps.install(name, lambda f, text, i=i: progress(((i + f) / len(names), text)),
                             cancel)
            return names

        self._cancel = self._run(self, work, self.finished, self.show_progress)

    def show_progress(self, value):
        fraction, text = value if isinstance(value, tuple) else (value, "")
        self.progress.set(fraction)
        if text:
            self.status.configure(text=text)

    def finished(self, kind, value):
        self._cancel = None
        if kind == "success":
            self.ok = True
            self.progress.set(1)
            self.status.configure(text="All set. TrimToFit is ready.", text_color="green")
            self.after(900, self.close)
            return
        self.progress.set(0)
        self.status.configure(
            text="Cancelled." if kind == "cancelled" else f"Could not install: {value}",
            text_color="gray" if kind == "cancelled" else "#e0645c", wraplength=500)
        self.install_btn.configure(state="normal", text="Try again")
        self.later_btn.configure(text="Later", command=self.later)
        for name, (_, cb) in self.checks.items():
            if not deps.TOOLS[name]["required"]:
                cb.configure(state="normal")

    def cancel(self):
        if self._cancel is not None:
            self._cancel.set()
            self.status.configure(text="Cancelling...")

    def later(self):
        if self._cancel is not None:
            return self.cancel()
        self.close()

    def close(self):
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        if self.on_done:
            self.on_done(self.ok)
