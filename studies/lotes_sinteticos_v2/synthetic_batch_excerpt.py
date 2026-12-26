class SyntheticLibraries:
    def __init__(self, root):
        self.path = root / "bibliotecas-sinteticas-v2.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {
            "images": {f"Muestra {i:02d}": {"shape": "Rectangulo" if i % 2 else "Circulo", "color": color, "background": "#202b38"}
                       for i,color in enumerate(("#d1495b","#00798c","#edae49","#30638e","#68b684","#7a5195","#ee8959","#2e86ab","#7f8c8d","#b56576"),1)},
            "configs": {k:dict(v) for k,v in GENERIC_BATCH_CONFIGS.items()}, "templates": {}, "references": {}}
    def put(self, kind, name, value):
        name = name.strip()
        if not name: raise ValueError("Escribi un nombre.")
        current = self.data[kind]
        if name in current: raise ValueError("Ese nombre ya existe. Usa otro.")
        current[name] = value
        self.persist()
    def persist(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
    def image(self,name):
        from PySide6.QtGui import QColor, QPainter
        record = self.data["images"][name]
        img = QImage(640,480,QImage.Format_RGB32); img.fill(QColor(record["background"]))
        painter = QPainter(img); painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor(record["color"])); painter.setPen(QColor("#e0e7ed"))
        if record["shape"] == "Circulo": painter.drawEllipse(180,120,280,240)
        elif record["shape"] == "Rectangulo": painter.drawRoundedRect(180,120,280,240,18,18)
        else:
            from PySide6.QtCore import QPoint
            from PySide6.QtGui import QPolygon
            painter.drawPolygon(QPolygon([QPoint(320,90),QPoint(490,350),QPoint(150,350)]))
        painter.end(); return img

GENERIC_BATCH_PROMPTS = {
    "Paneo suave":"A horizontal camera pan around the synthetic geometric object.",
    "Acercamiento":"A camera push-in toward the synthetic geometric object.",
    "Rotacion":"The synthetic geometric object rotates against its plain background.",
    "Alejamiento":"A camera pull-back from the synthetic geometric object."
}
GENERIC_BATCH_CONFIGS = {"Para probar":{"megapixels":0.3,"length":147,"fps":12,"steps":10},
                         "Media":{"megapixels":0.6,"length":294,"fps":24,"steps":20}}
def synthetic_prompt(rec):
    return GENERIC_BATCH_PROMPTS[rec["motion"]] + {"Lento":" Slow and smooth motion.", "Normal":" Natural steady motion.", "Rapido":" Brisk smooth motion."}[rec["speed"]] + " Preserve the shape, color and background. Only abstract objects, no people or faces."

def save_generic_test_batch(lab, names, preset, template, reference, prefix="Proyecto"):
    if LIVE or VERIFY: raise ValueError("Solo disponible en la copia independiente.")
    lib = SyntheticLibraries(lab.root)
    if not names or len(names)!=len(set(names)) or any(n not in lib.data["images"] for n in names):
        raise ValueError("Selecciona imagenes sinteticas distintas.")
    cfg = GlobalDefaults.from_mapping({**SEED, **lib.data["configs"][preset]}).to_mapping()
    prompt = synthetic_prompt(lib.data["templates"][template])
    if reference: refs = lib.data["references"][reference]
    else: refs = []
    stamp=datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid4().hex[:6]
    created=[]
    with tempfile.TemporaryDirectory(prefix="orq-synthetic-") as temp:
        def import_sample(name):
            p=Path(temp)/(uuid4().hex+".png")
            if not lib.image(name).save(str(p),"PNG"): raise RuntimeError("No se pudo crear la imagen.")
            return lab.import_images([p])[0]
        shared=[import_sample(n) for n in refs]
        try:
            for i,name in enumerate(names,1):
                model={"cfg":dict(cfg),"initial":import_sample(name),"refs":list(shared),
                       "prompts":[prompt,prompt],"overrides":[],"name_parts":{}}
                title=f"{prefix.strip() or 'Proyecto'} {i:02d} - {name} - {template} - {preset} - {stamp}"
                created.append(lab.new(title,model))
        except Exception:
            for p,e in created: lab.lib.delete_project(p)
            raise
    return created

