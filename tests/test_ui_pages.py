import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from phasepilot.ui.pages import match_titles


def test_match_exact_and_substring():
    idx, mode = match_titles(["Твитер лев", "Мид лев"], ["мид лев", "Твитер лев sweep"])
    assert mode == "names" and idx == [1, 0]


def test_match_fallback_order():
    idx, mode = match_titles(["A", "B"], ["x1", "x2"])
    assert mode == "order" and idx == [0, 1]


def test_gating():
    from PySide6.QtWidgets import QApplication
    from phasepilot.ui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    ok, why = w._prereq(1)
    assert not ok and why
    assert w._prereq(0)[0]
    w.close()
