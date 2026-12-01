// Exact order-ideal counting on Hasse elimination bags using only feasible assignments.
// Build: g++ -O2 -std=c++17 compute/restart_exact/ideal_bag_dp.cpp -o ideal_bag_dp
#include <algorithm>
#include <array>
#include <bitset>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#ifdef __BMI2__
#include <immintrin.h>
#endif

using bits64 = std::uint64_t;
using Count = unsigned __int128;
static inline void add_count(Count& sum, Count term) {
#ifdef G4_CHECK_COUNTS
    if (__builtin_add_overflow(sum,term,&sum)) throw std::overflow_error("count addition overflow");
#else
    sum += term;
#endif
}
static inline void multiply_count(Count& product, Count factor) {
#ifdef G4_CHECK_COUNTS
    if (__builtin_mul_overflow(product,factor,&product)) throw std::overflow_error("count multiplication overflow");
#else
    product *= factor;
#endif
}
using Clock = std::chrono::steady_clock;
#ifndef G4_MAX_VERTICES
#define G4_MAX_VERTICES 1024
#endif
constexpr int MAX_VERTICES = G4_MAX_VERTICES;
using Mask = std::bitset<MAX_VERTICES>;
static int pop(bits64 x) { return __builtin_popcountll(x); }
static double elapsed(Clock::time_point start) { return std::chrono::duration<double>(Clock::now() - start).count(); }
static std::string decimal(Count x) {
    if (!x) return "0";
    std::string s;
    while (x) { s.push_back(char('0' + x % 10)); x /= 10; }
    std::reverse(s.begin(),s.end());
    return s;
}
static std::uint64_t bounded_add(std::uint64_t a, std::uint64_t b, std::uint64_t cap) {
    return a >= cap - std::min(b,cap) ? cap : a+b;
}
struct Poset {
    int q=0, n=0, offset=0;
    std::vector<bits64> code;
    std::vector<int> rank;
    std::vector<Mask> down,up,adj;
    explicit Poset(std::vector<bits64> sorted): n(sorted.size()),code(std::move(sorted)) {
        if(n>MAX_VERTICES) throw std::runtime_error("leaf exceeds word capacity");
        construct();
    }
    explicit Poset(std::istream& in) {
        int chain;
        if (!(in>>q>>n>>offset>>chain) || n<0 || n>MAX_VERTICES || chain<0 || chain>44)
            throw std::runtime_error("invalid input header");
        for(int i=0,j;i<chain;++i) if (!(in>>j)) throw std::runtime_error("missing chain coordinate");
        code.resize(n);
        for(auto& x:code) if(!(in>>x)) throw std::runtime_error("missing coordinate");
        std::sort(code.begin(),code.end(),[](auto a,auto b){return pop(a)==pop(b)?a<b:pop(a)<pop(b);});
        if(std::adjacent_find(code.begin(),code.end())!=code.end()) throw std::runtime_error("duplicate vertex");
        construct();
    }
    Poset(const Poset& root,const Mask& selected):q(root.q),n(selected.count()) {
        for(auto v=selected._Find_first();v<MAX_VERTICES;v=selected._Find_next(v)) code.push_back(root.code[v]);
        construct();
    }
    void construct() {
        rank.resize(n); down.resize(n);up.resize(n);adj.resize(n);
        for(int i=0;i<n;++i) {
            rank[i]=pop(code[i]);
            for(int j=0;j<=i;++j) if(!(code[j]&~code[i])) {down[i].set(j);up[j].set(i);}
            Mask lower=down[i];lower.reset(i);
            for(int j=i-1;j>=0 && lower.any();--j) if(lower[j]) {
                adj[i].set(j);adj[j].set(i);lower&=~down[j];
            }
        }
    }
    double chain_bound(const Mask& s) const {
        std::vector<int> top, length;
        for(auto i=s._Find_first();i<MAX_VERTICES;i=s._Find_next(i)) {
            int best=-1;
            for(int k=0;k<(int)top.size();++k)
                if(down[i][top[k]] && (best<0 || length[k]>length[best])) best=k;
            if(best>=0) {top[best]=i;++length[best];}
            else {top.push_back(i);length.push_back(1);}
        }
        double ans=0;
        for(int k:length) ans+=std::log2(k+1.);
        return ans;
    }
    // A rank antichain gives a rigorous a(S) >= 2^k cheaply.
    int rank_lower_log2(const Mask& s) const {
        int levels[65]={};int mx=0;
        for(auto v=s._Find_first();v<MAX_VERTICES;v=s._Find_next(v))
            mx=std::max(mx,++levels[rank[v]]);
        return mx;
    }
};
struct Elimination {
    std::vector<int> order;
    std::vector<Mask> bags;
    std::vector<std::vector<int>> kids;
    int maxbag=0;
    Elimination(const Poset& p,const std::string& kind,int shortlist) {
        auto g=p.adj;
        Mask alive;for(int i=0;i<p.n;++i) alive.set(i);
        while(alive.any()) {
            std::vector<std::pair<int,int>> cand;
            for(auto j=alive._Find_first();j<MAX_VERTICES;j=alive._Find_next(j))
                cand.emplace_back(g[j].count(),j);
            int take=std::min((int)cand.size(),kind=="degree"?1:shortlist);
            std::partial_sort(cand.begin(),cand.begin()+take,cand.end());
            int selected=cand.front().second; double best=std::numeric_limits<double>::infinity();
            for(int k=0;k<take;++k) {
                const auto [degree,v]=cand[k];
                Mask bag=g[v];bag.set(v);
                double score=degree;
                if(kind=="chain" || kind=="mixed") score=p.chain_bound(bag);
                if(kind=="fill" || kind=="mixed") {
                    int twice=0;
                    for(auto j=g[v]._Find_first();j<MAX_VERTICES;j=g[v]._Find_next(j))
                        twice+=(g[v]&~g[j]).count()-1;
                    score=kind=="fill"?double(twice):score+std::log2(1.+twice)*0.75;
                }
                if(score<best) {best=score;selected=v;}
            }
            int v=selected; auto neighbor=g[v]; auto bag=neighbor;bag.set(v);
            maxbag=std::max(maxbag,(int)bag.count());
            order.push_back(v);bags.push_back(bag);
            for(auto j=neighbor._Find_first();j<MAX_VERTICES;j=neighbor._Find_next(j)) {
                g[j]|=neighbor;g[j].reset(j);g[j].reset(v);
            }
            alive.reset(v);
        }
        kids.resize(p.n);
        std::vector<int> position(p.n);
        for(int i=0;i<p.n;++i) position[order[i]]=i;
        for(int i=0;i<p.n;++i) {
            int parent=p.n;
            for(auto j=bags[i]._Find_first();j<MAX_VERTICES;j=bags[i]._Find_next(j))
                if((int)j!=order[i]) parent=std::min(parent,position[j]);
            if(parent!=p.n) kids[parent].push_back(i);
        }
    }
};
class BagProfiler {
    const Poset& p;
    std::unordered_map<Mask,std::uint64_t> memo;
    std::uint64_t cap;
public:
    BagProfiler(const Poset& ps,std::uint64_t c):p(ps),cap(c) {memo.emplace(Mask{},1);}
    std::uint64_t size(const Mask& m) {
        auto found=memo.find(m);if(found!=memo.end()) return found->second;
        int v=-1;std::size_t best=0;
        for(auto j=m._Find_first();j<MAX_VERTICES;j=m._Find_next(j)) {
            auto score=std::min((m&p.down[j]).count(),(m&p.up[j]).count());
            if(score>best) {best=score;v=j;}
        }
        std::uint64_t value;
        if(best==1) {
            bool antichain=true;
            for(auto j=m._Find_first();j<MAX_VERTICES;j=m._Find_next(j))
                if((m&p.down[j]).count()>1) {antichain=false;break;}
            if(antichain) {
                auto width=m.count(); value=width>=63?cap:std::min<std::uint64_t>(cap,std::uint64_t(1)<<width);
                if(memo.size()<50000) memo.emplace(m,value); return value;
            }
        }
        auto left=size(m&~p.down[v]);
        value=left==cap?cap:bounded_add(left,size(m&~p.up[v]),cap);
        if(memo.size()<50000) memo.emplace(m,value);
        return value;
    }
    std::uint64_t estimate(const Mask& m) {
        int k=p.rank_lower_log2(m);
        if(k>=63 || (1ull<<k)>=cap) return cap;
        return size(m);
    }
};
template<unsigned Words> struct Key {
    std::array<bits64,Words> words{};
    bool operator==(const Key& b) const {return words==b.words;}
    bool operator[](unsigned x) const {return (words[x/64]>>(x%64))&1;}
    void set(unsigned x){words[x/64]|=1ull<<(x%64);}
    Key operator|(const Key& b) const {
        Key r;
        for(unsigned k=0;k<Words;++k) r.words[k]=words[k]|b.words[k];
        return r;
    }
};
template<unsigned Words> struct KeyHash {
    std::size_t operator()(const Key<Words>& a) const {
        std::size_t h=a.words[0]*0x9e3779b97f4a7c15ull;
        for(unsigned k=1;k<Words;++k) h=(h^(a.words[k]+(h>>21)))*0x9e3779b97f4a7c15ull;
        return h^(h>>29);
    }
};
template<unsigned W> class BucketSolver {
    using K=Key<W>;
    using Table=std::unordered_map<K,Count,KeyHash<W>>;
    struct Factor {
        Table dict;
        std::vector<Count> dense;
        std::vector<bits64> slots;
        std::size_t position(bits64 key) const {
            bits64 h=key;h^=h>>30;h*=0xbf58476d1ce4e5b9ull;h^=h>>27;h*=0x94d049bb133111ebull;h^=h>>31;
            std::size_t i=h&(slots.size()-1);
            while(slots[i] && slots[i]!=key+1) i=(i+1)&(slots.size()-1);
            return i;
        }
        Count& entry(const K& k) {
            if(dense.empty()) return dict[k];
            if(slots.empty()) return dense[k.words[0]];
            auto i=position(k.words[0]);slots[i]=k.words[0]+1;return dense[i];
        }
        Count get(const K& k) const {
            if(dense.empty()) return dict.at(k);
            return dense[slots.empty()?k.words[0]:position(k.words[0])];
        }
    };
    const Poset& p;const Elimination& e;
    const std::vector<std::uint64_t>& work;
    std::vector<Factor> tables;
    std::vector<std::vector<int>> columns;
    struct Projection {std::vector<int> bits;bits64 mask=0;};
    static K project(const K& a,const Projection& map) {
        K out;
#ifdef __BMI2__
        if constexpr(W==1) {out.words[0]=_pext_u64(a.words[0],map.mask);return out;}
#endif
        for(unsigned j=0;j<map.bits.size();++j) if(a[map.bits[j]]) out.set(j);
        return out;
    }
public:
    BucketSolver(const Poset& P,const Elimination& E,const std::vector<std::uint64_t>& ws):
        p(P),e(E),work(ws),tables(p.n),columns(p.n) {}
    Count run() {
        Count scalar=1;
        for(int i=0;i<p.n;++i) {
            const auto& B=e.bags[i]; const auto& kids=e.kids[i];auto v=e.order[i];
            std::vector<int> bag;std::vector<int> local(p.n,-1);
            for(auto j=B._Find_first();j<MAX_VERTICES;j=B._Find_next(j)) {
                local[j]=bag.size();bag.push_back(j);if((int)j!=v) columns[i].push_back(j);
            }
            auto make_projection=[&](const std::vector<int>& cols){
                Projection pr;
                for(auto j:cols) {
                    if(local[j]<0) throw std::logic_error("separator containment");
                    pr.bits.push_back(local[j]);
                    if constexpr(W==1) pr.mask|=bits64(1)<<local[j];
                }
                return pr;
            };
            auto output=make_projection(columns[i]);
            std::vector<Projection> projections;
            for(int child:kids) projections.push_back(make_projection(columns[child]));
            std::vector<K> principal(bag.size());
            std::vector<Mask> incomparable(bag.size());Mask all;
            for(unsigned j=0;j<bag.size();++j) {
                all.set(j);
                for(unsigned k=0;k<bag.size();++k) {
                    if(p.down[bag[j]][bag[k]]) principal[j].set(k);
                    if(!p.down[bag[j]][bag[k]]&&!p.up[bag[j]][bag[k]]) incomparable[j].set(k);
                }
            }
            // Enumerate each antichain once by its increasing sequence; its
            // union of principal ideals is exactly one feasible bag assignment.
            auto& dst=tables[i];std::uint64_t visited=0;
            if constexpr(W==1) {
                int sz=columns[i].size();
                if(sz<24 && (bits64(1)<<sz)<=std::max<std::uint64_t>(32,work[i]*2))
                    dst.dense.resize(bits64(1)<<sz);
                else {
                    std::size_t capacity=1;
                    while(capacity<2*work[i]) capacity*=2;
                    dst.dense.resize(capacity);dst.slots.resize(capacity);
                }
            }
            auto record=[&](const K& ideal) {
                ++visited;Count product=1;
                for(unsigned k=0;k<kids.size();++k)
                    multiply_count(product,tables[kids[k]].get(project(ideal,projections[k])));
                add_count(dst.entry(project(ideal,output)),product);
            };
            auto enumerate=[&](auto&& self,Mask allowed,const K& ideal)->void {
                record(ideal);
                while(allowed.any()) {
                    auto j=allowed._Find_first();allowed.reset(j);
                    self(self,allowed&incomparable[j],ideal|principal[j]);
                }
            };
            if constexpr(W==1) {
                std::vector<bits64> links;for(const auto& a:incomparable) links.push_back(a.to_ullong());
                auto fast=[&](auto&& self,bits64 allowed,bits64 ideal)->void {
                    K k;k.words[0]=ideal;record(k);
                    while(allowed) {
                        int v=__builtin_ctzll(allowed);allowed&=allowed-1;
                        self(self,allowed&links[v],ideal|principal[v].words[0]);
                    }
                };
                fast(fast,all.to_ullong(),0);
            } else enumerate(enumerate,all,K{});
            if(visited!=work[i]) throw std::logic_error("bag profile mismatch");
            for(auto child:kids) tables[child]=Factor{};
            if(columns[i].empty()) {multiply_count(scalar,dst.get(K{}));dst=Factor{};}
        }
        return scalar;
    }
};
struct TreeStats {
    std::uint64_t calls=0, splits=0, leaf=0, components=0, cache_hits=0, total_rows=0, max_rows=0;
    std::size_t max_done=0;
    double slowleaf=0, dp_seconds=0;
};
struct StopTree {};
class Hybrid {
    const Poset& root;
    Clock::time_point started=Clock::now();
    double budget;
    std::uint64_t cap,totalcap;
    std::string ordering;
    int shortlist;
    std::unordered_map<Mask,Count> done;
    Mask rootmask;
    std::vector<Mask> pieces(const Mask& s,bool comparable) const {
        Mask unseen=s;std::vector<Mask> result;
        while(unseen.any()) {
            Mask todo,component;
            todo.set(unseen._Find_first());unseen&=~todo;
            while(todo.any()) {
                auto v=todo._Find_first();todo.reset(v);component.set(v);
                auto adj=root.down[v]|root.up[v];
                Mask add=unseen&(comparable?adj:~adj);
                unseen&=~add;todo|=add;
            }
            result.push_back(component);
        }
        return result;
    }
    std::vector<Mask> chain_parts(const Mask& s,const Mask& hard) const {
        std::vector<int> vs;
        for(auto v=s._Find_first();v<MAX_VERTICES;v=s._Find_next(v)) vs.push_back(v);
        unsigned weight=hard.any()?std::max(1u,(unsigned)(vs.size()/hard.count())):0;
        int n=vs.size();
        std::vector<int> D(n),U(n),prev(n,-1);
        double scale=16.*(1.+(hard.any()?1.:0.));
        std::vector<double> discount((1+weight)*n+1);
        for(unsigned k=0;k<discount.size();++k) discount[k]=std::exp2(-double(k)/scale);
        for(int i=0;i<n;++i) {
            D[i]=(root.down[vs[i]]&s).count()+weight*(root.down[vs[i]]&hard).count();
            U[i]=(root.up[vs[i]]&s).count()+weight*(root.up[vs[i]]&hard).count();
        }
        std::vector<double> dp(n);
        double finish=std::numeric_limits<double>::infinity();int end=-1;
        for(int i=0;i<n;++i) {
            dp[i]=discount[U[i]];
            for(int j=0;j<i;++j) if(root.down[vs[i]][vs[j]]) {
                auto val=dp[j]+discount[D[j]+U[i]];
                if(val<dp[i]) {dp[i]=val;prev[i]=j;}
            }
            auto val=dp[i]+discount[D[i]];
            if(val<finish) {finish=val;end=i;}
        }
        std::vector<int> c;
        for(int i=end;i!=-1;i=prev[i]) c.push_back(vs[i]);
        std::reverse(c.begin(),c.end());
        std::vector<Mask> out;int p=-1;
        for(int v:c) {
            Mask t=s&~root.up[v];if(p!=-1)t&=~root.down[p];
            out.push_back(t);p=v;
        }
        out.push_back(s&~root.down[p]);
#ifdef G4_AUDIT_CHAINS
        // Check the emitted residuals against the chain-prefix definition,
        // using scalar coordinate inclusion independently of the order masks.
        if (c.empty() || out.size() != c.size() + 1)
            throw std::logic_error("empty chain or wrong number of prefixes");
        for (size_t i = 1; i < c.size(); ++i) {
            const auto lo = root.code[c[i-1]], hi = root.code[c[i]];
            if (lo == hi || (lo & hi) != lo)
                throw std::logic_error("prefix pivots do not form a strict chain");
        }
        for (size_t j = 0; j <= c.size(); ++j) {
            Mask expected;
            for (int v : vs) {
                const auto x = root.code[v];
                const bool in = j && (x & root.code[c[j-1]]) == x;
                const bool excluded = j < c.size() && (x & root.code[c[j]]) == root.code[c[j]];
                if (in && excluded) throw std::logic_error("inconsistent prefix");
                if (!in && !excluded) expected.set(v);
            }
            if (expected != out[j]) throw std::logic_error("incorrect induced residual");
        }
#endif
        std::sort(out.begin(),out.end(),[](const Mask& a,const Mask& b){return a.count()>b.count();});
        return out;
    }
    bool leaf(const Mask& s,Count& value,Mask& hard) {
        auto t=Clock::now();Poset p(root,s);
        Elimination e(p,ordering,shortlist);
        std::vector<int> ids(p.n);std::iota(ids.begin(),ids.end(),0);
        std::sort(ids.begin(),ids.end(),[&](int i,int j){return e.bags[i].count()>e.bags[j].count();});
        std::vector<int> to_root;
        for(auto j=s._Find_first();j<MAX_VERTICES;j=s._Find_next(j)) to_root.push_back(j);
        BagProfiler prof(p,cap+1);std::uint64_t total=0;std::vector<std::uint64_t> counts(p.n);
        int worst=ids.front();std::uint64_t worstRows=0;
        for(int i:ids) {
            auto size=prof.estimate(e.bags[i]);
            counts[i]=size;total+=size;
            if(size>worstRows){worstRows=size;worst=i;}
            if(size>cap || total>totalcap) {
                for(auto v=e.bags[worst]._Find_first();v<MAX_VERTICES;v=e.bags[worst]._Find_next(v))
                    hard.set(to_root[v]);
                return false;
            }
        }
        if(e.maxbag<=64)value=BucketSolver<1>(p,e,counts).run();
        else if(e.maxbag<=128)value=BucketSolver<2>(p,e,counts).run();
        else if(e.maxbag<=256)value=BucketSolver<4>(p,e,counts).run();
        else return false;
        ++stat.leaf;stat.total_rows+=total;stat.max_rows=std::max(stat.max_rows,total);
        stat.max_done=std::max(stat.max_done,s.count());
        auto spent=elapsed(t);stat.dp_seconds+=spent;stat.slowleaf=std::max(stat.slowleaf,spent);
        return true;
    }
public:
    TreeStats stat;
    Hybrid(const Poset& r,double t,std::uint64_t c,std::uint64_t tc,std::string ord,int shortlist):
        root(r),budget(t),cap(c),totalcap(tc),ordering(std::move(ord)),shortlist(shortlist) {
        for(int i=0;i<r.n;++i) rootmask.set(i);
    }
    Count recurse(const Mask& s) {
        if(elapsed(started)>budget) throw StopTree{};
        if(s.none()) return 1;
        if(s.count()==1) return 2;
        ++stat.calls;auto hit=done.find(s);
        if(hit!=done.end()) {++stat.cache_hits;return hit->second;}
        auto ps=pieces(s,true);Count val=0;
        if(ps.size()>1) {val=1;++stat.components;for(const auto& a:ps)multiply_count(val,recurse(a));}
        else {
            ps=pieces(s,false);
            if(ps.size()>1) {val=1;++stat.components;for(const auto& a:ps)add_count(val,recurse(a)-1);}
            else {
                Mask hard;
                if(s.count()>400 || !leaf(s,val,hard)) {
                    ++stat.splits;
                    for(const auto& a:chain_parts(s,hard)) add_count(val,recurse(a));
                }
            }
        }
        if(done.size()<100000)done.emplace(s,val);
        return val;
    }
    Count run() {return recurse(rootmask);}
    template<class Callback> std::uint64_t stream_frontier(int cutoff,bool peel,Callback consume) const {
        std::vector<Mask> todo{rootmask};std::uint64_t visits=0;
        if(peel) {
            // Count from the empty anchor, then restore every deleted vertex.
            // An antichain containing v corresponds to an antichain among
            // v's surviving incomparable vertices. The empty anchor counts 1.
            todo.clear();todo.emplace_back();
            Mask current=rootmask;
            while(current.any()) {
                int chosen=-1;unsigned low=MAX_VERTICES+1;Mask neighborhood;
                for(auto v=current._Find_first();v<MAX_VERTICES;v=current._Find_next(v)) {
                    auto adj=current&~(root.down[v]|root.up[v]);
                    if(adj.count()<low) {chosen=v;low=adj.count();neighborhood=adj;}
                }
                todo.push_back(neighborhood);current.reset(chosen);
            }
        }
        while(!todo.empty()) {
            Mask s=todo.back();todo.pop_back();
            if((int)s.count()<=cutoff) {consume(s);continue;}
            ++visits;
            auto children=chain_parts(s,Mask{});
            todo.insert(todo.end(),children.begin(),children.end());
        }
        return visits;
    }
    void frontier(int cutoff,std::vector<int> sample,bool peel) const {
        std::unordered_map<Mask,std::uint64_t> leaves;
        std::uint64_t occurrences=0;
        auto visits=stream_frontier(cutoff,peel,[&](const Mask& s){++leaves[s];++occurrences;});
        if(!sample.empty()) {
            if(sample[0]==-2) {sample.resize(leaves.size());std::iota(sample.begin(),sample.end(),0);}
            std::vector<const Mask*> sorted;
            for(const auto& kv:leaves) sorted.push_back(&kv.first);
            std::sort(sorted.begin(),sorted.end(),[](auto a,auto b){
                for(int i=MAX_VERTICES-1;i>=0;--i) if((*a)[i]!=(*b)[i]) return (*a)[i]<(*b)[i];
                return false;
            });
            for(int id:sample) {
                if(id<0 || (unsigned)id>=sorted.size()) throw std::runtime_error("sample index out of range");
                const auto& chosen=*sorted[id];
                if(sample.size()>1) std::cout<<"TASK "<<id<<" "<<leaves.at(chosen)<<"\n";
                std::cout<<root.q<<" "<<chosen.count()<<" 0 0\n";
                for(auto j=chosen._Find_first();j<MAX_VERTICES;j=chosen._Find_next(j)) std::cout<<root.code[j]<<"\n";
            }
        } else {
            std::cout<<"q "<<root.q<<" cutoff "<<cutoff<<" internal_visits "<<visits
                     <<" leaf_occurrences "<<occurrences<<" distinct_leaves "<<leaves.size()
                     <<" elapsed_s "<<elapsed(started)<<"\n";
        }
    }
};
static void global_frontier(std::istream& in,int cutoff) {
    constexpr int globalN=1474;
    using Global=std::bitset<globalN>;
    int n,queries;
    if(!(in>>n>>queries)||n!=globalN) throw std::runtime_error("global catalogue header");
    std::unordered_map<bits64,std::array<int,4>> ids;
    for(int i=0;i<n;++i) {
        bits64 x;std::array<int,4> perm;
        if(!(in>>x>>perm[0]>>perm[1]>>perm[2]>>perm[3])) throw std::runtime_error("global permutations");
        ids[x]=perm;
    }
    struct Aggregate {__int128 weight=0;unsigned occurrences=0;};
    std::unordered_set<Global> literal;
    std::unordered_map<Global,Aggregate> orbit;
    std::uint64_t total=0;auto started=Clock::now();
    auto earlier=[](const Global& a,const Global& b){
        for(int j=globalN-1;j>=0;--j) if(a[j]!=b[j])return a[j]<b[j];
        return false;
    };
    for(int k=0;k<queries;++k) {
        long long coeff;if(!(in>>coeff)) throw std::runtime_error("catalogue coefficient");
        Poset p(in);std::vector<std::array<int,4>> relabel;
        for(auto x:p.code) relabel.push_back(ids.at(x));
        Hybrid h(p,0.,0,0,"fill",1);
        h.stream_frontier(cutoff,false,[&](const Mask& s){
            std::array<Global,4> out{};
            for(auto v=s._Find_first();v<MAX_VERTICES;v=s._Find_next(v))
                for(int j=0;j<4;++j) out[j].set(relabel[v][j]);
            literal.insert(out[0]);++total;
            int best=0;auto besthash=std::hash<Global>{}(out[0]);
            for(int i=1;i<4;++i) {
                auto hash=std::hash<Global>{}(out[i]);
                if(hash<besthash || (hash==besthash&&earlier(out[i],out[best]))) {best=i;besthash=hash;}
            }
            auto& agg=orbit[out[best]];agg.weight+=coeff;++agg.occurrences;
        });
    }
    std::size_t zero=0;unsigned peak=0;
    for(const auto& kv:orbit) {zero+=kv.second.weight==0;peak=std::max(peak,kv.second.occurrences);}
    std::cout<<"occurrences "<<total<<" literal "<<literal.size()<<" orbit "<<orbit.size()
             <<" signed_zero "<<zero<<" active "<<orbit.size()-zero<<" max_multiplicity "<<peak
             <<" elapsed_s "<<elapsed(started)<<"\n";
}
// The clean run streams leaf inputs to persistent worker processes. Only
// completed counts are emitted, with the caller's task ID on every line.
static void count_stream() {
    std::string task;
    while (std::cin >> task) {
        Poset p(std::cin);
        Hybrid solver(p,std::numeric_limits<double>::infinity(),100000,1400000,"fill",12);
        Count answer=solver.run();
        std::cout << task << " " << decimal(answer) << " " << solver.stat.total_rows << '\n';
    }
    if (!std::cin.eof()) throw std::runtime_error("invalid task stream");
}

