const Applet = imports.ui.applet;
const PopupMenu = imports.ui.popupMenu;
const Mainloop = imports.mainloop;
const { Gio, GLib, Pango, St } = imports.gi;

const BIN = GLib.build_filenamev([GLib.get_home_dir(), ".local", "bin"]);
// Yeni ad turanx-code; eski kurulumlarda yalnız evren-code bulunabilir.
const LAUNCHER = ["turanx-code", "evren-code"]
    .map((name) => GLib.build_filenamev([BIN, name]))
    .find((path) => GLib.file_test(path, GLib.FileTest.IS_EXECUTABLE)) || GLib.build_filenamev([BIN, "turanx-code"]);
const CONFIG = GLib.build_filenamev([GLib.get_user_config_dir(), "evren-code"]);
const CACHE = "panel-status.json";
const APP_NAME = "TuranX Code";
const SHORT_PERIODS = { day: "Bugün", hour: "Son 1 saat" };
const OTHER_PERIODS = { week: "Bu hafta", month: "Bu ay", year: "Bu yıl" };
const NUMBER = new Intl.NumberFormat("tr-TR");
const COMPACT = new Intl.NumberFormat("tr-TR", { notation: "compact", maximumFractionDigits: 1 });
const CREDIT = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 4 });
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

// Yenilenmeye bir saatten az kaldıysa dakika, değilse saat: "03.00’te", "40 dakika sonra".
function renewText(value, now = Date.now()) {
    const time = Date.parse(value);
    if (!Number.isFinite(time) || time <= now) return null;
    const minutes = Math.ceil((time - now) / 60000);
    if (minutes < 60) return `Kota ${minutes} dakika sonra yenileniyor`;
    const date = new Date(time);
    const clock = CLOCK.format(date).replace(":", ".");
    return `Kota ${clock}’${clockSuffix(date.getHours(), date.getMinutes())} yenileniyor`;
}

// Okunuşa göre bulunma eki: 03.00’te, 06.00’da, 01.00’de, 10.30’da.
function clockSuffix(hour, minute) {
    const n = minute || hour;
    const tens = { 0: "da", 10: "da", 20: "de", 30: "da", 40: "ta", 50: "de" };
    const ones = { 1: "de", 2: "de", 3: "te", 4: "te", 5: "te", 6: "da", 7: "de", 8: "de", 9: "da" };
    return n % 10 ? ones[n % 10] : tens[n];
}

const MODEL_WORDS = { deepseek: "DeepSeek", qwen: "Qwen", glm: "GLM", gemma: "Gemma", llama: "Llama", gpt: "GPT", vl: "VL" };

// "deepseek-v4.1-flash" -> "DeepSeek V4.1 Flash"
function modelName(id) {
    return id.split(/[-_]/).filter(Boolean).map((part) => {
        const low = part.toLowerCase();
        const known = Object.keys(MODEL_WORDS).find((key) => low.startsWith(key));
        if (known) return MODEL_WORDS[known] + part.slice(known.length);
        if (/^v\d/.test(low) || /^\d+(\.\d+)?b$/.test(low)) return part.toUpperCase();
        return part.charAt(0).toUpperCase() + part.slice(1);
    }).join(" ");
}

function usageText(period) {
    if (!period) return "Bilgi yok";
    if (!period.replies) return "Kullanılmadı";
    return `${NUMBER.format(period.replies)} yanıt, ${tokens(period.tokens)}`;
}

// En kısa dönemden başlayarak kullanım olan ilk dönemin dökümü.
function breakdownText(usage) {
    const names = { day: "Bugün", week: "Bu hafta", month: "Bu ay" };
    for (const key of ["day", "week", "month"]) {
        const p = usage?.[key];
        if (p?.replies && Number.isFinite(p.sent)) {
            return [`${names[key]} ayrıntısı`,
                `  Yeni gönderilen: ${tokens(p.sent)}`,
                `  Önbellekten okunan: ${tokens(p.cached)}`,
                `  Modelin yazdığı: ${tokens(p.output)}`].join("\n");
        }
    }
    return "";
}

// Günlük kotanın kullanılan kısmı: "%0,03", "%42".
function usedPercent(used) {
    const digits = used > 0 && used < 0.01 ? 2 : 0;
    return `%${new Intl.NumberFormat("tr-TR", { maximumFractionDigits: digits }).format(used * 100)}`;
}

