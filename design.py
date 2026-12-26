from PySide6.QtCore import Qt, QSize, QRectF, QPointF, Signal, QEvent
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor, QFont, QImage, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QSizePolicy, QSlider, QSpinBox, QFrame, QMenu)
from time import perf_counter

ACCENT='#ff6842'
WHITE='#f5f5f6'
SUB='#a9aaaf'
DARK='#161719'
ICONS={
 'logo':'<path stroke="none" fill="#ff6842" d="M1 4h22l-3 4H1zM4 10h15l-3 4H1zM8 16h7l-3 4H5z"/>',
 'keys':'<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 9h.2M10 9h.2M14 9h.2M18 9h.2M6 12h.2M10 12h.2M14 12h.2M18 12h.2M9 15h6"/>',
 'settings':'<path d="m9 4 1-2h4l1 2 2 1 2.4-.2 2 3.5L20 11v2l1.4 2.7-2 3.5L17 19l-2 1-1 2h-4l-1-2-2-1-2.4.2-2-3.5L4 13v-2L2.6 8.3l2-3.5L7 5z"/><circle cx="12" cy="12" r="3.3"/>',
 'cam':'<rect x="2" y="5" width="14" height="14" rx="3"/><path d="m16 10 6-4v12l-6-4"/>',
 'send':'<circle cx="12" cy="12" r="2" fill="currentColor"/><path d="M8 7a6.4 6.4 0 0 0 0 10M16 7a6.4 6.4 0 0 1 0 10M5 4a10.5 10.5 0 0 0 0 16M19 4a10.5 10.5 0 0 1 0 16"/>',
 'stop':'<rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor"/>',
 'down':'<path d="m6 9 6 6 6-6"/>',
 'expand':'<path d="M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5"/>',
 'flip':'<path d="M12 3v2m0 4v2m0 3v2m0 3v2M9 5l-7 13h7zM15 5l7 13h-7z"/>',
 'refresh':'<path d="M3 10a9 9 0 1 1 1 7M3 4v6h6"/>',
 'play':'<path d="M5 4l14 8-14 8z" fill="currentColor"/>',
 'pause':'<path stroke-width="4" d="M8 5v14m8-14v14"/>',
 'freeze':'<path d="M12 2v20M3.3 7l17.4 10M3.3 17 20.7 7M9 4l3 3 3-3m-6 16 3-3 3 3M4 10l4-.8-.8-4M20 14l-4 .8.8 4M4 14l4 .8-.8 4M20 10l-4-.8.8-4"/>',
 'clear':'<path d="m3 13 9-10q1-1 2 0l7 6q1 1 0 2l-9 10H8l-5-5q-1-1 0-3Zm4-4 9 8m-4 4h10"/>',
 'tune':'<path d="M3 6h4m4 0h10M3 12h10m4 0h4M3 18h5m4 0h9"/><circle cx="9" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
 'save':'<path d="M6 4q0-1 1-1h10q1 0 1 1v17l-6-4-6 4z"/>',
 'layers':'<path d="M2 7 12 2l10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
 'mosh':'<path stroke-width="2.4" d="M3 5h12m-7 5h13M3 15h12m-8 5h10"/>',
 'bloom':'<rect x="3" y="3" width="12" height="12" rx="1"/><path d="M9 15v6h12V9h-6"/>',
 'melt':'<path stroke-width="2.2" d="M4 4v9M9 4v16M14 4v7M19 4v12"/>',
 'signal':'<path stroke-width="2.5" d="M4 19v-3m5 3v-7m5 7V8m5 11V4"/>',
 'screen':'<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8m-4-3v3"/>',
 'file':'<path d="M2 19V5q0-1 1-1h6l3 3h9q1 0 1 1v11q0 1-1 1H3q-1 0-1-1Z"/>',
 'bolt':'<path d="M14 2 4 14h7l-1 8 10-12h-7z"/>'
}

