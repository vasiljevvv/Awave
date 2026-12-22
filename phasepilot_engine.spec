# -*- mode: python ; coding: utf-8 -*-
# Вычислительный модуль (numpy + чтение .mdat), отдельный процесс без Qt.
# Сборка: pyinstaller --noconfirm --clean phasepilot_engine.spec ; затем dist/PhasePilotEngine копируется в dist/PhasePilot/engine
a = Analysis(
    ["engine_main.py"],
    pathex=["."],
    hiddenimports=["javaobj", "javaobj.v2"],
    excludes=["PySide6", "shiboken6", "matplotlib", "scipy", "tkinter", "PyQt5", "PyQt6", "PySide2",
              "IPython", "pytest", "PIL", "pydoc"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="PhasePilotEngine",
    console=True,  # консольный процесс с каналами stdin/stdout; окно скрывается флагом CREATE_NO_WINDOW при запуске
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="PhasePilotEngine")
