// Nextlink Penguin: press Ctrl+Alt+Shift+P and a penguin waddles across the screen.
//
// It only draws: one non-reactive picture added on top of the desktop, moved by a timer and
// destroyed at the end. Clicks pass through it and it never takes focus. No network, no
// files written, no commands. User session only: GNOME disables it on the lock screen,
// and disable() removes the picture and the shortcut. The frames are SVGs that the
// installer writes into frames/ (drawn by scripts/desktop_art.py).
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const SIZE = 112;          // logical px; St scales it for HiDPI
const TICK_MS = 16;
const STEP_MS = 170;       // one footstep
const SPEED = 260;         // logical px per second
const PAUSE = [            // [until ms into the pause, pose]
    [180, 'blink'], [500, 'left'], [1900, 'wave'], [2100, 'blink'], [2400, 'left'],
];

export default class NextlinkPenguin extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._interface = new Gio.Settings({schema_id: 'org.gnome.desktop.interface'});
        const frames = this.dir.get_child('frames');
        this._icons = {};
        for (const pose of ['left', 'right', 'wave', 'blink'])
            this._icons[pose] = Gio.FileIcon.new(frames.get_child(`${pose}.svg`));
        Main.wm.addKeybinding('walk-shortcut', this._settings, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, () => this.walk());
    }

    disable() {
        Main.wm.removeKeybinding('walk-shortcut');
        this._stop();
        this._settings = null;
        this._interface = null;
        this._icons = null;
    }

    walk() {
        // One walk at a time, and none when the person asked for less motion.
        if (this._actor || !this._interface.get_boolean('enable-animations'))
            return;
        const monitor = Main.layoutManager.primaryIndex;
        const area = Main.layoutManager.getWorkAreaForMonitor(monitor);
        this._actor = new St.Icon({gicon: this._icons.left, icon_size: SIZE, reactive: false});
        this._actor.set_pivot_point(0.5, 1);
        Main.layoutManager.uiGroup.add_child(this._actor);
        this._left = area.x - SIZE;
        this._right = area.x + area.width + SIZE;
        this._stopAt = area.x + area.width * 0.66;
        this._y = area.y + area.height - SIZE - 2;
        this._x = this._left;
        this._phase = 'in';
        this._pauseStart = 0;
        this._last = GLib.get_monotonic_time();
        this._start = this._last;
        this._place(0);
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, TICK_MS, () => this._tick());
    }

    _tick() {
        const now = GLib.get_monotonic_time();
        const dt = (now - this._last) / 1e6;
        this._last = now;
        const ms = (now - this._start) / 1000;
        if (this._phase === 'pause') {
            const into = ms - this._pauseStart;
            const step = PAUSE.find(([until]) => into < until);
            if (step) {
                this._actor.gicon = this._icons[step[1]];
                this._actor.rotation_angle_z = step[1] === 'wave' ? Math.sin(into / 120) * 3 : 0;
                this._actor.translation_y = 0;
                return GLib.SOURCE_CONTINUE;
            }
            this._phase = 'out';
        }
        this._x += SPEED * dt;
        if (this._phase === 'in' && this._x >= this._stopAt) {
            this._phase = 'pause';
            this._pauseStart = ms;
            return GLib.SOURCE_CONTINUE;
        }
        if (this._x >= this._right) {
            this._timer = 0;
            this._stop();
            return GLib.SOURCE_REMOVE;
        }
        this._place(ms);
        return GLib.SOURCE_CONTINUE;
    }

    _place(ms) {
        // Waddle: alternate feet, rock side to side, and bob a little with each step.
        const swing = Math.sin((ms / STEP_MS) * Math.PI);
        this._actor.gicon = Math.floor(ms / STEP_MS) % 2 ? this._icons.right : this._icons.left;
        this._actor.rotation_angle_z = swing * 6;
        this._actor.translation_y = -Math.abs(swing) * 4;
        this._actor.set_position(Math.round(this._x), Math.round(this._y));
    }

    _stop() {
        if (this._timer) {
            GLib.source_remove(this._timer);
            this._timer = 0;
        }
        this._actor?.destroy();
        this._actor = null;
    }
}
