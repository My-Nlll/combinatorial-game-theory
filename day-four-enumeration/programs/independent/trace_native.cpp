// Bulk operations on the input order. Each little-endian word is a set of 64 points.
#include <algorithm>
#include <cstdint>
#include <vector>
using Word = std::uint64_t;
#ifdef _WIN32
#define G4_EXPORT extern "C" __declspec(dllexport)
#else
#define G4_EXPORT extern "C"
#endif

G4_EXPORT void trace_profiles(int n, int count, const Word* down, const Word* up,
                              const Word* forced, const int* pairs, Word* masks,
                              int* sizes, int* removed, int* comparisons) {
    const int words=(n+63)/64;
    std::vector<Word> residual(words);
    for(int i=0;i<count;++i) {
        const int s=pairs[2*i], q=pairs[2*i+1];
        auto core=masks+std::size_t(i)*words;
        for(int w=0;w<words;++w) core[w]=residual[w]=down[q*words+w]&~forced[s*words+w];
        int size=0,k=0,pairs_below=0;
        for(int b=0;b<words;++b) for(Word value=residual[b];value;value&=value-1) {
            int v=64*b+__builtin_ctzll(value);
            const Word* d=down+v*words;
            const Word* u=up+v*words;
            Word incomparable=0;
            for(int w=0;w<words;++w) {
                incomparable |= residual[w]&~(d[w]|u[w]);
                pairs_below += __builtin_popcountll(d[w]&residual[w]);
            }
            ++size;
            if(!incomparable) {core[b]^=Word(1)<<(v%64);++k;}
        }
        sizes[i]=size-k;
        removed[i]=k;
        comparisons[i]=pairs_below-k*(size-k)-k*(k+1)/2;
    }
}

// Report cover edges on an induced subposet. IDs are in linear-extension order.
G4_EXPORT int trace_covers(int n,const Word* down,const Word* mask,
                          const int* vertices,int size,int* edges,int capacity) {
    const int words=(n+63)/64;
    std::vector<int> local(n);
    std::vector<Word> candidates(words);
    for(int i=0;i<size;++i) local[vertices[i]]=i;
    int used=0;
    for(int i=0;i<size;++i) {
        int v=vertices[i];
        for(int w=0;w<words;++w) candidates[w]=down[v*words+w]&mask[w];
        candidates[v/64]^=Word(1)<<(v%64);
        for(int w=v/64;w>=0;--w) while(candidates[w]) {
            int u=64*w+63-__builtin_clzll(candidates[w]);
            if(used<capacity) {edges[2*used]=local[u];edges[2*used+1]=i;}
            ++used;
            for(int j=0;j<=w;++j) candidates[j]&=~down[u*words+j];
        }
    }
    return used;
}
