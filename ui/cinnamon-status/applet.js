const Applet = imports.ui.applet;
const PopupMenu = imports.ui.popupMenu;
const Mainloop = imports.mainloop;
const { Gio, GLib, St } = imports.gi;

const LAUNCHER = GLib.build_filenamev([GLib.get_home_dir(), ".local", "bin", "evren-code"]);
const CONFIG = GLib.build_filenamev([GLib.get_user_config_dir(), "evren-code"]);
const CACHE = "panel-status.json";
const PERIODS = { hour: "Son 1 saat", day: "Bugün", week: "Bu hafta", month: "Bu ay", year: "Bu yıl" };

function number(value) {
    return typeof value === "number" ? value.toLocaleString("tr-TR") : "—";
}

function date(value) {
    const time = value && new Date(value);
    return time && Number.isFinite(time.getTime()) ? time.toLocaleString("tr-TR") : "—";
}

class EvrenStatus extends Applet.TextIconApplet {
    constructor(metadata, orientation, height, instance) {
        super(orientation, height, instance);
        this.status = {};
        this.set_applet_icon_path(GLib.build_filenamev([metadata.path, "icon.png"]));
        this.set_applet_label("EVREN");
        this.set_applet_tooltip("Evren Code");
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.manager = new PopupMenu.PopupMenuManager(this);
        this.manager.addMenu(this.menu);
        this.rows = {};
        for (const key of ["model", "context", "quota", "reset", "checked", ...Object.keys(PERIODS)]) {
            if (key === "hour") this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
            const item = new PopupMenu.PopupBaseMenuItem({ reactive: false, activate: false });
            const label = new St.Label({ text: "—" });
            item.addActor(label);
            this.rows[key] = label;
            this.menu.addMenuItem(item);
        }
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this.menu.addAction("Kotayı yenile", () => this.refresh());
        this.menu.addAction("Evren Code'u aç", () => Gio.Subprocess.new([LAUNCHER], Gio.SubprocessFlags.NONE));

        try {
            this.monitor = Gio.File.new_for_path(CONFIG).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null);
            this.monitor.connect("changed", (_, file, other) => {
                if ([file, other].some((entry) => entry && entry.get_basename() === CACHE)) this.readCache();
            });
        } catch (error) {
            global.logError(error);
        }
        this.readCache();
        this.refresh();
        this.timer = Mainloop.timeout_add_seconds(3600, () => {
            this.refresh();
            return true;
        });
    }

    readCache() {
        try {
            const file = Gio.File.new_for_path(GLib.build_filenamev([CONFIG, CACHE]));
            if (!file.query_exists(null)) return;
            const [, bytes] = file.load_contents(null);
            const data = JSON.parse(imports.byteArray.toString(bytes));
            this.status = { ...this.status, ...data };
            this.render();
        } catch (error) {
            global.logError(error);
        }
    }

    render() {
        const s = this.status;
        const remaining = s.daily_remaining_tokens;
        const compact = typeof remaining === "number"
            ? new Intl.NumberFormat("tr-TR", { notation: "compact", maximumFractionDigits: 1 }).format(remaining) : "";
        this.set_applet_label(compact ? `EVREN ${compact}` : "EVREN");
        const tooltip = s.model ? `${s.model}\nKalan token: ${number(remaining)}` : "Evren Code";
        this.set_applet_tooltip(tooltip);
        this.rows.model.text = `Model   ${s.model || "—"}`;
        this.rows.context.text = `Bağlam sınırı   ${number(s.context_length)} token`;
        this.rows.quota.text = `Günlük kalan   ${number(remaining)} / ${number(s.daily_limit_tokens)}`;
        this.rows.reset.text = `Yenileme   ${date(s.daily_reset_at)}`;
        this.rows.checked.text = `Son sorgulama   ${date(s.checked_at)}`;
        for (const [key, title] of Object.entries(PERIODS)) {
            const usage = s.usage?.[key];
            const top = usage?.top_model ? `   •   ${usage.top_model}` : "";
            this.rows[key].text = `${title}   ${number(usage?.tokens)} yerel token${top}`;
        }
    }

    refresh() {
        if (this.running) return;
        this.running = true;
        try {
            const process = Gio.Subprocess.new([LAUNCHER, "--panel-status"],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
            process.communicate_utf8_async(null, null, (child, result) => {
                try {
                    const [, output] = child.communicate_utf8_finish(result);
                    if (!this.removed && child.get_successful()) {
                        this.status = JSON.parse(output);
                        this.render();
                    }
                } catch (error) {
                    global.logError(error);
                } finally {
                    this.running = false;
                }
            });
        } catch (error) {
            this.running = false;
            global.logError(error);
        }
    }

    on_applet_clicked() {
        this.readCache();
        this.menu.toggle();
    }

    on_applet_removed_from_panel() {
        this.removed = true;
        if (this.timer) Mainloop.source_remove(this.timer);
        if (this.monitor) this.monitor.cancel();
        this.menu.destroy();
    }
}

function main(metadata, orientation, height, instance) {
    return new EvrenStatus(metadata, orientation, height, instance);
}
