import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from tkmacosx import Button as MacButton
from MongoDB.admin_service import AdminService


class AdminDashboardFrame(tk.Frame):
    """Interactive Admin / Teacher Profile & Subject Analytics Dashboard."""

    PRIMARY = "#8a2e7f"
    PRIMARY_DARK = "#6b2163"
    ACCENT_GREEN = "#15803d"
    ACCENT_RED = "#b91c1c"
    ACCENT_AMBER = "#d97706"
    ACCENT_BLUE = "#2563eb"
    BG_LIGHT = "#f3f4f6"
    CARD_BG = "#ffffff"
    BORDER = "#e5e7eb"
    TEXT_DARK = "#111827"
    TEXT_MUTED = "#6b7280"

    def __init__(self, master, service=None, on_data_changed=None, **kwargs):
        super().__init__(master, bg=self.BG_LIGHT, **kwargs)
        self.service = service or AdminService()
        self.on_data_changed = on_data_changed
        self.current_subject = "Hindi"
        self.current_filter = "All"
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._populate_table())
        self.all_summary = {}

        self._build_ui()
        self.refresh_dashboard()

    # ------------------------------------------------------------------ #
    # UI Construction
    # ------------------------------------------------------------------ #
    def _build_ui(self):
        # 1. Top Teacher Profile & Subject Selector Strip
        profile_card = tk.Frame(
            self, bg=self.CARD_BG, highlightthickness=1, highlightbackground=self.BORDER
        )
        profile_card.pack(fill=tk.X, padx=24, pady=(14, 10))

        # Left: Avatar + Profile Info
        left_prof = tk.Frame(profile_card, bg=self.CARD_BG)
        left_prof.pack(side=tk.LEFT, padx=16, pady=12)

        self.avatar_canvas = tk.Canvas(
            left_prof, width=54, height=54, bg=self.CARD_BG, highlightthickness=0
        )
        self.avatar_canvas.pack(side=tk.LEFT, padx=(0, 14))

        info_box = tk.Frame(left_prof, bg=self.CARD_BG)
        info_box.pack(side=tk.LEFT)

        self.prof_name_lbl = tk.Label(
            info_box, text="Tanmay Khosla", fg=self.TEXT_DARK, bg=self.CARD_BG,
            font=("Helvetica", 16, "bold")
        )
        self.prof_name_lbl.pack(anchor="w")

        self.prof_meta_lbl = tk.Label(
            info_box, text="Admin / Senior Lecturer • Computer Science & AI",
            fg=self.TEXT_MUTED, bg=self.CARD_BG, font=("Helvetica", 11)
        )
        self.prof_meta_lbl.pack(anchor="w", pady=(2, 0))

        self.prof_email_lbl = tk.Label(
            info_box, text="admin@smartattendance.edu",
            fg=self.PRIMARY, bg=self.CARD_BG, font=("Helvetica", 10, "bold")
        )
        self.prof_email_lbl.pack(anchor="w")

        edit_prof_btn = MacButton(
            left_prof, text="✎ Edit Profile", command=self._open_edit_profile,
            fg=self.PRIMARY, bg="#fdf2f8", activebackground="#fce7f3",
            activeforeground=self.PRIMARY_DARK, width=110, height=30,
            borderless=1, font=("Helvetica", 11, "bold")
        )
        edit_prof_btn.pack(side=tk.LEFT, padx=(18, 0))

        # Right: DB Status + Subject Pills + Refresh
        right_ctrl = tk.Frame(profile_card, bg=self.CARD_BG)
        right_ctrl.pack(side=tk.RIGHT, padx=16, pady=12)

        self.db_status_lbl = tk.Label(
            right_ctrl, text="● MongoDB Connected", fg=self.ACCENT_GREEN,
            bg="#dcfce7", padx=10, pady=4, font=("Helvetica", 10, "bold")
        )
        self.db_status_lbl.pack(side=tk.RIGHT, padx=(10, 0))

        refresh_btn = MacButton(
            right_ctrl, text="↻ Refresh", command=self.refresh_dashboard,
            fg="#ffffff", bg="#374151", activebackground="#1f2937",
            activeforeground="#ffffff", width=95, height=32,
            borderless=1, font=("Helvetica", 11, "bold")
        )
        refresh_btn.pack(side=tk.RIGHT, padx=(10, 0))

        # Subject Pill Buttons
        subj_frame = tk.Frame(right_ctrl, bg="#f3f4f6", padx=4, pady=4)
        subj_frame.pack(side=tk.RIGHT)
        self.subject_buttons = {}
        for subj in ("Hindi", "English", "All Subjects"):
            btn = MacButton(
                subj_frame, text=subj,
                command=lambda s=subj: self._select_subject(s),
                width=105, height=30, borderless=1,
                font=("Helvetica", 11, "bold")
            )
            btn.pack(side=tk.LEFT, padx=2)
            self.subject_buttons[subj] = btn

        # 2. KPI Summary Cards Row
        kpi_row = tk.Frame(self, bg=self.BG_LIGHT)
        kpi_row.pack(fill=tk.X, padx=24, pady=(0, 10))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1, uniform="kpi")

        self.kpi_cards = {}
        kpi_specs = [
            ("enrolled", "Enrolled Students", "0", "Active: 0 | Zero: 0", self.PRIMARY),
            ("sessions", "Max Classes Logged", "0", "Total marks: 0", self.ACCENT_BLUE),
            ("average", "Average Attendance", "0.0", "Per student average", self.ACCENT_GREEN),
            ("top", "Top Attendee", "—", "Highest attendance", self.ACCENT_AMBER),
        ]
        for idx, (key, title, val, sub, color) in enumerate(kpi_specs):
            card = tk.Frame(
                kpi_row, bg=self.CARD_BG, highlightthickness=1, highlightbackground=self.BORDER
            )
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 6, 0 if idx == 3 else 6))

            strip = tk.Frame(card, bg=color, height=4)
            strip.pack(fill=tk.X, side=tk.TOP)

            body = tk.Frame(card, bg=self.CARD_BG)
            body.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

            tk.Label(body, text=title, fg=self.TEXT_MUTED, bg=self.CARD_BG,
                     font=("Helvetica", 11, "bold")).pack(anchor="w")
            val_lbl = tk.Label(body, text=val, fg=self.TEXT_DARK, bg=self.CARD_BG,
                               font=("Helvetica", 22, "bold"))
            val_lbl.pack(anchor="w", pady=(2, 2))
            sub_lbl = tk.Label(body, text=sub, fg=color, bg=self.CARD_BG,
                               font=("Helvetica", 10))
            sub_lbl.pack(anchor="w")

            self.kpi_cards[key] = (val_lbl, sub_lbl)

        # 3. Main Content Split: Left Table & Actions (62%) | Right Charts (38%)
        content_pane = tk.Frame(self, bg=self.BG_LIGHT)
        content_pane.pack(fill=tk.BOTH, expand=True, padx=24, pady=(0, 16))
        content_pane.columnconfigure(0, weight=62)
        content_pane.columnconfigure(1, weight=38)
        content_pane.rowconfigure(0, weight=1)

        # --- LEFT: Student Details Table + Search + Action Toolbar ---
        table_card = tk.Frame(
            content_pane, bg=self.CARD_BG, highlightthickness=1, highlightbackground=self.BORDER
        )
        table_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        # Toolbar Header (Title + Search + Filter)
        tbl_top = tk.Frame(table_card, bg=self.CARD_BG)
        tbl_top.pack(fill=tk.X, padx=14, pady=(12, 8))

        self.table_title_lbl = tk.Label(
            tbl_top, text="Hindi — Student Attendance Details",
            fg=self.TEXT_DARK, bg=self.CARD_BG, font=("Helvetica", 14, "bold")
        )
        self.table_title_lbl.pack(side=tk.LEFT)

        # Filter Combobox
        self.filter_combo = ttk.Combobox(
            tbl_top, values=["All", "Regular", "Low", "No Attendance"],
            state="readonly", width=14, font=("Helvetica", 11)
        )
        self.filter_combo.set("All")
        self.filter_combo.pack(side=tk.RIGHT, padx=(8, 0))
        self.filter_combo.bind("<<ComboboxSelected>>", lambda e: self._on_filter_change())

        # Search Entry
        search_box = tk.Entry(
            tbl_top, textvariable=self.search_var, width=20,
            fg=self.TEXT_DARK, bg="#f9fafb", insertbackground=self.TEXT_DARK,
            highlightthickness=1, highlightbackground="#d1d5db", highlightcolor=self.PRIMARY,
            font=("Helvetica", 11)
        )
        search_box.pack(side=tk.RIGHT, padx=(8, 0))
        tk.Label(tbl_top, text="Search:", fg=self.TEXT_MUTED, bg=self.CARD_BG,
                 font=("Helvetica", 11)).pack(side=tk.RIGHT)

        # Treeview
        tree_wrap = tk.Frame(table_card, bg=self.CARD_BG)
        tree_wrap.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 8))

        cols = ("roll_no", "name", "subject", "attendance", "rate", "status", "samples")
        self.tree = ttk.Treeview(tree_wrap, columns=cols, show="headings", selectmode="browse")

        headings = [
            ("roll_no", "Roll No", 95),
            ("name", "Student Name", 145),
            ("subject", "Subject", 75),
            ("attendance", "Classes", 70),
            ("rate", "Rate %", 70),
            ("status", "Status", 105),
            ("samples", "Face Samples", 90),
        ]
        for col_id, text, width in headings:
            self.tree.heading(col_id, text=text, command=lambda c=col_id: self._sort_tree(c, False))
            self.tree.column(col_id, width=width, anchor=tk.CENTER if col_id != "name" else tk.W)

        self.tree.tag_configure("regular", background="#f0fdf4")
        self.tree.tag_configure("low", background="#fffbeb")
        self.tree.tag_configure("zero", background="#fef2f2")

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # Admin Actions Footer Bar
        action_bar = tk.Frame(table_card, bg="#f9fafb", highlightthickness=1, highlightbackground=self.BORDER)
        action_bar.pack(fill=tk.X, side=tk.BOTTOM, padx=14, pady=(0, 12))

        btns = [
            ("+1 Present", self.ACCENT_GREEN, "#166534", lambda: self._adjust_attendance(1), 100),
            ("-1", self.ACCENT_AMBER, "#b45309", lambda: self._adjust_attendance(-1), 55),
            ("Set Count", self.ACCENT_BLUE, "#1d4ed8", self._set_exact_attendance, 95),
            ("Delete Student", self.ACCENT_RED, "#991b1b", self._delete_selected, 115),
            ("Export CSV", self.PRIMARY, self.PRIMARY_DARK, self._export_csv, 100),
            ("Reset Subject", "#4b5563", "#374151", self._reset_subject, 110),
        ]
        for text, bg, abg, cmd, w in btns:
            MacButton(
                action_bar, text=text, command=cmd, fg="#ffffff", bg=bg,
                activebackground=abg, activeforeground="#ffffff",
                width=w, height=32, borderless=1, font=("Helvetica", 11, "bold")
            ).pack(side=tk.LEFT, padx=5, pady=8)

        # --- RIGHT: Interactive Visual Analytics (Canvas Charts) ---
        chart_card = tk.Frame(
            content_pane, bg=self.CARD_BG, highlightthickness=1, highlightbackground=self.BORDER
        )
        chart_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        tk.Label(
            chart_card, text="Subject Analytics & Breakdown",
            fg=self.TEXT_DARK, bg=self.CARD_BG, font=("Helvetica", 14, "bold")
        ).pack(anchor="w", padx=14, pady=(12, 4))

        self.bar_canvas = tk.Canvas(chart_card, bg=self.CARD_BG, height=230, highlightthickness=0)
        self.bar_canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=(4, 6))
        self.bar_canvas.bind("<Configure>", lambda e: self._draw_charts())

        tk.Frame(chart_card, bg=self.BORDER, height=1).pack(fill=tk.X, padx=14, pady=4)

        self.donut_canvas = tk.Canvas(chart_card, bg=self.CARD_BG, height=175, highlightthickness=0)
        self.donut_canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=(4, 12))
        self.donut_canvas.bind("<Configure>", lambda e: self._draw_charts())

    # ------------------------------------------------------------------ #
    # Data & State Updates
    # ------------------------------------------------------------------ #
    def refresh_dashboard(self):
        connected = self.service.is_connected()
        if connected:
            self.db_status_lbl.config(text="● MongoDB Connected", fg=self.ACCENT_GREEN, bg="#dcfce7")
        else:
            self.db_status_lbl.config(text="● MongoDB Offline", fg=self.ACCENT_RED, bg="#fee2e2")

        self._load_profile()
        self.all_summary = self.service.get_all_subjects_summary()
        self._update_subject_buttons()
        self._update_kpis()
        self._populate_table()
        self._draw_charts()

    def _load_profile(self):
        prof = self.service.get_profile()
        name = prof.get("name", "Admin")
        self.prof_name_lbl.config(text=name)
        self.prof_meta_lbl.config(text=f"{prof.get('role', 'Teacher')}  •  {prof.get('department', '')}")
        self.prof_email_lbl.config(text=f"{prof.get('email', '')}  |  Subjects: {prof.get('subjects', '')}")

        # Draw crisp initials avatar
        self.avatar_canvas.delete("all")
        self.avatar_canvas.create_oval(2, 2, 52, 52, fill=self.PRIMARY, outline="")
        parts = [p[0].upper() for p in name.split() if p]
        initials = "".join(parts[:2]) or "AD"
        self.avatar_canvas.create_text(27, 27, text=initials, fill="#ffffff", font=("Helvetica", 18, "bold"))

    def _select_subject(self, subject):
        self.current_subject = subject
        self._update_subject_buttons()
        self._update_kpis()
        self._populate_table()
        self._draw_charts()

    def _update_subject_buttons(self):
        for subj, btn in self.subject_buttons.items():
            if subj == self.current_subject:
                btn.config(bg=self.PRIMARY, fg="#ffffff", activebackground=self.PRIMARY_DARK)
            else:
                btn.config(bg="#e5e7eb", fg=self.TEXT_DARK, activebackground="#d1d5db")

    def _get_active_records(self):
        if self.current_subject == "All Subjects":
            combined = []
            for s in ("Hindi", "English"):
                combined.extend(self.all_summary.get(s, {}).get("records", []))
            return combined
        return self.all_summary.get(self.current_subject, {}).get("records", [])

    def _update_kpis(self):
        if self.current_subject == "All Subjects":
            h = self.all_summary.get("Hindi", {})
            e = self.all_summary.get("English", {})
            total_st = max(h.get("total_students", 0), e.get("total_students", 0))
            total_marks = h.get("total_marks", 0) + e.get("total_marks", 0)
            max_sess = max(h.get("max_sessions", 0), e.get("max_sessions", 0))
            recs = self._get_active_records()
            avg = round(total_marks / len(recs), 2) if recs else 0.0
            top_rec = max(recs, key=lambda x: x["attendance"], default=None)
            top_name = f"{top_rec['name']} ({top_rec['subject']})" if top_rec and top_rec["attendance"] > 0 else "—"
            top_sub = f"{top_rec['attendance']} classes" if top_rec and top_rec["attendance"] > 0 else "No attendance yet"

            self.kpi_cards["enrolled"][0].config(text=str(total_st))
            self.kpi_cards["enrolled"][1].config(text=f"Hindi: {h.get('total_students', 0)} | English: {e.get('total_students', 0)}")
            self.kpi_cards["sessions"][0].config(text=str(max_sess))
            self.kpi_cards["sessions"][1].config(text=f"Combined marks: {total_marks}")
            self.kpi_cards["average"][0].config(text=str(avg))
            self.kpi_cards["average"][1].config(text="Across both subjects")
            self.kpi_cards["top"][0].config(text=top_name[:18])
            self.kpi_cards["top"][1].config(text=top_sub)
            self.table_title_lbl.config(text="All Subjects — Student Attendance Details")
        else:
            stats = self.all_summary.get(self.current_subject, {})
            total_st = stats.get("total_students", 0)
            active = stats.get("active_count", 0)
            zero = stats.get("zero_count", 0)
            max_s = stats.get("max_sessions", 0)
            marks = stats.get("total_marks", 0)
            avg = stats.get("avg_attendance", 0.0)
            top = stats.get("top_student", "—")

            self.kpi_cards["enrolled"][0].config(text=str(total_st))
            self.kpi_cards["enrolled"][1].config(text=f"Active: {active}  |  Zero: {zero}")
            self.kpi_cards["sessions"][0].config(text=str(max_s))
            self.kpi_cards["sessions"][1].config(text=f"Total marks logged: {marks}")
            self.kpi_cards["average"][0].config(text=str(avg))
            self.kpi_cards["average"][1].config(text="Classes per student")
            self.kpi_cards["top"][0].config(text=top[:18])
            self.kpi_cards["top"][1].config(text=f"Best in {self.current_subject}")
            self.table_title_lbl.config(text=f"{self.current_subject} — Student Attendance Details")

    def _on_filter_change(self):
        self.current_filter = self.filter_combo.get()
        self._populate_table()

    def _populate_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        query = self.search_var.get().strip().lower()
        recs = self._get_active_records()

        for r in recs:
            if query and query not in r["name"].lower() and query not in r["roll_no"].lower():
                continue
            if self.current_filter != "All" and r["status"] != self.current_filter:
                continue

            tag = "regular" if r["status"] == "Regular" else ("low" if r["status"] == "Low" else "zero")
            self.tree.insert(
                "", tk.END,
                values=(
                    r["roll_no"], r["name"], r["subject"], r["attendance"],
                    f"{r['percentage']}%", r["status"], r["samples"]
                ),
                tags=(tag,)
            )

    def _sort_tree(self, col, reverse):
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        try:
            items.sort(key=lambda t: float(t[0].replace("%", "")), reverse=reverse)
        except ValueError:
            items.sort(key=lambda t: t[0].lower(), reverse=reverse)
        for index, (_, k) in enumerate(items):
            self.tree.move(k, "", index)
        self.tree.heading(col, command=lambda: self._sort_tree(col, not reverse))

    # ------------------------------------------------------------------ #
    # Canvas Charts
    # ------------------------------------------------------------------ #
    def _draw_charts(self):
        self._draw_bar_chart()
        self._draw_donut_chart()

    def _draw_bar_chart(self):
        c = self.bar_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 80 or h < 80:
            return

        c.create_text(10, 10, anchor="nw", text="Attendance by Student",
                      fill=self.TEXT_DARK, font=("Helvetica", 11, "bold"))

        recs = self._get_active_records()
        if not recs:
            c.create_text(w // 2, h // 2, text="No records found", fill=self.TEXT_MUTED, font=("Helvetica", 11))
            return

        # Show up to 7 students sorted by attendance
        top_recs = sorted(recs, key=lambda x: x["attendance"], reverse=True)[:7]
        max_val = max((r["attendance"] for r in top_recs), default=1)
        max_val = max(max_val, 1)

        top_pad = 36
        bottom_pad = 14
        left_pad = 108
        right_pad = 40
        avail_h = max(h - top_pad - bottom_pad, 40)
        row_h = avail_h / len(top_recs)
        bar_h = min(20, max(10, row_h * 0.58))
        bar_max_w = max(w - left_pad - right_pad, 30)

        for i, r in enumerate(top_recs):
            cy = top_pad + i * row_h + row_h / 2
            label = f"{r['name'][:13]}"
            if self.current_subject == "All Subjects":
                label = f"{r['name'][:10]} ({r['subject'][0]})"
            c.create_text(left_pad - 8, cy, anchor="e", text=label,
                          fill=self.TEXT_DARK, font=("Helvetica", 10))

            # Background track
            c.create_rectangle(left_pad, cy - bar_h / 2, left_pad + bar_max_w, cy + bar_h / 2,
                               fill="#f3f4f6", outline="")

            fill_w = (r["attendance"] / max_val) * bar_max_w if r["attendance"] > 0 else 3
            color = self.ACCENT_GREEN if r["status"] == "Regular" else (
                self.ACCENT_AMBER if r["status"] == "Low" else "#ef4444"
            )
            c.create_rectangle(left_pad, cy - bar_h / 2, left_pad + fill_w, cy + bar_h / 2,
                               fill=color, outline="")
            c.create_text(left_pad + bar_max_w + 6, cy, anchor="w",
                          text=str(r["attendance"]), fill=self.TEXT_DARK, font=("Helvetica", 10, "bold"))

    def _draw_donut_chart(self):
        c = self.donut_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 80 or h < 80:
            return

        c.create_text(10, 6, anchor="nw", text="Attendance Status Distribution",
                      fill=self.TEXT_DARK, font=("Helvetica", 11, "bold"))

        recs = self._get_active_records()
        total = len(recs)
        if total == 0:
            c.create_text(w // 2, h // 2, text="No data", fill=self.TEXT_MUTED, font=("Helvetica", 11))
            return

        reg = sum(1 for r in recs if r["status"] == "Regular")
        low = sum(1 for r in recs if r["status"] == "Low")
        zero = sum(1 for r in recs if r["status"] == "No Attendance")

        size = min(w * 0.42, h - 42, 120)
        cx = 24 + size / 2
        cy = 30 + (h - 36) / 2
        x0, y0, x1, y1 = cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2

        slices = [
            ("Regular", reg, self.ACCENT_GREEN),
            ("Low", low, self.ACCENT_AMBER),
            ("No Attendance", zero, "#ef4444"),
        ]

        start = 90
        for _, count, color in slices:
            if count <= 0:
                continue
            extent = -(count / total) * 360
            if count == total:
                c.create_oval(x0, y0, x1, y1, fill=color, outline="#ffffff", width=2)
            else:
                c.create_arc(x0, y0, x1, y1, start=start, extent=extent,
                             fill=color, outline="#ffffff", width=2, style=tk.PIESLICE)
            start += extent

        # Inner cutout for donut look
        inner = size * 0.52
        c.create_oval(cx - inner / 2, cy - inner / 2, cx + inner / 2, cy + inner / 2,
                      fill=self.CARD_BG, outline="")
        c.create_text(cx, cy - 6, text=str(total), fill=self.TEXT_DARK, font=("Helvetica", 14, "bold"))
        c.create_text(cx, cy + 10, text="Total", fill=self.TEXT_MUTED, font=("Helvetica", 9))

        # Legend on the right
        lx = cx + size / 2 + 24
        ly = cy - 32
        for name, count, color in slices:
            pct = round((count / total) * 100)
            c.create_rectangle(lx, ly, lx + 12, ly + 12, fill=color, outline="")
            c.create_text(lx + 18, ly + 6, anchor="w",
                          text=f"{name}: {count} ({pct}%)",
                          fill=self.TEXT_DARK, font=("Helvetica", 11))
            ly += 26

    # ------------------------------------------------------------------ #
    # Admin Interactive Actions
    # ------------------------------------------------------------------ #
    def _get_selected_record(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select Student", "Please select a student row from the table first.")
            return None
        vals = self.tree.item(sel[0], "values")
        return {
            "roll_no": str(vals[0]),
            "name": str(vals[1]),
            "subject": str(vals[2]),
            "attendance": int(vals[3]),
        }

    def _adjust_attendance(self, delta):
        rec = self._get_selected_record()
        if not rec:
            return
        new_val = max(0, rec["attendance"] + delta)
        if self.service.update_attendance(rec["subject"], rec["roll_no"], rec["name"], new_val):
            self.refresh_dashboard()
            if self.on_data_changed:
                self.on_data_changed()

    def _set_exact_attendance(self):
        rec = self._get_selected_record()
        if not rec:
            return
        val = simpledialog.askinteger(
            "Set Attendance",
            f"Enter attendance count for {rec['name']} ({rec['subject']}):",
            initialvalue=rec["attendance"],
            minvalue=0,
            parent=self,
        )
        if val is not None:
            if self.service.update_attendance(rec["subject"], rec["roll_no"], rec["name"], val):
                self.refresh_dashboard()
                if self.on_data_changed:
                    self.on_data_changed()

    def _delete_selected(self):
        rec = self._get_selected_record()
        if not rec:
            return
        ok = messagebox.askyesno(
            "Confirm Delete",
            f"Remove '{rec['name']}' (Roll: {rec['roll_no']}) from MongoDB records?",
            parent=self,
        )
        if ok:
            self.service.delete_student(rec["subject"], rec["roll_no"], rec["name"], all_subjects=True)
            self.refresh_dashboard()
            if self.on_data_changed:
                self.on_data_changed()

    def _reset_subject(self):
        if self.current_subject == "All Subjects":
            messagebox.showinfo("Select Subject", "Please select a specific subject (Hindi or English) to reset.")
            return
        ok = messagebox.askyesno(
            "Reset Subject Attendance",
            f"Are you sure you want to reset ALL attendance counts in '{self.current_subject}' to 0?",
            parent=self,
        )
        if ok:
            self.service.reset_subject_attendance(self.current_subject)
            self.refresh_dashboard()
            if self.on_data_changed:
                self.on_data_changed()

    def _export_csv(self):
        target_subj = "Hindi" if self.current_subject == "All Subjects" else self.current_subject
        path = filedialog.asksaveasfilename(
            parent=self,
            title=f"Export {target_subj} Attendance Report",
            defaultextension=".csv",
            initialfile=f"{target_subj}_Attendance_Report.csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if path:
            self.service.sync_subject_csv(target_subj, custom_path=path)
            messagebox.showinfo("Export Complete", f"Report saved to:\n{path}", parent=self)

    def _open_edit_profile(self):
        prof = self.service.get_profile()
        dlg = tk.Toplevel(self)
        dlg.title("Edit Teacher / Admin Profile")
        dlg.geometry("420x350")
        dlg.configure(bg=self.CARD_BG)
        dlg.resizable(False, False)
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        tk.Label(dlg, text="Teacher / Admin Profile", fg="#ffffff", bg=self.PRIMARY,
                 font=("Helvetica", 14, "bold"), height=2).pack(fill=tk.X)

        form = tk.Frame(dlg, bg=self.CARD_BG)
        form.pack(fill=tk.BOTH, expand=True, padx=24, pady=16)

        fields = [
            ("Full Name", "name"),
            ("Role / Title", "role"),
            ("Department", "department"),
            ("Email", "email"),
            ("Assigned Subjects", "subjects"),
        ]
        entries = {}
        for idx, (label, key) in enumerate(fields):
            tk.Label(form, text=label, fg=self.TEXT_DARK, bg=self.CARD_BG,
                     font=("Helvetica", 11, "bold")).grid(row=idx, column=0, sticky="w", pady=7)
            ent = tk.Entry(form, width=26, fg=self.TEXT_DARK, bg="#f9fafb",
                           highlightthickness=1, highlightbackground="#d1d5db",
                           font=("Helvetica", 11))
            ent.insert(0, prof.get(key, ""))
            ent.grid(row=idx, column=1, sticky="ew", padx=(12, 0), pady=7)
            entries[key] = ent

        def save():
            self.service.save_profile(
                entries["name"].get(),
                entries["role"].get(),
                entries["department"].get(),
                entries["email"].get(),
                entries["subjects"].get(),
            )
            self._load_profile()
            dlg.destroy()

        btn_row = tk.Frame(dlg, bg=self.CARD_BG)
        btn_row.pack(fill=tk.X, padx=24, pady=(0, 16))
        MacButton(
            btn_row, text="Save Profile", command=save, fg="#ffffff", bg=self.PRIMARY,
            activebackground=self.PRIMARY_DARK, activeforeground="#ffffff",
            width=140, height=34, borderless=1, font=("Helvetica", 12, "bold")
        ).pack(side=tk.RIGHT)
        MacButton(
            btn_row, text="Cancel", command=dlg.destroy, fg=self.TEXT_DARK, bg="#e5e7eb",
            activebackground="#d1d5db", activeforeground=self.TEXT_DARK,
            width=100, height=34, borderless=1, font=("Helvetica", 12, "bold")
        ).pack(side=tk.RIGHT, padx=(0, 10))
