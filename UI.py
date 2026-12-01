import tkinter as tk
from tkinter import filedialog, messagebox as mess
import os
import csv
import queue
from threading import Thread
from tkinter import ttk
from PIL import Image, ImageTk
import datetime

from ui_widgets import MacButton
from app_paths import ensure_writable_data, resource_path, data_path
from Generate_Dataset import Enroll_From_Images, Generate_Data
from Model_train import Model_Training
from Recognizer import Recognition, recognize_image_file, warmup_recognition
from MongoDB.admin_service import AdminService
from admin_dashboard import AdminDashboardFrame

ensure_writable_data()
# Pre-warm FaceNet, classifier, detector, and DB client in background for instant camera launch
Thread(target=warmup_recognition, daemon=True).start()


window = tk.Tk()
window.title("Smart Attendance System - Khosla")


class FullScreenApp(object):
    def __init__(self, master, **kwargs):
        self.master = master
        pad = 3
        self._geom = '200x200+0+0'
        master.geometry("{0}x{1}+0+0".format(
            master.winfo_screenwidth() - pad, master.winfo_screenheight() - pad))
        master.bind('<Escape>', self.toggle_geom)

    def toggle_geom(self, event):
        geom = self.master.winfo_geometry()
        self.master.geometry(self._geom)
        self._geom = geom


app = FullScreenApp(window)
admin_service = AdminService()

# Configure TTK Style for modern Treeview & Progressbar
style = ttk.Style()
style.theme_use('clam')
style.configure('Treeview',
                background='#ffffff',
                foreground='#111827',
                rowheight=26,
                fieldbackground='#ffffff',
                font=('Helvetica', 11))
style.configure('Treeview.Heading',
                background='#8a2e7f',
                foreground='#ffffff',
                relief='flat',
                font=('Helvetica', 11, 'bold'))
style.map('Treeview.Heading', background=[('active', '#712367')])

# ==============================================================================
# TOP NAVIGATION HEADER BAR (with rightmost corner Switch Button)
# ==============================================================================
header_bar = tk.Frame(window, bg="#712367", height=64)
header_bar.pack(fill=tk.X, side=tk.TOP)
header_bar.pack_propagate(False)

# Left: Brand Title & Mode Pill
brand_box = tk.Frame(header_bar, bg="#712367")
brand_box.pack(side=tk.LEFT, padx=22)

tk.Label(
    brand_box, text="Smart Attendance System", fg="#ffffff", bg="#712367",
    font=('Helvetica', 22, 'bold')
).pack(side=tk.LEFT)

mode_badge = tk.Label(
    brand_box, text="● Attendance Portal", fg="#bbf7d0", bg="#581c51",
    padx=10, pady=4, font=('Helvetica', 11, 'bold')
)
mode_badge.pack(side=tk.LEFT, padx=(14, 0))

# Rightmost corner: Switch Profile / View Button
right_header = tk.Frame(header_bar, bg="#712367")
right_header.pack(side=tk.RIGHT, padx=20)

current_view = "portal"  # "portal" or "admin"


def switch_view():
    global current_view
    if current_view == "portal":
        current_view = "admin"
        portal_frame.pack_forget()
        admin_frame.refresh_dashboard()
        admin_frame.pack(fill=tk.BOTH, expand=True)
        switch_btn.config(text="⇄ Switch to Attendance Portal", bg="#15803d", activebackground="#166534")
        mode_badge.config(text="● Admin / Teacher Profile", fg="#fde68a")
    else:
        current_view = "portal"
        admin_frame.pack_forget()
        portal_frame.pack(fill=tk.BOTH, expand=True)
        switch_btn.config(text="⇄ Switch to Admin / Teacher", bg="#111827", activebackground="#1f2937")
        mode_badge.config(text="● Attendance Portal", fg="#bbf7d0")


switch_btn = MacButton(
    right_header,
    text="⇄ Switch to Admin / Teacher",
    command=switch_view,
    fg="#ffffff",
    bg="#111827",
    activebackground="#1f2937",
    activeforeground="#ffffff",
    width=235,
    height=38,
    borderless=1,
    font=('Helvetica', 12, 'bold')
)
switch_btn.pack(side=tk.RIGHT)

# Live Date & Clock next to Switch Button
clock_lbl = tk.Label(
    right_header, text="", fg="#f3e8ff", bg="#581c51",
    padx=12, pady=6, font=('Helvetica', 12, 'bold')
)
clock_lbl.pack(side=tk.RIGHT, padx=(0, 14))


def tick_clock():
    now_str = datetime.datetime.now().strftime('%d %B %Y  |  %I:%M:%S %p')
    clock_lbl.config(text=now_str)
    window.after(1000, tick_clock)