def icon(name,color=WHITE,size=20):
    svg=('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="'+color+'" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+ICONS[name].replace('currentColor',color)+'</svg>')
    px=QPixmap(size*3,size*3)
    px.fill(Qt.transparent)
    p=QPainter(px)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    px.setDevicePixelRatio(3)
    return QIcon(px)

def box(widget=None,vertical=False,spacing=8,pad=0):
    layout=(QVBoxLayout if vertical else QHBoxLayout)(widget)
    layout.setSpacing(spacing)
    layout.setContentsMargins(*((pad,)*4 if isinstance(pad,int) else pad))
    return layout

def label(text,size=13,color=WHITE,bold=False,mono=False):
    a=QLabel(text)
    family="Cascadia Mono" if mono else "Segoe UI"
    a.setStyleSheet(f"font: {'600' if bold else '400'} {size}px '{family}'; color:{color}; background:transparent;")
    return a

def symbol(name,size=18,color=SUB):
    w=QLabel()
    w.setPixmap(icon(name,color,size).pixmap(QSize(size,size)))
    w.setFixedSize(size,size)
    return w

def button(text='',glyph=None,tip='',style='tool',size=18):
    b=QPushButton(text)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    b.setFixedHeight(36)
    if glyph:
        b.setIcon(icon(glyph,WHITE if style!='white' else DARK,size))
        b.setIconSize(QSize(size,size))
    if not text:
        b.setFixedWidth(36)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    return b

def line(vertical=False):
    f=QFrame()
    f.setStyleSheet("background:#303136;")
    if vertical:
        f.setFixedSize(1,18)
    else:
        f.setFixedHeight(1)
    return f

class Dropdown(QPushButton):
    def __init__(self,glyph):
        super().__init__()
        self.setObjectName("field")
        self.setFixedHeight(39)
        self.setCursor(Qt.PointingHandCursor)
        bar=box(self,pad=(12,0,10,0),spacing=10)
        bar.addWidget(symbol(glyph,17,WHITE))
        self.title=label('',14,WHITE,True)
        self.title.setMinimumWidth(0)
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        bar.addWidget(self.title,1)
        bar.addWidget(symbol('down',15))
        self.popup=QMenu(self)
        self.clicked.connect(self.open)
    def set(self,name):
        self.title.setText(self.title.fontMetrics().elidedText(name,Qt.ElideRight,max(105,self.width()-75)))
        self.setAccessibleName(name)
        self.setToolTip(name)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.toolTip():
            self.set(self.toolTip())
    def open(self):
        self.popup.setMinimumWidth(self.width())
        self.popup.popup(self.mapToGlobal(self.rect().bottomLeft()))

class Pad(QPushButton):
    def __init__(self,text,glyph,accent=False):
        super().__init__()
        self.setObjectName('primary' if accent else 'pad')
        self.setCursor(Qt.PointingHandCursor)
        self.setProperty("deck",True)
        self.setFixedHeight(60)
        bar=box(self,pad=(16,0,14,0),spacing=9)
        self.glyph = symbol(glyph,20,DARK if accent else WHITE)
        bar.addWidget(self.glyph)
        self.title=label(text,15,DARK if accent else WHITE,True)
        bar.addWidget(self.title)
        bar.addStretch()
        self.key=label("")
        self.key.setFixedHeight(26)
        self.key.setStyleSheet("font:12px 'Cascadia Mono';padding:3px 6px;border-radius:4px; background:"+("rgba(0,0,0,0.07);color:#19191b;border:1px solid rgba(0,0,0,0.19);" if accent else "#18191c;color:#c5c6cb;border:1px solid #404147;"))
        bar.addWidget(self.key)
        self.setAccessibleName(text)

class Track(QSlider):
    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(20)
    def seek(self,e):
        f=(e.position().x()-7)/max(1,self.width()-14)
        self.setValue(round(self.minimum()+f*(self.maximum()-self.minimum())))
    def mousePressEvent(self,e):
        self.seek(e)
    def mouseMoveEvent(self,e):
        if e.buttons() & Qt.LeftButton:
            self.seek(e)
    def mouseDoubleClickEvent(self,e):
        self.setValue(self.default)
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f=(self.value()-self.minimum())/(self.maximum()-self.minimum())
        x=7+(self.width()-14)*f
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#414248'))
        p.drawRoundedRect(QRectF(1,8,self.width()-2,4),2,2)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(QRectF(1,8,x,4),2,2)
        p.setBrush(QColor(WHITE))
        p.drawEllipse(QPointF(x,10),7 if self.underMouse() else 6,7 if self.underMouse() else 6)
        p.end()

class Control(QWidget):
    def __init__(self,name,low,high,unit,tip,default):
        super().__init__()
        self.setToolTip(tip)
        layout=box(self,True,0)
        row=box()
        row.addWidget(label(name,14,'#e1e1e4',True))
        row.addStretch()
        self.number=QSpinBox()
        self.number.setButtonSymbols(QSpinBox.NoButtons)
        self.number.setAlignment(Qt.AlignRight)
        self.number.setRange(low,high)
        self.number.setSuffix(unit)
        self.number.setFixedSize(78,24)
        self.number.setKeyboardTracking(False)
        row.addWidget(self.number)
        layout.addLayout(row)
        self.slide=Track()
        self.slide.default=default
        self.slide.setRange(low,high)
        self.slide.setAccessibleName(name)
        self.number.setAccessibleName(name)
        self.slide.valueChanged.connect(self.number.setValue)
        self.number.valueChanged.connect(self.slide.setValue)
        layout.addWidget(self.slide)

class Monitor(QWidget):
    expand = Signal()
    def __init__(self):
        super().__init__()
        self.frame=None
        self.message="Opening input…"
        self.badge="PREVIEW"
        self.started=perf_counter()
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.setMinimumSize(320,180)
    def mouseDoubleClickEvent(self,e):
        self.expand.emit()
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(),QColor('#09090b'))
        if self.frame is None:
            p.setPen(QColor(SUB))
            p.drawText(self.rect().adjusted(35,0,-35,0),Qt.AlignCenter|Qt.TextWordWrap,self.message)
        else:
            h,w=self.frame.shape[:2]
            image=QImage(self.frame.data,w,h,self.frame.strides[0],QImage.Format_BGR888)
            size=image.size().scaled(self.size(),Qt.KeepAspectRatio)
            rect=QRectF(0,0,size.width(),size.height())
            rect.moveCenter(QPointF(self.rect().center()))
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(rect,image)
            if not self.isFullScreen():
                font=QFont('Cascadia Mono')
                font.setPixelSize(12)
                p.setFont(font)
                x,y=rect.x()+16,rect.y()+16
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(9,10,13,190))
                p.drawRoundedRect(QRectF(x,y,p.fontMetrics().horizontalAdvance(self.badge)+35,25),5,5)
                p.setBrush(QColor('#70dfaa' if 'LIVE' in self.badge else ACCENT if self.badge!='PREVIEW' else '#cdced2'))
                p.drawEllipse(QPointF(x+13,y+12.5),3.4,3.4)
                p.setPen(QColor(WHITE))
                p.drawText(QPointF(x+24,y+17),self.badge)
                t=int((perf_counter()-self.started)*100)
                tc=f'{t//360000:02}:{t//6000%60:02}:{t//100%60:02}.{t%100:02}'
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(9,10,13,180))
                p.drawRoundedRect(QRectF(rect.right()-115,y,99,25),5,5)
                p.setPen(QColor(WHITE))
                p.drawText(QPointF(rect.right()-105,y+17),tc)
        p.end()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:
            self.expand.emit()
        else:
            super().keyPressEvent(e)
    def closeEvent(self,e):
        if self.isFullScreen():
            e.ignore()
            self.expand.emit()
        else:
            super().closeEvent(e)

