from streamlit.testing.v1 import AppTest
from .data import ROOT
def run():
    app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=90).run()
    assert not app.exception,app.exception
    assert len(app.tabs)==4
    app.radio[0].set_value("2022").run()
    assert not app.exception
    app.radio[1].set_value("2022 stress test").run()
    assert not app.exception
    app.radio[2].set_value("Calibrated upper").run()
    assert not app.exception
    app.slider[0].set_value(120).run()
    assert not app.exception
    print("Four tabs, filters and optimizer tested")
if __name__=="__main__":run()
