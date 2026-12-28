"""Run from a disposable X11 display, without opening block devices."""

import sys
import tempfile
import os
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as temp:
    os.environ["XDG_CONFIG_HOME"] = temp
    import main as a

    app = a.Adw.Application(application_id=a.ID + ".UITest")
    app.register(None)
    with patch.object(a.Window, "refresh", lambda *x: False):
        w = a.Window(app)
        theme = a.Gtk.IconTheme.get_for_display(w.get_display())
        for name in ("folder", "drive", "mode", "check", "history"):
            assert theme.has_icon("flashkit-" + name + "-symbolic"), name
        w.set_default_size(400, 620)
        w.present()

        def drain():
            loop = a.GLib.MainLoop()
            a.GLib.timeout_add(300, lambda: loop.quit())
            loop.run()

        drain()
        assert not w.art.get_visible()
        assert not w.start.get_sensitive()
        d = a.core.Disk("one", "foo", "/dev/notreal", "USB", 100000, "", 42, 7, (), 512)
        other = a.core.Disk(
            "two", "bar", "/dev/other", "USB2", 200000, "", 43, 8, (), 512
        )
        w.found([d], "")
        w.found([other, d], "")
        assert w.target() == d
        bad = Path(temp) / "invalid.iso"
        bad.write_bytes(b"not an image")
        w.load(str(bad))
        drain()
        assert not w.start.get_sensitive()
        good = Path(temp) / "valid.img"
        good.write_bytes(bytes(4096))
        w.load(str(good))
        drain()
        assert w.start.get_sensitive()
        w.found([other], "")
        assert w.target() is None and not w.start.get_sensitive()
        w.disk.set_selected(1)
        assert w.target() == other
        for mode in range(6):
            w.mode.set_selected(mode)
            assert w.image.get_visible() == (mode < 4)
        w.verify.set_active(False)
        assert not a.prefs["verify"]
        w.close()
        print("UI checks passed")
