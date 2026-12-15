const Applet = imports.ui.applet;
const PopupMenu = imports.ui.popupMenu;
const Mainloop = imports.mainloop;
const { Gio, GLib, Pango, St } = imports.gi;

const LAUNCHER = GLib.build_filenamev([GLib.get_home_dir(), ".local", "bin", "evren-code"]);
const CONFIG = GLib.build_filenamev([GLib.get_user_config_dir(), "evren-code"]);
const CACHE = "panel-status.json";
const APP_NAME = "TuranX Code";
const SHORT_PERIODS = { day: "Bugün", hour: "Son 1 saat" };
const OTHER_PERIODS = { week: "Bu hafta", month: "Bu ay", year: "Bu yıl" };
const NUMBER = new Intl.NumberFormat("tr-TR");
const COMPACT = new Intl.NumberFormat("tr-TR", { notation: "compact", maximumFractionDigits: 1 });
const CLOCK = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit" });
const DATE_TIME = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
// Masaüstü uygulamasıyla aynı renkler: camgöbeği, kehribar, mercan.
const METER_TRACK = [0.16, 0.21, 0.33];
const METER_COLORS = {
    normal: [0.24, 0.88, 0.96],
    low: [0.97, 0.74, 0.31],
    critical: [1.0, 0.54, 0.54],
};

function tokens(value) {
    return Number.isFinite(value) && value >= 0 ? `${NUMBER.format(value)} token` : "Bilgi yok";
}

function quotaRatio(remaining, limit) {
    if (!Number.isFinite(remaining) || remaining < 0 || !Number.isFinite(limit) || limit <= 0) return null;
    return Math.min(remaining / limit, 1);
}

function percent(ratio) {
    if (ratio === null) return "";
    if (ratio > 0 && ratio < 0.01) return "%1’den az";
    if (ratio < 1 && ratio > 0.99) return "%99+";
    return `%${Math.round(ratio * 100)}`;
}

function resetTime(value, now = Date.now()) {
    const time = Date.parse(value);
    if (!Number.isFinite(time)) return "Bilgi yok";
    if (time <= now) return "Şimdi yenileniyor";
    const minutes = Math.ceil((time - now) / 60000);
    if (minutes < 60) return `${minutes} dk sonra`;
    if (minutes < 1440) {
        const hours = Math.floor(minutes / 60);
        const remainder = minutes % 60;
        return remainder ? `${hours} sa ${remainder} dk sonra` : `${hours} sa sonra`;
    }
    return DATE_TIME.format(time);
}

// Paneldeki kısa süre: "11 sa", "45 dk".
function shortWait(value, now = Date.now()) {
    const time = Date.parse(value);
    if (!Number.isFinite(time) || time <= now) return null;
    const minutes = Math.ceil((time - now) / 60000);
    if (minutes < 60) return `${minutes} dk`;
    if (minutes < 1440) return `${Math.floor(minutes / 60)} sa`;
    return `${Math.floor(minutes / 1440)} gün`;
}

function shortModel(id) {
    return id && id.length > 20 ? `${id.slice(0, 19)}…` : id;
}

// Panelde sırayla gösterilecek kısa bilgiler.
function panelLines(s, ratio) {
    if (s.has_key === false) return [APP_NAME];
    const remaining = s.daily_remaining_tokens;
    if (!Number.isFinite(remaining) || remaining < 0) return [s.refresh_error ? "EVREN’e ulaşılamadı" : APP_NAME];
    const lines = [];
    const amount = COMPACT.format(remaining);
    // Yüzde yalnız kota azaldığında anlamlı; doluyken kalabalık eder.
    lines.push(ratio !== null && ratio < 0.25 ? `${amount} kaldı · ${percent(ratio)}` : `${amount} token kaldı`);
    const wait = shortWait(s.daily_reset_at);
    if (wait) lines.push(`${wait} sonra yenilenir`);
    const today = s.usage?.day?.tokens;
    if (Number.isFinite(today) && today > 0) lines.push(`Bu PC bugün: ${COMPACT.format(today)} token`);
    if (s.model) lines.push(shortModel(s.model));
    if (s.refresh_error) lines.push("EVREN’e ulaşılamadı");
    return lines;
}

function lastCheck(value) {
    const time = Date.parse(value);
    if (!Number.isFinite(time)) return "";
    return new Date(time).toDateString() === new Date().toDateString() ? CLOCK.format(time) : DATE_TIME.format(time);
}

function label(styleClass) {
    return new St.Label({ style_class: styleClass || "" });
}

