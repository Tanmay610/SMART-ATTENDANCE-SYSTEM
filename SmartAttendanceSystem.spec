# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# Read-only bundled assets + initial seed data
datas = []
asset_entries = [
    ("landscape.png", "."),
    ("shape_predictor_68_face_landmarks.dat", "."),
    ("Students_Enrollment.csv", "."),
    ("images", "images"),
    ("PreTrained_model", "PreTrained_model"),
    ("Model_architecture", "Model_architecture"),
    ("FaceDetection", "FaceDetection"),
    ("Model", "Model"),
    ("people", "people"),
    ("English_attendance", "English_attendance"),
    ("Hindi_attendance", "Hindi_attendance"),
]

for src, dst in asset_entries:
    if os.path.exists(src):
        datas.append((src, dst))

# Collect package data files needed at runtime
datas += collect_data_files("tensorflow")
datas += collect_data_files("keras")
if sys.platform == "darwin":
    datas += collect_data_files("tkmacosx")

hiddenimports = [
    "tensorflow",
    "keras",
    "keras.models",
    "keras.layers",
    "keras.optimizers",
    "keras.utils",
    "cv2",
    "dlib",
    "PIL",
    "PIL.Image",
    "PIL.ImageTk",
    "pymongo",
    "dns",
    "dns.resolver",
    "h5py",
    "sklearn",
    "sklearn.model_selection",
    "pandas",
    "numpy",
    "tkinter",
    "tkinter.ttk",
    "tkinter.messagebox",
    "tkinter.simpledialog",
    "tkinter.filedialog",
    "Model_architecture.modelArch",
    "FaceDetection.face_detection",
    "MongoDB.admin_service",
    "MongoDB.retrieve_pymongo_data",
    "app_paths",
    "ui_widgets",
]

hiddenimports += collect_submodules("keras")
hiddenimports += collect_submodules("pymongo")
if sys.platform == "darwin":
    hiddenimports.append("tkmacosx")

a = Analysis(
    ["UI.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SmartAttendanceSystem",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="SmartAttendanceSystem",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="SmartAttendanceSystem.app",
        icon=None,
        bundle_identifier="com.tanmaykhosla.smartattendance",
        info_plist={
            "NSHighResolutionCapable": True,
            "NSCameraUsageDescription": "Smart Attendance System needs camera access to capture student face samples and mark attendance.",
        },
    )
