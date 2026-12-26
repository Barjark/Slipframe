import json
import sys
import ctypes
from dataclasses import asdict,replace
from pathlib import Path
from time import perf_counter
from PySide6.QtCore import QTimer,QStandardPaths,Qt,QSize
from PySide6.QtWidgets import (QApplication,QWidget,QButtonGroup,QFrame,QDialog,QComboBox,
    QCheckBox,QFileDialog,QInputDialog,QMessageBox,QSizePolicy)
from design import (box,line,label,button,symbol,icon,Monitor,Dropdown,Pad,Control,
    ACCENT,WHITE,SUB,DARK,STYLE)
from shortcuts import DEFAULTS,Hotkeys,edit_keys
from pipeline import Pipeline,Source,Input,cameras,output_name
from engine import PRESETS,Effect

PARAMS = {
 'gain':("Motion gain",0,400," %","How far blocks travel relative to the measured movement."),
 'block':("Block size",4,64," px","Use larger blocks for chunky, broken edges."),
 'persistence':("Persistence",0,100," %","How long the image survives. At 100% it stays until you clear it."),
 'sensitivity':("Sensitivity",0,100," %","Raise to pick up subtle motion while moshing. Lower to ignore camera noise."),
 'split':("Color split",0,32," px","Offset red and blue in opposite directions."),
 'mix':("Effect mix",0,100," %","Blend the processed frame with the clean input."),
}
SIZES=[(640,360),(960,540),(1280,720),(1920,1080)]
RATES=[24,30,60]
VIDEOS="Video files (*.mp4 *.mov *.mkv *.avi *.webm *.m4v)"

def parse_fx(data):
    fx=Effect(**data)
    if fx.mode not in range(3) or not all(type(getattr(fx,k)) is int and l<=getattr(fx,k)<=h for k,(_,l,h,*_) in PARAMS.items()):
        raise ValueError
    return fx