function metric(container, title) {
    const row = new St.BoxLayout({ style_class: "evren-panel-metric" });
    const key = label("evren-panel-secondary");
    key.text = title;
    const value = label("evren-panel-value");
    value.clutter_text.ellipsize = Pango.EllipsizeMode.END;
    row.add(key);
    row.add(value, { expand: true, x_fill: false, x_align: St.Align.END });
    container.add(row);
    return value;
}

function meter(styleClass, getRatio) {
    const area = new St.DrawingArea({ style_class: styleClass });
    area.connect("repaint", () => {
        const ratio = getRatio();
        const cr = area.get_context();
        const [width, height] = area.get_surface_size();
        const radius = height / 2;
        const bar = (length, color) => {
            if (length <= 0 || radius <= 0) return;
            const edge = Math.min(radius, length / 2);
            cr.newPath();
            cr.arc(length - edge, radius, edge, -Math.PI / 2, Math.PI / 2);
            cr.arc(edge, radius, edge, Math.PI / 2, 3 * Math.PI / 2);
            cr.closePath();
            cr.setSourceRGB(...color);
            cr.fill();
        };
        bar(width, METER_TRACK);
        if (ratio > 0) {
            const color = ratio <= 0.1 ? METER_COLORS.critical : ratio <= 0.25 ? METER_COLORS.low : METER_COLORS.normal;
            bar(Math.min(width, Math.max(height, width * ratio)), color);
        }
        cr.$dispose();
    });
    return area;
}