tick_clock()

# ==============================================================================
# MAIN CONTENT CONTAINER
# ==============================================================================
content_container = tk.Frame(window, bg="#f3f4f6")
content_container.pack(fill=tk.BOTH, expand=True)


# ==============================================================================
# VIEW 1: ATTENDANCE & ENROLLMENT PORTAL
# ==============================================================================
class BackgroundFrame(tk.Frame):
    def __init__(self, master, *pargs):
        super().__init__(master, *pargs)
        self.image = Image.open(resource_path("landscape.png"))
        self.img_copy = self.image.copy()
        self.background_image = ImageTk.PhotoImage(self.image)
        self.background = tk.Label(self, image=self.background_image)
        self.background.pack(fill=tk.BOTH, expand=tk.YES)
        self.background.bind('<Configure>', self._resize_image)

    def _resize_image(self, event):
        if event.width < 10 or event.height < 10:
            return
        self.image = self.img_copy.resize((event.width, event.height))
        self.background_image = ImageTk.PhotoImage(self.image)
        self.background.configure(image=self.background_image)


portal_frame = BackgroundFrame(content_container)
portal_frame.pack(fill=tk.BOTH, expand=True)

# Left Card: Already Registered
frame1 = tk.Frame(portal_frame, bg="#ffffff", highlightthickness=1, highlightbackground="#e5e7eb")
frame1.place(relx=0.06, rely=0.06, relwidth=0.39, relheight=0.88)

head1 = tk.Label(frame1, text="For Already Registered", fg="white", bg="#8a2e7f",
                 font=('Helvetica', 16, 'bold'), height=2)
head1.pack(fill=tk.X, side=tk.TOP)

# Right Card: New Enrollment
frame2 = tk.Frame(portal_frame, bg="#ffffff", highlightthickness=1, highlightbackground="#e5e7eb")
frame2.place(relx=0.55, rely=0.06, relwidth=0.39, relheight=0.88)

head2 = tk.Label(frame2, text="For New Enrollment", fg="white", bg="#8a2e7f",
                 font=('Helvetica', 16, 'bold'), height=2)
head2.pack(fill=tk.X, side=tk.TOP)

# ----------------- RIGHT CARD (Enrollment) -----------------
lbl = tk.Label(frame2, text="Enter Roll Number", width=22, height=1, fg="white", bg="#8a2e7f",
               font=('Helvetica', 12, 'bold'))
lbl.place(relx=0.25, rely=0.12)

txt = tk.Entry(frame2, width=22, fg="#111827", bg="#f9fafb", insertbackground="#111827",
               highlightbackground="#9ca3af", highlightcolor="#8a2e7f", highlightthickness=1,
               font=('Helvetica', 13))
txt.place(relx=0.25, rely=0.18)

lbl2 = tk.Label(frame2, text="Enter Student's Name", width=22, height=1, fg="white", bg="#8a2e7f",
                font=('Helvetica', 12, 'bold'))
lbl2.place(relx=0.25, rely=0.28)

txt2 = tk.Entry(frame2, width=22, fg="#111827", bg="#f9fafb", insertbackground="#111827",
                highlightbackground="#9ca3af", highlightcolor="#8a2e7f", highlightthickness=1,
                font=('Helvetica', 13))
txt2.place(relx=0.25, rely=0.34)


def get_data():
    Name = txt2.get().strip()
    Roll = txt.get().strip()
    if not Name or not Roll:
        mess.showwarning("Input Error", "Please enter both Roll Number and Name")
        return
    try:
        count = Generate_Data(Name, Roll, master=window)
        if count > 0:
            train_status_lbl.config(text=f"Captured {count} samples for {Name}. Click Train The Model.", fg="#15803d")
        else:
            train_status_lbl.config(text="Capture stopped with 0 samples.", fg="#d97706")
    except Exception as exc:
        mess.showerror("Camera Error", str(exc))


def upload_enrollment_photos():
    Name = txt2.get().strip()
    Roll = txt.get().strip()
    if not Name or not Roll:
        mess.showwarning("Input Error", "Please enter both Roll Number and Name")
        return
    paths = filedialog.askopenfilenames(
        title="Select Student Face Image(s)",
        filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.webp")],
    )
    if not paths:
        return
    saved = Enroll_From_Images(Name, Roll, paths)
    if saved > 0:
        train_status_lbl.config(text=f"Saved {saved} sample(s) for {Name}. Click Train The Model.", fg="#15803d")
        mess.showinfo("Images Uploaded", f"Added {saved} face sample(s) for {Name} (Roll: {Roll}).\nNow click 'Train The Model'.")
    else:
        mess.showwarning("No Valid Images", "Could not read any valid images from selection.")