static void batch_leaves(std::istream& input) {
    int root_id, n, offset, chain;
    if(!(input>>root_id>>n>>offset>>chain) || n<0 || n>1474 || chain!=0)
        throw std::runtime_error("invalid root coordinate file");
    std::vector<bits64> coordinates(n);
    for(auto& x:coordinates) if(!(input>>x)) throw std::runtime_error("short root");
    std::sort(coordinates.begin(),coordinates.end(),[](auto a,auto b){
        return pop(a)==pop(b)?a<b:pop(a)<pop(b);
    });
    std::string hex; unsigned long long id;
    while(std::cin>>id) {
        if(!(std::cin>>hex) || hex.size()!=std::size_t((n+3)/4) + (n==0))
            throw std::runtime_error("invalid leaf mask length");
        std::vector<bits64> selected;
        for(std::size_t i=0;i<hex.size();++i) {
            char c=hex[i];
            int nibble=c>='0'&&c<='9'?c-'0':c>='a'&&c<='f'?c-'a'+10:-1;
            if(nibble<0) throw std::runtime_error("invalid leaf mask");
            for(int b=0;b<4;++b) if(nibble&(1<<b))
                selected.push_back(coordinates.at(4*i+b));
        }
        Poset leaf(std::move(selected));
        Hybrid solver(leaf,std::numeric_limits<double>::infinity(),100000,1400000,"fill",12);
        auto value=solver.run();
        std::cout<<id<<" "<<decimal(value)<<" "<<solver.stat.total_rows<<'\n';
    }
    if(!std::cin.eof()) throw std::runtime_error("invalid leaf ID");
}