// "%84’ünü", "%20’sini", "%0,03’ünü": okunuşun son kelimesine göre belirtme eki.
function percentObject(text) {
    const digits = text.replace(/\D/g, "");
    const ones = { 1: "ini", 2: "sini", 3: "ünü", 4: "ünü", 5: "ini", 6: "sını", 7: "sini", 8: "ini", 9: "unu" };
    const tens = { 1: "unu", 2: "sini", 3: "unu", 4: "ını", 5: "sini", 6: "ını", 7: "ini", 8: "ini", 9: "ını" };
    let suffix;
    if (text.includes(",") || Number(digits) % 10) suffix = ones[digits.slice(-1)] || "ını";
    else if (digits === "100") suffix = "ünü";
    else if (digits === "0") suffix = "ını";
    else suffix = tens[digits.slice(-2, -1)];
    return `${text}’${suffix}`;
}

// Kullanıma göre kısa, yüreklendirici bir söz.
const CHEERS = [
    [0, "Bugün henüz başlamadınız, kota sizi bekliyor"],
    [0.01, "Daha ısınma turundasınız"],
    [0.1, "İyi başlangıç, kotanın çoğu duruyor"],
    [0.25, "Tempolu gidiyorsunuz, yakıt bol"],
    [0.5, "Güzel ilerliyorsunuz, yarısı bile bitmedi"],
    [0.75, "Yarıyı geçtiniz, kısa isteklerle devam"],
    [0.9, "Son düzlük: hedefli sorular sorun"],
    [1, "Kota bitmek üzere, kalanı iyi kullanın"],
];

function cheer(used) {
    if (used >= 1) return "Bugünlük bu kadar, yarın yeniden";
    if (used <= 0) return CHEERS[0][1];
    return CHEERS.find(([limit]) => used < limit && limit > 0)[1];
}

// TuranX Code’daki “Oturum izinleri” seçimi.
const PERMISSIONS = { plan: "İnceleme (yalnız okur)", manual: "Onaylı (her adımda sorar)", bypassPermissions: "Tam yetki (sormadan çalışır)" };
const PERMISSION_NAMES = { plan: "İnceleme", manual: "Onaylı", bypassPermissions: "Tam yetki" };
const PERMISSION_LINE = { plan: "İnceleme modundasınız", manual: "Onaylı moddasınız", bypassPermissions: "Tam yetki modundasınız" };

// EVREN yoğun saat tarifesi (İstanbul saati, UTC+3). Döner: { active, text } ya da null.
// Saatin okunuşuna göre yönelme eki: 18.00’e, 17.00’ye, 09.00’a.
function dative(clock) {
    const [h, m] = clock.split(":").map(Number);
    const spoken = m ? m : h;
    const ONES = ["", "e", "ye", "e", "e", "e", "ya", "ye", "e", "a"];
    const TENS = ["a", "a", "ye", "a", "a", "ye"];
    return spoken === 0 ? "a" : spoken % 10 ? ONES[spoken % 10] : TENS[spoken / 10];
}

function peakState(peak, now = Date.now()) {
    if (!peak || !peak.start || !peak.end || !Array.isArray(peak.days)) return null;
    const local = new Date(now + 3 * 3600000);
    const day = local.getUTCDay() || 7; // 1 = pazartesi … 7 = pazar
    const date = local.toISOString().slice(0, 10);
    const minutes = local.getUTCHours() * 60 + local.getUTCMinutes();
    const toMinutes = (text) => Number(text.slice(0, 2)) * 60 + Number(text.slice(3, 5));
    const start = toMinutes(peak.start);
    const end = toMinutes(peak.end);
    const times = `${peak.start.replace(":", ".")}-${peak.end.replace(":", ".")}`;
    const factor = Number(peak.multiplier) > 1 ? `normalin ${CREDIT.format(peak.multiplier)} katı kredi harcanır` : "fiyat farklı";
    const workday = peak.days.includes(day) && !(peak.excluded_dates || []).includes(date);
    if (workday && minutes >= start && minutes < end) {
        const until = peak.end.replace(":", ".");
        return { active: true, text: `Yoğun saat: ${until}’${dative(peak.end)} kadar ${factor}` };
    }
    const weekdays = peak.days.length === 5 && peak.days.every((d) => d >= 1 && d <= 5) ? "hafta içi" : "belirli günlerde";
    return { active: false, text: `Normal fiyat saati (yoğun saat ${weekdays} ${times})` };
}

