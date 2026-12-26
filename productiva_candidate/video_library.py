"""Local video catalogue, non-destructive trim and conservative media cleanup."""
import hashlib, json, os, re, sqlite3, subprocess, shutil, math
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

def digest(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def safe_part(s):
    s=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',str(s)).strip(' .')[:110].rstrip(' .')
    if not s or s.upper().split('.')[0] in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}: 
        raise ValueError("Nombre de carpeta o archivo no válido.")
    return s

def contained(root, raw):
    root=Path(root).resolve()
    p=(root/str(raw)).resolve()
    if p==root or not p.is_relative_to(root):raise ValueError("Ruta fuera de la carpeta autorizada.")
    return p

def json_write(p,v):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+"."+uuid4().hex+".tmp")
    try:
        tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding="utf-8")
        os.replace(tmp,p)
    finally:
        if tmp.exists():tmp.unlink()

def db_names(db):
    return {str(e):(str(n),str(p),str(state)) for e,n,p,state in db.execute("SELECT e.id,p.name,p.id,e.state FROM executions e JOIN projects p ON e.project_id=p.id")}

def backup_files(root,backups):
    files=list(Path(root).glob("orquestador-*-respaldo-*.sqlite3"))
    files+=list(Path(backups).glob("limpieza-*/orquestador.sqlite3"))
    return sorted(files,key=lambda x:x.stat().st_mtime,reverse=True)

def backup_names(root,backups):
    out={}
    for p in backup_files(root,backups):
        try:
            db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True)
            try:
                for k,v in db_names(db).items():out.setdefault(k,v)
            finally:db.close()
        except (sqlite3.Error,OSError):continue
    return out