takeImg = MacButton(frame2, text="Take Images", command=get_data,
                    fg="#ffffff", bg="#8a2e7f", activebackground="#712367", activeforeground="#ffffff",
                    width=145, height=38, borderless=1, font=('Helvetica', 12, 'bold'))
takeImg.place(relx=0.14, rely=0.44)

uploadImg = MacButton(frame2, text="Upload Photos", command=upload_enrollment_photos,
                      fg="#ffffff", bg="#6b21a8", activebackground="#581c87", activeforeground="#ffffff",
                      width=145, height=38, borderless=1, font=('Helvetica', 12, 'bold'))
uploadImg.place(relx=0.52, rely=0.44)

# Progress Bar & Training
train_status_lbl = tk.Label(frame2, text="Model Status: Ready", fg="#6b7280", bg="#ffffff",
                            font=('Helvetica', 11, 'bold'), anchor=tk.CENTER)
train_status_lbl.place(relx=0.08, rely=0.56, relwidth=0.84)

_training_state = {"running": False, "queue": queue.Queue()}


def _poll_training_queue():
    q = _training_state["queue"]
    done = False
    while not q.empty():
        kind, pct, msg = q.get_nowait()
        if kind == "progress":
            progress['value'] = pct
            color = "#15803d" if pct >= 100 else "#d97706"
            train_status_lbl.config(text=f"Model Status: {msg}", fg=color)
            if pct >= 100:
                done = True
        elif kind == "error":
            progress['value'] = 0
            train_status_lbl.config(text="Model Status: Training Failed", fg="#b91c1c")
            mess.showerror("Training Error", msg)
            done = True

    if done:
        _training_state["running"] = False
        trainImg.config(state=tk.NORMAL)
    elif _training_state["running"]:
        window.after(80, _poll_training_queue)


def _run_training(q):
    try:
        def on_progress(pct, msg):
            q.put(("progress", pct, msg))

        Model_Training(progress_callback=on_progress)
    except Exception as exc:
        q.put(("error", 0, str(exc)))


def bar():
    if _training_state["running"]:
        return
    _training_state["running"] = True
    _training_state["queue"] = queue.Queue()
    trainImg.config(state=tk.DISABLED)
    progress['value'] = 0
    train_status_lbl.config(text="Model Status: Starting training...", fg="#d97706")
    Thread(target=_run_training, args=(_training_state["queue"],), daemon=True).start()
    window.after(80, _poll_training_queue)


trainImg = MacButton(frame2, text="Train The Model", fg="#ffffff", bg="#507d2a",
                     activebackground="#3b5d1f", activeforeground="#ffffff",
                     command=bar, width=300, height=42, borderless=1,
                     font=('Helvetica', 14, 'bold'))
trainImg.place(relx=0.18, rely=0.63)

progress = ttk.Progressbar(frame2, length=260, orient=tk.HORIZONTAL, mode='determinate')
progress.place(relx=0.22, rely=0.75)

# Watermark label in bottom right corner
watermark_lbl = tk.Label(frame2, text="Designed & Developed by Tanmay Khosla", fg="#9ca3af", bg="#ffffff",
                         font=('Helvetica', 10, 'italic'))
watermark_lbl.place(relx=0.32, rely=0.92)

# ----------------- LEFT CARD (Attendance) -----------------
lbl3 = tk.Label(frame1, text="Select Class", width=20, fg="white", bg="#8a2e7f",
                height=1, font=('Helvetica', 12, 'bold'))
lbl3.place(relx=0.28, rely=0.10)

v = tk.IntVar()
v.set(1)
selection = 1


def ShowChoice():
    global selection
    selection = v.get()
    Show_attendance(silent=True)


first = tk.Radiobutton(frame1, text="Hindi", variable=v, command=ShowChoice, value=1,
                       bg="#ffffff", fg="#111827", activebackground="#ffffff", activeforeground="#8a2e7f",
                       selectcolor="#ffffff", font=('Helvetica', 13, 'bold'))
first.place(relx=0.28, rely=0.17)

second = tk.Radiobutton(frame1, text="English", variable=v, command=ShowChoice, value=2,
                        bg="#ffffff", fg="#111827", activebackground="#ffffff", activeforeground="#8a2e7f",
                        selectcolor="#ffffff", font=('Helvetica', 13, 'bold'))
second.place(relx=0.55, rely=0.17)


def Recognizer():
    try:
        marked = Recognition(selection, master=window)
        Show_attendance()
        if "admin_frame" in globals():
            admin_frame.refresh_dashboard()
        if marked:
            names = ", ".join(f"{m['name']} ({m['roll_no']})" for m in marked)
            mess.showinfo("Attendance Marked", f"Marked present: {names}")
    except Exception as exc:
        mess.showerror("Recognition Error", str(exc))


