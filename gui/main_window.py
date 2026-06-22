import json
import math
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem,
    QFileDialog, QLabel, QToolBar, QStatusBar, QTabWidget,
    QHeaderView, QComboBox, QPushButton, QSpinBox, QGroupBox,
    QSlider, QFrame
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QFont, QColor

from .radar_view import RadarView
from decoder.asterix import parse_asterix_file


def _get_record_time(rec):
    cat = rec.get('category')
    if cat == 48:
        return rec.get('I140', {}).get('Time of Day (s)', None)
    elif cat == 34:
        return rec.get('I030', {}).get('Time of Day (s)', None)
    return None


def _format_seconds(s):
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s % 60
    return f"{h:02d}:{m:02d}:{sec:05.2f}"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Asterix Tool Decoder by Rafik — Cat 34 / Cat 48")
        self.setMinimumSize(1400, 800)
        self.records = []
        self.current_file = None

        # Playback state
        self._sorted_records = []
        self._time_min = 0.0
        self._time_max = 0.0
        self._playback_time = 0.0
        self._playing = False
        self._playback_speed = 1.0
        self._trail_duration = 8.0
        self._timer = QTimer()
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._playback_tick)

        self._setup_ui()
        self._setup_menu()
        self._setup_toolbar()
        self._setup_statusbar()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(5, 5, 5, 5)

        content_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel: record list + detail
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Filter bar
        filter_group = QGroupBox("Filtres")
        filter_layout = QHBoxLayout(filter_group)
        filter_layout.addWidget(QLabel("Catégorie:"))
        self.cat_filter = QComboBox()
        self.cat_filter.addItems(["Toutes", "Cat 34", "Cat 48"])
        self.cat_filter.currentTextChanged.connect(self._apply_filter)
        filter_layout.addWidget(self.cat_filter)
        filter_layout.addStretch()
        left_layout.addWidget(filter_group)

        # Records table
        self.record_table = QTableWidget()
        self.record_table.setColumnCount(8)
        self.record_table.setHorizontalHeaderLabels([
            "#", "Cat", "SAC/SIC", "Heure", "Type", "Mode-3/A", "Callsign", "FL"
        ])
        self.record_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.record_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.record_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.record_table.setAlternatingRowColors(True)
        self.record_table.currentCellChanged.connect(self._on_record_selected)
        self.record_table.setFont(QFont("Monospace", 10))
        left_layout.addWidget(self.record_table, stretch=3)

        # Detail tree
        detail_label = QLabel("Détails du record sélectionné")
        detail_label.setFont(QFont("Monospace", 10, QFont.Weight.Bold))
        left_layout.addWidget(detail_label)

        self.detail_tree = QTreeWidget()
        self.detail_tree.setHeaderLabels(["Champ", "Valeur"])
        self.detail_tree.setAlternatingRowColors(True)
        self.detail_tree.setFont(QFont("Monospace", 10))
        self.detail_tree.header().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        left_layout.addWidget(self.detail_tree, stretch=2)

        content_splitter.addWidget(left_panel)

        # Right panel: radar view + stats
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)

        right_tabs = QTabWidget()

        # Radar tab
        radar_container = QWidget()
        radar_layout = QVBoxLayout(radar_container)
        radar_layout.setContentsMargins(0, 0, 0, 0)

        radar_controls = QHBoxLayout()
        radar_controls.addWidget(QLabel("Portée max (NM):"))
        self.range_spin = QSpinBox()
        self.range_spin.setRange(10, 512)
        self.range_spin.setValue(256)
        self.range_spin.valueChanged.connect(self._update_range)
        radar_controls.addWidget(self.range_spin)

        self.label_btn = QPushButton("Labels ON")
        self.label_btn.setCheckable(True)
        self.label_btn.setChecked(True)
        self.label_btn.clicked.connect(self._toggle_labels)
        radar_controls.addWidget(self.label_btn)

        radar_controls.addWidget(QLabel("  Zoom:"))
        self.zoom_out_btn = QPushButton("-")
        self.zoom_out_btn.setFixedWidth(30)
        self.zoom_out_btn.clicked.connect(self._zoom_out)
        radar_controls.addWidget(self.zoom_out_btn)

        self.zoom_label = QLabel("x1.0")
        self.zoom_label.setFixedWidth(50)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        radar_controls.addWidget(self.zoom_label)

        self.zoom_in_btn = QPushButton("+")
        self.zoom_in_btn.setFixedWidth(30)
        self.zoom_in_btn.clicked.connect(self._zoom_in)
        radar_controls.addWidget(self.zoom_in_btn)

        self.zoom_reset_btn = QPushButton("Reset")
        self.zoom_reset_btn.clicked.connect(self._zoom_reset)
        radar_controls.addWidget(self.zoom_reset_btn)

        radar_controls.addStretch()
        radar_layout.addLayout(radar_controls)

        self.radar_view = RadarView()
        self.radar_view.on_target_selected = self._on_radar_target_selected
        self.radar_view.on_zoom_changed = self._on_zoom_changed
        radar_layout.addWidget(self.radar_view)
        right_tabs.addTab(radar_container, "Vue Radar")

        # Stats tab
        stats_widget = QWidget()
        stats_layout = QVBoxLayout(stats_widget)
        self.stats_label = QLabel("Aucun fichier chargé")
        self.stats_label.setFont(QFont("Monospace", 11))
        self.stats_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.stats_label.setWordWrap(True)
        stats_layout.addWidget(self.stats_label)
        right_tabs.addTab(stats_widget, "Statistiques")

        right_layout.addWidget(right_tabs)
        content_splitter.addWidget(right_panel)

        content_splitter.setSizes([700, 700])
        main_layout.addWidget(content_splitter, stretch=1)

        # === Playback panel (bottom) ===
        playback_frame = QFrame()
        playback_frame.setFrameStyle(QFrame.Shape.StyledPanel)
        playback_frame.setStyleSheet("""
            QFrame { background-color: #1a1a1a; border: 1px solid #333; border-radius: 5px; padding: 5px; }
        """)
        playback_layout = QVBoxLayout(playback_frame)
        playback_layout.setContentsMargins(10, 5, 10, 5)
        playback_layout.setSpacing(5)

        # Row 1: transport controls + time display + speed
        transport_row = QHBoxLayout()

        self.btn_skip_back = QPushButton("<<")
        self.btn_skip_back.setFixedWidth(35)
        self.btn_skip_back.setToolTip("Retour au début")
        self.btn_skip_back.clicked.connect(self._playback_skip_start)
        transport_row.addWidget(self.btn_skip_back)

        self.btn_step_back = QPushButton("<")
        self.btn_step_back.setFixedWidth(35)
        self.btn_step_back.setToolTip("Reculer d'un pas")
        self.btn_step_back.clicked.connect(self._playback_step_back)
        transport_row.addWidget(self.btn_step_back)

        self.btn_play = QPushButton("PLAY")
        self.btn_play.setFixedWidth(70)
        self.btn_play.setCheckable(True)
        self.btn_play.setStyleSheet("""
            QPushButton { background-color: #004400; color: #00ff00; font-weight: bold; border: 1px solid #006600; }
            QPushButton:checked { background-color: #660000; color: #ff4444; }
            QPushButton:hover { background-color: #005500; }
        """)
        self.btn_play.clicked.connect(self._playback_toggle)
        transport_row.addWidget(self.btn_play)

        self.btn_step_fwd = QPushButton(">")
        self.btn_step_fwd.setFixedWidth(35)
        self.btn_step_fwd.setToolTip("Avancer d'un pas")
        self.btn_step_fwd.clicked.connect(self._playback_step_fwd)
        transport_row.addWidget(self.btn_step_fwd)

        self.btn_skip_end = QPushButton(">>")
        self.btn_skip_end.setFixedWidth(35)
        self.btn_skip_end.setToolTip("Aller à la fin")
        self.btn_skip_end.clicked.connect(self._playback_skip_end)
        transport_row.addWidget(self.btn_skip_end)

        transport_row.addSpacing(15)

        # Current time display
        self.time_display = QLabel("00:00:00.00")
        self.time_display.setFont(QFont("Monospace", 14, QFont.Weight.Bold))
        self.time_display.setStyleSheet("color: #00ff00; background-color: #0a0a0a; padding: 3px 10px; border: 1px solid #333; border-radius: 3px;")
        self.time_display.setFixedWidth(160)
        self.time_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        transport_row.addWidget(self.time_display)

        transport_row.addSpacing(5)
        self.time_range_label = QLabel("/ 00:00:00.00")
        self.time_range_label.setFont(QFont("Monospace", 10))
        self.time_range_label.setStyleSheet("color: #888;")
        transport_row.addWidget(self.time_range_label)

        transport_row.addSpacing(20)

        # Speed control
        transport_row.addWidget(QLabel("Vitesse:"))
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["0.25x", "0.5x", "1x", "2x", "5x", "10x", "20x", "50x"])
        self.speed_combo.setCurrentText("1x")
        self.speed_combo.currentTextChanged.connect(self._speed_changed)
        self.speed_combo.setFixedWidth(70)
        transport_row.addWidget(self.speed_combo)

        transport_row.addSpacing(20)

        # Trail duration
        transport_row.addWidget(QLabel("Trail (s):"))
        self.trail_spin = QSpinBox()
        self.trail_spin.setRange(1, 120)
        self.trail_spin.setValue(8)
        self.trail_spin.setFixedWidth(60)
        self.trail_spin.valueChanged.connect(self._trail_changed)
        transport_row.addWidget(self.trail_spin)

        transport_row.addSpacing(20)

        # Active targets count
        self.active_targets_label = QLabel("Cibles: 0")
        self.active_targets_label.setFont(QFont("Monospace", 10, QFont.Weight.Bold))
        self.active_targets_label.setStyleSheet("color: #00cc00;")
        transport_row.addWidget(self.active_targets_label)

        transport_row.addStretch()

        # Mode toggle
        self.mode_btn = QPushButton("Mode: Statique")
        self.mode_btn.setCheckable(True)
        self.mode_btn.setToolTip("Basculer entre vue statique (tous les records) et playback")
        self.mode_btn.clicked.connect(self._toggle_playback_mode)
        transport_row.addWidget(self.mode_btn)

        playback_layout.addLayout(transport_row)

        # Row 2: timeline slider
        slider_row = QHBoxLayout()

        self.time_start_label = QLabel("00:00:00")
        self.time_start_label.setFont(QFont("Monospace", 8))
        self.time_start_label.setStyleSheet("color: #666;")
        slider_row.addWidget(self.time_start_label)

        self.timeline_slider = QSlider(Qt.Orientation.Horizontal)
        self.timeline_slider.setRange(0, 10000)
        self.timeline_slider.setValue(0)
        self.timeline_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                border: 1px solid #444; height: 8px; background: #1a1a1a; border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #00cc00; border: 1px solid #009900; width: 16px; margin: -5px 0;
                border-radius: 8px;
            }
            QSlider::sub-page:horizontal {
                background: #004400; border-radius: 4px;
            }
        """)
        self.timeline_slider.sliderPressed.connect(self._slider_pressed)
        self.timeline_slider.sliderReleased.connect(self._slider_released)
        self.timeline_slider.sliderMoved.connect(self._slider_moved)
        slider_row.addWidget(self.timeline_slider)

        self.time_end_label = QLabel("00:00:00")
        self.time_end_label.setFont(QFont("Monospace", 8))
        self.time_end_label.setStyleSheet("color: #666;")
        slider_row.addWidget(self.time_end_label)

        playback_layout.addLayout(slider_row)

        main_layout.addWidget(playback_frame)

    def _setup_menu(self):
        menu = self.menuBar()
        file_menu = menu.addMenu("&Fichier")

        open_action = QAction("&Ouvrir fichier .ast", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_file)
        file_menu.addAction(open_action)

        export_action = QAction("&Exporter JSON", self)
        export_action.setShortcut("Ctrl+E")
        export_action.triggered.connect(self.export_json)
        file_menu.addAction(export_action)

        file_menu.addSeparator()
        quit_action = QAction("&Quitter", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = menu.addMenu("&Vue")
        refresh_action = QAction("&Rafraîchir", self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self._refresh)
        view_menu.addAction(refresh_action)

        playback_menu = menu.addMenu("&Playback")
        play_action = QAction("Play/Pause", self)
        play_action.setShortcut("Space")
        play_action.triggered.connect(self._playback_toggle)
        playback_menu.addAction(play_action)

    def _setup_toolbar(self):
        toolbar = QToolBar("Barre d'outils")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        open_btn = QAction("Ouvrir", self)
        open_btn.triggered.connect(self.open_file)
        toolbar.addAction(open_btn)

        export_btn = QAction("Exporter JSON", self)
        export_btn.triggered.connect(self.export_json)
        toolbar.addAction(export_btn)

    def _setup_statusbar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Prêt — Ouvrez un fichier ASTERIX (.ast)")

    # === File loading ===

    def open_file(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Ouvrir fichier ASTERIX", "",
            "Fichiers ASTERIX (*.ast *.bin *.raw);;Tous (*)"
        )
        if not filepath:
            return
        self.current_file = filepath
        try:
            self.records = parse_asterix_file(filepath)
            self._prepare_playback_data()
            self._populate_table(self.records)
            self.radar_view.set_targets(self.records)
            self._update_stats()
            self.status_bar.showMessage(
                f"Fichier chargé: {filepath} — {len(self.records)} records décodés"
            )
        except Exception as e:
            self.status_bar.showMessage(f"Erreur: {e}")

    def _prepare_playback_data(self):
        self._sorted_records = []
        for rec in self.records:
            t = _get_record_time(rec)
            if t is not None:
                self._sorted_records.append((t, rec))
        self._sorted_records.sort(key=lambda x: x[0])

        if self._sorted_records:
            self._time_min = self._sorted_records[0][0]
            self._time_max = self._sorted_records[-1][0]
        else:
            self._time_min = 0
            self._time_max = 0

        self._playback_time = self._time_min
        self.time_start_label.setText(_format_seconds(self._time_min)[:8])
        self.time_end_label.setText(_format_seconds(self._time_max)[:8])
        self.time_range_label.setText(f"/ {_format_seconds(self._time_max)}")
        self._update_time_display()

    # === Table ===

    def _populate_table(self, records):
        self.record_table.setRowCount(0)
        self.record_table.setRowCount(len(records))
        for row, rec in enumerate(records):
            cat = rec.get('category', '?')
            i010 = rec.get('I010', {})
            sac_sic = f"{i010.get('SAC', '?')}/{i010.get('SIC', '?')}" if i010 else ""

            time_str = ""
            if cat == 48:
                time_str = rec.get('I140', {}).get('Time', '')
            elif cat == 34:
                time_str = rec.get('I030', {}).get('Time', '')

            rec_type = ""
            if cat == 34:
                rec_type = rec.get('I000', {}).get('Message Type', '')
            elif cat == 48:
                rec_type = rec.get('I020', {}).get('TYP', '')

            mode3a = rec.get('I070', {}).get('Mode-3/A', '') if cat == 48 else ''
            callsign = rec.get('I240', {}).get('Aircraft Identification', '') if cat == 48 else ''
            fl = rec.get('I090', {}).get('Flight Level', '') if cat == 48 else ''
            fl_str = f"FL{int(fl)}" if fl != '' else ''

            items = [
                str(row + 1), str(cat), sac_sic, time_str,
                rec_type, mode3a, callsign, fl_str
            ]
            for col, text in enumerate(items):
                item = QTableWidgetItem(text)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if cat == 34:
                    item.setForeground(QColor(100, 150, 255))
                else:
                    item.setForeground(QColor(0, 180, 0))
                self.record_table.setItem(row, col, item)

    # === Detail ===

    def _on_record_selected(self, row, col, prev_row, prev_col):
        if row < 0 or row >= len(self._filtered_records()):
            return
        records = self._filtered_records()
        record = records[row]
        self._show_detail(record)

    def _show_detail(self, record):
        self.detail_tree.clear()
        cat = record.get('category', '?')
        QTreeWidgetItem(self.detail_tree, ["Catégorie", str(cat)])

        frn_list = record.get('frn_list', [])
        QTreeWidgetItem(self.detail_tree, ["FSPEC (FRNs)", str(frn_list)])

        for key, value in record.items():
            if key in ('category', 'frn_list'):
                continue
            if isinstance(value, dict):
                parent = QTreeWidgetItem(self.detail_tree, [key, ""])
                parent.setExpanded(True)
                self._add_dict_items(parent, value)
            else:
                QTreeWidgetItem(self.detail_tree, [key, str(value)])

        self.detail_tree.expandAll()

    def _add_dict_items(self, parent, d):
        for k, v in d.items():
            if isinstance(v, dict):
                child = QTreeWidgetItem(parent, [str(k), ""])
                self._add_dict_items(child, v)
            elif isinstance(v, list):
                child = QTreeWidgetItem(parent, [str(k), f"[{len(v)} items]"])
                for i, item in enumerate(v):
                    if isinstance(item, dict):
                        sub = QTreeWidgetItem(child, [f"[{i}]", ""])
                        self._add_dict_items(sub, item)
                    else:
                        QTreeWidgetItem(child, [f"[{i}]", str(item)])
            else:
                QTreeWidgetItem(parent, [str(k), str(v)])

    # === Radar interaction ===

    def _on_radar_target_selected(self, index):
        cat48_indices = [i for i, r in enumerate(self._filtered_records())
                         if r.get('category') == 48 and 'I040' in r]
        if index < len(cat48_indices):
            row = cat48_indices[index]
            self.record_table.selectRow(row)

    # === Filters ===

    def _apply_filter(self, text):
        records = self._filtered_records()
        self._populate_table(records)
        if not self.mode_btn.isChecked():
            self.radar_view.set_targets(records)

    def _filtered_records(self):
        filt = self.cat_filter.currentText()
        if filt == "Cat 34":
            return [r for r in self.records if r.get('category') == 34]
        elif filt == "Cat 48":
            return [r for r in self.records if r.get('category') == 48]
        return self.records

    # === Radar controls ===

    def _update_range(self, value):
        self.radar_view.max_range = value
        self.radar_view._update_range_rings()
        self.radar_view.update()

    def _toggle_labels(self):
        self.radar_view.show_labels = self.label_btn.isChecked()
        self.label_btn.setText("Labels ON" if self.radar_view.show_labels else "Labels OFF")
        self.radar_view.update()

    def _zoom_in(self):
        self.radar_view.zoom_level = min(self.radar_view.max_zoom, self.radar_view.zoom_level * 1.3)
        self.radar_view.update()
        self.zoom_label.setText(f"x{self.radar_view.zoom_level:.1f}")

    def _zoom_out(self):
        self.radar_view.zoom_level = max(self.radar_view.min_zoom, self.radar_view.zoom_level / 1.3)
        self.radar_view.update()
        self.zoom_label.setText(f"x{self.radar_view.zoom_level:.1f}")

    def _zoom_reset(self):
        self.radar_view.reset_view()
        self.zoom_label.setText("x1.0")

    def _on_zoom_changed(self, zoom):
        self.zoom_label.setText(f"x{zoom:.1f}")

    # === Playback ===

    def _toggle_playback_mode(self):
        if self.mode_btn.isChecked():
            self.mode_btn.setText("Mode: Playback")
            self._playback_time = self._time_min
            self._update_playback_view()
        else:
            self.mode_btn.setText("Mode: Statique")
            self._stop_playback()
            self.radar_view.set_targets(self._filtered_records())

    def _playback_toggle(self):
        if not self.mode_btn.isChecked():
            self.mode_btn.setChecked(True)
            self.mode_btn.setText("Mode: Playback")

        if self._playing:
            self._stop_playback()
        else:
            self._start_playback()

    def _start_playback(self):
        if self._playback_time >= self._time_max:
            self._playback_time = self._time_min
        self._playing = True
        self.btn_play.setChecked(True)
        self.btn_play.setText("PAUSE")
        self._timer.start()

    def _stop_playback(self):
        self._playing = False
        self._timer.stop()
        self.btn_play.setChecked(False)
        self.btn_play.setText("PLAY")

    def _playback_tick(self):
        dt = self._timer.interval() / 1000.0
        self._playback_time += dt * self._playback_speed

        if self._playback_time >= self._time_max:
            self._playback_time = self._time_max
            self._stop_playback()

        self._update_playback_view()

    def _update_playback_view(self):
        self._update_time_display()
        self._update_slider_position()

        t_now = self._playback_time
        trail = self._trail_duration

        # Collect latest position per track within the trail window
        visible_tracks = {}
        trail_history = {}

        for t, rec in self._sorted_records:
            if t > t_now:
                break
            if t < t_now - trail:
                continue
            cat = rec.get('category')
            if cat != 48:
                continue
            if 'I040' not in rec:
                continue

            track_key = rec.get('I161', {}).get('Track Number', None)
            if track_key is None:
                callsign = rec.get('I240', {}).get('Aircraft Identification', '')
                mode3a = rec.get('I070', {}).get('Mode-3/A', '')
                track_key = callsign or mode3a or id(rec)

            visible_tracks[track_key] = rec

            if track_key not in trail_history:
                trail_history[track_key] = []
            i040 = rec.get('I040', {})
            rho = i040['RHO (NM)']
            theta = i040['THETA (deg)']
            trail_history[track_key].append({
                'x': i040.get('X (NM)', rho * math.sin(math.radians(theta))),
                'y': i040.get('Y (NM)', rho * math.cos(math.radians(theta))),
                'time': t,
                'age': (t_now - t) / trail
            })

        # Feed visible records to radar
        visible_records = list(visible_tracks.values())
        self.radar_view.set_targets(visible_records)
        self.radar_view.trail_data = trail_history
        self.radar_view.update()

        self.active_targets_label.setText(f"Cibles: {len(visible_records)}")

        # Highlight current records in table
        self._highlight_active_records(t_now, trail)

    def _highlight_active_records(self, t_now, trail):
        for row in range(self.record_table.rowCount()):
            pass

    def _update_time_display(self):
        self.time_display.setText(_format_seconds(self._playback_time))
        # Update slider without triggering signal
        if not self.timeline_slider.isSliderDown():
            self._update_slider_position()

    def _update_slider_position(self):
        if self._time_max <= self._time_min:
            return
        ratio = (self._playback_time - self._time_min) / (self._time_max - self._time_min)
        self.timeline_slider.blockSignals(True)
        self.timeline_slider.setValue(int(ratio * 10000))
        self.timeline_slider.blockSignals(False)

    def _speed_changed(self, text):
        self._playback_speed = float(text.replace('x', ''))

    def _trail_changed(self, value):
        self._trail_duration = float(value)
        if self.mode_btn.isChecked() and not self._playing:
            self._update_playback_view()

    def _slider_pressed(self):
        self._was_playing = self._playing
        if self._playing:
            self._timer.stop()

    def _slider_released(self):
        if self._was_playing:
            self._timer.start()

    def _slider_moved(self, value):
        if self._time_max <= self._time_min:
            return
        ratio = value / 10000.0
        self._playback_time = self._time_min + ratio * (self._time_max - self._time_min)
        self._update_playback_view()

    def _playback_skip_start(self):
        self._playback_time = self._time_min
        if self.mode_btn.isChecked():
            self._update_playback_view()

    def _playback_skip_end(self):
        self._playback_time = self._time_max
        self._stop_playback()
        if self.mode_btn.isChecked():
            self._update_playback_view()

    def _playback_step_fwd(self):
        if not self.mode_btn.isChecked():
            self.mode_btn.setChecked(True)
            self.mode_btn.setText("Mode: Playback")

        for t, rec in self._sorted_records:
            if t > self._playback_time + 0.001:
                self._playback_time = t
                break
        self._update_playback_view()

    def _playback_step_back(self):
        if not self.mode_btn.isChecked():
            self.mode_btn.setChecked(True)
            self.mode_btn.setText("Mode: Playback")

        prev_t = self._time_min
        for t, rec in self._sorted_records:
            if t >= self._playback_time - 0.001:
                break
            prev_t = t
        self._playback_time = prev_t
        self._update_playback_view()

    # === Stats ===

    def _update_stats(self):
        total = len(self.records)
        cat34 = sum(1 for r in self.records if r.get('category') == 34)
        cat48 = sum(1 for r in self.records if r.get('category') == 48)
        targets_with_pos = sum(1 for r in self.records if r.get('category') == 48 and 'I040' in r)
        targets_with_id = sum(1 for r in self.records if 'I240' in r)
        targets_with_fl = sum(1 for r in self.records if 'I090' in r and r.get('category') == 48)

        sacs_sics = set()
        for r in self.records:
            i010 = r.get('I010', {})
            if i010:
                sacs_sics.add(f"{i010.get('SAC', '?')}/{i010.get('SIC', '?')}")

        mode3a_codes = set()
        for r in self.records:
            m = r.get('I070', {}).get('Mode-3/A', '')
            if m:
                mode3a_codes.add(m)

        duration = self._time_max - self._time_min if self._time_max > self._time_min else 0

        stats = f"""<h3>Statistiques du fichier</h3>
