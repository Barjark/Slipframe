"""Windows hotkeys only. No keyboard hook or background polling."""
import ctypes
from ctypes import wintypes
from PySide6.QtCore import QAbstractNativeEventFilter, Qt, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication,QDialog,QKeySequenceEdit,QMessageBox
from design import box,label,button,SUB

DEFAULTS = {'Toggle mosh':'F8','Freeze / resume':'F9','Clear trails':'F10',
            'Next preset':'Ctrl+F8','Virtual camera':'Ctrl+Shift+F8'}
user=ctypes.windll.user32

def keycode(sequence):
    if not sequence:
        return None
    k = QKeySequence(sequence)[0]
    key = k.key().value
    modifiers = k.keyboardModifiers()
    mask = 0x4000
    for bit,mod in [(1,Qt.AltModifier),(2,Qt.ControlModifier),(4,Qt.ShiftModifier)]:
        if modifiers & mod:
            mask |= bit
    if modifiers & (Qt.MetaModifier|Qt.KeypadModifier):
        raise ValueError
    if Qt.Key_F1<=key<=Qt.Key_F24:
        vk = 112+key-Qt.Key_F1
    elif (65<=key<=90 or 48<=key<=57 or key==32) and mask&3:
        vk=key
    else:
        raise ValueError
    if vk==123:
        raise ValueError
    return mask,vk

class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self,actions):
        super().__init__()
        self.actions=actions
        self.registered=[]
        QApplication.instance().installNativeEventFilter(self)

    def remove(self):
        for i in self.registered:
            user.UnregisterHotKey(None,i)
        self.registered=[]

    def assign(self,keys):
        self.remove()
        errors=[]
        for i,name in enumerate(DEFAULTS):
            try:
                pair=keycode(keys[name])
                if pair:
                    if user.RegisterHotKey(None,i+330,*pair):
                        self.registered.append(i+330)
                    else:
                        errors.append(keys[name])
            except (ValueError,TypeError):
                errors.append(str(keys[name]))
        return errors

    def nativeEventFilter(self,kind,message):
        msg=wintypes.MSG.from_address(int(message))
        if msg.message==0x312 and msg.wParam in self.registered:
            if QApplication.activeModalWidget() is None:
                QTimer.singleShot(0,self.actions[msg.wParam-330])
            return True,0
        return False,0

def edit_keys(parent,keys,manager):
    d=QDialog(parent)
    d.setWindowTitle("Global shortcuts")
    d.setMinimumWidth(435)
    layout=box(d,True,13,22)
    layout.addWidget(label("Global shortcuts",20,bold=True))
    helptext=label("Click a field and press a shortcut. Use F1–F24 (except F12), or Ctrl / Alt with a letter, digit or Space. Clear a field to disable it.",13,SUB)
    helptext.setWordWrap(True)
    layout.addWidget(helptext)
    fields={}
    for name,value in keys.items():
        row=box()
        row.addWidget(label(name,14))
        row.addStretch()
        edit=QKeySequenceEdit(QKeySequence(value))
        edit.setMaximumSequenceLength(1)
        edit.setClearButtonEnabled(True)
        edit.setFixedSize(188,38)
        row.addWidget(edit)
        fields[name]=edit
        layout.addLayout(row)
    row=box()
    reset=button("Defaults")
    reset.clicked.connect(lambda:[e.setKeySequence(QKeySequence(DEFAULTS[n])) for n,e in fields.items()])
    row.addWidget(reset)
    row.addStretch()
    cancel=button("Cancel")
    cancel.clicked.connect(d.reject)
    row.addWidget(cancel)
    save=button("Save",style="white")
    row.addWidget(save)
    layout.addLayout(row)
    def accept():
        values={n:e.keySequence().toString() for n,e in fields.items()}
        errors=manager.assign(values)
        if errors:
            manager.remove()
            QMessageBox.warning(d,'Unavailable shortcut','Unsupported, duplicated or already in use\n'+', '.join(errors))
            return
        keys.update(values)
        d.accept()
    save.clicked.connect(accept)
    manager.remove()
    d.exec()
    return manager.assign(keys)
