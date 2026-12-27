#!/usr/bin/python3
import gi, os, gettext, json, threading, platform, time
from pathlib import Path

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gtk, GLib, Gio, Gdk
import core, jobs

ID = "io.github.nullxdead.FlashKit"
HOME = Path(__file__).resolve().parent
R = json.loads((HOME / "RELEASE.json").read_text())
VERSION = R["version"].replace(".0-beta.", " Beta ")
URL = "https://github.com/nullxdead/FlashKit"
STATE = Path(GLib.get_user_config_dir()) / "flashkit"
STATE.mkdir(exist_ok=True, parents=True, mode=0o700)
CONFIG = STATE / "settings.json"
prefs = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
lang = ["", "en", "uk", "ru"][prefs.get("lang", 0)]
_ = gettext.translation(
    "flashkit",
    HOME / "locale",
    languages=[lang, "en"] if lang else list(GLib.get_language_names()) + ["en"],
    fallback=True,
).gettext
MODES = [
    _("Automatic"),
    "DD",
    "ISO · UEFI",
    "Windows · UEFI",
    _("Format USB"),
    _("Restore USB"),
]
SANDBOX = Path("/.flatpak-info").exists() or bool(os.getenv("SNAP"))


def box():
    return Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        spacing=14,
        margin_start=20,
        margin_end=20,
        margin_top=12,
        margin_bottom=20,
    )


def button(title, fn):
    b = Gtk.Button(label=title)
    b.connect("clicked", lambda *_: fn())
    return b


