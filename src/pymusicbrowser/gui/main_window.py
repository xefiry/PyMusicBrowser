from __future__ import annotations

from typing import TYPE_CHECKING

from pymusicbrowser.player import State

if TYPE_CHECKING:
    from ..player import Player

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton, QSlider

from ..database.setting import Key, Setting
from .utils import get_child, load_widget_from_file, s_to_t

ICON = {
    "main": QIcon.fromTheme(QIcon.ThemeIcon.AudioCard),
    "quit": QIcon.fromTheme(QIcon.ThemeIcon.ApplicationExit),
    "clear": QIcon.fromTheme(QIcon.ThemeIcon.EditClear),
    "play": QIcon.fromTheme(QIcon.ThemeIcon.MediaPlaybackStart),
    "pause": QIcon.fromTheme(QIcon.ThemeIcon.MediaPlaybackPause),
    "prev": QIcon.fromTheme(QIcon.ThemeIcon.MediaSkipBackward),
    "next": QIcon.fromTheme(QIcon.ThemeIcon.MediaSkipForward),
    "stop": QIcon.fromTheme(QIcon.ThemeIcon.MediaPlaybackStop),
    "volHigh": QIcon.fromTheme(QIcon.ThemeIcon.AudioVolumeHigh),
    "volMedium": QIcon.fromTheme(QIcon.ThemeIcon.AudioVolumeMedium),
    "volLow": QIcon.fromTheme(QIcon.ThemeIcon.AudioVolumeLow),
    "volMuted": QIcon.fromTheme(QIcon.ThemeIcon.AudioVolumeMuted),
}


class MainWindow:
    def __init__(self) -> None:
        # Load UI
        self.ui = load_widget_from_file(
            "src/pymusicbrowser/gui/main_window.ui", QMainWindow
        )

        self.rescan_action = get_child(self.ui, QAction, "rescan_action")
        self.rescan_action.triggered.connect(self.do_scan)

        self.prev_button = get_child(self.ui, QPushButton, "prev_button")
        self.play_button = get_child(self.ui, QPushButton, "play_button")
        self.next_button = get_child(self.ui, QPushButton, "next_button")
        self.stop_button = get_child(self.ui, QPushButton, "stop_button")
        self.volume_button = get_child(self.ui, QPushButton, "volume_button")
        self.volume_slider = get_child(self.ui, QSlider, "volume_slider")
        self.volume_label = get_child(self.ui, QLabel, "volume_label")
        self.time_slider = get_child(self.ui, QSlider, "time_slider")

        self.time_current_label = get_child(self.ui, QLabel, "time_current_label")
        self.time_total_label = get_child(self.ui, QLabel, "time_total_label")

        self.prev_button.setIcon(ICON["prev"])
        self.play_button.setIcon(ICON["play"])
        self.next_button.setIcon(ICON["next"])
        self.stop_button.setIcon(ICON["stop"])
        self.volume_button.setIcon(ICON["volMedium"])

        self.volume = int(Setting.get_value(Key.VOLUME, "50"))
        self.muted = Setting.get_value(Key.VOLUME_MUTED, "False") == "True"

    def set_player(self, player: Player) -> None:
        self.player = player

        self.play_button.pressed.connect(self.do_play_pause)
        self.prev_button.pressed.connect(self.player.previous)
        self.next_button.pressed.connect(self.player.next)
        self.stop_button.pressed.connect(self.do_stop)
        self.volume_button.pressed.connect(self.do_mute_volume)
        self.volume_slider.valueChanged.connect(self.do_change_volume)
        self.time_slider.valueChanged.connect(self.do_change_time)

        # set mute & volume only when we have the player loaded
        self.set_volume(self.volume, self.muted)

    def do_play_pause(self) -> None:
        self.player.play_pause()

        new_icon = "pause" if self.player.state == State.PLAY else "play"
        self.play_button.setIcon(ICON[new_icon])

        self.time_slider.setEnabled(True)

    def do_stop(self) -> None:
        self.player.stop()

        self.play_button.setIcon(ICON["play"])

        self.time_slider.setEnabled(False)

    def set_time_current(self, time: int) -> None:
        _time = int(time / 1000)
        self.time_current_label.setText(s_to_t(_time))
        self.time_slider.blockSignals(True)
        self.time_slider.setValue(_time)
        self.time_slider.blockSignals(False)

    def set_time_total(self, time: int) -> None:
        _time = int(time / 1000)
        self.time_total_label.setText(s_to_t(_time))
        self.time_slider.blockSignals(True)
        self.time_slider.setRange(0, _time)
        self.time_slider.blockSignals(False)

    def do_mute_volume(self) -> None:
        self.muted = not self.muted
        self.set_volume(self.volume, self.muted)

    def do_change_volume(self) -> None:
        self.set_volume(self.volume_slider.value(), self.muted)

    def set_volume(self, volume: int, muted: bool) -> None:
        self.volume = volume
        self.muted = muted

        if self.muted:
            self.player.set_volume(0)
        else:
            self.player.set_volume(volume / 100)

        self.volume_slider.blockSignals(True)
        self.volume_slider.setValue(volume)
        self.volume_slider.blockSignals(False)
        self.volume_label.setText(f"{volume} %")

        if muted:
            strength = "volMuted"
        elif volume > 66:
            strength = "volHigh"
        elif volume > 33:
            strength = "volMedium"
        else:
            strength = "volLow"

        self.volume_button.setIcon(ICON[strength])

        Setting.upsert(Key.VOLUME, str(volume))
        Setting.upsert(Key.VOLUME_MUTED, str(muted))

    def do_change_time(self) -> None:
        time = self.time_slider.value() * 1000
        self.player.seek(time)

    def show(self) -> None:
        self.ui.show()

    def do_scan(self) -> None:
        # TODO: write this
        print("do_scan")
