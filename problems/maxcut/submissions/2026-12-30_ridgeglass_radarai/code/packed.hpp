#pragma once
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <vector>
using U=uint64_t;
using RealTime=std::chrono::steady_clock;
using Stamp=std::chrono::time_point<RealTime>;
using namespace std;
inline double elapsed(Stamp t){return chrono::duration<double>(RealTime::now()-t).count();}
struct Random {
 U a,b;
 explicit Random(U seed){mt19937_64 x(seed);a=x();b=x();}
 static U rot(U x, int n){return (x<<n)|(x>>(64-n));}
 inline U word(){
    U x=a,y=b,v=x+y;y^=x;a=rot(x,24)^y^(y<<16);b=rot(y,37);
    return v;
 }
 inline int below(int n){return int(((word()>>32)*unsigned(n))>>32);}
 inline double uniform(){return ((word()>>12)+.5)*0x1p-52;}
 template<class V> void shuffle(V& v){for(int j=(int)v.size();j>1;j--)swap(v[j-1],v[below(j)]);}
};
struct Edge {int u,v,w;};
struct Adj {int v,w;};
struct Graph {
 int n,m,positive=0;
 vector<Edge> e;
 vector<vector<Adj>> a;
 vector<int> order;
 explicit Graph(istream& f){
    if(!(f>>n>>m)||n>65535||n<=0||m<0)throw invalid_argument("graph size");
    a.resize(n);order.resize(n);
    iota(order.begin(),order.end(),0);
    for(int i=0;i<m;i++){
        int u,v,w;
        if(!(f>>u>>v>>w)||u<1||v>n||u>=v||!w)throw invalid_argument("edge");
        --u;--v;e.push_back({u,v,w});a[u].push_back({v,w});a[v].push_back({u,w});
        if(w>0)positive+=w;
    }
 }
 int cut(const vector<int8_t>& x)const{
    int c=0;
    for(auto [u,v,w]:e)c+=(x[u]!=x[v])*w;
    return c;
 }
};
struct WordCounts {
 U b[8];
 // First store one residual per bit, then sum carry words independently.
 template<int N> inline void count(const U* x,int q=0){
    if constexpr(N==1){b[q]=x[0];}
    else{
        U carry[N/2],s=x[0];
        for(int i=1;i+1<N;i+=2){
            U y=x[i],z=x[i+1],r=y^z;
            carry[i/2]=(y&z)|(r&s);s^=r;
        }
        if constexpr(N%2==0){carry[N/2-1]=s&x[N-1];s^=x[N-1];}
        b[q]=s;
        count<N/2>(carry,q+1);
    }
 }
 template<int B> inline U ge(const WordCounts& t) const {
    U c=b[0]|~t.b[0];
    for(int k=1;k<B;k++)c=(b[k]&~t.b[k])|((b[k]|~t.b[k])&c);
    return c;
 }
};
struct Packed {
 const Graph& g;
 static const int TAB=512;
 struct Link {int d=0;uint16_t id[20];int8_t invert[20];};
 vector<Link> links;
 vector<int> degrees;
 vector<vector<WordCounts>> table;
 vector<U> s,active;
 Random& rng;
 vector<int> ord;
 Packed(const Graph& h,Random& r): g(h),links(g.n),table(255),s(h.n),active(h.n,~U(0)),rng(r),ord(h.order){
    for(int i:ord){
        auto& z=links[i];
        for(auto [j,w]:g.a[i]){
            if(w>254-z.d||w<z.d-254)throw invalid_argument("weighted degree too large");
            for(int q=0;q<abs(w);q++){
               if(z.d<20){z.id[z.d]=j;z.invert[z.d]=w>0?-1:0;}
               z.d++;
            }
        }
        if(table[z.d].empty()){degrees.push_back(z.d);table[z.d].resize(TAB);}
    }
 }
 void randomize(){for(auto& v:s)v=rng.word();}
 void heat(double beta){
    // Tabulate independent logistic thresholds in the lanes of each word.
    // For a degree d, accept iff bad >= ceil((d + logistic/beta)/2).
    // If a degree falls by 2, its inclusive threshold falls by 1
    // (clipped at zero). Reuse the table distribution within each parity.
    for(int parity=0;parity<2;parity++){
        int d=-1;for(int k:degrees)if((k&1)==parity)d=max(d,k);
        if(d<0)continue;
        uint32_t cdf[255]={};
        for(int k=0;k<=d;k++){
            double p=1./(1.+exp(beta*(d-2*k)));
            cdf[k]=uint32_t(p*4294967295.);
        }
        for(int q=0;q<TAB;q++){
            WordCounts x{};
            for(int lane=0;lane<64;lane++){
                uint32_t v=uint32_t(rng.word()>>32);
                int k=int(lower_bound(cdf,cdf+d+1,v)-cdf);
                for(int j=0;j<8;j++)x.b[j]|=U(k>>j&1)<<lane;
            }
            for(int k=d;k>=0;k-=2){
                if(!table[k].empty()){
                    table[k][q]=x;
                    // Short-degree sites compare only five bits. Any
                    // threshold >= 32 must reject rather than wrap.
                    if(k<=20){
                       U high=x.b[5]|x.b[6]|x.b[7];
                       for(int j=0;j<5;j++)table[k][q].b[j]|=high;
                    }
                }
                U sub=0;for(int j=0;j<8;j++)sub|=x.b[j];
                for(int j=0;j<8;j++){U before=x.b[j];x.b[j]^=sub;sub&=~before;}
            }
        }
    }
 }
 template<int D> inline void site(int i,const Link& z,const WordCounts& t){
    U x[D],v=s[i];
    for(int k=0;k<D;k++)x[k]=v^s[z.id[k]]^U(z.invert[k]);
    WordCounts wc{};wc.count<D>(x);
    s[i]^=wc.ge<5>(t)&active[i];
 }
 void sweep(bool reverse){
    for(int j=0;j<g.n;j++){
        const int i=ord[reverse?g.n-1-j:j];
        const Link& z=links[i];const auto& t=table[z.d][rng.word()>>(64-9)];
        switch(z.d){
        case 0:s[i]^=WordCounts{}.ge<5>(t)&active[i];break;
        case 20:site<20>(i,z,t);break;
        case 15:site<15>(i,z,t);break;
        case 3:site<3>(i,z,t);break;
        case 2:site<2>(i,z,t);break;
        case 1:site<1>(i,z,t);break;
        case 4:site<4>(i,z,t);break;
        case 5:site<5>(i,z,t);break;
        case 6:site<6>(i,z,t);break;
        case 7:site<7>(i,z,t);break;
        case 8:site<8>(i,z,t);break;
        case 9:site<9>(i,z,t);break;
        case 10:site<10>(i,z,t);break;
        case 11:site<11>(i,z,t);break;
        case 12:site<12>(i,z,t);break;
        case 13:site<13>(i,z,t);break;
        case 14:site<14>(i,z,t);break;
        case 16:site<16>(i,z,t);break;
        case 17:site<17>(i,z,t);break;
        case 18:site<18>(i,z,t);break;
        case 19:site<19>(i,z,t);break;
        default:{
           WordCounts w{};
           for(auto [v,a]:g.a[i]){
              U x=s[i]^s[v]^(a>0?~U(0):U(0));
              for(int b=0,n=abs(a);n;n>>=1,b++)if(n&1){
                 U c=x;for(int bit=b;bit<8;bit++){U t=w.b[bit];w.b[bit]^=c;c&=t;}
              }
           }
           s[i]^=w.ge<8>(t)&active[i];
        }}
    }
 }
 vector<int8_t> lane(int j)const{
    vector<int8_t> x(g.n);
    for(int i=0;i<g.n;i++)x[i]=int((s[i]>>j)&1)*2-1;
    return x;
 }
 vector<int> cuts()const{
    vector<int> c(64);
    for(int j=0;j<64;j++)c[j]=g.cut(lane(j));
    return c;
 }
};