def combo(group, title, items):
    row = Adw.ComboRow(title=title, model=Gtk.StringList.new(items), use_markup=False)
    group.add(row)
    return row


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(
            application=app, title="FlashKit", default_width=580, default_height=650
        )
        self.busy = False
        self.devices = []
        self.path = self.sums = None
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(self.get_display(), self.css, 800)
        self.style()
        toolbar = Adw.ToolbarView()
        self.set_content(toolbar)
        header = Adw.HeaderBar()
        toolbar.add_top_bar(header)
        menu = Gio.Menu()
        for i, (name, fn, key) in enumerate(
            [
                (_("Open image"), self.choose, "<Ctrl>o"),
                (_("Settings"), self.settings, "<Ctrl>comma"),
                (_("History"), self.history, "<Ctrl>h"),
                (_("Event log"), self.log, "<Ctrl>l"),
                (_("Help"), lambda: self.info(_("Help"), _("Guide")), "F1"),
                (
                    _("Updates"),
                    lambda: self.info(
                        _("Updates"),
                        VERSION + " · " + R["channel"] + "\n" + _("Package manager"),
                    ),
                    None,
                ),
                (_("About FlashKit"), self.about, None),
            ]
        ):
            action = Gio.SimpleAction.new("cmd" + str(i), None)
            action.connect(
                "activate", lambda *args, f=fn: f() if not self.busy else None
            )
            self.add_action(action)
            nameid = "win." + action.get_name()
            menu.append(name, nameid)
            if key:
                app.set_accels_for_action(nameid, [key])
        self.menu = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu)
        header.pack_end(self.menu)
        outer = box()
        toolbar.set_content(
            Gtk.ScrolledWindow(
                child=Adw.Clamp(child=outer, maximum_size=560),
                hscrollbar_policy=Gtk.PolicyType.NEVER,
            )
        )
        logo = Gtk.Image.new_from_file(str(HOME / "data/icon.svg"))
        logo.set_pixel_size(66)
        outer.append(logo)
        outer.append(
            Gtk.Label(label="Flash anything. Boot anywhere.", css_classes=["title-2"])
        )
        self.form = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=9
        )
        outer.append(self.form)
        group = Adw.PreferencesGroup(title=_("Destination"))
        self.form.append(group)
        self.disk = combo(group, _("USB drive"), [_("Connect a drive")])
        self.disk.connect("notify::selected", self.update)
        self.detail = Adw.ActionRow(
            title=_("Partitions"), use_markup=False, subtitle_lines=2
        )
        group.add(self.detail)
        group = Adw.PreferencesGroup(title=_("Source"))
        self.form.append(group)
        self.image = Adw.ActionRow(
            title=_("Open image"),
            subtitle=_("Drop image"),
            activatable=True,
            use_markup=False,
            title_lines=1,
        )
        self.image.add_prefix(Gtk.Image(icon_name="media-optical-symbolic"))
        self.image.add_suffix(Gtk.Image(icon_name="document-open-symbolic"))
        self.image.connect("activated", lambda *_: self.choose())
        group.add(self.image)
        self.mode = combo(group, _("Mode"), MODES)
        self.options = Adw.PreferencesGroup()
        self.form.append(self.options)
        self.table = combo(self.options, _("Partition table"), ["GPT", "MBR"])
        self.fs = combo(self.options, _("File system"), ["FAT32", "NTFS", "exFAT"])
        self.label = Adw.EntryRow(title=_("Label"), text="FLASHKIT")
        self.options.add(self.label)
        self.cluster = combo(
            self.options,
            _("Cluster size"),
            [_("Automatic"), "4096", "8192", "16384", "32768"],
        )
        self.sumrow = Adw.ActionRow(
            title="SHA256SUMS", activatable=True, use_markup=False
        )
        self.sumrow.connect("activated", lambda *_: self.choose(True))
        self.options.add(self.sumrow)
        self.status = Gtk.Label(
            wrap=True,
            wrap_mode=2,
            selectable=True,
            css_classes=["dim-label"],
            label=_("Ready"),
        )
        self.bar = Gtk.ProgressBar(visible=False, show_text=True)
        outer.append(self.bar)
        outer.append(self.status)
        self.start = button(_("Start"), self.confirm)
        self.start.set_css_classes(["pill", "suggested-action"])
        outer.append(self.start)
        self.mode.connect("notify::selected", self.update)
        self.fs.connect("notify::selected", self.update)
        drop = Gtk.DropTarget.new(Gio.File, Gdk.DragAction.COPY)
        drop.connect("drop", lambda w, file, *a: self.load(file.get_path()))
        self.add_controller(drop)
        self.connect("close-request", self.closing)
        self.scanning = False
        self.update()
        self.refresh()
        GLib.timeout_add_seconds(3, self.refresh)

    def style(self):
        Adw.StyleManager.get_default().set_color_scheme(
            [
                Adw.ColorScheme.DEFAULT,
                Adw.ColorScheme.FORCE_LIGHT,
                Adw.ColorScheme.FORCE_DARK,
            ][prefs.get("theme", 0)]
        )
        color = ["#7844db", "#2466bc", "#187559"][prefs.get("accent", 0)]
        self.css.load_from_data(
            (
                "@define-color accent_bg_color "
                + color
                + "; .suggested-action, progress {background-color:"
                + color
                + ";color:white;}"
            ).encode()
        )

    def refresh(self):
        if not self.busy and not self.scanning:
            self.scanning = True

            def scan():
                try:
                    GLib.idle_add(self.found, core.disks(), "")
                except Exception as e:
                    GLib.idle_add(self.found, [], str(e))

            threading.Thread(target=scan, daemon=True).start()
        return True

    def found(self, items, error):
        self.scanning = False
        if self.busy:
            return
        if error:
            self.status.set_text(_("Sandbox") + " " + error if SANDBOX else error)
        if items != self.devices:
            self.devices = items
            self.disk.set_model(
                Gtk.StringList.new(
                    [f"{d.model} · {GLib.format_size(d.size)}" for d in items]
                    or [_("Connect a drive")]
                )
            )
            self.update()

    def target(self):
        i = self.disk.get_selected()
        return self.devices[i] if i < len(self.devices) else None

    def update(self, *args):
        d = self.target()
        m = self.mode.get_selected()
        self.detail.set_visible(bool(d))
        if d:
            self.detail.set_title(f"{d.node}  ·  {GLib.format_size(d.size)}")
            self.detail.set_subtitle(
                "  ·  ".join(
                    f"{p.split('/')[-1]} {fs} {GLib.format_size(n)}"
                    for p, fs, n in d.parts
                    if p != d.path or fs
                )
            )
        self.image.set_visible(m < 4)
        advanced = prefs.get("advanced", False)
        self.options.set_visible(m in (2, 3, 4) or (advanced and m < 4))
        self.table.set_visible(m in (2, 3, 4))
        self.label.set_visible(m in (2, 3, 4))
        self.fs.set_visible(m == 4)
        self.cluster.set_visible(
            advanced and (m in (2, 3) or m == 4 and self.fs.get_selected() == 0)
        )
        self.sumrow.set_visible(advanced and m < 4)
        self.start.set_sensitive(self.busy or bool(d and (m >= 4 or self.path)))
        if not self.busy:
            self.start.set_label(MODES[m] if m >= 4 else _("Start"))

    def choose(self, sums=False):
        if self.busy:
            return
        if sums and self.sums:
            self.sums = None
            self.sumrow.set_subtitle("")
            return

        def picked(dialog, result):
            try:
                path = dialog.open_finish(result).get_path()
                if sums and path:
                    self.sums = path
                    self.sumrow.set_subtitle(Path(path).name + " ×")
                else:
                    self.load(path)
            except GLib.Error:
                pass

        Gtk.FileDialog().open(self, None, picked)

    def load(self, path):
        if not path or self.busy:
            return False
        self.path = path
        self.sums = None
        self.sumrow.set_subtitle("")
        self.image.set_title(Path(path).name)
        self.image.set_subtitle(_("Checking image"))

        def inspect():
            try:
                if not Path(path).is_file():
                    raise ValueError("Invalid image")
                with open(path, "rb") as f:
                    iso, hyb, name, packed = core.inspect(f)
                    arch = next(
                        (
                            a
                            for a in ("amd64", "arm64", "x86_64", "aarch64", "i386")
                            if a in (name + Path(path).name).lower()
                        ),
                        "",
                    )
                    desc = " · ".join(
                        filter(
                            None,
                            [
                                GLib.format_size(os.fstat(f.fileno()).st_size),
                                (
                                    "Hybrid ISO"
                                    if iso and hyb
                                    else "ISO" if iso else "IMG"
                                ),
                                name,
                                arch,
                            ],
                        )
                    )
            except Exception as e:
                desc = _(str(e))
            GLib.idle_add(
                lambda: self.image.set_subtitle(desc) if self.path == path else None
            )

        threading.Thread(target=inspect, daemon=True).start()
        self.update()
        return True

    def info(self, title, body, fn=None):
        dialog = Adw.MessageDialog(transient_for=self, heading=title, body=body)
        dialog.add_response("close", _("Back"))
        if fn:
            dialog.add_response("yes", _("Continue"))
            dialog.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.connect("response", lambda d, r: fn() if r == "yes" else None)
        dialog.set_close_response("close")
        dialog.set_default_response("close")
        dialog.present()

    def closing(self, *a):
        if self.busy:
            self.confirm()
        return self.busy

    def confirm(self):
        if self.busy:
            self.info(_("Cancel"), _("Cancellation warning"), self.stop.set)
            return
        d = self.target()
        if not d:
            return
        m = self.mode.get_selected()
        args = [
            self.path if m < 4 else None,
            m,
            ["GPT", "MBR"][self.table.get_selected()] if m in (2, 3, 4) else "GPT",
            ["FAT32", "NTFS", "exFAT"][self.fs.get_selected()],
            self.label.get_text() if m in (2, 3, 4) else "FLASHKIT",
            (
                self.cluster.get_selected_item().get_string()
                if self.cluster.get_visible() and self.cluster.get_selected()
                else ""
            ),
            self.sums if m < 4 and self.sumrow.get_visible() else None,
        ]
        if m < 4:
            try:
                st = os.stat(args[0])
                if not Path(args[0]).is_file():
                    raise ValueError(_("Invalid image"))
                self.identity = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
            except (OSError, ValueError) as e:
                self.info(_("Error"), str(e))
                return
        else:
            self.identity = None
        self.info(
            _("Erase drive?"),
            f'{d.model}\n{d.node} · {GLib.format_size(d.size)}\n{MODES[m]} · {args[0] or ""}\n\n'
            + _("All data")
            + "\n"
            + _("FAT warning") * (m in (0, 2, 3)),
            lambda: self.begin(d, args),
        )

    def begin(self, d, args):
        if self.busy:
            return
        self.busy = True
        self.stop = threading.Event()
        self.menu.set_sensitive(False)
        self.form.set_sensitive(False)
        self.start.set_label(_("Cancel"))
        self.start.set_sensitive(True)
        self.last = ""
        self.trace = []
        self.started = time.monotonic()

        def worker():
            try:
                sha = jobs.run(
                    d,
                    *args,
                    prefs.get("verify", True),
                    prefs.get("eject", False),
                    self.report,
                    self.identity,
                )
                result = _("Done") + " · SHA256 " + sha
            except InterruptedError:
                result = _("Cancellation warning")
            except Exception as e:
                result = _("Error") + " · " + (_(str(e)) or type(e).__name__)
            GLib.idle_add(self.finish, result, args, d.model)

        threading.Thread(target=worker, daemon=True).start()

    def report(self, stage, n, total):
        if self.stop.is_set():
            raise InterruptedError()
        now = time.monotonic()
        if self.last != stage:
            self.last = stage
            self.trace.append(time.strftime("%H:%M:%S") + " " + _(stage))
            self.when = now
            self.sent = 0
        if now - self.sent < 0.15 and (not total or n != total):
            return
        self.sent = now
        rate = n / max(0.001, now - self.when)
        line = _(stage)
        if rate and total:
            line += f" · {n/1e6:.1f} / {total/1e6:.1f} MB · {rate/1e6:.1f} MB/s · {now-self.started:.0f}s · ETA {(total-n)/rate:.0f}s"

        def progress():
            self.status.set_text(line)
            self.bar.set_visible(bool(total))
            self.bar.set_fraction(min(n / max(total, 1), 1))

        GLib.idle_add(progress)

    def finish(self, result, args, model):
        self.busy = False
        self.menu.set_sensitive(True)
        self.form.set_sensitive(True)
        self.bar.hide()
        self.status.set_text(result)
        self.update()
        record = [time.strftime("%Y-%m-%d %H:%M"), model, result, args, self.trace]
        with (STATE / "history").open("a") as f:
            f.write(json.dumps(record) + "\n")
        if prefs.get("notify", True):
            note = Gio.Notification.new("FlashKit")
            note.set_body(result)
            self.get_application().send_notification(None, note)

    def page(self, title):
        win = Adw.Window(
            title=title,
            transient_for=self,
            modal=True,
            default_width=460,
            default_height=500,
        )
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        content = box()
        view.set_content(
            Gtk.ScrolledWindow(child=content, hscrollbar_policy=Gtk.PolicyType.NEVER)
        )
        win.set_content(view)
        win.present()
        return win, content

    def settings(self):
        win, content = self.page(_("Settings"))
        group = Adw.PreferencesGroup()
        content.append(group)

        def save(k, v):
            prefs[k] = v
            CONFIG.write_text(json.dumps(prefs))
            self.style()
            self.update()

        for key, title, items in [
            (
                "lang",
                _("Language after restart"),
                [_("System"), "English", "Українська", "Русский"],
            ),
            ("theme", _("Theme"), [_("System"), _("Light"), _("Dark")]),
            ("accent", _("Accent"), [_("Purple"), _("Blue"), _("Green")]),
        ]:
            row = combo(group, title, items)
            row.set_selected(prefs.get(key, 0))
            row.connect(
                "notify::selected", lambda w, p, k=key: save(k, w.get_selected())
            )
        for k, title, default in [
            ("verify", _("Verifying"), True),
            ("notify", _("Notifications"), True),
            ("eject", _("Power off"), False),
            ("advanced", _("Advanced"), False),
            ("verbose", _("Detailed log"), False),
        ]:
            row = Adw.SwitchRow(title=title, active=prefs.get(k, default))
            row.connect("notify::active", lambda w, p, key=k: save(key, w.get_active()))
            group.add(row)

    def history(self, log=False):
        win, b = self.page(_("Event log") if log else _("History"))
        path = STATE / "history"
        rows = (
            [json.loads(x) for x in path.read_text().splitlines()]
            if path.exists()
            else []
        )
        if not rows:
            b.append(Gtk.Label(label=_("No operations")))

        def repeat(args):
            p, m, t, fs, label, cluster, sums = args
            self.mode.set_selected(m)
            self.table.set_selected(int(t == "MBR"))
            self.fs.set_selected(["FAT32", "NTFS", "exFAT"].index(fs))
            self.label.set_text(label)
            self.cluster.set_selected(
                ["", "4096", "8192", "16384", "32768"].index(cluster)
            )
            if p:
                self.load(p)
            self.sums = sums
            self.sumrow.set_subtitle(Path(sums).name if sums else "")
            win.close()

        lines = []
        for date, model, result, args, *trace in reversed(rows):
            line = f'{date} · {model}\n{MODES[args[1]]} · {Path(args[0]).name if args[0] else ""}\n{result}'
            if log and prefs.get("verbose"):
                line += "\n" + str(args) + "\n" + "\n".join(trace[0] if trace else [])
            lines.append(line)
            b.append(
                Gtk.Label(label=line, wrap=True, wrap_mode=2, selectable=True, xalign=0)
            )
            if not log:
                b.append(button(_("Repeat"), lambda a=args: repeat(a)))
        if log and rows:

            def export():
                def done(dialog, res):
                    try:
                        dialog.save_finish(res).replace_contents(
                            "\n\n".join(lines).encode(),
                            None,
                            False,
                            Gio.FileCreateFlags.PRIVATE,
                            None,
                        )
                    except GLib.Error as e:
                        self.info(_("Error"), str(e))

                Gtk.FileDialog(initial_name="flashkit.log").save(win, None, done)

            b.prepend(button(_("Export"), export))

    def log(self):
        self.history(True)

    def about(self):
        kind = (
            "Flatpak"
            if Path("/.flatpak-info").exists()
            else (
                "Snap"
                if os.getenv("SNAP")
                else "DEB" if str(HOME).startswith("/usr/") else "Source"
            )
        )
        Adw.AboutWindow(
            transient_for=self,
            application_name="FlashKit",
            application_icon=ID,
            version=VERSION,
            developer_name=R["developer"],
            website=URL,
            issue_url=URL + "/issues",
            license_type=Gtk.License.GPL_3_0,
            comments=f"#{R['build']} · {R['channel']} · {kind} · {platform.machine()}",
        ).present()


if __name__ == "__main__":
    if not os.getuid():
        raise SystemExit("Do not run FlashKit as root")
    app = Adw.Application(application_id=ID)
    app.connect("activate", lambda a: (a.get_active_window() or Window(a)).present())
    app.run()
