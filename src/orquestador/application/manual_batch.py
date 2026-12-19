"""Single-dispatch manual queue with durable FIFO, safe stop and explicit recovery."""

import json
import os
import threading

class ManualBatch:
    # Una sola instancia productiva posee el candado compartido de v12.
    # Coordinación adicional entre el hilo Qt y el único dispatcher.
    lock=threading.RLock()

    def __init__(self,path):
        self.path=path
        self.reload()

    def reload(self):
        with self.lock:
            self.rows=json.loads(self.path.read_text(encoding="utf8")) if self.path.exists() else []
            states=("Pendiente","Procesando","Completado","Revisar","Aislado por operador")
            if not isinstance(self.rows,list) or any(not isinstance(r,dict) or r.get("state") not in states or
                    not all(isinstance(r.get(k),str) for k in ("p","e","name","mark","note")) for r in self.rows):
                raise ValueError("Cola manual ilegible: no se despacha.")
            if len({r["e"] for r in self.rows})!=len(self.rows):raise ValueError("Cola manual con duplicados: no se despacha.")

    def persist(self):
        with self.lock:
            tmp=self.path.with_suffix(".next")
            with tmp.open("w",encoding="utf8") as stream:
                json.dump(self.rows,stream,ensure_ascii=False,indent=2)
                stream.flush();os.fsync(stream.fileno())
            os.replace(tmp,self.path)

    def add(self,p,e,name,mark):
        with self.lock:
            self.reload()
            if any(r["e"]==e for r in self.rows):raise ValueError("Este borrador ya está en el lote.")
            self.rows.append({"p":p,"e":e,"name":name,"mark":mark,"state":"Pendiente","note":""});self.persist()

    def manage(self,key,delta):
        with self.lock:
            self.reload()
            i=key if isinstance(key,int) else next((i for i,r in enumerate(self.rows) if r["e"]==key),-1)
            ix=[j for j,r in enumerate(self.rows) if r["state"]=="Pendiente"]
            if i not in ix:return False
            if delta is None:self.rows.pop(i)
            else:
                k=ix.index(i)+delta
                if not 0<=k<len(ix):return False
                j=ix[k];self.rows[i],self.rows[j]=self.rows[j],self.rows[i]
            self.persist();return True

    def isolate(self,key):
        with self.lock:
            self.reload()
            i=key if isinstance(key,int) else next((i for i,r in enumerate(self.rows) if r["e"]==key),-1)
            if i<0 or i>=len(self.rows) or self.rows[i]["state"] not in ("Procesando","Revisar"):return False
            self.rows[i]["state"]="Aislado por operador";self.persist();return True

    def run(self,work,stop):
        while True:
            with self.lock:
                self.reload()
                if any(r["state"] in ("Procesando","Revisar") for r in self.rows):
                    return False,"La cola requiere revisión; no se reenvía ningún trabajo."
                if stop():return True,"Cola detenida. Los demás trabajos quedan pendientes."
                r=next((r for r in self.rows if r["state"]=="Pendiente"),None)
                if r is None:return True,"No quedan trabajos pendientes."
                r.update(state="Procesando",note="");self.persist()
                job=dict(r)
            try:ok,msg=work(job)
            except Exception as exc:ok,msg=False,str(exc)
            with self.lock:
                self.reload()
                live=next((r for r in self.rows if r["e"]==job["e"] and r["state"]=="Procesando"),None)
                if live is None:return False,"No se pudo reconciliar el trabajo actual; no se envían otros."
                live.update(state="Completado" if ok else "Revisar",note=msg);self.persist()
            if not ok:return False,"Cola detenida: "+msg