STYLE="""
* {color:#f4f4f5; font:14px 'Segoe UI';}
QWidget {background:transparent;}
QWidget#root,QDialog,QMessageBox,QInputDialog {background:#131416;}
QFrame#panel {background:#1c1d20;border:1px solid #313236;border-radius:12px;}
QFrame#top {background:#191a1d;border-bottom:1px solid #303135;}
QFrame#status {background:#191a1d;border-top:1px solid #303135;}
QPushButton,QLineEdit,QComboBox,QKeySequenceEdit {background:#28292d; border:1px solid #393a40; border-radius:7px; padding:0 12px; font-weight:600; min-height:32px;}
QPushButton:hover {background:#36373c;border-color:#494a4f;}
QPushButton:pressed {background:#1f2023;}
QPushButton#tool {padding:0 6px;background:transparent;border-color:transparent;color:#cdcdd2;}
QPushButton#tool:hover {background:#2b2c31;}
QPushButton#field,QPushButton#pad,QPushButton#primary {padding:0;}
QPushButton[deck="true"] {min-height:56px;}
QPushButton#field {min-height:37px;}
QPushButton#primary {background:#ff6842;border-color:#ff7f5e;color:#131416;}
QPushButton#primary:hover {background:#ff7958;}
QPushButton#primary:pressed {background:#e85633;}
QPushButton#white {background:#f2f2f3;border-color:#f5f5f6;color:#171719;}
QPushButton#white:hover {background:#dcdde0;}
QPushButton:checked {background:#482a23;border-color:#99533f;color:#ff835f;}
QPushButton#tool:checked {background:#503027;}
QPushButton#mode {background:transparent;border:0;border-radius:5px;padding:0 3px;color:#b9bac1;font-size:13px;}
QPushButton#mode:hover {background:#25262a;}
QPushButton#mode:checked {background:#393a3f;color:white;}
QSpinBox {font:13px 'Cascadia Mono';border:1px solid transparent; border-radius:4px;color:#d4d4d8;padding:0 2px;}
QSpinBox:hover,QSpinBox:focus {background:#141517; border-color:#393a40;color:#ff805c;}
QMenu,QComboBox QAbstractItemView {background:#232428;border:1px solid #424349;border-radius:6px;padding:5px;selection-background-color:#393a40;outline:none;}
QMenu::item {padding:7px 25px 7px 12px;border-radius:4px;}
QMenu::item:selected {background:#3a3b40;}
QMenu::separator {height:1px;background:#3a3b40;margin:4px;}
QToolTip {color:white;background:#323336;border:1px solid #494a50;padding:5px;}
QKeySequenceEdit QLineEdit {border:none;background:transparent;}
QComboBox::drop-down {width:23px;border:0;}
QCheckBox {spacing:10px;}
QCheckBox::indicator {width:16px;height:16px;border:1px solid #55565d;border-radius:4px;background:#28292d;}
QCheckBox::indicator:checked {background:#ff6842;border-color:#ff6842;}
"""
