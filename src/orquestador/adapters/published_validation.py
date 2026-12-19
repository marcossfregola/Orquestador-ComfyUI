"""Bounded retry of Windows FFprobe interruption on the exact published final."""

import subprocess
import time
from pathlib import Path

from .assembly import AssemblyError, FFmpegAssemblyAdapter

def is_ffprobe_ctrl_exit(exc):
    cause=exc.__cause__
    return (isinstance(exc,AssemblyError) and str(exc).startswith("ffprobe failed:") and
            isinstance(cause,subprocess.CalledProcessError) and (cause.returncode & 0xffffffff)==0xc000013a)

class PublishedValidationAdapter(FFmpegAssemblyAdapter):
    def __init__(self,ffprobe,ffmpeg,target,cancelled,*,delays=(.15,.4)):
        super().__init__(ffprobe,ffmpeg)
        self.target=Path(target).resolve();self.cancelled=cancelled;self.delays=delays

    def inspect(self,path):
        if Path(path).resolve()!=self.target:return super().inspect(path)
        # Only a published final is eligible, never staging, concat, output or backend submission.
        for wait in (*self.delays,None):
            try:return super().inspect(path)
            except AssemblyError as exc:
                if not is_ffprobe_ctrl_exit(exc) or wait is None or self.cancelled():raise
                end=time.monotonic()+wait
                while time.monotonic()<end:
                    if self.cancelled():raise
                    time.sleep(min(.05,max(0,end-time.monotonic())))
                if self.cancelled():raise
