#include <cstdio>
#include <vector>
#include <cstdint>
#include <algorithm>
#include <limits>
#include <chrono>
#include <numeric>
#include <cmath>
#include <cstdlib>
#include <stdexcept>
using namespace std;
using U=unsigned __int128;
using L=uint64_t;
struct Step {U here,force;vector<pair<U,U>> entered;};
struct Node {U key=0,val=0;};
static L mix(L x){x^=x>>30;x*=0xbf58476d1ce4e5b9ULL;x^=x>>27;x*=0x94d049bb133111ebULL;return x^(x>>31);}
struct Table {
 vector<Node> arr; vector<int> idx;
 Table(int n):arr(n){}
 void add(U key,U val){
  size_t i=mix(L(key)^mix(L(key>>64)))&(arr.size()-1);
  while(arr[i].val && arr[i].key!=key)i=(i+1)&(arr.size()-1);
  if(!arr[i].val){arr[i].key=key;idx.push_back(i);}
  arr[i].val+=val;
 }
 void clear(){for(int k:idx)arr[k].val=0;idx.clear();}
};
struct Plan { vector<Step> st; int maxsize=10000;double score=1e100;};
Plan plan(int n,vector<vector<int>>& adj,vector<int>ord,const vector<L>& ids,bool rev,bool canonical){
 vector<int> slot(n,-1), free;for(int i=127;i>=0;i--)free.push_back(i);
 int width=0; double score=0;Plan p;vector<int> frontier;
 for(auto v:ord){
  U here=0,force=0;vector<int> entered;
  if(slot[v]>=0){here=U(1)<<slot[v];free.push_back(slot[v]);slot[v]=-1;if(canonical)frontier.erase(find(frontier.begin(),frontier.end(),v));}
  for(auto w:adj[v]){if(slot[w]<0){
     if(free.empty())return p;
     slot[w]=free.back();free.pop_back();if(canonical){entered.push_back(w);frontier.push_back(w);}
   }
   force|=U(1)<<slot[w];}
  Step st{here,force,{}};
  if(canonical){
   auto le=[&](int i,int j){return rev ? !(ids[j]&~ids[i]) : !(ids[i]&~ids[j]);};
   for(int y:entered){
    U pred=0;for(int x:frontier)if(x!=y && le(x,y))pred|=U(1)<<slot[x];
    if(pred)st.entered.push_back({pred,U(1)<<slot[y]});
   }
   for(int y:frontier)if(le(v,y))st.force|=U(1)<<slot[y];
  }
  p.st.push_back(move(st));width=max(width,128-int(free.size()));
  score+=ldexp(1.0,128-int(free.size()));
 }
 p.maxsize=width;p.score=score;return p;
}
static void print(U n){if(n>=10)print(n/10);putchar('0'+(int)(n%10));}
int main(int argc,char**argv){int statecut=argc>1?atoi(argv[1]):250000; if(statecut<1 || statecut>20000000){fprintf(stderr,"state cap must be between 1 and 20000000\n");return 2;} int ts=1;while(ts<statecut*3)ts*=2;
 Table ta(ts),tb(ts);
 int key,n,m;while(scanf("%d%d%d",&key,&n,&m)==3){
   vector<L> ids(n);for(auto&x:ids){unsigned long long a;scanf("%llu",&a);x=a;}
   vector<vector<int>>g(n),h(n);
   for(int i=0;i<m;i++){int l,r;scanf("%d%d",&l,&r);g[l].push_back(r);h[r].push_back(l);}
   auto t0=chrono::steady_clock::now(); Plan best;vector<int> bestOrd;bool bestRev=false;
   for(int rot=0;rot<48;rot++){
     vector<int> bits(44);iota(bits.begin(),bits.end(),0);
     if(rot){
        L seed=rot;for(int j=43;j>0;j--){seed=mix(seed);swap(bits[j],bits[seed%(j+1)]);}
     }
     vector<L> k(n);for(int i=0;i<n;i++)for(int b=0;b<44;b++)k[i]|=((ids[i]>>b)&1ULL)<<bits[b];
     vector<int> o(n);iota(o.begin(),o.end(),0);
     sort(o.begin(),o.end(),[&](int i,int j){return k[i]<k[j];});
     for(int rev=0;rev<2;rev++){
       if(rev)reverse(o.begin(),o.end());
       auto p=plan(n,rev?h:g,o,ids,rev,false);if(p.score<best.score){best=move(p);bestOrd=o;bestRev=rev;}
     }
   }
   if(!bestOrd.empty())best=plan(n,bestRev?h:g,bestOrd,ids,bestRev,true);
   Table *a=&ta,*b=&tb;
   a->clear();b->clear();a->add(0,1);
   int peak=1,i=0;L accum=0;bool fail=false;
   if(best.maxsize>128){printf("v=%d n=%d w=129 layers=0 peak=0 work=0 s=%.4f ans=OPEN\n",key,n,chrono::duration<double>(chrono::steady_clock::now()-t0).count());fflush(stdout);continue;}
   for(auto st:best.st){
     accum+=a->idx.size();
     for(auto slot:a->idx){
       auto item=a->arr[slot]; U k=item.key&~st.here;
       for(auto pr:st.entered)if(k&pr.first)k|=pr.second;
       if(!(item.key&st.here))b->add(k,item.val);
       b->add(k|st.force,item.val);
     }
     peak=max(peak,int(b->idx.size()));a->clear();swap(a,b);i++;
     if(peak>statecut){fail=true;break;}
   }
   printf("v=%d n=%d w=%d layers=%d peak=%d work=%llu s=%.4f ans=",key,n,best.maxsize,i,peak,(unsigned long long)accum,chrono::duration<double>(chrono::steady_clock::now()-t0).count());
   if(fail)printf("OPEN");else print(a->arr[a->idx.at(0)].val);puts("");fflush(stdout);
 }
}
