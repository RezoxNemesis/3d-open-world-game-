"""Adds the GPU + system RAM level to OREZ Forge's engine.py (idempotent).
ggml's CUDA backend allocates with cudaMallocManaged when GGML_CUDA_ENABLE_UNIFIED_MEMORY=1,
so on Linux the model can grow past the card's VRAM and the overflow pages into system RAM."""
import sys
p = sys.argv[1]
s = open(p).read()
if "ram: bool" not in s:
    s = s.replace("""    max_tokens: int = 49152   # HR token budget; lower = less GPU memory at 1024/1536

    def key(self) -> str:
        return f"gpu{self.gpu}_tok{self.max_tokens}\"""", """    max_tokens: int = 49152   # HR token budget; lower = less GPU memory at 1024/1536
    ram: bool = False         # GPU + system RAM: unified memory, overflow beyond VRAM lives in RAM

    def key(self) -> str:
        return f"gpu{self.gpu}_tok{self.max_tokens}" + ("_ram" if self.ram else "")""")
    s = s.replace("""        self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(rt)""", """        if self.profile.ram and self.profile.gpu >= 0:
            env.insert("GGML_CUDA_ENABLE_UNIFIED_MEMORY", "1")
        self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(rt)""")
    s = s.replace("""        self._set_state("starting", "GPU" if self.profile.gpu >= 0 else "CPU mode")""",
                  """        self._set_state("starting", ("GPU + RAM" if self.profile.ram else "GPU") if self.profile.gpu >= 0 else "CPU mode")""")
    assert "GGML_CUDA_ENABLE_UNIFIED_MEMORY" in s and "ram: bool" in s and "_ram" in s
    open(p, "w").write(s)
print("engine ok")