class Catalogue:
    def __init__(self,root,db,backups):
        self.root=Path(root).resolve()
        self.db=db
        self.backups=Path(backups)
        self.folder=self.root/"Biblioteca de videos"
        if self.folder.resolve().parent!=self.root:raise ValueError("Carpeta de biblioteca no válida.")
        self.index=self.folder/"catalogo.json"
        self.entries=json.loads(self.index.read_text(encoding="utf8")) if self.index.exists() else {}
        if not isinstance(self.entries,dict):raise ValueError("Catálogo no válido; no se sobrescribe.")
    def path(self,rec):
        return contained(self.folder,rec["file"])
    def save(self):json_write(self.index,self.entries)
    def location(self,title,category,key):
        parts=[safe_part(x) for x in category.replace("\\","/").split("/") if x.strip()]
        if not parts:parts=["Sin clasificar"]
        rel=Path(*parts)/(safe_part(title)+" ["+key[:12]+"].mp4")
        contained(self.folder,rel)
        return self.folder/rel
    def sync(self):
        names=db_names(self.db)
        verified={e for e, in self.db.execute("SELECT DISTINCT execution_id FROM execution_assembly_attempts WHERE state='succeeded'")}
        old=None; changed=False
        for src in sorted(self.root.glob("assembled-*.mp4")):
            if not src.is_file() or src.is_symlink():continue
            key=src.stem.removeprefix("assembled-")
            try:UUID(key)
            except ValueError:continue
            state="Proyecto vigente" if key in names and key in verified and names[key][2]=="succeeded" else "Por verificar" if key in names else "Sin proyecto"
            if key in self.entries:
                rec=self.entries[key]
                if rec.get("status")!=state:rec["status"]=state;changed=True
                if key in names and rec.get("kind")=="original":
                    name=names[key][0]
                    previous=rec.get("project_name")
                    if previous is None:
                        # Legacy catalogue entries are initialized to the current DB name.
                        rec["project_name"]=name;changed=True
                    elif name!=previous:
                        # A project rename updates its original alias, not its folder or
                        # canonical MP4. Manual titles remain until the project is renamed.
                        alias=self.path(rec)
                        if not alias.is_file() or not os.path.samefile(alias,src):
                            raise ValueError("El enlace del video no coincide con el original; no se renombró.")
                        self.reclassify(key,name,rec["category"])
                        rec["project_name"]=name;changed=True
                continue
            if key not in names and old is None:old=backup_names(self.root,self.backups)
            match=names.get(key) or (old or {}).get(key)
            title=match[0] if match else "Video sin identificar "+key[:12]
            category={"Proyecto vigente":"Proyectos","Por verificar":"Por revisar","Sin proyecto":"Sin proyecto"}[state]
            dst=self.location(title,category,key)
            dst.parent.mkdir(parents=True,exist_ok=True)
            # Hard link: durable canonical path remains intact. No extra media copy.
            if dst.exists():
                if not os.path.samefile(src,dst):raise ValueError("Conflicto de nombre en biblioteca: "+dst.name)
            else:os.link(src,dst)
            self.entries[key]={"title":title,"category":category,"file":dst.relative_to(self.folder).as_posix(),"source":src.name,
                               "project_id":match[1] if match else None,"execution_id":key,"status":state,"kind":"original",
                               "project_name":match[0] if match else None,
                               "created":datetime.fromtimestamp(src.stat().st_mtime).isoformat(timespec="seconds")}
            changed=True
        for key,rec in self.entries.items():
            if rec.get("kind")=="trim":
                state="Versión recortada" if rec.get("execution_id") in names else "Recorte sin proyecto"
                if rec.get("status")!=state:rec["status"]=state;changed=True
        if changed or not self.index.exists():self.save()
        return len(self.entries)
    def reclassify(self,key,title,category):
        rec=self.entries[key];old=self.path(rec);new=self.location(title,category,key)
        if old==new:
            previous=dict(rec)
            # On Windows a case-only change compares equal as Path, but still
            # needs to update the directory entry and the catalogue spelling.
            if old.name!=new.name and old.is_file():
                tmp=old.with_name("."+uuid4().hex+".rename.mp4")
                os.rename(old,tmp)
                try:os.rename(tmp,new)
                except Exception:os.rename(tmp,old);raise
                try:
                    rec.update(title=title,category=category,file=new.relative_to(self.folder).as_posix())
                    self.save()
                except Exception:
                    rec.update(previous);os.rename(new,tmp);os.rename(tmp,old);raise
            else:
                rec.update(title=title,category=category);self.save()
            return
        if not old.is_file():raise ValueError("El archivo no existe.")
        new.parent.mkdir(parents=True,exist_ok=True)
        created=not new.exists()
        if created:os.link(old,new)
        elif not os.path.samefile(old,new):raise ValueError("El destino ya está ocupado.")
        previous=dict(rec)
        try:
            rec.update(title=title,category=category,file=new.relative_to(self.folder).as_posix())
            self.save()
        except Exception:
            rec.update(previous)
            if created:new.unlink()
            raise
        try:old.unlink()
        except OSError as exc:raise ValueError("Se creó el nuevo enlace, pero quedó el anterior: "+str(exc))
    def forget_missing(self,keys):
        changed=False
        for k in keys:
            if k not in self.entries:continue
            rec=self.entries[k]
            if self.path(rec).exists():continue
            if rec.get("kind")=="original" and (self.root/rec.get("source","")).is_file():continue
            del self.entries[k];changed=True
        if changed:self.save()
    def trim(self,key,start,end,ffmpeg="ffmpeg",ffprobe="ffprobe"):
        rec=self.entries[key];source=self.path(rec)
        if not source.is_file():raise ValueError("Video no disponible.")
        duration=probe_duration(source,ffprobe)
        start=float(start);end=float(end)
        if not 0<=start<end<=duration+0.05 or end-start<0.1:raise ValueError("Rango de recorte inválido.")
        newkey=str(uuid4());title=rec["title"]+" - recorte"
        dest=self.location(title,rec["category"],newkey)
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_name("."+newkey+".tmp.mp4")
        try:
            cmd=[str(ffmpeg),"-hide_banner","-loglevel","error","-nostdin","-n","-ss",str(start),"-i",str(source),
                 "-t",str(min(end,duration)-start),"-map","0:v:0","-map","0:a?","-c:v","libx264","-preset","fast","-crf","18","-c:a","aac","-movflags","+faststart",str(tmp)]
            run=subprocess.run(cmd,capture_output=True,timeout=600,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if run.returncode:raise ValueError("No se pudo guardar el recorte: "+run.stderr.decode(errors="replace")[-800:])
            actual=probe_duration(tmp,ffprobe)
            if abs(actual-(min(end,duration)-start))>0.35:raise ValueError("La duración del recorte no coincide.")
            os.link(tmp,dest)
            self.entries[newkey]={"title":title,"category":rec["category"],"file":dest.relative_to(self.folder).as_posix(),"source":None,
                "project_id":rec.get("project_id"),"execution_id":rec.get("execution_id"),"status":"Versión recortada","kind":"trim",
                "parent":key,"start":start,"end":end,"created":datetime.now().isoformat(timespec="seconds")}
            try:self.save()
            except Exception:self.entries.pop(newkey,None);dest.unlink();raise
            return newkey
        finally:
            if tmp.exists():tmp.unlink()

def probe_duration(p,ffprobe="ffprobe"):
    out=subprocess.run([str(ffprobe),"-v","error","-show_entries","format=duration:stream=codec_type","-of","json",str(p)],
                       capture_output=True,check=True,timeout=30,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    v=json.loads(out.stdout)
    d=float(v["format"]["duration"])
    if d<=0 or not any(x.get("codec_type")=="video" for x in v["streams"]):raise ValueError("MP4 no válido.")
    return d

def walk_strings(v):
    if isinstance(v,str):yield v
    elif isinstance(v,list):
        for x in v:yield from walk_strings(x)
    elif isinstance(v,dict):
        for x in v.values():yield from walk_strings(x)

def image_strings(v):
    if not isinstance(v,dict):return
    for k in ("initial_image","initial","references","refs","image","reference"):
        yield from walk_strings(v.get(k))

def collect_media(cat,execution_ids,*,entire=False,visual=None,comfy_output=None):
    """Only explicitly evidenced media paths, never arbitrary directories."""
    db=cat.db;root=cat.root;scope={str(x) for x in execution_ids}
    if not scope:return [],[]
    candidates=set(); protected=set()
    def add(e,value,kind):
        if not isinstance(value,str) or not value or len(value)>512:return
        try:p=contained(root,value)
        except (ValueError,OSError):return
        rel=p.relative_to(root)
        if kind=="image":
            if rel.parts[0] not in ("inputs","derived") or p.suffix.lower() not in (".png",".jpg",".jpeg",".webp",".bmp",".bin",""):return
        elif kind=="fragment":
            if rel.parts[0]!="video" or p.suffix.lower()!=".mp4":return
        elif kind=="transition":
            if rel.parts[0]!="transitions" or p.suffix.lower()!=".png":return
        elif kind=="assembly":
            if p.suffix.lower()!=".mp4" or not (rel.parts[0]==".orquestador-assembly" or (len(rel.parts)==1 and p.name.startswith("assembled-"))):return
        else:return
        if str(e) in scope:
            if kind in ("fragment","transition") or entire:candidates.add(p)
        else:protected.add(p)
    for e,output in db.execute("SELECT c.execution_id,a.output FROM attempts a JOIN chunks c ON a.chunk_id=c.id"):
        add(e,output,"fragment")
    for e,output,path in db.execute("SELECT execution_id,output,path FROM artifacts"):
        add(e,output,"fragment");add(e,path,"fragment")
    for e,a,output in db.execute("SELECT execution_id,source_attempt_id,source_output FROM transitions"):
        add(e,output,"fragment");add(e,"transitions/"+str(a)+".png","transition")
    for e,d,s in db.execute("SELECT execution_id,destination_uri,staging_uri FROM execution_assembly_attempts"):
        add(e,d,"assembly");add(e,s,"assembly")
    # Historical/orphan final names may exist even without an assembly row.
    if entire:
        for e in scope:
            add(e,"assembled-"+e+".mp4","assembly")
            for p in (root/".orquestador-assembly"/e).glob("attempt-*.mp4"):
                add(e,str(p),"assembly")
    # Image paths in defaults are shared by design; check every live project,
    # execution and chunk plus the independently maintained visual library.
    if entire:
        project_ids={p for e,p in db.execute("SELECT id,project_id FROM executions") if e in scope}
        for e,v in list(db.execute("SELECT id,defaults FROM executions"))+list(db.execute("SELECT execution_id,defaults FROM chunks")):
            for s in image_strings(json.loads(v)):
                add(e,s,"image")
        for p,v in db.execute("SELECT id,defaults FROM projects"):
            for s in image_strings(json.loads(v)):
                add(next(iter(scope)) if p in project_ids else "",s,"image")
        for s in walk_strings(visual or {}):add("",s,"image")
    # Preserve material referenced by earlier removed projects, even when only
    # their final video survives. Backups are metadata, not media; conservative
    # protection avoids guessing ownership of shared historical assets.
    live={e for e, in db.execute("SELECT id FROM executions")}
    for b in backup_files(root,cat.backups):
        old=None
        try:
            old=sqlite3.connect(b.resolve().as_uri()+"?mode=ro",uri=True)
            former={e for e, in old.execute("SELECT id FROM executions") if e not in live}
            if not former:continue
            for e,v in list(old.execute("SELECT id,defaults FROM executions"))+list(old.execute("SELECT execution_id,defaults FROM chunks")):
                if e in former:
                    for raw in image_strings(json.loads(v)):add("",raw,"image")
            for e,raw in old.execute("SELECT execution_id,output FROM artifacts"):
                if e in former:add("",raw,"fragment")
            for e,attempt,raw in old.execute("SELECT execution_id,source_attempt_id,source_output FROM transitions"):
                if e in former:add("",raw,"fragment");add("","transitions/"+str(attempt)+".png","transition")
        except (sqlite3.Error,ValueError,OSError):
            # Existing backups may have an earlier schema. Never infer a path from them.
            continue
        finally:
            if old is not None:old.close()
    paths=sorted(p for p in candidates-protected if p.is_file() and not p.is_symlink())
    # A verified matching backend original is attributable to the same job.
    if comfy_output:
        for p in list(paths):
            if p.relative_to(root).parts[0]!="video":continue
            try:q=contained(comfy_output,p.relative_to(root))
            except ValueError:continue
            if q.is_file() and not q.is_symlink() and p.stat().st_size==q.stat().st_size and digest(p)==digest(q):paths.append(q)
    keys=[]
    if entire:
        for k,r in cat.entries.items():
            if r.get("execution_id") not in scope:continue
            p=cat.path(r)
            if p.is_file() and not p.is_symlink():paths.append(p)
            keys.append(k)
    return sorted(set(paths)),keys

def cleanup_verified(cat,eid,*,ffprobe="ffprobe",comfy_output=None):
    db=cat.db
    row=db.execute("SELECT state FROM executions WHERE id=?",(eid,)).fetchone()
    evidence=db.execute("SELECT destination_uri,expected_sha256 FROM execution_assembly_attempts WHERE execution_id=? AND state='succeeded' ORDER BY attempt_number DESC LIMIT 1",(eid,)).fetchone()
    if not row or row[0]!="succeeded" or not evidence or not evidence[1]:raise ValueError("Solo se permite limpiar fragmentos de un MP4 final verificado.")
    if db.execute("SELECT 1 FROM queue_items WHERE execution_id=? AND state IN ('active','queued')",(eid,)).fetchone():raise ValueError("La ejecución aún está en cola.")
    final=contained(cat.root,evidence[0])
    if not final.is_file() or digest(final)!=evidence[1]:raise ValueError("No coincide el MP4 final con su registro.")
    probe_duration(final,ffprobe)
    return collect_media(cat,{eid},comfy_output=comfy_output)[0]

def send_to_trash(paths):
    """Qt native recycle bin; never fall back to irreversible unlink."""
    from PySide6.QtCore import QFile
    done=[];failed=[]
    if not QFile.supportsMoveToTrash():raise ValueError("La Papelera de Windows no está disponible.")
    for p in paths:
        p=Path(p)
        if not p.is_file():continue
        q=QFile(str(p))
        if q.moveToTrash() and not p.exists():done.append(p)
        else:failed.append((p,q.errorString()))
    return done,failed

def trash_report(done,failed):
    msg=f"{len(done)} archivos enviados a la Papelera de Windows."
    if failed:msg+=f"\n{len(failed)} no se pudieron mover; quedaron intactos:\n"+"\n".join(str(p)+" — "+err for p,err in failed[:5])
    return msg

from PySide6.QtCore import Qt,QUrl,QProcess,QEvent,QTimer
from PySide6.QtGui import QDesktopServices,QPixmap,QShortcut,QKeySequence
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLineEdit,QComboBox,QTreeWidget,QTreeWidgetItem,QHeaderView,QLabel,QPushButton,QInputDialog,QMessageBox,QDoubleSpinBox,QSlider,QWidget,QApplication,QStackedWidget,QSizePolicy)
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput,QVideoSink

class FirstFrame(QLabel):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.frame=QPixmap()
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background: black; color: #ddd;")
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.reset("Seleccioná un video")

    def reset(self,text):
        self.frame=QPixmap()
        self.clear()
        self.setText(text)

    def set_frame(self,frame):
        self.frame=frame
        self._scale()

    def _scale(self):
        if not self.frame.isNull():
            self.setPixmap(self.frame.scaled(self.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self._scale()


class PlaybackFrame(FirstFrame):
    """Paint decoded frames in a regular QWidget, never a separate native window."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.reset("")
        self.sink=QVideoSink(self)
        self.sink.videoFrameChanged.connect(self.show_video_frame)

    def show_video_frame(self,frame):
        if not frame.isValid():return
        image=frame.toImage()
        if not image.isNull():
            self.set_frame(QPixmap.fromImage(image))


# Metadata is cached for unchanged files for the lifetime of the application.
VIDEO_METADATA_CACHE={}
NUMERIC_ROLE=int(Qt.UserRole)+1

class VideoRow(QTreeWidgetItem):
    def __lt__(self,other):
        tree=self.treeWidget()
        col=tree.sortColumn() if tree else 0
        if col in (4,5,6):
            a=self.data(col,NUMERIC_ROLE)
            b=other.data(col,NUMERIC_ROLE)
            return (-1 if a is None else a)<(-1 if b is None else b)
        return self.text(col).casefold()<other.text(col).casefold()


class LibraryDialog(QDialog):
    def __init__(self,parent,cat,ffmpeg="ffmpeg",ffprobe="ffprobe",comfy_output=None):
        super().__init__(parent);self.cat=cat;self.ffmpeg=ffmpeg;self.ffprobe=ffprobe
        self.comfy_output=comfy_output;self.current=None;self.loaded=None;self.preview_end=None
        self.setWindowTitle("Biblioteca de videos");self.resize(1400,780)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint,True)
        self.preview_process=None;self.fullscreen_mode=False;self.was_maximized=False
        self.metadata_process=None;self.metadata_active=None;self.metadata_pending={};self.metadata_items={};self.metadata_closed=False
        lay=QVBoxLayout(self);head=QHBoxLayout();lay.addLayout(head)
        self.search=QLineEdit();self.search.setPlaceholderText("Buscar por nombre, carpeta o estado");head.addWidget(self.search,2)
        self.category=QComboBox();head.addWidget(self.category)
        self.status=QLabel("");lay.addWidget(self.status)
        body=QHBoxLayout();lay.addLayout(body,1)
        self.table=QTreeWidget();self.table.setHeaderLabels(["Video","Carpeta","Estado","Fecha","Duración","Tamaño","Resolución"]);self.table.setRootIsDecorated(False)
        self.table.setSortingEnabled(True);body.addWidget(self.table,3)
        h=self.table.header();h.setStretchLastSection(False);h.setSectionResizeMode(0,QHeaderView.Stretch)
        for col,width in ((1,95),(2,108),(3,92),(4,76),(5,88),(6,100)):
            h.setSectionResizeMode(col,QHeaderView.Interactive);self.table.setColumnWidth(col,width)
        self.table.sortItems(3,Qt.DescendingOrder)
        preview=QVBoxLayout();body.addLayout(preview,2)
        self.preview_stack=QStackedWidget();self.preview_stack.setMinimumSize(340,240);preview.addWidget(self.preview_stack,1)
        self.first_frame=FirstFrame();self.preview_stack.addWidget(self.first_frame)
        self.video=PlaybackFrame();self.preview_stack.addWidget(self.video)
        self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.audio.setVolume(0.5)
        self.player.setAudioOutput(self.audio);self.player.setVideoSink(self.video.sink)
        self.first_frame.setToolTip("Doble clic para reproducir en pantalla completa")
        self.video.setToolTip("Doble clic: pantalla completa / volver. Esc: salir.")
        self.video.setFocusPolicy(Qt.StrongFocus)
        self.first_frame.installEventFilter(self)
        self.video.installEventFilter(self)
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(0,0);preview.addWidget(self.slider)
        self.player.positionChanged.connect(self.position);self.player.durationChanged.connect(self.duration)
        self.slider.sliderMoved.connect(lambda x:self.player.setPosition(x))
        self.player.errorOccurred.connect(lambda *_: self.status.setText("No se pudo reproducir el video en la vista previa. Podés abrirlo externamente."))
        controls=QHBoxLayout();preview.addLayout(controls)
        self.btn(controls,"Reproducir / Pausa",self.play)
        self.btn(controls,"Abrir externo",self.open_video)
        controls.addWidget(QLabel("Velocidad:"))
        self.speed=QComboBox()
        for value,label in ((0.25,"0,25×"),(0.5,"0,5×"),(0.75,"0,75×"),(1.0,"1×"),(1.25,"1,25×"),(1.5,"1,5×"),(2.0,"2×"),(3.0,"3×")):
            self.speed.addItem(label,value)
        self.speed.setCurrentIndex(3)
        self.speed.setToolTip("Velocidad de reproducción; no modifica el archivo")
        self.speed.currentIndexChanged.connect(self.change_speed)
        controls.addWidget(self.speed)
        self.time=QLabel("0.0 s");controls.addWidget(self.time)
        self.fullscreen_button=self.btn(controls,"Pantalla completa",self.toggle_fullscreen)
        self.fullscreen_button.setToolTip("Ampliar el video dentro de la biblioteca")
        self.escape_shortcut=QShortcut(QKeySequence("Esc"),self)
        self.escape_shortcut.activated.connect(self.exit_fullscreen);self.escape_shortcut.setEnabled(False)
        self.space_shortcut=QShortcut(QKeySequence("Space"),self)
        self.space_shortcut.activated.connect(lambda:self.guard(self.play));self.space_shortcut.setEnabled(False)
        trim=QHBoxLayout();preview.addLayout(trim)
        trim.addWidget(QLabel("Desde (s):"));self.start=QDoubleSpinBox();self.start.setDecimals(2);self.start.setRange(0,0);trim.addWidget(self.start)
        self.btn(trim,"Usar posición",lambda:self.start.setValue(self.player.position()/1000))
        trim.addWidget(QLabel("Hasta (s):"));self.end=QDoubleSpinBox();self.end.setDecimals(2);self.end.setRange(0,0);trim.addWidget(self.end)
        self.btn(trim,"Usar posición",lambda:self.end.setValue(self.player.position()/1000))
        tools=QHBoxLayout();preview.addLayout(tools)
        self.btn(tools,"Previsualizar recorte",self.preview_trim);self.btn(tools,"Guardar recorte como copia",self.save_trim)
        foot=QHBoxLayout();lay.addLayout(foot)
        self.btn(foot,"Renombrar / mover",self.organize)
        self.btn(foot,"Abrir carpeta",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.cat.folder))))
        self.btn(foot,"Actualizar",self.refresh)
        self.btn(foot,"Limpiar fragmentos",self.clean_fragments)
        self.btn(foot,"Retirar video",self.remove_video)
        self.btn(foot,"Cerrar",self.accept)
        self.fullscreen_hidden=[self.status,self.table]
        for section in (head,trim,tools,foot):
            self.fullscreen_hidden.extend(section.itemAt(i).widget() for i in range(section.count()) if section.itemAt(i).widget() is not None)
        self.search.textChanged.connect(self.fill)
        self.category.currentIndexChanged.connect(self.fill)
        self.table.itemSelectionChanged.connect(self.select)
        self.table.itemDoubleClicked.connect(lambda *_:self.play())
        self.refresh()
    def change_speed(self,*_):
        self.player.setPlaybackRate(float(self.speed.currentData()))

    def eventFilter(self,watched,event):
        if watched in (self.first_frame,self.video) and event.type()==QEvent.MouseButtonDblClick and event.button()==Qt.LeftButton:
            self.guard(self.toggle_fullscreen)
            return True
        return super().eventFilter(watched,event)

    def toggle_fullscreen(self):
        if self.fullscreen_mode:
            self.exit_fullscreen();return
        if self.current not in self.cat.entries:return
        if self.preview_stack.currentWidget() is self.first_frame:
            self.play()
        self.was_maximized=self.isMaximized()
        self.normal_rect=self.normalGeometry() if self.was_maximized else self.geometry()
        self.fullscreen_mode=True
        for widget in self.fullscreen_hidden:widget.hide()
        self.fullscreen_button.setText("Volver a biblioteca (Esc)")
        self.escape_shortcut.setEnabled(True);self.space_shortcut.setEnabled(True)
        self.showFullScreen()
        self.video.setFocus()

    def exit_fullscreen(self):
        if not self.fullscreen_mode:return
        self.fullscreen_mode=False
        self.escape_shortcut.setEnabled(False);self.space_shortcut.setEnabled(False)
        self.fullscreen_button.setText("Pantalla completa")
        for widget in self.fullscreen_hidden:widget.show()
        if self.was_maximized:self.showMaximized()
        else:
            self.showNormal()
            self.setGeometry(self.normal_rect)
        self.video.setFocus()

    def reject(self):
        if self.fullscreen_mode:self.exit_fullscreen()
        else:super().reject()

    def closeEvent(self,event):
        if self.fullscreen_mode:
            event.ignore();self.exit_fullscreen()
        else:super().closeEvent(event)

    def btn(self,layout,title,f):
        b=QPushButton(title);b.clicked.connect(lambda:self.guard(f));layout.addWidget(b);return b
    def guard(self,f):
        try:f()
        except Exception as exc:QMessageBox.warning(self,"Biblioteca",str(exc))
    def refresh(self):
        self.cat.sync()
        before=self.category.currentText()
        self.category.blockSignals(True);self.category.clear();self.category.addItem("Todas las carpetas")
        self.category.addItems(sorted({x["category"] for x in self.cat.entries.values()},key=str.casefold))
        i=self.category.findText(before)
        self.category.setCurrentIndex(max(0,i));self.category.blockSignals(False);self.fill()
    def fill(self,*_):
        key=self.current; term=self.search.text().casefold();category=self.category.currentText()
        self.table.blockSignals(True);self.table.setSortingEnabled(False);self.table.clear();self.metadata_items={};self.metadata_pending={}
        for k,r in self.cat.entries.items():
            path=self.cat.path(r)
            try:stat=path.stat() if path.is_file() else None
            except OSError:stat=None
            available=stat is not None
            state=r["status"] if available else "Archivo no disponible"
            if category!="Todas las carpetas" and category!=r["category"]:continue
            fields=[r["title"],r["category"],state,r.get("created","")[:10]]
            if term not in " ".join(fields).casefold():continue
            item=VideoRow(fields+["—","—","—"]);item.setData(0,Qt.UserRole,k)
            for col,value in enumerate(fields):item.setToolTip(col,value)
            for col in (4,5,6):item.setTextAlignment(col,Qt.AlignRight|Qt.AlignVCenter)
            if stat is not None:
                signature=(str(path),stat.st_size,stat.st_mtime_ns)
                item.setData(5,NUMERIC_ROLE,stat.st_size)
                item.setText(5,f"{stat.st_size/1000000:.2f}".replace(".",",")+" MB")
                item.setToolTip(5,f"{stat.st_size:,} bytes".replace(",","."))
                self.metadata_items.setdefault(signature,[]).append(item)
                if signature in VIDEO_METADATA_CACHE:
                    self.apply_metadata(item,VIDEO_METADATA_CACHE[signature])
                else:
                    item.setText(4,"…");item.setText(6,"…")
                    if signature!=self.metadata_active:self.metadata_pending[signature]=path
            self.table.addTopLevelItem(item)
            if k==key:self.table.setCurrentItem(item)
        self.table.setSortingEnabled(True);self.table.blockSignals(False)
        self.status.setText(f"{self.table.topLevelItemCount()} de {len(self.cat.entries)} videos. Seleccioná para ver la imagen inicial; doble clic para reproducir.")
        self.select()
        self.advance_metadata()

    def apply_metadata(self,item,value):
        duration,width,height=value
        if duration is None:
            item.setText(4,"—")
        else:
            item.setData(4,NUMERIC_ROLE,duration)
            item.setText(4,f"{duration:.1f}".replace(".",",")+" s")
            item.setToolTip(4,f"{duration:.3f} s")
        if width and height:
            item.setData(6,NUMERIC_ROLE,width*height)
            item.setText(6,f"{width} × {height}")
            item.setToolTip(6,f"{width} × {height} píxeles")
        else:item.setText(6,"—")

    def advance_metadata(self):
        if self.metadata_closed or self.metadata_process is not None or not self.metadata_pending:return
        signature=next(iter(self.metadata_pending))
        path=self.metadata_pending.pop(signature)
        proc=QProcess(self);self.metadata_process=proc;self.metadata_active=signature
        proc.setProgram(str(self.ffprobe))
        proc.setArguments(["-v","error","-select_streams","v:0","-show_entries","format=duration:stream=width,height","-of","json",str(path)])
        proc.finished.connect(lambda code,state:self.metadata_result(proc,signature,code==0 and state==QProcess.NormalExit))
        proc.errorOccurred.connect(lambda error:self.metadata_result(proc,signature,False) if error==QProcess.FailedToStart else None)
        timer=QTimer(proc);timer.setSingleShot(True);timer.timeout.connect(proc.kill);timer.start(7000)
        proc.start()

    def metadata_result(self,proc,signature,ok):
        if self.metadata_process is not proc:return
        self.metadata_process=None;self.metadata_active=None
        value=(None,None,None)
        if ok:
            try:
                data=json.loads(bytes(proc.readAllStandardOutput()))
                try:
                    duration=float(data.get("format",{}).get("duration"))
                    if not math.isfinite(duration) or duration<0:duration=None
                except (TypeError,ValueError):duration=None
                stream=next(iter(data.get("streams",[])),{})
                width=int(stream.get("width",0));height=int(stream.get("height",0))
                value=(duration,width if width>0 else None,height if height>0 else None)
            except (ValueError,TypeError,AttributeError):pass
        proc.deleteLater()
        if self.metadata_closed:return
        VIDEO_METADATA_CACHE[signature]=value
        for item in self.metadata_items.get(signature,[]):
            self.apply_metadata(item,value)
        QTimer.singleShot(0,self.advance_metadata)

    def select(self):
        i=self.table.currentItem();key=i.data(0,Qt.UserRole) if i else None
        if key==self.current and key is not None:return
        self.player.stop();self.player.setSource(QUrl());self.current=key;self.loaded=None;self.preview_end=None
        self.start.setRange(0,0);self.end.setRange(0,0);self.slider.setRange(0,0)
        self.time.setText("0.0 s")
        self.video.reset("")
        self.show_first_frame()

    def stop_first_frame(self):
        proc=self.preview_process
        self.preview_process=None
        if proc is not None:
            if proc.state()!=QProcess.NotRunning:
                proc.kill()

    def show_first_frame(self):
        self.stop_first_frame()
        self.preview_stack.setCurrentWidget(self.first_frame)
        if self.current not in self.cat.entries:
            self.first_frame.reset("Seleccioná un video");return
        path=self.cat.path(self.cat.entries[self.current])
        if not path.is_file():
            self.first_frame.reset("Archivo no disponible");return
        self.first_frame.reset("Cargando imagen inicial...")
        proc=QProcess(self);self.preview_process=proc
        proc.setProgram(str(self.ffmpeg))
        proc.setArguments(["-hide_banner","-loglevel","error","-nostdin","-i",str(path),
            "-map","0:v:0","-frames:v","1","-vf","scale=960:960:force_original_aspect_ratio=decrease",
            "-an","-f","image2pipe","-c:v","png","-threads","1","pipe:1"])
        proc.finished.connect(lambda code,state:self.first_frame_ready(proc,code,state))
        proc.errorOccurred.connect(lambda error:self.first_frame_error(proc,error))
        proc.start()

    def first_frame_error(self,proc,error):
        if error!=QProcess.FailedToStart:return
        if self.preview_process is proc:
            self.preview_process=None
            self.first_frame.reset("No se pudo cargar la imagen inicial")
        proc.deleteLater()

    def first_frame_ready(self,proc,code,state):
        if self.preview_process is proc:
            self.preview_process=None
            frame=QPixmap()
            if code==0 and state==QProcess.NormalExit and frame.loadFromData(proc.readAllStandardOutput(),"PNG"):
                self.first_frame.set_frame(frame)
            else:self.first_frame.reset("No se pudo cargar la imagen inicial")
        proc.deleteLater()

    def selected(self):
        if self.current not in self.cat.entries:raise ValueError("Elegí un video.")
        r=self.cat.entries[self.current]
        p=self.cat.path(r)
        if not p.is_file():raise ValueError("El archivo no está disponible.")
        return r,p
    def load_media(self):
        r,p=self.selected()
        if self.loaded==self.current:return
        d=probe_duration(p,self.ffprobe)
        self.start.setRange(0,d);self.end.setRange(0,d);self.start.setValue(0);self.end.setValue(d)
        self.loaded=self.current;self.player.setSource(QUrl.fromLocalFile(str(p)));self.change_speed()
    def play(self):
        self.load_media();self.preview_end=None
        if self.preview_stack.currentWidget() is self.first_frame and not self.first_frame.frame.isNull():
            self.video.set_frame(self.first_frame.frame)
        self.preview_stack.setCurrentWidget(self.video)
        if self.player.playbackState()==QMediaPlayer.PlayingState:self.player.pause()
        else:self.player.play()
    def open_video(self):
        _,p=self.selected();QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
    def duration(self,d):
        self.slider.setRange(0,max(0,d))
    def position(self,p):
        self.slider.setValue(p);self.time.setText(f"{p/1000:.2f} s")
        if self.preview_end is not None and p>=self.preview_end:
            self.preview_end=None;self.player.pause()
    def preview_trim(self):
        self.load_media()
        if self.end.value()<=self.start.value():raise ValueError("El final debe ser posterior al inicio.")
        self.preview_stack.setCurrentWidget(self.video);self.preview_end=int(self.end.value()*1000);self.player.setPosition(int(self.start.value()*1000));self.player.play()
    def save_trim(self):
        self.load_media();start=self.start.value();end=self.end.value()
        if start>=end:raise ValueError("El final debe ser posterior al inicio.")
        if QMessageBox.question(self,"Guardar copia recortada",f"Guardar desde {start:.2f} s hasta {end:.2f} s, sin cambiar el original?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        self.player.pause();QApplication.setOverrideCursor(Qt.WaitCursor)
        try:key=self.cat.trim(self.current,start,end,self.ffmpeg,self.ffprobe)
        finally:QApplication.restoreOverrideCursor()
        self.current=None;self.refresh()
        QMessageBox.information(self,"Recorte guardado","Se guardó una copia independiente. El MP4 original quedó intacto.")
    def organize(self):
        r,_=self.selected();title,ok=QInputDialog.getText(self,"Nombre del video","Nombre:",text=r["title"])
        if not ok:return
        categories=sorted({x["category"] for x in self.cat.entries.values()},key=str.casefold)
        category,ok=QInputDialog.getItem(self,"Carpeta","Elegí o escribí una carpeta. Usá / para subcarpetas:",categories,categories.index(r["category"]),True)
        if not ok:return
        self.player.stop();self.player.setSource(QUrl());self.loaded=None
        self.cat.reclassify(self.current,title,category);self.refresh()
    def remove_video(self):
        rec,p=self.selected();eid=rec.get("execution_id")
        if getattr(self.parent(),"dispatch_in_progress",False):raise ValueError("Esperá que termine la generación.")
        live=self.cat.db.execute("SELECT 1 FROM executions WHERE id=?",(eid,)).fetchone()
        if rec.get("kind")=="original" and live:
            raise ValueError("Este video tiene un proyecto vigente. Usá Eliminar proyecto para conservar la integridad del registro.")
        paths=[p]
        if rec.get("kind")=="original":
            UUID(eid)
            original=contained(self.cat.root,"assembled-"+eid+".mp4")
            if original.is_file():
                if not os.path.samefile(original,p):raise ValueError("El original no coincide con la biblioteca.")
                paths.append(original)
            for stage in (self.cat.root/".orquestador-assembly"/eid).glob("attempt-*.mp4"):
                if stage.is_file() and not stage.is_symlink() and os.path.samefile(stage,p):paths.append(stage)
        msg="¿Enviar este video y sus enlaces físicos verificados a la Papelera de Windows? No se borran otros videos ni fragmentos de procedencia incierta."
        if QMessageBox.question(self,"Retirar video",msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        self.player.stop();self.player.setSource(QUrl());self.loaded=None
        key=self.current;done,failed=send_to_trash(paths);self.cat.forget_missing([key]);self.current=None;self.refresh()
        QMessageBox.information(self,"Retirar video",trash_report(done,failed))
    def clean_fragments(self):
        r,_=self.selected()
        if getattr(self.parent(),"dispatch_in_progress",False):raise ValueError("Esperá que termine la generación.")
        if r.get("kind")!="original":raise ValueError("Seleccioná el MP4 original de un proyecto vigente.")
        eid=r.get("execution_id")
        paths=cleanup_verified(self.cat,eid,ffprobe=self.ffprobe,comfy_output=self.comfy_output)
        if not paths:QMessageBox.information(self,"Limpieza","No quedan fragmentos exclusivos para mover.");return
        size=sum(p.stat().st_size for p in paths)/1e6
        if QMessageBox.question(self,"Limpiar fragmentos",
            f"Se verificó el video final. Mover {len(paths)} archivos intermedios ({size:.1f} MB) a la Papelera de Windows?\nSe conserva el MP4 final, las imágenes originales y el proyecto. Los fragmentos ya no estarán disponibles para reensamblar.",
            QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        done,failed=send_to_trash(paths);QMessageBox.information(self,"Limpieza",trash_report(done,failed))
    def done(self,r):
        self.metadata_closed=True;self.metadata_pending.clear()
        if self.metadata_process is not None and self.metadata_process.state()!=QProcess.NotRunning:
            self.metadata_process.kill()
        self.exit_fullscreen();self.stop_first_frame();self.player.stop();self.player.setSource(QUrl());super().done(r)
