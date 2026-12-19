"""Validate existing final video without re-rendering or starting the queue."""

import re

from .assembly import FinalizeExecutionUseCase
from ..domain.core import AssemblyAttempt, AssemblyState, Lifecycle

def is_durable_ctrl_failure(attempt):
    return (attempt.state is AssemblyState.FAILED and
        (attempt.error or "").startswith("published MP4 validation/finalization failed: ffprobe failed:") and
        re.search(r"returned non-zero exit status (?:3221225786|-1073741510)\.$",attempt.error) is not None)

def validate_existing_mp4(repo,adapter,p,e,before_commit):
    """Append a validation-only attempt through the native repository; never re-render."""
    finalizer=FinalizeExecutionUseCase(repo,adapter,repo.root)
    project,run=finalizer._load_exact(p,e)
    latest=run.latest_assembly_attempt()
    # Require unambiguous durable evidence, no scheduler claim nor live chunk.
    if latest is None or run.state not in (Lifecycle.RUNNING,Lifecycle.SUCCEEDED):
        raise ValueError("No hay un ensamblado recuperable en este proyecto.")
    if repo.has_live_queue_item(run.id) or any(
            c.state is not Lifecycle.SUCCEEDED or not c.attempts or
            any(a.state in (Lifecycle.PENDING,Lifecycle.RUNNING) for a in c.attempts) for c in run.chunks):
        raise ValueError("El trabajo aún tiene actividad o no completó todos los fragmentos.")
    if len(run.chunks)<2:raise ValueError("No corresponde a un ensamblado de varios fragmentos.")
    repair=run.state is Lifecycle.RUNNING
    if repair:
        if not is_durable_ctrl_failure(latest):raise ValueError("No es una interrupción recuperable de ffprobe sobre el MP4 publicado.")
        failed=latest
    else:
        if len(run.assembly_attempts)<2 or latest.state is not AssemblyState.SUCCEEDED:
            raise ValueError("No hay una validación de recuperación pendiente.")
        failed=run.assembly_attempts[-2]
        if not is_durable_ctrl_failure(failed):raise ValueError("No coincide con una recuperación registrada.")
    sources,_=finalizer._source_manifest(run,require_exact_transitions=True)
    if (latest.destination_uri!=finalizer._destination_uri(run) or failed.sources!=sources or latest.sources!=sources or
            failed.expected_sha256 is None or failed.probe_signature is None or
            latest.expected_sha256!=failed.expected_sha256 or latest.probe_signature!=failed.probe_signature):
        raise ValueError("No coincide el registro del MP4 ni su procedencia.")
    destination=finalizer._resolve(latest.destination_uri,must_exist=True)
    digest,sig=adapter.inspect(destination)
    if digest!=failed.expected_sha256 or tuple(sig)!=failed.probe_signature:
        raise ValueError("El MP4 no coincide en huella o firma. La cola permanece detenida.")
    def durable_identity(x):
        q=x.latest_assembly_attempt()
        return (x.state,q.number,q.state,q.expected_sha256,q.probe_signature,q.sources,q.error)
    if not repair:return
    number=latest.number+1
    staging_uri=finalizer._staging_uri(run,number)
    if finalizer._resolve(staging_uri).exists():raise ValueError("Ya existe un archivo inesperado para el intento de validación.")
    if not before_commit():raise ValueError("No se pudo respaldar la base y la cola antes de validar.")
    repo.db.execute("BEGIN IMMEDIATE")
    try:
        current_project,current=finalizer._load_exact(p,e)
        if durable_identity(current)!=durable_identity(run) or repo.has_live_queue_item(current.id):
            raise ValueError("El estado cambió; no se modifica el registro.")
        if finalizer._source_manifest(current,require_exact_transitions=True)[0]!=sources:
            raise ValueError("Cambió la procedencia de los fragmentos.")
        if finalizer._sha256(destination)!=digest:raise ValueError("Cambió el MP4 durante la validación.")
        entry=AssemblyAttempt(current.id,number,AssemblyState.PENDING,latest.destination_uri,staging_uri,sources)
        current.assembly_attempts.append(entry)
        repo.save(current_project,[current],_in_transaction=True)
        entry.transition(AssemblyState.ASSEMBLING)
        repo.save(current_project,[current],_in_transaction=True)
        entry.record_staged_output(digest,sig)
        repo.save(current_project,[current],_in_transaction=True)
        entry.transition(AssemblyState.SUCCEEDED)
        current.transition(Lifecycle.SUCCEEDED)
        repo.save(current_project,[current],_in_transaction=True)
        repo.db.execute("COMMIT")
    except BaseException:
        if repo.db.in_transaction:repo.db.execute("ROLLBACK")
        raise
