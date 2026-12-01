"""Input, trace and packed-worker regression checks without historical counts."""
from collections import Counter
from pathlib import Path
import subprocess
import tempfile

from native import Native
from order import Order, bits
from run import NO_WINDOW, compile_binaries, pack, count_batch


def main():
    p=Order()
    native=Native(p)
    pairs=[(s,q) for q in range(p.n) for s in bits(p.down[q]) if (s*13+q*7)%991==0]
    for s,q,mask,k,sig in native.profiles(pairs):
        assert (mask,k)==p.core(s,q)
        assert sig==(mask.bit_count(),sum((p.down[i]&mask).bit_count() for i in bits(mask)))
        if (s+q)%7==0:
            assert p.cover_edges(mask)==native.cover_edges(mask)
    def antichains(mask,join=0):
        yield join
        while mask:
            bit=mask&-mask
            mask^=bit
            v=bit.bit_length()-1
            yield from antichains(mask&~p.comp[v],join|p.coords[v])
    cases=0
    for q,scope in enumerate(p.down):
        if scope.bit_count()>27:
            continue
        masses=Counter(antichains(scope))
        masses[0]-=1
        for s in bits(scope):
            core,k=p.core(s,q)
            assert sum(1 for _ in antichains(core))+k==int(s==0)+sum(
                masses[p.coords[v]] for v in bits(scope&p.up[s]))
            cases+=1
    with tempfile.TemporaryDirectory() as folder:
        folder=Path(folder)
        planner,worker=compile_binaries(folder)
        for n in (0,1,13,47,82,111):
            # Test the pack ordering even for inputs larger than the artificial cutoff.
            m=p.core(n,n)[0]
            path=folder/"root.in"
            path.write_text(p.payload(m),encoding="ascii")
            masks=subprocess.check_output([str(planner),str(path),"frontier-pack","12"],creationflags=NO_WINDOW).splitlines()
            answers=count_batch(worker,path,0,list(enumerate(masks)))
            baseline=subprocess.check_output([str(planner),"--stream"],input="x "+p.payload(m),text=True,creationflags=NO_WINDOW)
            assert sum(int(x[2]) for x in answers)==int(baseline.split()[1])
    print(f"PASS external order, {len(pairs)} native profiles, {cases} exhaustive trace identities, packed C++ worker.")


if __name__=="__main__":
    main()