def open_generic_test_batch(window):
    from PySide6.QtWidgets import QListWidgetItem,QSpinBox,QDoubleSpinBox,QColorDialog,QFormLayout
    from PySide6.QtGui import QColor
    lib=SyntheticLibraries(window.lab.root)
    dlg=QDialog(window);dlg.setWindowTitle("Creacion por lotes - biblioteca sintetica")
    dlg.setWindowFlags(dlg.windowFlags()|Qt.WindowMaximizeButtonHint);dlg.resize(1010,720)
    layout=QVBoxLayout(dlg)
    tip=QLabel("Selecciona una o varias imagenes sinteticas. Las tres bibliotecas son independientes; cada imagen crea un borrador.")
    tip.setWordWrap(True);layout.addWidget(tip)
    prefix=QLineEdit("Proyecto");prefix.setPlaceholderText("Nombre base de los proyectos");layout.addWidget(prefix)
    split=QSplitter(Qt.Horizontal);layout.addWidget(split,1)
    left=QWidget();ll=QVBoxLayout(left);ll.setContentsMargins(0,0,0,0);split.addWidget(left)
    ll.addWidget(QLabel("Imagenes iniciales: hace clic para seleccionar o deseleccionar cada una."))
    choices=QListWidget();choices.setObjectName("initialChoices");choices.setSelectionMode(QListWidget.MultiSelection)
    choices.setViewMode(QListWidget.IconMode);choices.setResizeMode(QListWidget.Adjust);choices.setMovement(QListWidget.Static)
    choices.setIconSize(QSize(112,84));choices.setGridSize(QSize(148,122));choices.setSpacing(4);ll.addWidget(choices,1)
    right=QWidget();rl=QVBoxLayout(right);rl.setContentsMargins(8,0,0,0);split.addWidget(right)
    rl.addWidget(QLabel("Imagenes iniciales seleccionadas"))
    selected=QListWidget();selected.setObjectName("selectedImages");selected.setIconSize(QSize(72,54));selected.setMaximumHeight(116);rl.addWidget(selected)
    rl.addWidget(QLabel("Detalle de configuracion"))
    config_detail=QLabel("Sin configuracion elegida");config_detail.setObjectName("configDetail");config_detail.setWordWrap(True);rl.addWidget(config_detail)
    rl.addWidget(QLabel("Prompt completo"))
    prompt_detail=QPlainTextEdit();prompt_detail.setReadOnly(True);prompt_detail.setObjectName("promptDetail");prompt_detail.setMinimumHeight(82);rl.addWidget(prompt_detail,1)
    rl.addWidget(QLabel("Referencias comunes"))
    ref_detail=QListWidget();ref_detail.setObjectName("refDetail");ref_detail.setIconSize(QSize(72,54));ref_detail.setMaximumHeight(135);rl.addWidget(ref_detail)
    split.setSizes([560,450])
    def populate_images():
        old={i.text() for i in choices.selectedItems()};choices.clear()
        for name in lib.data["images"]:
            item=QListWidgetItem(QIcon(QPixmap.fromImage(lib.image(name))),name);choices.addItem(item)
            item.setSelected(name in old)
    populate_images()
    image_row=QHBoxLayout();layout.addLayout(image_row)
    select_all=QPushButton("Seleccionar todas");clear=QPushButton("Limpiar seleccion");add_img=QPushButton("Crear muestra sintetica")
    select_all.clicked.connect(choices.selectAll);clear.clicked.connect(choices.clearSelection)
    for b in (select_all,clear,add_img):image_row.addWidget(b)
    form=QFormLayout();layout.addLayout(form)
    combos={}
    def show_options(kind,select=None):
        combo=combos[kind];old=select or combo.currentData();combo.clear()
        combo.addItem("Sin referencias comunes" if kind=="references" else "Elegir de la biblioteca...",None)
        for name in lib.data[kind]:combo.addItem(name,name)
        idx=combo.findData(old);combo.setCurrentIndex(max(idx,0))
    def new_entry(kind):
        d=QDialog(dlg);d.setWindowTitle("Nueva plantilla");l=QVBoxLayout(d);f=QFormLayout();l.addLayout(f)
        name=QLineEdit();f.addRow("Nombre",name)
        if kind=="configs":
            values={}
            for key,label,minimum,maximum,start in (("megapixels","Megapixeles",0.1,2.0,0.3),("length","Fotogramas",16,600,147),("fps","FPS",1,60,12),("steps","Pasos",1,100,10)):
                widget=QDoubleSpinBox() if key=="megapixels" else QSpinBox()
                widget.setRange(minimum,maximum);widget.setValue(start);f.addRow(label,widget);values[key]=widget
            def value():
                result={k:w.value() for k,w in values.items()}
                GlobalDefaults.from_mapping({**SEED,**result})
                return result
        elif kind=="templates":
            motion=QComboBox();motion.addItems(list(GENERIC_BATCH_PROMPTS));speed=QComboBox();speed.addItems(["Lento","Normal","Rapido"])
            f.addRow("Movimiento",motion);f.addRow("Velocidad",speed)
            desc=QLabel();desc.setWordWrap(True);l.addWidget(desc)
            def value():return {"motion":motion.currentText(),"speed":speed.currentText()}
            def update():desc.setText(synthetic_prompt(value()))
            motion.currentIndexChanged.connect(update);speed.currentIndexChanged.connect(update);update()
        else:
            refs=QListWidget();refs.setSelectionMode(QListWidget.MultiSelection);refs.setIconSize(QSize(75,55))
            for key in lib.data["images"]:refs.addItem(QListWidgetItem(QIcon(QPixmap.fromImage(lib.image(key))),key))
            l.addWidget(QLabel("Selecciona las imagenes sinteticas del conjunto"));l.addWidget(refs)
            def value():
                result=[i.text() for i in refs.selectedItems()]
                if not result:raise ValueError("Selecciona al menos una referencia.")
                return result
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);l.addWidget(buttons)
        def commit():
            try:lib.put(kind,name.text(),value());show_options(kind,name.text().strip());d.accept()
            except Exception as exc:QMessageBox.warning(d,"No se guardo",str(exc))
        buttons.accepted.connect(commit);buttons.rejected.connect(d.reject);d.exec()
    def new_sample():
        d=QDialog(dlg);d.setWindowTitle("Nueva imagen sintetica");l=QVBoxLayout(d);f=QFormLayout();l.addLayout(f)
        name=QLineEdit();shape=QComboBox();shape.addItems(["Rectangulo","Circulo","Triangulo"])
        color=QPushButton("#4477cc");bg=QPushButton("#202b38")
        def pick(btn):
            c=QColorDialog.getColor(QColor(btn.text()),d)
            if c.isValid():btn.setText(c.name());btn.setStyleSheet(f"background:{c.name()}")
        color.clicked.connect(lambda:pick(color));bg.clicked.connect(lambda:pick(bg))
        for label,w in (("Nombre",name),("Figura",shape),("Color",color),("Fondo",bg)):f.addRow(label,w)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);l.addWidget(buttons)
        def commit():
            try:lib.put("images",name.text(),{"shape":shape.currentText(),"color":color.text(),"background":bg.text()});populate_images();d.accept()
            except Exception as exc:QMessageBox.warning(d,"No se guardo",str(exc))
        buttons.accepted.connect(commit);buttons.rejected.connect(d.reject);d.exec()
    add_img.clicked.connect(new_sample)
    for kind,label in (("configs","Configuracion tecnica"),("templates","Plantilla de prompt"),("references","Grupo de referencias")):
        row=QHBoxLayout();combo=QComboBox();combos[kind]=combo;show_options(kind)
        new=QPushButton("Crear y guardar");new.clicked.connect(lambda checked=False,k=kind:new_entry(k))
        row.addWidget(combo,1);row.addWidget(new);form.addRow(label,row)
    preview=QLabel();preview.setWordWrap(True);layout.addWidget(preview)
    actions=QHBoxLayout();layout.addLayout(actions)
    save=QPushButton("Guardar proyectos");close=QPushButton("Cerrar");actions.addWidget(save);actions.addWidget(close)
    def refresh():
        names=[i.text() for i in choices.selectedItems()]
        n=len(names)
        selected.clear()
        for name in names:
            selected.addItem(QListWidgetItem(QIcon(QPixmap.fromImage(lib.image(name))),name))
        cfg=combos["configs"].currentData()
        if cfg:
            data=GlobalDefaults.from_mapping({**SEED,**lib.data["configs"][cfg]}).to_mapping()
            config_detail.setText(" | ".join(f"{label}: {data[key]}" for key,label in (("megapixels","MP"),("length","Fotogramas"),("fps","FPS"),("steps","Pasos"))) + f" | Duracion aprox.: {data['length']/data['fps']:.1f} s")
        else:config_detail.setText("Sin configuracion elegida")
        tpl=combos["templates"].currentData()
        prompt_detail.setPlainText(synthetic_prompt(lib.data["templates"][tpl]) if tpl else "Sin prompt elegido")
        ref_detail.clear();group=combos["references"].currentData()
        if group:
            for name in lib.data["references"][group]:
                ref_detail.addItem(QListWidgetItem(QIcon(QPixmap.fromImage(lib.image(name))),name))
        else:ref_detail.addItem("Sin referencias comunes")
        preview.setText(f"{n} proyectos independientes | {combos['configs'].currentText()} | {combos['templates'].currentText()} | {combos['references'].currentText()}")
        save.setEnabled(n>0 and combos["configs"].currentData() is not None and combos["templates"].currentData() is not None)
    def commit():
        names=[i.text() for i in choices.selectedItems()]
        if QMessageBox.question(dlg,"Confirmar",f"Guardar {len(names)} borradores independientes, sin generar?")!=QMessageBox.Yes:return
        try:
            saved=save_generic_test_batch(window.lab,names,combos["configs"].currentData(),combos["templates"].currentData(),combos["references"].currentData(),prefix.text())
            window.refresh();choices.clearSelection();preview.setText(f"Guardados {len(saved)} proyectos independientes.")
        except Exception as exc:QMessageBox.warning(dlg,"No se completo",str(exc))
    choices.itemSelectionChanged.connect(refresh)
    for c in combos.values():c.currentIndexChanged.connect(refresh)
    save.clicked.connect(commit);close.clicked.connect(dlg.close);refresh();dlg.exec()