class EvrenStatus extends Applet.TextIconApplet {
    constructor(metadata, orientation, height, instance) {
        super(orientation, height, instance);
        this.status = {};
        this.ratio = null;
        this.lastAttempt = 0;
        this.set_applet_icon_path(GLib.build_filenamev([metadata.path, "icon.png"]));
        this.set_show_label_in_vertical_panels(false);

        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.manager = new PopupMenu.PopupMenuManager(this);
        this.manager.addMenu(this.menu);

        const summary = this.addSection(this.menu, "evren-panel-summary");
        const heading = label("evren-panel-title");
        heading.text = "EVREN günlük kotası";
        summary.add(heading);
        this.quotaHint = metric(summary, "Kalan");
        this.remaining = label("evren-panel-remaining");
        summary.add(this.remaining);
        this.quotaMeter = meter("evren-panel-quota-meter", () => this.ratio);
        summary.add(this.quotaMeter);
        this.limit = metric(summary, "Günlük sınır");
        this.reset = metric(summary, "Yenilenme");

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const details = this.addSection(this.menu, "evren-panel-details");
        this.model = metric(details, "Model");
        this.model.add_style_class_name("evren-panel-model");
        this.context = metric(details, "Bağlam");

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const usage = this.addSection(this.menu, "evren-panel-details");
        const usageTitle = label("evren-panel-section-title");
        usageTitle.text = "Bu bilgisayardaki kullanım";
        usage.add(usageTitle);
        this.usage = {};
        for (const [key, title] of Object.entries(SHORT_PERIODS)) this.usage[key] = metric(usage, title);
        const other = new PopupMenu.PopupSubMenuMenuItem("Hafta, ay ve yıl");
        this.menu.addMenuItem(other);
        const periods = this.addSection(other.menu, "evren-panel-periods");
        for (const [key, title] of Object.entries(OTHER_PERIODS)) this.usage[key] = metric(periods, title);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const footer = this.addSection(this.menu, "evren-panel-footer");
        this.feedback = label("evren-panel-secondary");
        footer.add(this.feedback);
        this.menu.addAction("Şimdi yenile", () => this.refresh());
        this.menu.addAction("TuranX Code’u aç", () => {
            try {
                Gio.Subprocess.new([LAUNCHER], Gio.SubprocessFlags.NONE);
            } catch (error) {
                this.feedback.text = "TuranX Code başlatılamadı.";
                global.logError(error);
            }
        });

        try {
            this.monitor = Gio.File.new_for_path(CONFIG).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, null);
            this.monitor.connect("changed", (_, file, other) => {
                if ([file, other].some((entry) => entry && entry.get_basename() === CACHE)) this.readCache();
            });
        } catch (error) {
            global.logError(error);
        }
        this.readCache();
        this.render();
        this.refresh();
        this.timer = Mainloop.timeout_add_seconds(3600, () => {
            this.refresh();
            return true;
        });
        // Panel yazısı birkaç saniyede bir sıradaki bilgiye geçer; menü açıkken durur.
        this.lineTimer = Mainloop.timeout_add_seconds(6, () => {
            if (!this.menu.isOpen && this.lines?.length > 1) {
                this.lineIndex = (this.lineIndex || 0) + 1;
                if (this.lineIndex % this.lines.length === 1) this.lines = panelLines(this.status, this.ratio);
                this.showLine();
            }
            return true;
        });
        this.clockTimer = Mainloop.timeout_add_seconds(30, () => {
            if (this.menu.isOpen) this.reset.text = resetTime(this.status.daily_reset_at);
            return true;
        });
    }

    showLine() {
        const lines = this.lines || [APP_NAME];
        this.lineIndex = (this.lineIndex || 0) % lines.length;
        this.set_applet_label(lines[this.lineIndex]);
    }

    addSection(menu, styleClass) {
        const item = new PopupMenu.PopupBaseMenuItem({ reactive: false, activate: false });
        item.actor.remove_style_pseudo_class("insensitive");
        const content = new St.BoxLayout({ vertical: true, style_class: styleClass });
        item.addActor(content, { span: -1, expand: true });
        menu.addMenuItem(item);
        return content;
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
        this.ratio = quotaRatio(remaining, s.daily_limit_tokens);
        const share = percent(this.ratio);
        this.lines = panelLines(s, this.ratio);
        this.showLine();
        this.quotaMeter.queue_repaint();
        const checked = lastCheck(s.checked_at);
        const tooltip = [
            APP_NAME,
            `Günlük kalan: ${tokens(remaining)}${share ? ` (${share})` : ""}`,
            s.daily_reset_at ? `Yenilenme: ${resetTime(s.daily_reset_at)}` : "",
            Number.isFinite(s.usage?.day?.tokens) ? `Bugün bu bilgisayarda: ${tokens(s.usage.day.tokens)}` : "",
            s.model ? `Model: ${s.model}` : "",
            checked ? `Son bakış: ${checked}` : "",
        ].filter(Boolean);
        this.set_applet_tooltip(tooltip.join("\n"));

        this.quotaHint.text = share ? `${share} kaldı` : "";
        for (const level of ["low", "critical"]) this.remaining.remove_style_class_name(`evren-panel-${level}`);
        if (this.ratio !== null && this.ratio <= 0.1) this.remaining.add_style_class_name("evren-panel-critical");
        else if (this.ratio !== null && this.ratio <= 0.25) this.remaining.add_style_class_name("evren-panel-low");
        this.remaining.text = tokens(remaining);
        this.limit.text = tokens(s.daily_limit_tokens);
        this.reset.text = resetTime(s.daily_reset_at);
        this.model.text = s.model || "Seçilmedi";
        this.context.text = tokens(s.context_length);
        for (const [key, value] of Object.entries(this.usage)) value.text = tokens(s.usage?.[key]?.tokens);
        this.feedback.text = this.running ? "Yenileniyor…"
            : s.has_key === false ? "Kotayı görmek için TuranX Code’a EVREN anahtarınızı ekleyin."
            : s.refresh_error ? "EVREN’e ulaşılamadı. Son bilinen değerler gösteriliyor."
            : checked ? `Son bakış ${checked}` : "Kota henüz alınmadı.";
    }

    refresh() {
        if (this.running) return;
        this.lastAttempt = GLib.get_monotonic_time();
        this.running = true;
        this.render();
        try {
            const process = Gio.Subprocess.new([LAUNCHER, "--panel-status"],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
            process.communicate_utf8_async(null, null, (child, result) => {
                this.running = false;
                if (this.removed) return;
                try {
                    const [, output] = child.communicate_utf8_finish(result);
                    if (!child.get_successful()) throw new Error("Panel kotası alınamadı.");
                    this.status = JSON.parse(output);
                } catch (error) {
                    this.status.refresh_error = true;
                    global.logError(error);
                }
                this.render();
            });
        } catch (error) {
            this.running = false;
            this.status.refresh_error = true;
            this.render();
            global.logError(error);
        }
    }

    on_applet_clicked() {
        this.readCache();
        this.menu.toggle();
        if (this.menu.isOpen && GLib.get_monotonic_time() - this.lastAttempt > 300 * GLib.USEC_PER_SEC) this.refresh();
    }

    on_applet_removed_from_panel() {
        this.removed = true;
        if (this.timer) Mainloop.source_remove(this.timer);
        if (this.clockTimer) Mainloop.source_remove(this.clockTimer);
        if (this.lineTimer) Mainloop.source_remove(this.lineTimer);
        if (this.monitor) this.monitor.cancel();
        this.menu.destroy();
    }
}

function main(metadata, orientation, height, instance) {
    return new EvrenStatus(metadata, orientation, height, instance);
}
