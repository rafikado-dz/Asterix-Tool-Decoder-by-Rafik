import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import QPainter, QPen, QColor, QFont, QBrush, QPainterPath


class RadarView(QWidget):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.max_range = 256
        self.range_rings = [50, 100, 150, 200, 250]
        self.setMinimumSize(500, 500)
        self.selected_target = None
        self.hovered_target = None
        self.show_labels = True
        self.show_tracks = True

        # Zoom & pan
        self.zoom_level = 1.0
        self.min_zoom = 0.2
        self.max_zoom = 20.0
        self.pan_offset_x = 0.0
        self.pan_offset_y = 0.0
        self._panning = False
        self._pan_start_x = 0
        self._pan_start_y = 0
        self._pan_start_offset_x = 0
        self._pan_start_offset_y = 0

        # Trail data from playback
        self.trail_data = {}

        self.setMouseTracking(True)

    def set_targets(self, records):
        self.targets = []
        for rec in records:
            if rec.get('category') != 48:
                continue
            i040 = rec.get('I040', {})
            if 'RHO (NM)' not in i040:
                continue
            rho = i040['RHO (NM)']
            theta = i040['THETA (deg)']
            target = {
                'rho': rho,
                'theta': theta,
                'x': i040.get('X (NM)', rho * math.sin(math.radians(theta))),
                'y': i040.get('Y (NM)', rho * math.cos(math.radians(theta))),
                'callsign': rec.get('I240', {}).get('Aircraft Identification', ''),
                'mode3a': rec.get('I070', {}).get('Mode-3/A', ''),
                'fl': rec.get('I090', {}).get('Flight Level', ''),
                'track_num': rec.get('I161', {}).get('Track Number', ''),
                'addr': rec.get('I220', {}).get('Aircraft Address', ''),
                'gs': rec.get('I200', {}).get('Ground Speed (kt)', ''),
                'hdg': rec.get('I200', {}).get('Heading (deg)', ''),
                'typ': rec.get('I020', {}).get('TYP', ''),
                'time': rec.get('I140', {}).get('Time', ''),
                'sac': rec.get('I010', {}).get('SAC', ''),
                'sic': rec.get('I010', {}).get('SIC', ''),
            }
            self.targets.append(target)
            if rho > self.max_range * 0.8:
                self.max_range = int(rho * 1.3)
                self._update_range_rings()
        self.update()

    def _update_range_rings(self):
        step = max(10, int(self.max_range / 5 / 10) * 10)
        self.range_rings = list(range(step, self.max_range + 1, step))

    def _to_screen(self, x_nm, y_nm, cx, cy, scale):
        sx = cx + (x_nm * scale + self.pan_offset_x) * self.zoom_level
        sy = cy - (y_nm * scale + self.pan_offset_y) * self.zoom_level
        return QPointF(sx, sy)

    def _base_scale(self):
        w = self.width()
        h = self.height()
        radius = min(w, h) / 2 - 30
        return radius / self.max_range

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        cx = w / 2
        cy = h / 2
        base_scale = self._base_scale()
        scale = base_scale

        # Background
        painter.fillRect(0, 0, w, h, QColor(10, 15, 10))

        # Clip to widget
        painter.setClipRect(0, 0, w, h)

        # Range rings
        pen = QPen(QColor(0, 80, 0), 1)
        painter.setPen(pen)
        for rr in self.range_rings:
            r = rr * scale * self.zoom_level
            center = QPointF(cx + self.pan_offset_x * self.zoom_level,
                             cy - self.pan_offset_y * self.zoom_level)
            painter.drawEllipse(center, r, r)
            painter.setPen(QPen(QColor(0, 120, 0), 1))
            font = QFont("Monospace", 8)
            painter.setFont(font)
            painter.drawText(int(center.x() + 3), int(center.y() - r + 12), f"{rr} NM")
            painter.setPen(pen)

        # Azimuth lines every 30 degrees
        pen = QPen(QColor(0, 60, 0), 1, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        outer_r = self.max_range * scale * self.zoom_level
        center = QPointF(cx + self.pan_offset_x * self.zoom_level,
                         cy - self.pan_offset_y * self.zoom_level)
        for angle in range(0, 360, 30):
            rad = math.radians(angle)
            x2 = center.x() + outer_r * math.sin(rad)
            y2 = center.y() - outer_r * math.cos(rad)
            painter.drawLine(center, QPointF(x2, y2))
            lx = center.x() + (outer_r + 15) * math.sin(rad)
            ly = center.y() - (outer_r + 15) * math.cos(rad)
            painter.setPen(QPen(QColor(0, 150, 0), 1))
            painter.drawText(int(lx - 10), int(ly + 4), f"{angle}°")
            painter.setPen(pen)

        # Center cross
        pen = QPen(QColor(0, 150, 0), 2)
        painter.setPen(pen)
        painter.drawLine(QPointF(center.x() - 8, center.y()), QPointF(center.x() + 8, center.y()))
        painter.drawLine(QPointF(center.x(), center.y() - 8), QPointF(center.x(), center.y() + 8))

        # Trails (position history during playback)
        if self.trail_data:
            for track_key, points in self.trail_data.items():
                if len(points) < 2:
                    continue
                for j in range(len(points) - 1):
                    p1 = points[j]
                    p2 = points[j + 1]
                    pos1 = self._to_screen(p1['x'], p1['y'], cx, cy, scale)
                    pos2 = self._to_screen(p2['x'], p2['y'], cx, cy, scale)
                    alpha = int(255 * (1.0 - p1['age']) * 0.6)
                    alpha = max(20, min(255, alpha))
                    painter.setPen(QPen(QColor(0, 180, 0, alpha), 2))
                    painter.drawLine(pos1, pos2)
                # Trail dots
                for p in points[:-1]:
                    pos = self._to_screen(p['x'], p['y'], cx, cy, scale)
                    alpha = int(255 * (1.0 - p['age']) * 0.5)
                    alpha = max(10, min(200, alpha))
                    dot_size = max(2, int(4 * (1.0 - p['age'])))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(QColor(0, 150, 0, alpha)))
                    painter.drawEllipse(pos, dot_size, dot_size)

        # Targets
        for i, t in enumerate(self.targets):
            pos = self._to_screen(t['x'], t['y'], cx, cy, scale)

            is_selected = (i == self.selected_target)
            is_hovered = (i == self.hovered_target)

            # Target symbol
            if is_selected:
                painter.setPen(QPen(QColor(255, 255, 0), 2))
                painter.setBrush(QBrush(QColor(255, 255, 0)))
            elif is_hovered:
                painter.setPen(QPen(QColor(0, 255, 180), 2))
                painter.setBrush(QBrush(QColor(0, 255, 180)))
            else:
                painter.setPen(QPen(QColor(0, 255, 0), 2))
                painter.setBrush(QBrush(QColor(0, 255, 0)))

            size = 6
            painter.drawRect(QRectF(pos.x() - size/2, pos.y() - size/2, size, size))

            # Heading line
            if t['hdg'] and t['gs']:
                hdg_rad = math.radians(float(t['hdg']))
                line_len = 25
                hx = pos.x() + line_len * math.sin(hdg_rad)
                hy = pos.y() - line_len * math.cos(hdg_rad)
                if is_selected:
                    col = QColor(255, 255, 0)
                elif is_hovered:
                    col = QColor(0, 255, 180)
                else:
                    col = QColor(0, 200, 0)
                painter.setPen(QPen(col, 1))
                painter.drawLine(pos, QPointF(hx, hy))

            # Labels
            if self.show_labels:
                if is_selected:
                    col = QColor(255, 255, 100)
                elif is_hovered:
                    col = QColor(0, 255, 200)
                else:
                    col = QColor(0, 220, 0)
                painter.setPen(QPen(col, 1))
                font = QFont("Monospace", 9)
                painter.setFont(font)

                label_lines = []
                if t['callsign']:
                    label_lines.append(t['callsign'])
                elif t['mode3a']:
                    label_lines.append(f"A:{t['mode3a']}")
                if t['fl']:
                    label_lines.append(f"FL{int(t['fl'])}")
                if t['gs']:
                    label_lines.append(f"{int(float(t['gs']))}kt")

                lx = pos.x() + 12
                ly = pos.y() - 5
                for line in label_lines:
                    painter.drawText(int(lx), int(ly), line)
                    ly += 14

        # Hover tooltip — extended label
        if self.hovered_target is not None and 0 <= self.hovered_target < len(self.targets):
            t = self.targets[self.hovered_target]
            pos = self._to_screen(t['x'], t['y'], cx, cy, scale)
            self._draw_tooltip(painter, t, pos, w, h)

        # HUD overlay
        painter.setPen(QPen(QColor(0, 180, 0), 1))
        font = QFont("Monospace", 10)
        painter.setFont(font)
        painter.drawText(10, 20, f"Targets: {len(self.targets)}")
        painter.drawText(10, 35, f"Range: {self.max_range} NM")
        painter.drawText(10, 50, f"Zoom: x{self.zoom_level:.1f}")

        # Zoom help
        painter.setPen(QPen(QColor(0, 100, 0), 1))
        font = QFont("Monospace", 8)
        painter.setFont(font)
        painter.drawText(10, h - 10, "Molette=Zoom | Clic droit+Glisser=Déplacer | Double-clic=Reset")

        painter.end()

    def _draw_tooltip(self, painter, target, pos, w, h):
        lines = []
        if target['callsign']:
            lines.append(f"Callsign:  {target['callsign']}")
        if target['mode3a']:
            lines.append(f"Mode-3/A:  {target['mode3a']}")
        if target['addr']:
            lines.append(f"ICAO Addr: {target['addr']}")
        if target['fl']:
            lines.append(f"FL:        {int(target['fl'])}  ({int(float(target['fl'])*100)} ft)")
        if target['gs']:
            lines.append(f"GS:        {int(float(target['gs']))} kt")
        if target['hdg']:
            lines.append(f"Heading:   {float(target['hdg']):.1f}°")
        lines.append(f"Rho:       {target['rho']:.2f} NM")
        lines.append(f"Theta:     {target['theta']:.2f}°")
        lines.append(f"X:         {target['x']:.2f} NM")
        lines.append(f"Y:         {target['y']:.2f} NM")
        if target['track_num']:
            lines.append(f"Track #:   {target['track_num']}")
        if target['typ']:
            lines.append(f"Type:      {target['typ']}")
        if target['time']:
            lines.append(f"Time:      {target['time']}")
        if target['sac'] or target['sic']:
            lines.append(f"SAC/SIC:   {target['sac']}/{target['sic']}")

        if not lines:
            return

        font = QFont("Monospace", 9)
        painter.setFont(font)
        fm = painter.fontMetrics()
        line_height = fm.height() + 2
        max_text_w = max(fm.horizontalAdvance(l) for l in lines)
        padding = 8
        box_w = max_text_w + padding * 2
        box_h = len(lines) * line_height + padding * 2

        # Position tooltip — try right of target, flip if near edge
        tx = pos.x() + 20
        ty = pos.y() - box_h / 2
        if tx + box_w > w - 10:
            tx = pos.x() - box_w - 20
        if ty < 10:
            ty = 10
        if ty + box_h > h - 10:
            ty = h - box_h - 10

        # Background
        painter.setPen(QPen(QColor(0, 200, 0), 1))
        painter.setBrush(QBrush(QColor(15, 25, 15, 230)))
        painter.drawRoundedRect(QRectF(tx, ty, box_w, box_h), 5, 5)

        # Text
        painter.setPen(QPen(QColor(0, 240, 0), 1))
        text_y = ty + padding + fm.ascent()
        for line in lines:
            painter.drawText(int(tx + padding), int(text_y), line)
            text_y += line_height

        # Connector line from target to tooltip
        painter.setPen(QPen(QColor(0, 150, 0, 120), 1, Qt.PenStyle.DashLine))
        if tx > pos.x():
            painter.drawLine(pos, QPointF(tx, ty + box_h / 2))
        else:
            painter.drawLine(pos, QPointF(tx + box_w, ty + box_h / 2))

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        mouse_pos = event.position()

        old_zoom = self.zoom_level
        factor = 1.15 if delta > 0 else 1 / 1.15
        self.zoom_level = max(self.min_zoom, min(self.max_zoom, self.zoom_level * factor))

        # Zoom toward mouse cursor
        cx = self.width() / 2
        cy = self.height() / 2
        mx = mouse_pos.x() - cx
        my = mouse_pos.y() - cy

        if old_zoom != 0:
            ratio = self.zoom_level / old_zoom
            self.pan_offset_x = mx / self.zoom_level - (mx / old_zoom - self.pan_offset_x)
            self.pan_offset_y = -(my / self.zoom_level - (my / old_zoom + self.pan_offset_y))

        self.update()
        if hasattr(self, 'on_zoom_changed'):
            self.on_zoom_changed(self.zoom_level)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self._panning = True
            self._pan_start_x = event.position().x()
            self._pan_start_y = event.position().y()
            self._pan_start_offset_x = self.pan_offset_x
            self._pan_start_offset_y = self.pan_offset_y
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self._select_target_at(event.position().x(), event.position().y())

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.zoom_level = 1.0
            self.pan_offset_x = 0.0
            self.pan_offset_y = 0.0
            self.update()
            if hasattr(self, 'on_zoom_changed'):
                self.on_zoom_changed(self.zoom_level)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseMoveEvent(self, event):
        if self._panning:
            dx = event.position().x() - self._pan_start_x
            dy = event.position().y() - self._pan_start_y
            self.pan_offset_x = self._pan_start_offset_x + dx / self.zoom_level
            self.pan_offset_y = self._pan_start_offset_y - dy / self.zoom_level
            self.update()
            return

        # Hover detection
        self._detect_hover(event.position().x(), event.position().y())

    def _detect_hover(self, mx, my):
        if not self.targets:
            self.hovered_target = None
            self.update()
            return

        w = self.width()
        h = self.height()
        cx = w / 2
        cy = h / 2
        scale = self._base_scale()

        min_dist = 20
        closest = None
        for i, t in enumerate(self.targets):
            pos = self._to_screen(t['x'], t['y'], cx, cy, scale)
            dist = math.sqrt((mx - pos.x())**2 + (my - pos.y())**2)
            if dist < min_dist:
                min_dist = dist
                closest = i

        if closest != self.hovered_target:
            self.hovered_target = closest
            self.update()

    def _select_target_at(self, click_x, click_y):
        if not self.targets:
            return
        w = self.width()
        h = self.height()
        cx = w / 2
        cy = h / 2
        scale = self._base_scale()

        min_dist = 20
        closest = None
        for i, t in enumerate(self.targets):
            pos = self._to_screen(t['x'], t['y'], cx, cy, scale)
            dist = math.sqrt((click_x - pos.x())**2 + (click_y - pos.y())**2)
            if dist < min_dist:
                min_dist = dist
                closest = i

        self.selected_target = closest
        self.update()
        if closest is not None and hasattr(self, 'on_target_selected'):
            self.on_target_selected(closest)

    def reset_view(self):
        self.zoom_level = 1.0
        self.pan_offset_x = 0.0
        self.pan_offset_y = 0.0
        self.update()