// Panelde sırayla gösterilecek kısa bilgiler.
function panelLines(s, ratio) {
    if (s.has_key === false) return ["EVREN anahtarı girilmedi"];
    const remaining = s.daily_remaining_tokens;
    if (!Number.isFinite(remaining) || remaining < 0) return [s.refresh_error ? "EVREN’e ulaşılamıyor" : APP_NAME];
    const lines = [];
    if (remaining === 0) lines.push("Günlük kota bitti");
    else if (ratio !== null && ratio < 0.25) lines.push(`Kota azaldı: ${NUMBER.format(remaining)} token kaldı`);
    else lines.push(`Kalan kota: ${NUMBER.format(remaining)} token`);
    const limit = s.daily_limit_tokens;
    if (Number.isFinite(limit) && limit > 0 && limit >= remaining) {
        const used = (limit - remaining) / limit;
        if (used > 0) {
            lines.push(`Bugün harcanan: ${NUMBER.format(limit - remaining)} token`);
            lines.push(`Günlük kotanın ${percentObject(usedPercent(used))} kullandınız`);
        }
        lines.push(cheer(used));
    }
    const peak = peakState(s.peak);
    if (peak) lines.push(peak.text);
    const renew = renewText(s.daily_reset_at);
    if (renew) lines.push(renew);
    if (Number.isFinite(s.remaining_cr)) lines.push(`CR bakiyesi: ${CREDIT.format(s.remaining_cr)} CR`);
    if (s.model) lines.push(`Model: ${modelName(s.model)}`);
    if (PERMISSION_LINE[s.permission]) lines.push(PERMISSION_LINE[s.permission]);
    const year = s.usage?.year;
    if (year?.top_model) lines.push(`Bu yıl en çok: ${modelName(year.top_model)}`);
    const today = s.usage?.day;
    if (today?.replies) lines.push(`Claude Code bugün ${NUMBER.format(today.replies)} yanıt aldı`);
    if (s.refresh_error) lines.push("Son sorgu başarısız, eski bilgi");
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
    // Uzun değerler (model adı, "161 yanıt, 19.781.994 token") kesilmez, gerekirse alt satıra geçer.
    value.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
    value.clutter_text.line_wrap = true;
    value.clutter_text.line_alignment = Pango.Alignment.RIGHT;
    row.add(key);
    row.add(value, { expand: true, x_fill: false, x_align: St.Align.END });
    container.add(row);
    value.keyLabel = key;
    value.keyTitle = title;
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
        this.metadata = metadata;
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
        this.cheer = label("evren-panel-secondary");
        summary.add(this.cheer);
        this.limit = metric(summary, "EVREN’in günlük hakkı");
        this.reset = metric(summary, "Yenilenme");
        this.credit = metric(summary, "CR bakiyesi");
        this.peak = label("evren-panel-secondary");
        summary.add(this.peak);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const details = this.addSection(this.menu, "evren-panel-details");
        this.model = metric(details, "Model");
        this.model.add_style_class_name("evren-panel-model");
        this.permission = metric(details, "Yetki");
        this.context = metric(details, "Bağlam");

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const usage = this.addSection(this.menu, "evren-panel-details");
        const usageTitle = label("evren-panel-section-title");
        usageTitle.text = "EVREN ile Claude Code kullanımı";
        usage.add(usageTitle);
        this.usage = {};
        for (const [key, title] of Object.entries(SHORT_PERIODS)) this.usage[key] = metric(usage, title);
        this.breakdown = label("evren-panel-secondary");
        usage.add(this.breakdown);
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
        // Panel normalde kalan kotayı gösterir; saatte bir kez öteki bilgileri
        // sırayla (her biri 8 saniye) gösterip yeniden kalan kotaya döner.
        this.tourTimer = Mainloop.timeout_add_seconds(3600, () => {
            this.startTour();
            return true;
        });
        this.clockTimer = Mainloop.timeout_add_seconds(30, () => {
            if (this.menu.isOpen) this.reset.text = resetTime(this.status.daily_reset_at);
            return true;
        });
    }

    startTour() {
        if (this.lineTimer || this.menu.isOpen || !(this.lines?.length > 1)) return;
        this.lineIndex = 0;
        this.lineTimer = Mainloop.timeout_add_seconds(8, () => {
            this.lineIndex += 1;
            if (this.menu.isOpen || this.lineIndex >= this.lines.length) {
                this.lineIndex = 0;
                this.showLine();
                this.lineTimer = 0;
                return false;
            }
            this.showLine();
            return true;
        });
    }

    showLine() {
        const lines = this.lines || [APP_NAME];
        this.lineIndex = (this.lineIndex || 0) % lines.length;
        this.set_applet_label(lines[this.lineIndex]);
        // Yazı kendini anlatıyorsa ikon fazlalık; yalnız bilgi yokken ikon kalsın.
        if (lines.length > 1) this.hide_applet_icon();
        else this.set_applet_icon_path(GLib.build_filenamev([this.metadata.path, "icon.png"]));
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

    readPermission() {
        try {
            const file = Gio.File.new_for_path(GLib.build_filenamev([CONFIG, "ui_prefs.json"]));
            if (!file.query_exists(null)) return null;
            const [, bytes] = file.load_contents(null);
            return JSON.parse(imports.byteArray.toString(bytes)).permission_mode || null;
        } catch (error) {
            return null;
        }
    }

    render() {
        this.status.permission = this.readPermission();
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
            s.usage?.day?.replies ? `Bugün: ${usageText(s.usage.day)}` : "",
            s.model ? `Model: ${modelName(s.model)}` : "",
            PERMISSIONS[s.permission] ? `Yetki: ${PERMISSIONS[s.permission]}` : "",
            checked ? `Son bakış: ${checked}` : "",
        ].filter(Boolean);
        this.set_applet_tooltip(tooltip.join("\n"));

        this.quotaHint.text = share ? `${share} kaldı` : "";
        for (const level of ["low", "critical"]) this.remaining.remove_style_class_name(`evren-panel-${level}`);
        if (this.ratio !== null && this.ratio <= 0.1) this.remaining.add_style_class_name("evren-panel-critical");
        else if (this.ratio !== null && this.ratio <= 0.25) this.remaining.add_style_class_name("evren-panel-low");
        this.remaining.text = tokens(remaining);
        this.limit.text = tokens(s.daily_limit_tokens);
        const limitOk = Number.isFinite(s.daily_limit_tokens) && s.daily_limit_tokens > 0 && Number.isFinite(remaining) && remaining >= 0;
        const usedShare = limitOk ? Math.max(0, (s.daily_limit_tokens - remaining) / s.daily_limit_tokens) : null;
        this.cheer.text = usedShare === null ? "" : usedShare > 0
            ? `Günlük kotanın ${percentObject(usedPercent(usedShare))} kullandınız. ${cheer(usedShare)}.`
            : `${cheer(usedShare)}.`;
        this.reset.text = resetTime(s.daily_reset_at);
        this.credit.text = Number.isFinite(s.remaining_cr) ? `${CREDIT.format(s.remaining_cr)} CR` : "Bilgi yok";
        this.peak.text = peakState(s.peak)?.text || "";
        this.model.text = s.model ? modelName(s.model) : "Seçilmedi";
        this.permission.text = PERMISSION_NAMES[s.permission] || "Bilgi yok";
        this.context.text = tokens(s.context_length);
        // Yanıt sayısı soldaki etikete, token sayısı sağa: satırlar menüye sığar.
        for (const [key, value] of Object.entries(this.usage)) {
            const period = s.usage?.[key];
            value.keyLabel.text = period?.replies ? `${value.keyTitle}, ${NUMBER.format(period.replies)} yanıt` : value.keyTitle;
            value.text = !period ? "Bilgi yok" : period.replies ? tokens(period.tokens) : "Kullanılmadı";
        }
        this.breakdown.text = breakdownText(s.usage);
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
        if (this.tourTimer) Mainloop.source_remove(this.tourTimer);
        if (this.monitor) this.monitor.cancel();
        this.menu.destroy();
    }
}

function main(metadata, orientation, height, instance) {
    return new EvrenStatus(metadata, orientation, height, instance);
}