def selftest_generic_batch(lab,window):
    lib=SyntheticLibraries(lab.root)
    lib.put("images","Triangulo de prueba",{"shape":"Triangulo","color":"#00aabb","background":"#101010"})
    lib.put("configs","Mi config",{"megapixels":0.4,"length":147,"fps":12,"steps":15})
    lib.put("templates","Mi movimiento",{"motion":"Acercamiento","speed":"Lento"})
    lib.put("references","Grupo A",["Muestra 01","Triangulo de prueba"])
    assert SyntheticLibraries(lab.root).data == lib.data
    btn=next(b for b in window.findChildren(QPushButton) if b.text()=="Creacion por lotes")
    seen=[]
    def inspect_dialog():
        dlg=QApplication.activeModalWidget()
        if dlg is not None:
            choices=dlg.findChild(QListWidget,"initialChoices")
            choices.item(0).setSelected(True);choices.item(1).setSelected(True)
            for combo in dlg.findChildren(QComboBox):
                for value in ("Mi config","Mi movimiento","Grupo A"):
                    idx=combo.findData(value)
                    if idx>=0:combo.setCurrentIndex(idx)
            assert dlg.findChild(QListWidget,"selectedImages").count()==2
            assert "Pasos: 15" in dlg.findChild(QLabel,"configDetail").text()
            assert "camera push-in" in dlg.findChild(QPlainTextEdit,"promptDetail").toPlainText()
            assert dlg.findChild(QListWidget,"refDetail").count()==2
            seen.append((dlg.windowTitle(),choices.count()));dlg.reject()
    QTimer.singleShot(100,inspect_dialog);btn.click()
    assert seen==[("Creacion por lotes - biblioteca sintetica",11)],seen
    before=set(lab.repo.list_project_ids())
    queue_before=window.batch_file.read_bytes() if window.batch_file.exists() else None
    saved=save_generic_test_batch(lab,["Muestra 01","Muestra 03","Triangulo de prueba"],"Mi config","Mi movimiento","Grupo A","Ensayo")
    assert len(saved)==3 and len(set(saved))==3 and len(set(lab.repo.list_project_ids())-before)==3
    rows=[lab.load(*x) for x in saved]
    assert len({r["initial"] for r in rows})==3
    assert all(r["refs"]==rows[0]["refs"] and len(r["refs"])==2 and r["prompts"][0]==synthetic_prompt(lib.data["templates"]["Mi movimiento"]) for r in rows)
    assert all(r["cfg"]["fps"]==12 and r["cfg"]["steps"]==15 for r in rows)
    assert (window.batch_file.read_bytes() if window.batch_file.exists() else None)==queue_before
    print("PASS: bibliotecas persistentes, imagen nueva, tres borradores, referencias compartidas, cola intacta.")

