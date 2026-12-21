// Nextlink Penguin: press Ctrl+Alt+Shift+P and a penguin waddles to the middle of the screen,
// waves while blue and gold fireworks go off behind it and a bubble says "Built by Patrick
// Hurd", then walks off to the right. 11 seconds, silent.
//
// It only draws: one non-reactive layer added on top of the desktop for the 11 seconds, then
// destroyed. Clicks pass through and it never takes focus. No network, no files written, no
// commands. User session only: GNOME disables it on the lock screen, and disable() removes
// the layer and the shortcut. Nothing is on screen at rest. Timing follows
// NextDesk-4K/Handoff/animation/index.html (laid out for a 1920x1080 screen, then scaled).
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const POSES = ['walk-1', 'walk-2', 'walk-3', 'front', 'wave', 'blink'];
const WALK_CYCLE = [0, 1, 2, 1];
const POSE_NUDGE = [12, 4, 1, 5, 0, 0];  // centres each pose's body on the path
const SIZE = 182;                        // penguin size on a 1920-wide screen
const LENGTH = 11;                       // seconds
const ARRIVE = 3.7, LEAVE = 7.3;         // walking in until ARRIVE, out after LEAVE
const CREDIT_IN = 3.85, CREDIT_OUT = 7.15;
const TICK_MS = 16;
// [start s, x, y, radius, colour] on a 1920x1080 screen.
const BURSTS = [[3.99, 420, 298, 220, '#ffbd50'], [4.05, 1435, 327, 190, '#b4e6ff'],
    [4.28, 866, 196, 127, '#ffeead'], [4.48, 1660, 190, 95, '#ffc461'], [4.6, 640, 411, 96, '#80caff'],
    [5.35, 1200, 225, 165, '#ffce75'], [5.78, 330, 392, 130, '#99dbff'], [6.04, 1570, 330, 187, '#ffe592'],
    [6.42, 710, 229, 156, '#ffbf45']];
const SPARKS = 90, TRAIL = 6, BURST_LIFE = 2.25;

function rgb(hex) {
    return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);
}

