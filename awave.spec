# -*- mode: python ; coding: utf-8 -*-
# Интерфейс (PySide6, без numpy/scipy/matplotlib) — стартует мгновенно.
# Сборка: pyinstaller --noconfirm --clean awave.spec ; движок — awave_engine.spec, кладётся в dist/Awave/engine
a = Analysis(
    ["main.py"],
    pathex=["."],
    datas=[("assets/awave.ico", "assets")],
    excludes=["numpy", "scipy", "matplotlib", "javaobj", "tkinter", "PyQt5", "PyQt6", "PySide2",
              "IPython", "pytest", "PIL", "unittest", "pydoc", "test"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Awave",
    console=False,
    icon="assets/awave.ico",
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Awave")
