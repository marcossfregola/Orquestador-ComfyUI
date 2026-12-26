
from pathlib import Path
import datetime, json, os, sqlite3
from urllib.parse import urlsplit
from uuid import uuid4

def _utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def _write_json_atomic(path, data):
    tmp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    with tmp.open("wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def _params(ids):
    return ",".join("?" for _ in ids), tuple(ids)

def _refs(db, ids):
    if not ids:
        return []
    marks, args = _params(ids)
    return db.execute(f"SELECT a.id,a.external_job_ref,a.state FROM attempts a JOIN chunks c ON c.id=a.chunk_id WHERE c.execution_id IN ({marks}) AND a.state IN ('pending','running')", args).fetchall()

def _local_connection_refused(client,exc):
    """Only explicit TCP refusal at a literal loopback endpoint; never timeouts,
    remote endpoints, protocol errors or generic transport failures."""
    endpoint=urlsplit(getattr(client,"endpoint",""))
    if endpoint.hostname not in ("127.0.0.1","::1"):return False
    todo=[exc];seen=set()
    while todo:
        err=todo.pop()
        if err is None or id(err) in seen:continue
        seen.add(id(err))
        if isinstance(err,ConnectionRefusedError) or getattr(err,"winerror",None)==10061:
            return True
        if isinstance(err,BaseException):
            todo.extend([err.__cause__,getattr(err,"reason",None)])
    return False

def _verify_idle(client, refs, offline_confirm=None):
    # Exact backend references only. Never interrupt an unrelated GPU job.
    if not refs or client is None:
        return
    try:
        snap=client.queue()
    except Exception as exc:
        if not _local_connection_refused(client,exc):
            raise ValueError("No se pudo comprobar la cola de ComfyUI. No se modificó nada.") from exc
        if offline_confirm is None or not offline_confirm():
            raise ValueError("ComfyUI local no responde. La limpieza se canceló; no se modificó nada.") from exc
        # Recheck after operator confirmation in case the server came back.
        try:snap=client.queue()
        except Exception as retry:
            if _local_connection_refused(client,retry):return
            raise ValueError("Cambió el estado de ComfyUI; no se pudo confirmar una limpieza segura.") from retry
    if getattr(snap.state,"value",snap.state)=="unknown":
        raise ValueError("No se pudo comprobar la cola de ComfyUI. No se modificó nada.")
    running={str(getattr(x,"value",x)) for x in snap.running}
    pending={str(getattr(x,"value",x)) for x in snap.pending}
    target={str(ref) for _,ref,_ in refs if ref}
    if running & target:
        raise ValueError("ComfyUI sigue ejecutando un fragmento de este trabajo. Esperá a que finalice y repetí la limpieza. No se modificó nada.")
    if any(not ref and state=="running" for _,ref,state in refs) and running:
        raise ValueError("No se puede identificar el fragmento activo con certeza. No se modificó nada.")
    to_remove=sorted(pending & target)
    if to_remove:
        client.delete_pending(to_remove)
        snap=client.queue()
        if getattr(snap.state,"value",snap.state)=="unknown":
            raise ValueError("No se confirmó la retirada de ComfyUI. No se modificó la base.")
        live={str(getattr(x,"value",x)) for x in (*snap.running,*snap.pending)}
        if live & target:
            raise ValueError("Todavía hay trabajos asociados en ComfyUI. No se modificó la base.")

def maintenance(repo, batch, backup_root, *, project_id=None, client=None, offline_confirm=None):
    """Confirmed operator maintenance; caller must stop its dispatcher first.
    Keep physical artifacts. Backup SQLite and JSON before updating either.
    project_id=None empties both queues, preserving all projects and drafts.
    """
    db=repo.db
    if db.in_transaction:
        raise ValueError("Hay una transacción abierta. Volvé a intentar.")
    batch.reload()
    rows=list(batch.rows)
    old_bytes=batch.path.read_bytes() if batch.path.exists() else b"[]"
    if project_id is None:
        selected=rows
        qrows=db.execute("SELECT id,execution_id,state FROM queue_items").fetchall()
        scope={r["e"] for r in rows} | {e for _,e,_ in qrows}
        remain=[]
    else:
        project_id=str(project_id)
        if not db.execute("SELECT 1 FROM projects WHERE id=?",(project_id,)).fetchone():
            raise ValueError("El proyecto ya no existe.")
        scope={e for e, in db.execute("SELECT id FROM executions WHERE project_id=?",(project_id,))}
        selected=[r for r in rows if str(r["p"])==project_id]
        remain=[r for r in rows if str(r["p"])!=project_id]
        qrows=[r for r in db.execute("SELECT id,execution_id,state FROM queue_items") if r[1] in scope]
    scope=sorted(scope)
    qids=[r[0] for r in qrows]
    # Make a recoverable checkpoint, including manual abandon audit history.
    folder=Path(backup_root)/("limpieza-"+uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    dst=sqlite3.connect(str(folder/"orquestador.sqlite3"))
    try:
        db.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()!=("ok",):
            raise ValueError("No se verificó el respaldo.")
    finally:
        dst.close()
    (folder/"cola-manual-v12.json").write_bytes(old_bytes)
    _verify_idle(client,_refs(db,scope),offline_confirm)
    json_changed=False
    db.execute("BEGIN IMMEDIATE")
    try:
        if scope:
            marks,args=_params(scope)
            # No metadata cancellation of a live external job. Confirmed check
            # happens before transaction, with the dispatch worker quiescent.
            db.execute(f"UPDATE attempts SET state='cancelled' WHERE state IN ('pending','running') AND chunk_id IN (SELECT id FROM chunks WHERE execution_id IN ({marks}))",args)
            # Keep virgin pending drafts available; cancel nonvirgin/incomplete runs.
            impacted=[e for e in scope if (state:=db.execute("SELECT state FROM executions WHERE id=?",(e,)).fetchone()) and state[0]!="succeeded" and not repo._queue_execution_is_editable_virgin(e)]
            if impacted:
                im,ia=_params(impacted)
                db.execute(f"UPDATE chunks SET state='cancelled' WHERE execution_id IN ({im}) AND state IN ('pending','running','unknown')",ia)
                db.execute(f"UPDATE executions SET state='cancelled' WHERE id IN ({im}) AND state IN ('pending','running','unknown')",ia)
                db.execute(f"UPDATE execution_assembly_attempts SET state='failed',error='Cancelado por el operador durante limpieza de cola',updated_at=? WHERE execution_id IN ({im}) AND state IN ('pending','assembling')",(_utc(),*ia))
            for table in ("stop_after_chunk_requests","execution_chunk_admissions"):
                db.execute(f"DELETE FROM {table} WHERE execution_id IN ({marks})",args)
        if qids:
            qm,qa=_params(qids)
            db.execute(f"UPDATE queue_control SET paused=1,active_queue_item_id=NULL,revision=revision+1 WHERE active_queue_item_id IN ({qm})",qa)
            # Archive is in checkpoint; delete dependent metadata first.
            db.execute(f"DELETE FROM manual_abandon_audit WHERE queue_item_id IN ({qm})",qa)
            db.execute(f"DELETE FROM queue_items WHERE id IN ({qm})",qa)
        if project_id is None:
            db.execute("UPDATE queue_control SET paused=1,revision=revision+1 WHERE paused=0")
        elif scope:
            marks,args=_params(scope)
            # Keep all files; remove every FK-dependent record for this project.
            for table in ("manual_abandon_audit","execution_assembly_attempts","stop_after_chunk_requests","execution_chunk_admissions","execution_name_parts","transitions","artifacts","errors"):
                exists=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone()
                if exists:
                    db.execute(f"DELETE FROM {table} WHERE execution_id IN ({marks})",args)
            db.execute(f"DELETE FROM attempts WHERE chunk_id IN (SELECT id FROM chunks WHERE execution_id IN ({marks}))",args)
            db.execute(f"DELETE FROM chunks WHERE execution_id IN ({marks})",args)
            db.execute(f"DELETE FROM executions WHERE id IN ({marks})",args)
        if project_id is not None:
            if db.execute("DELETE FROM projects WHERE id=?",(project_id,)).rowcount!=1:
                raise ValueError("El proyecto cambió durante la eliminación.")
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("La integridad de la base no se pudo verificar.")
        if batch.path.exists() and batch.path.read_bytes()!=old_bytes:
            raise ValueError("La cola cambió durante la limpieza. Reintentá.")
        batch.rows=remain
        batch.persist()
        json_changed=True
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        if json_changed:
            _write_json_atomic(batch.path,old_bytes)
        batch.reload()
        raise
    return len(selected),len(qrows),folder