export default class NextlinkPenguin extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        const frames = this.dir.get_child('frames');
        this._icons = POSES.map(pose => Gio.FileIcon.new(frames.get_child(`${pose}.png`)));
        let seed = 28;  // same sparks every time, like the reference
        const rand = () => (seed = seed * 16807 % 2147483647) / 2147483647;
        this._bursts = BURSTS.map(([t, x, y, r, c]) => ({
            t, x, y, r, c: rgb(c),
            sparks: Array.from({length: SPARKS}, (_, i) => {
                const a = i * 2.4, v = r * Math.sqrt(1 - rand() ** 2);
                return [v * Math.cos(a), v * Math.sin(a), rand()];
            }),
        }));
        Main.wm.addKeybinding('walk-shortcut', this._settings, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, () => this.walk());
        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this._stop());
    }

    disable() {
        Main.wm.removeKeybinding('walk-shortcut');
        Main.layoutManager.disconnect(this._monitorsId);
        this._stop();
        this._settings = null;
        this._interface = null;
        this._icons = null;
        this._bursts = null;
    }

    walk() {
        // One show at a time, and none when the person asked for less motion.
        if (this._layer || !this._interface.get_boolean('enable-animations'))
            return;
        const area = Main.layoutManager.getWorkAreaForMonitor(Main.layoutManager.primaryIndex);
        this._area = area;
        this._k = area.width / 1920;
        this._layer = new St.Widget({reactive: false, x: area.x, y: area.y, width: area.width, height: area.height});
        this._sky = new St.DrawingArea({reactive: false, width: area.width, height: area.height});
        this._sky.connect('repaint', () => this._paintFireworks());
        this._credit = new St.Label({
            reactive: false, opacity: 0,
            style: `font-size: ${Math.round(30 * this._k)}px; color: #ffffff; ` +
                `padding: ${Math.round(20 * this._k)}px ${Math.round(36 * this._k)}px; ` +
                `border-radius: ${Math.round(35 * this._k)}px; border: 1px solid rgba(255,255,255,0.3); ` +
                'background-gradient-direction: vertical; background-gradient-start: rgba(19,41,82,0.96); ' +
                'background-gradient-end: rgba(6,20,49,0.92); box-shadow: 0 10px 35px rgba(2,9,31,0.4);',
        });
        this._credit.clutter_text.set_markup('Built by <span foreground="#ffce70"><b>Patrick Hurd</b></span>');
        this._bird = new St.Icon({reactive: false, gicon: this._icons[0], icon_size: Math.round(SIZE * this._k)});
        this._bird.set_pivot_point(0.5, 0.96);
        this._layer.add_child(this._sky);
        this._layer.add_child(this._credit);
        this._layer.add_child(this._bird);
        Main.layoutManager.uiGroup.add_child(this._layer);
        this._start = GLib.get_monotonic_time();
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, TICK_MS, () => this._tick());
        this._tick();
    }

    _tick() {
        const t = (GLib.get_monotonic_time() - this._start) / 1e6;
        if (t >= LENGTH) {
            this._timer = 0;
            this._stop();
            return GLib.SOURCE_REMOVE;
        }
        this._t = t;
        const k = this._k, h = this._area.height;
        const moving = t < ARRIVE || t > LEAVE;
        const u = t < ARRIVE ? t / ARRIVE : t > LEAVE ? 1 + (t - LEAVE) / ARRIVE : 1;
        const x = (-105 + 1065 * u) * k;
        const step = u * 13, phase = step * Math.PI * 2;
        const blink = (t > 5.4 && t < 5.65) || (t > 6.54 && t < 6.69);
        const pose = moving ? WALK_CYCLE[Math.floor(step * 4) % 4] : t < 4 || t > 7 ? 3 : blink ? 5 : 4;
        const bounce = moving ? 9 * Math.sin(phase) ** 2 : 3 * Math.sin(t * 6);
        this._bird.gicon = this._icons[pose];
        this._bird.rotation_angle_z = moving ? 4 * Math.sin(phase) : 2 * Math.sin(t * 7);
        this._bird.set_position(Math.round(x - (91 + POSE_NUDGE[pose]) * k),
            Math.round(h - (SIZE + 4 + bounce) * k));
        // The credit bubble fades in above the penguin while it waves.
        const fade = Math.max(0, Math.min(1, (t - CREDIT_IN) * 4, (CREDIT_OUT - t) * 4));
        this._credit.opacity = Math.round(255 * fade);
        if (fade > 0) {
            const [, w] = this._credit.get_preferred_width(-1);
            const [, ch] = this._credit.get_preferred_height(w);
            this._credit.set_position(Math.round((this._area.width - w) / 2),
                Math.round(h - (SIZE + 70) * k - ch + 14 * (1 - fade) * k));
        }
        if (t > 3.9 && t < 6.42 + BURST_LIFE + 0.1)
            this._sky.queue_repaint();
        return GLib.SOURCE_CONTINUE;
    }

    _paintFireworks() {
        const cr = this._sky.get_context();
        const t = this._t ?? 0, k = this._k;
        for (const {t: start, x, y, r, c, sparks} of this._bursts) {
            const a = t - start;
            if (a < 0 || a > BURST_LIFE)
                continue;
            for (const [dx, dy, s] of sparks) {
                const life = Math.max(0, 1 - a / (1.2 + s)) * (0.76 + 0.24 * Math.sin(26 * a + s * 53));
                if (life <= 0)
                    continue;
                for (let j = 0; j < TRAIL; j++) {
                    const b = a - j * 0.03;
                    if (b < 0)
                        break;
                    const f = 1 - Math.exp(-b * 2.6);
                    const px = (x + dx * f) * k, py = (y + dy * f + 47 * b * b) * k;
                    const w = (j ? 1.6 : 2.6) * k;
                    const alpha = Math.min(1, 1.45 * life) * (1 - j / TRAIL);
                    if (j)
                        cr.setSourceRGBA(c[0], c[1], c[2], alpha);
                    else
                        cr.setSourceRGBA(1, 0.98, 0.89, alpha);
                    cr.rectangle(px, py, w, w);
                    cr.fill();
                }
            }
        }
        cr.$dispose();
    }

    _stop() {
        if (this._timer) {
            GLib.source_remove(this._timer);
            this._timer = 0;
        }
        this._layer?.destroy();
        this._layer = null;
        this._sky = null;
        this._credit = null;
        this._bird = null;
    }
}
