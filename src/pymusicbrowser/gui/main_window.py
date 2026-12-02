from __future__ import annotations

import base64
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer

from pymusicbrowser.player import State

if TYPE_CHECKING:
    from ..player import Player

from PySide6 import QtGui
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
    QWidget,
)

from .. import database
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


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        # Load UI
        self.setCentralWidget(
            load_widget_from_file("src/pymusicbrowser/gui/main_widget.ui", QWidget)
        )

        self.setWindowIcon(ICON["main"])
        self.setWindowTitle("PyMusicBrowser")

        # Menu bar
        self.menu_file = self.menuBar().addMenu("File")
        self.action_rescan = QAction("Rescan database", self)
        self.menu_file.addAction(self.action_rescan)

        # Controls

        self.prev_button = get_child(self, QPushButton, "prev_button")
        self.play_button = get_child(self, QPushButton, "play_button")
        self.next_button = get_child(self, QPushButton, "next_button")
        self.stop_button = get_child(self, QPushButton, "stop_button")
        self.volume_button = get_child(self, QPushButton, "volume_button")
        self.volume_slider = get_child(self, QSlider, "volume_slider")
        self.volume_label = get_child(self, QLabel, "volume_label")
        self.time_slider = get_child(self, QSlider, "time_slider")
        self.time_current_label = get_child(self, QLabel, "time_current_label")
        self.time_total_label = get_child(self, QLabel, "time_total_label")

        self.prev_button.setIcon(ICON["prev"])
        self.play_button.setIcon(ICON["play"])
        self.next_button.setIcon(ICON["next"])
        self.stop_button.setIcon(ICON["stop"])
        self.volume_button.setIcon(ICON["volMedium"])

        self.play_button.pressed.connect(self.do_play_pause)
        self.prev_button.pressed.connect(self.do_previous)
        self.next_button.pressed.connect(self.do_next)
        self.stop_button.pressed.connect(self.do_stop)
        self.volume_button.pressed.connect(self.do_mute_volume)
        self.volume_slider.valueChanged.connect(self.do_change_volume)
        self.time_slider.valueChanged.connect(self.do_change_time)

        # Tray icon/menu

        self.menu = QMenu()
        actions = [
            ("Play/Pause", "play", self.do_play_pause),
            ("Previous song", "prev", self.do_previous),
            ("Next song", "next", self.do_next),
            ("Stop", "stop", self.do_stop),
            ("Quit", "quit", self.quit),
        ]

        for text, icon_key, slot in actions:
            action = QAction(text, self, icon=ICON[icon_key])
            action.triggered.connect(slot)
            self.menu.addAction(action)

        self.tray = QSystemTrayIcon(ICON["main"], self, visible=True)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.do_handle_tray_click)

        # Timer for the double click on the tray icon
        self.tray_timer = QTimer()
        self.tray_timer.setSingleShot(True)
        self.tray_timer.setInterval(
            QApplication.styleHints().mouseDoubleClickInterval()
        )

        # Keyboard shortcuts

        # TODO Add mouse prev/next for prev/next song
        for shortcut, action in [
            (" ", self.do_play_pause),
            ("<", self.do_previous),
            (">", self.do_next),
            ("ctrl + s", self.do_stop),
            # ("ctrl + q", self.browser.do_queue_selected),
            # ("ctrl + l", self.browser.do_focus_playing_song),
            # ("ctrl + f", self.browser.do_focus_search_bar),
            ("ctrl + m", self.do_toggle_tray),
        ]:
            tmp = QtGui.QShortcut(self)
            tmp.setKey(shortcut)
            tmp.activated.connect(action)

        # Function calls

        if not database.has_songs():
            self.do_scan()

        # Settings / Status restore
        self.volume = int(Setting.get_value(Key.VOLUME, "50"))
        self.muted = Setting.get_value(Key.VOLUME_MUTED, "False") == "True"
        geometry = Setting.get_value(Key.UI_GEOMETRY)
        state = Setting.get_value(Key.UI_STATE)

        if geometry != "":
            self.restoreGeometry(base64.b64decode(geometry.encode("utf-8")))
        if state != "":
            self.restoreState(base64.b64decode(state.encode("utf-8")))

    def quit(self) -> None:
        self.show()
        self.close()

    def closeEvent(self, event):
        self.player.quit()

        # get current geometry/state as utf-8 str
        geometry = base64.b64encode(self.saveGeometry().data()).decode("utf-8")
        state = base64.b64encode(self.saveState().data()).decode("utf-8")

        # and save them in settings
        Setting.upsert(Key.UI_GEOMETRY, geometry)
        Setting.upsert(Key.UI_STATE, state)

        QWidget.closeEvent(self, event)

    def do_handle_tray_click(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        match reason:
            case QSystemTrayIcon.ActivationReason.Trigger:
                if self.tray_timer.isActive():
                    self.tray_timer.stop()
                    self.do_toggle_tray()
                else:
                    self.tray_timer.start()

            case QSystemTrayIcon.ActivationReason.DoubleClick:
                self.tray_timer.stop()
                self.do_toggle_tray()

            case QSystemTrayIcon.ActivationReason.MiddleClick:
                self.do_play_pause()

    def do_toggle_tray(self) -> None:
        self.setVisible(not self.isVisible())

        # if visible, make sure it is in foreground
        if self.isVisible():
            self.activateWindow()

    def set_player(self, player: Player) -> None:
        self.player = player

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

    def do_previous(self) -> None:
        self.player.previous()

    def do_next(self) -> None:
        self.player.next()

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

    def do_scan(self) -> None:
        # TODO: write this
        print("do_scan")