<p><b>Fichier:</b> {self.current_file}</p>
<hr>
<table>
<tr><td><b>Total records:</b></td><td>{total}</td></tr>
<tr><td><b>Cat 34 (Service):</b></td><td>{cat34}</td></tr>
<tr><td><b>Cat 48 (Cibles):</b></td><td>{cat48}</td></tr>
<tr><td><b>Avec position:</b></td><td>{targets_with_pos}</td></tr>
<tr><td><b>Avec callsign:</b></td><td>{targets_with_id}</td></tr>
<tr><td><b>Avec FL:</b></td><td>{targets_with_fl}</td></tr>
<tr><td><b>Sources (SAC/SIC):</b></td><td>{', '.join(sorted(sacs_sics))}</td></tr>
<tr><td><b>Codes Mode-3/A uniques:</b></td><td>{len(mode3a_codes)}</td></tr>
<tr><td><b>Durée enregistrement:</b></td><td>{_format_seconds(duration)}</td></tr>
<tr><td><b>Début:</b></td><td>{_format_seconds(self._time_min)}</td></tr>
<tr><td><b>Fin:</b></td><td>{_format_seconds(self._time_max)}</td></tr>
</table>
"""
        self.stats_label.setText(stats)

    def _refresh(self):
        if self.current_file:
            self.records = parse_asterix_file(self.current_file)
            self._prepare_playback_data()
            self._populate_table(self._filtered_records())
            self.radar_view.set_targets(self._filtered_records())
            self._update_stats()

    def export_json(self):
        if not self.records:
            return
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Exporter en JSON", "", "JSON (*.json)"
        )
        if filepath:
            def serialize(obj):
                if isinstance(obj, (int, float, str, bool, type(None))):
                    return obj
                if isinstance(obj, dict):
                    return {k: serialize(v) for k, v in obj.items()}
                if isinstance(obj, (list, tuple)):
                    return [serialize(v) for v in obj]
                return str(obj)

            with open(filepath, 'w') as f:
                json.dump(serialize(self.records), f, indent=2, ensure_ascii=False)
            self.status_bar.showMessage(f"Exporté: {filepath}")
