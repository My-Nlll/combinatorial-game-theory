"""Bulk C++ trace profiles and induced covers; integer masks remain exact."""
import ctypes as c
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from order import bits


class Native:
    def __init__(self, p):
        self.p = p
        self.folder = TemporaryDirectory(prefix="day4-traces-",ignore_cleanup_errors=True)
        ext = ".dll" if sys.platform=="win32" else ".so"
        file = Path(self.folder.name)/("traces"+ext)
        flags=["-static-libstdc++","-static-libgcc"] if sys.platform=="win32" else []
        subprocess.run(["g++","-O3","-march=native","-std=c++17","-shared","-fPIC",*flags,
                        str(Path(__file__).with_name("trace_native.cpp")),"-o",str(file)],check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.lib = c.CDLL(str(file))
        self.words = (p.n+63)//64
        self.width = self.words*8
        def pack(masks):
            return (c.c_uint64*(len(masks)*self.words)).from_buffer_copy(
                b"".join(m.to_bytes(self.width,"little") for m in masks))
        self.down,self.up,self.forced = map(pack,(p.down,p.up,p.forced))
        self.edges = (c.c_int*(p.n*16))()

    def profiles(self, pairs):
        n=len(pairs)
        for start in range(0,n,4096):
            chunk=pairs[start:start+4096]
            size=len(chunk)
            ids=(c.c_int*(2*size))(*(v for pair in chunk for v in pair))
            raw=(c.c_uint64*(size*self.words))()
            counts,removed,comparisons=((c.c_int*size)() for _ in range(3))
            self.lib.trace_profiles(self.p.n,size,self.down,self.up,self.forced,ids,raw,counts,removed,comparisons)
            data=bytes(raw)
            for i,(s,q) in enumerate(chunk):
                m=int.from_bytes(data[i*self.width:(i+1)*self.width],"little")
                yield s,q,m,removed[i],(counts[i],comparisons[i])

    def cover_edges(self,mask):
        vs=list(bits(mask))
        vertices=(c.c_int*len(vs))(*vs)
        m=(c.c_uint64*self.words).from_buffer_copy(mask.to_bytes(self.width,"little"))
        def fill():
            return self.lib.trace_covers(self.p.n,self.down,m,vertices,len(vs),self.edges,len(self.edges)//2)
        used=fill()
        if used>len(self.edges)//2:
            self.edges=(c.c_int*(used*2))()
            if fill()!=used:
                raise ArithmeticError("cover count")
        edges=self.edges[:2*used]
        return vs,list(zip(edges[::2],edges[1::2]))