class Studio(QWidget):
    def __init__(self,preferences=None):
        super().__init__()
        self.setObjectName("root")
        self.setWindowTitle("Slipframe")
        self.setWindowIcon(icon("logo",size=128))
        self.setAcceptDrops(True)
        self.resize(1190,752)
        self.setMinimumSize(980,658)
        self.pipe=Pipeline()
        self.destination=output_name()
        self.pref=preferences or Path(QStandardPaths.writableLocation(QStandardPaths.AppConfigLocation))/"settings.json"
        self.keys=DEFAULTS.copy()
        self.custom={}
        self.preset=next(iter(PRESETS))
        self.load()
        self.updating=False
        self.failed=False
        self.hotkeys=Hotkeys([self.toggle_fx,self.toggle_freeze,self.flush,self.next_preset,self.toggle_output])
        content=box(self,True,0)
        content.addWidget(self.header())
        main=box(spacing=18,pad=(21,19,21,19))
        main.addWidget(self.stage(),1)
        main.addWidget(self.rack())
        content.addLayout(main,1)
        content.addWidget(self.footer())
        self.refresh_sources()
        self.populate_presets()
        self.apply_effect(self.pipe.fx)
        self.set_keys(self.hotkeys.assign(self.keys))
        self.pipe.inputError.connect(self.input_error)
        self.pipe.outputError.connect(self.output_error)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)
        self.pipe.start()

    def load(self):
        try:
            values=json.loads(self.pref.read_text(encoding="utf-8"))
            fx=parse_fx(values['effect'])
            custom={k:parse_fx(v) for k,v in values['custom'].items() if k not in PRESETS}
            keys={k:str(values['keys'].get(k,v)) for k,v in DEFAULTS.items()}
            self.pipe.config=Input(size=SIZES[SIZES.index(tuple(values['size']))],fps=RATES[RATES.index(values['fps'])])
            self.pipe.mirror=bool(values['mirror'])
            self.custom=custom
            self.keys=keys
            if values['preset'] in self.presets():
                self.preset=values['preset']
            self.pipe.fx=fx
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            pass

    def save(self):
        data=dict(keys=self.keys,custom={k:asdict(v) for k,v in self.custom.items()},
                  preset=self.preset,effect=asdict(self.pipe.fx),size=self.pipe.config.size,
                  fps=self.pipe.config.fps,mirror=self.pipe.mirror)
        try:
            self.pref.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.pref.with_suffix('.tmp')
            tmp.write_text(json.dumps(data,indent=2),encoding="utf-8")
            tmp.replace(self.pref)
        except OSError as e:
            QMessageBox.warning(self,"Cannot save settings",str(e))

    def header(self):
        frame=QFrame()
        frame.setObjectName("top")
        frame.setFixedHeight(72)
        bar=box(frame,pad=(23,0,22,0),spacing=9)
        bar.addWidget(symbol("logo",36))
        bar.addWidget(label("Slipframe",23,WHITE,True))
        bar.addSpacing(9)
        bar.addWidget(line(True))
        bar.addSpacing(8)
        bar.addWidget(label("LIVE DATAMOSH",12,SUB,mono=True))
        bar.addStretch()
        shortcuts=button("  Shortcuts","keys")
        shortcuts.clicked.connect(self.edit_shortcuts)
        bar.addWidget(shortcuts)
        config=button("  Settings","settings")
        config.clicked.connect(self.settings)
        bar.addWidget(config)
        bar.addSpacing(8)
        self.out=button("  Start virtual camera","send",style="white",size=19)
        self.out.setFixedSize(203,40)
        self.out.clicked.connect(self.toggle_output)
        bar.addWidget(self.out)
        return frame

    def stage(self):
        frame=QWidget()
        layout=box(frame,True,14)
        top=box(spacing=7)
        self.input=Dropdown('cam')
        self.input.setMinimumWidth(210)
        self.input.setMaximumWidth(360)
        self.input.set("Demo signal")
        top.addWidget(self.input,1)
        refresh=button(glyph='refresh',tip="Refresh cameras")
        refresh.clicked.connect(lambda:self.refresh_sources(True))
        top.addWidget(refresh)
        top.addStretch(1)
        self.mirror=button(glyph="flip",tip="Mirror input and output")
        self.mirror.setCheckable(True)
        self.mirror.setChecked(self.pipe.mirror)
        self.mirror.toggled.connect(self.flip)
        top.addWidget(self.mirror)
        top.addWidget(line(True))
        expand=button(glyph="expand",tip="Full screen  ·  Double-click or Esc to return",size=20)
        expand.clicked.connect(self.fullscreen)
        top.addWidget(expand)
        layout.addLayout(top)
        self.monitor=Monitor()
        self.monitor.expand.connect(self.fullscreen)
        self.monitor_box=box(spacing=0)
        self.monitor_box.addWidget(self.monitor)
        layout.addLayout(self.monitor_box,1)
        deck=box(spacing=11)
        self.mosh=Pad("Start mosh","play",True)
        self.mosh.clicked.connect(self.toggle_fx)
        self.hold=Pad("Freeze","freeze")
        self.hold.setCheckable(True)
        self.hold.clicked.connect(self.toggle_freeze)
        self.clear=Pad("Clear trails","clear")
        self.clear.clicked.connect(self.flush)
        for pad,weight,tip in [(self.mosh,14,"Stop mosh, then sweep your hand to drag the trails and reveal detail. Clear trails resets the whole frame."),
                               (self.hold,10,"Pause or resume the displayed and transmitted frame."),
                               (self.clear,11,"Discard feedback and start from the current input.")]:
            pad.setToolTip(tip)
            deck.addWidget(pad,weight)
        layout.addLayout(deck)
        return frame

    def fullscreen(self):
        if self.monitor.isFullScreen():
            self.monitor.showNormal()
            self.monitor.setParent(self)
            self.monitor_box.addWidget(self.monitor)
            self.monitor.show()
            self.activateWindow()
        else:
            self.monitor.setParent(None)
            self.monitor.setWindowTitle("Slipframe monitor")
            self.monitor.showFullScreen()
            self.monitor.setFocus()

    def flip(self,value):
        self.pipe.mirror=value

    def rack(self):
        frame=QFrame()
        frame.setObjectName('panel')
        frame.setFixedWidth(314)
        layout=box(frame,True,6,(19,13,19,17))
        row=box(spacing=10)
        row.addWidget(symbol("tune",19,ACCENT))
        row.addWidget(label("Effect controls",17,WHITE,True))
        row.addStretch()
        reset=button(glyph="refresh",tip="Reset to this preset",size=16)
        reset.clicked.connect(lambda:self.choose(self.preset))
        row.addWidget(reset)
        layout.addLayout(row)
        layout.addSpacing(3)
        row=box(spacing=7)
        self.select=Dropdown('layers')
        row.addWidget(self.select,1)
        save=button(glyph='save',style='secondary',tip="Save custom preset",size=17)
        save.setFixedSize(39,39)
        save.clicked.connect(self.save_preset)
        row.addWidget(save)
        layout.addLayout(row)
        layout.addSpacing(5)
        switch=QFrame()
        switch.setStyleSheet("QFrame{background:#121315;border-radius:7px;}")
        strip=box(switch,pad=3,spacing=2)
        self.modes=QButtonGroup(self)
        for i,(name,svg,tip) in enumerate([('Mosh','mosh','Carry pixels with movement'),
                ('Bloom','bloom','Repeat motion vectors'),('Melt','melt','Let moving areas drip down')]):
            mode=button(' '+name,svg,tip,'mode',15)
            mode.setFixedHeight(32)
            mode.setCheckable(True)
            self.modes.addButton(mode,i)
            strip.addWidget(mode,1)
        self.modes.idClicked.connect(self.change)
        layout.addWidget(switch)
        layout.addSpacing(9)
        layout.addWidget(line())
        self.controls={}
        for k,params in PARAMS.items():
            layout.addStretch(1)
            ctrl=Control(*params,getattr(Effect(),k))
            self.controls[k]=ctrl
            ctrl.slide.valueChanged.connect(self.change)
            layout.addWidget(ctrl)
        layout.addStretch(1)
        return frame

    def footer(self):
        frame=QFrame()
        frame.setObjectName("status")
        frame.setFixedHeight(40)
        bar=box(frame,pad=(24,0,23,0),spacing=12)
        self.meter=symbol("signal",16,'#7bd8aa')
        bar.addWidget(self.meter)
        self.stats=label('',12,SUB,mono=True)
        bar.addWidget(self.stats)
        self.warn=label("",12,ACCENT)
        bar.addWidget(self.warn)
        bar.addStretch()
        self.state=label('',13,SUB)
        bar.addWidget(self.state)
        bar.addWidget(line(True))
        bar.addWidget(symbol("cam",16))
        bar.addWidget(label(self.destination,13,'#d7d7dc',True))
        return frame

    def refresh_sources(self,show=False):
        menu=self.input.popup
        menu.clear()
        menu.addAction(icon('screen'),"Demo signal",lambda:self.switch(Source()))
        menu.addAction(icon('file'),"Open video…",self.open_file)
        menu.addSeparator()
        devices=cameras()
        if not devices:
            menu.addAction("No cameras found").setEnabled(False)
        for src in devices:
            menu.addAction(icon('cam'),src.name,lambda checked=False,s=src:self.switch(s))
        if show:
            self.input.open()

    def open_file(self):
        path,_=QFileDialog.getOpenFileName(self,"Open a local video","",VIDEOS)
        if path:
            self.video(path)

    def video(self,path):
        self.switch(Source("file",Path(path).name,path))

    def dragEnterEvent(self,event):
        urls=event.mimeData().urls()
        if urls and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).suffix.lower() in ('.mp4','.mov','.avi','.mkv','.webm','.m4v'):
            event.acceptProposedAction()

    def dropEvent(self,event):
        self.video(event.mimeData().urls()[0].toLocalFile())
        event.acceptProposedAction()

    def switch(self,source,size=None,fps=None):
        cfg=self.pipe.config
        self.input.set(source.name)
        self.monitor.frame=None
        self.monitor.message='Opening input…'
        self.monitor.started=perf_counter()
        self.failed=False
        self.pipe.preview=None
        self.pipe.freeze=False
        self.pipe.config=Input(source,size or cfg.size,fps or cfg.fps,cfg.revision+1)
        self.update_pads()
        self.monitor.update()

    def input_error(self,cfg,reason):
        if self.pipe.config!=cfg:
            return
        self.failed=True
        self.pipe.broadcast=False
        self.monitor.frame=None
        self.monitor.message=reason+"\n\nSelect another input above to continue."
        self.monitor.update()
        self.update_output()

    def output_error(self,error):
        self.update_output()
        QMessageBox.warning(self,"Virtual camera unavailable",
            "Stop virtual camera output in OBS or any other sender and try again. "
            "If the driver is missing, install OBS Studio with its virtual camera.\n\n"+error)

    def toggle_output(self):
        if self.failed:
            return
        self.pipe.broadcast=not self.pipe.broadcast
        self.update_output()

    def update_output(self):
        active=self.pipe.broadcast
        self.out.setText("  Stop virtual camera" if active else "  Start virtual camera")
        self.out.setIcon(icon("stop" if active else "send",DARK))
        self.out.setObjectName("primary" if active else "white")
        self.out.style().unpolish(self.out)
        self.out.style().polish(self.out)

    def toggle_fx(self):
        self.pipe.enabled=not self.pipe.enabled
        if not self.pipe.enabled:
            self.pipe.freeze=False
        self.update_pads()

    def toggle_freeze(self):
        self.pipe.freeze=not self.pipe.freeze
        self.update_pads()

    def flush(self):
        self.pipe.freeze=False
        self.pipe.clear+=1
        self.update_pads()
        self.clear.title.setText("Cleared")
        QTimer.singleShot(490,lambda:self.clear.title.setText("Clear trails"))

    def update_pads(self):
        self.mosh.title.setText("Stop mosh" if self.pipe.enabled else "Start mosh")
        self.mosh.glyph.setPixmap(icon("stop" if self.pipe.enabled else "play",DARK).pixmap(20,20))
        self.hold.setChecked(self.pipe.freeze)
        self.hold.title.setText("Resume" if self.pipe.freeze else "Freeze")

    def tick(self):
        p=self.pipe
        if not self.failed:
            self.monitor.frame=p.preview
        mode = "FROZEN" if p.freeze else "MOSH" if p.enabled else "RECOVERY" if p.recovering else ""
        self.monitor.badge=("LIVE" if p.sending else "PREVIEW")+("  /  "+mode if mode else "")
        self.monitor.update()
        w,h=p.config.size
        fps,cost=p.stats
        self.stats.setText(f"{w} × {h}   /   {fps:.0f} FPS   /   {cost:.1f} ms")
        self.stats.setToolTip("Canvas size, output loop rate and average effect + send time")
        self.state.setText("Virtual camera live" if p.sending else "Starting…" if p.broadcast else "Virtual camera off")

    def presets(self):
        return {**PRESETS,**self.custom}

    def populate_presets(self):
        menu=self.select.popup
        menu.clear()
        for name in self.presets():
            menu.addAction(name,lambda checked=False,n=name:self.choose(n))
        if self.custom:
            menu.addSeparator()
            sub=menu.addMenu("Delete preset")
            for name in self.custom:
                sub.addAction(name,lambda checked=False,n=name:self.delete_preset(n))

    def choose(self,name):
        self.preset=name
        self.apply_effect(self.presets()[name])

    def next_preset(self):
        names=list(self.presets())
        self.choose(names[(names.index(self.preset)+1)%len(names)])

    def save_preset(self):
        name,ok=QInputDialog.getText(self,"Save preset","Preset name")
        name=name.strip()[:40]
        if not name or not ok:
            return
        if name in PRESETS:
            QMessageBox.warning(self,"Built-in preset","Choose a different name for your preset.")
            return
        if name in self.custom and QMessageBox.question(self,"Replace preset",f"Replace {name}?")!=QMessageBox.Yes:
            return
        self.custom[name]=self.pipe.fx
        self.populate_presets()
        self.choose(name)
        self.save()

    def delete_preset(self,name):
        if QMessageBox.question(self,"Delete preset",f"Delete {name}?")==QMessageBox.Yes:
            del self.custom[name]
            if self.preset==name:
                self.choose(next(iter(PRESETS)))
            self.populate_presets()
            self.save()

    def apply_effect(self,fx):
        self.updating=True
        self.modes.button(fx.mode).setChecked(True)
        for k,ctrl in self.controls.items():
            ctrl.slide.default=getattr(self.presets()[self.preset],k)
            ctrl.slide.setValue(getattr(fx,k))
        self.updating=False
        self.change()

    def change(self):
        if not self.updating:
            fx=Effect(mode=self.modes.checkedId(),**{k:c.slide.value() for k,c in self.controls.items()})
            self.pipe.fx=fx
            self.select.set(self.preset+("  *" if fx!=self.presets()[self.preset] else ""))

    def set_keys(self,errors):
        self.warn.setText("Shortcut in use   "+", ".join(errors) if errors else "")
        for pad,key in zip((self.mosh,self.hold,self.clear),self.keys.values()):
            pad.key.setText(key)
            pad.key.setVisible(bool(key) and key not in errors and len(key)<=8)
        self.out.setToolTip("Send output to "+self.destination+"   "+self.keys['Virtual camera'])

    def edit_shortcuts(self):
        self.set_keys(edit_keys(self,self.keys,self.hotkeys))
        self.save()

    def settings(self):
        d=QDialog(self)
        d.setWindowTitle("Settings")
        d.setFixedWidth(420)
        layout=box(d,True,15,23)
        layout.addWidget(label("Video output",20,WHITE,True))
        cfg=self.pipe.config
        combos=[]
        for title,options,index in [("Resolution",[f"{w} × {h}" for w,h in SIZES],SIZES.index(cfg.size)),
                ("Frame rate",[str(f)+" FPS" for f in RATES],RATES.index(cfg.fps))]:
            row=box()
            row.addWidget(label(title,14))
            row.addStretch()
            c=QComboBox()
            c.setFixedSize(165,38)
            c.addItems(options)
            c.setCurrentIndex(index)
            row.addWidget(c)
            combos.append(c)
            layout.addLayout(row)
        note=label("Changing the format restarts the input. Stop the virtual camera first if a call is in progress.",13,SUB)
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addWidget(line())
        layout.addWidget(label("Camera in other apps",15,WHITE,True))
        layout.addWidget(label(self.destination,15,ACCENT,True))
        helptext=label("Start the virtual camera here, then select this name in Discord or your browser. Leave OBS virtual output off. Only video is sent.",14,SUB)
        helptext.setWordWrap(True)
        layout.addWidget(helptext)
        row=box()
        row.addStretch()
        cancel=button("Cancel")
        cancel.clicked.connect(d.reject)
        row.addWidget(cancel)
        save=button("Apply",style="white")
        save.clicked.connect(d.accept)
        row.addWidget(save)
        layout.addLayout(row)
        if d.exec():
            size=SIZES[combos[0].currentIndex()]
            rate=RATES[combos[1].currentIndex()]
            if (size,rate)!=(cfg.size,cfg.fps):
                self.switch(cfg.source,size,rate)
                self.save()

    def closeEvent(self,event):
        self.timer.stop()
        self.hotkeys.remove()
        self.pipe.shutdown()
        self.save()
        self.monitor.hide()
        event.accept()

def main():
    app=QApplication(sys.argv)
    app.setApplicationName("Slipframe")
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    window=Studio()
    window.show()
    return app.exec()

if __name__=="__main__":
    sys.exit(main())