def Recognize_photo():
    path = filedialog.askopenfilename(
        title="Select Photo to Mark Attendance",
        filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.webp")],
    )
    if not path:
        return
    try:
        marked, faces_found = recognize_image_file(selection, path)
        Show_attendance()
        if "admin_frame" in globals():
            admin_frame.refresh_dashboard()
        if marked:
            names = "\n".join(f"• {m['name']} (Roll: {m['roll_no']}, Match: {int(m['score'] * 100)}%)" for m in marked)
            mess.showinfo("Attendance Marked", f"Attendance updated for:\n{names}")
        else:
            mess.showwarning(
                "No Match Found",
                f"Checked {faces_found} face(s) in the photo, but none matched an enrolled student with high confidence.\n"
                "Make sure you enrolled the student and clicked 'Train The Model'.",
            )
    except Exception as exc:
        mess.showerror("Photo Recognition Error", str(exc))


trackImg = MacButton(frame1, text="Take Attendance", fg="#ffffff", bg="#507d2a",
                     activebackground="#3b5d1f", activeforeground="#ffffff",
                     command=Recognizer, width=165, height=40, borderless=1,
                     font=('Helvetica', 13, 'bold'))
trackImg.place(relx=0.10, rely=0.25)

photoTrackImg = MacButton(frame1, text="Mark from Photo", fg="#ffffff", bg="#2563eb",
                          activebackground="#1d4ed8", activeforeground="#ffffff",
                          command=Recognize_photo, width=155, height=40, borderless=1,
                          font=('Helvetica', 13, 'bold'))
photoTrackImg.place(relx=0.52, rely=0.25)

# Treeview & Scrollbar
tree_container = tk.Frame(frame1, bg="#ffffff")
tree_container.place(relx=0.06, rely=0.41, relwidth=0.88, relheight=0.38)

tv = ttk.Treeview(tree_container, columns=('roll_no', 'name', 'attendance'),
                  selectmode='browse', show=["headings"])
tv.column('roll_no', width=110, anchor=tk.CENTER)
tv.column('name', width=150, anchor=tk.CENTER)
tv.column('attendance', width=110, anchor=tk.CENTER)

tv.heading('roll_no', text='Roll Number')
tv.heading('name', text='Name')
tv.heading('attendance', text='Attendance')

scroll = ttk.Scrollbar(tree_container, orient='vertical', command=tv.yview)
tv.configure(yscrollcommand=scroll.set)

tv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
scroll.pack(side=tk.RIGHT, fill=tk.Y)


def clear_tree():
    for child in tv.get_children():
        tv.delete(child)


def Show_attendance(silent=False):
    clear_tree()
    if selection == 1:
        subject = data_path("Hindi_attendance/Hindi_Attendance.csv")
    else:
        subject = data_path("English_attendance/English_Attendance.csv")

    if not os.path.exists(subject):
        if not silent:
            mess.showinfo("No Records", "No attendance records found for this class.")
        return

    with open(subject, newline="") as f:
        reader = csv.DictReader(f, delimiter=',')
        for row in reader:
            roll = row.get('Roll Number', '')
            Name = row.get('Name', '')
            attendance = row.get('Attendance', '0')
            tv.insert("", 0, values=(roll, Name, attendance))


Show_button = MacButton(frame1, text="Show Attendance", fg="#ffffff", bg="#15803d",
                        activebackground="#166534", activeforeground="#ffffff",
                        command=Show_attendance, width=140, height=34, borderless=1,
                        font=('Helvetica', 12, 'bold'))
Show_button.place(relx=0.12, rely=0.33)

Show_button1 = MacButton(frame1, text="Clear", fg="#ffffff", bg="#b91c1c",
                         activebackground="#991b1b", activeforeground="#ffffff",
                         command=clear_tree, width=110, height=34, borderless=1,
                         font=('Helvetica', 12, 'bold'))
Show_button1.place(relx=0.60, rely=0.33)


def destroy():
    window.destroy()


quitWindow = MacButton(frame1, text="Quit Application", fg="#ffffff", bg="#b91c1c",
                       activebackground="#991b1b", activeforeground="#ffffff",
                       command=destroy, width=300, height=38, borderless=1,
                       font=('Helvetica', 13, 'bold'))
quitWindow.place(relx=0.18, rely=0.84)

# ==============================================================================
# VIEW 2: ADMIN / TEACHER PROFILE & SUBJECT DASHBOARD
# ==============================================================================
admin_frame = AdminDashboardFrame(
    content_container,
    service=admin_service,
    on_data_changed=Show_attendance
)

Show_attendance(silent=True)
window.mainloop()