int main(int argc,char**argv) {
    if(argc<2 || argc>8) {std::cerr<<"usage: ideal_bag_dp INPUT [row_cap [order [mode [total_cap [shortlist [seconds]]]]]]\n";return 2;}
    try {
        if(std::string(argv[1])=="--stream") {count_stream();return 0;}
        std::ifstream f(argv[1]);
        if(argc==3 && std::string(argv[2])=="batch-leaves") {batch_leaves(f);return 0;}
        if(argc>=4 && std::string(argv[2])=="global-frontier") {
            int cutoff=std::stoi(argv[3]);if(cutoff<1) throw std::runtime_error("invalid frontier cutoff");
            global_frontier(f,cutoff);return 0;
        }
        Poset p(f);
        if(argc==4 && std::string(argv[2])=="frontier-pack") {
            const int cutoff=std::stoi(argv[3]);
            if(cutoff<1) throw std::runtime_error("invalid frontier cutoff");
            Hybrid solver(p,0.,0,0,"fill",1);
            solver.stream_frontier(cutoff,false,[&](const Mask& s){
                std::string hex(std::max(1,(p.n+3)/4),'0');
                for(int i=0;i<p.n;i+=4) {
                    unsigned nibble=0;
                    for(int b=0;b<4 && i+b<p.n;++b) if(s[i+b]) nibble|=1u<<b;
                    hex[i/4]="0123456789abcdef"[nibble];
                }
                std::cout<<hex<<'\n';
            });
            return 0;
        }
        if(argc>=4 && (std::string(argv[2])=="frontier" || std::string(argv[2])=="peel-frontier")) {
            int cutoff=std::stoi(argv[3]);if(cutoff<1) throw std::runtime_error("invalid frontier cutoff");
            std::vector<int> sample;
            if(argc>4) {
                if(std::string(argv[4])=="all") sample.push_back(-2);
                else {
                    std::istringstream input(argv[4]);std::string id;
                    while(std::getline(input,id,',')) sample.push_back(std::stoi(id));
                }
            }
            Hybrid solver(p,0.,0,0,"fill",1);solver.frontier(cutoff,sample,std::string(argv[2])=="peel-frontier");
            return 0;
        }
        auto cap=argc>2?std::stoull(argv[2]):250000;
        std::string order=argc>3?argv[3]:"mixed",mode=argc>4?argv[4]:"count";
        auto totalcap=argc>5?std::stoull(argv[5]):10000000;
        int shortlist=argc>6?std::stoi(argv[6]):12;
        auto started=Clock::now();
        if(mode=="hybrid") {
            Hybrid solver(p,argc>7?std::stod(argv[7]):30.,cap,totalcap,order,shortlist);
            std::cout<<"q "<<p.q<<" vertices "<<p.n;
            try { auto value=solver.run();std::cout<<" complete a_H "<<decimal(value)<<" a_T "<<decimal(value-p.offset); }
            catch(StopTree) { std::cout<<" timeout"; }
            const auto& s=solver.stat;
            std::cout<<" calls "<<s.calls<<" splits "<<s.splits<<" dp_leaves "<<s.leaf<<" component_nodes "<<s.components
                     <<" cache_hits "<<s.cache_hits<<" rows "<<s.total_rows<<" max_leaf_rows "<<s.max_rows
                     <<" max_leaf_vertices "<<s.max_done<<" slowest_leaf_s "<<s.slowleaf
                     <<" solving_leaves_s "<<s.dp_seconds<<" elapsed_s "<<elapsed(started)<<"\n";
            return 0;
        }
        Elimination e(p,order,shortlist);
        double decomp=elapsed(started);
        BagProfiler profiler(p,cap+1);
        std::vector<std::uint64_t> work;
        std::uint64_t total=0,largest=0,active=0,peaklive=0;int censored=0;
        std::vector<std::uint64_t> sizes(p.n);
        for(int i=0;i<p.n;++i) {
            auto w=profiler.estimate(e.bags[i]);work.push_back(w);
            largest=std::max(largest,w);total+=w;if(w>cap)++censored;
            Mask sep=e.bags[i];sep.reset(e.order[i]);sizes[i]=profiler.estimate(sep);
            active+=sizes[i];peaklive=std::max(peaklive,active);
            for(int j:e.kids[i]) active-=sizes[j];
            if(sep.none())active-=sizes[i];
        }
        auto prof=elapsed(started)-decomp;
        std::cout<<"q "<<p.q<<" vertices "<<p.n<<" bag "<<e.maxbag<<" censored "<<censored
                 <<" max_rows "<<largest<<" total_rows "<<total<<" peak_entries "<<peaklive
                 <<" decomposition_s "<<decomp<<" profile_s "<<prof;
        if(mode=="count" && censored==0 && total<=totalcap) {
            Count h;
            if(e.maxbag<=64) h=BucketSolver<1>(p,e,work).run();
            else if(e.maxbag<=128) h=BucketSolver<2>(p,e,work).run();
            else if(e.maxbag<=256) h=BucketSolver<4>(p,e,work).run();
            else throw std::runtime_error("bag encoding exceeds 256 vertices");
            std::cout<<" complete a_H "<<decimal(h)<<" a_T "<<decimal(h-p.offset);
        } else std::cout<<" "<<(mode=="count"?"cutoff":"profile");
        std::cout<<" elapsed_s "<<elapsed(started)<<"\n";
    } catch(const std::exception& err) {std::cerr<<err.what()<<"\n";return 2;}
    return 0;
}
