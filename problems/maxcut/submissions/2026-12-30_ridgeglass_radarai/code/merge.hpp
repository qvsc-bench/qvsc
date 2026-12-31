#pragma once
#include "packed.hpp"
using Spins=vector<int8_t>;
struct State {
 int cut;
 Spins x;
 State(int c,Spins v):cut(c),x(std::move(v)){}
};
struct Blend {
 const Graph& g;
 vector<int> open;
 vector<int8_t> diff;
 explicit Blend(const Graph& h):g(h),open(h.n),diff(h.n){}
 int distance(const Spins& a,const Spins& b)const{
    int n=0;for(int i=0;i<g.n;i++)n+=(a[i]!=b[i]);
    return n;
 }
 int combine(State& a,const State& b,int dir,Random& r){
    // The disagreement components are disjoint. Each gain depends only on its boundary.
    for(int i=0;i<g.n;i++)diff[i]=(a.x[i]!=dir*b.x[i]);
    int gains=0;
    for(int root=0;root<g.n;root++)if(diff[root]==1){
        int end=0,bonus=0;open[end++]=root;diff[root]=2;
        for(int h=0;h<end;h++){
            int u=open[h];
            for(auto [v,w]:g.a[u]){
                if(diff[v]==1){diff[v]=2;open[end++]=v;}
                else if(diff[v]==0)bonus+=w*int(a.x[v])*int(a.x[u]);
            }
        }
        if(bonus>0||(bonus==0&&(r.word()>>63))){
            for(int j=0;j<end;j++)a.x[open[j]]*=-1;
            gains+=bonus;
        }
    }
    a.cut+=gains;
    return gains;
 }
};
struct Elite {
 vector<State> pop;
 Blend blend;
 Random& rng;
 int n,margin=5;
 Elite(const Graph& g, Random& r):blend(g),rng(r),n(g.n){}
 void add(State p,int limit=64){
    int threshold=n*margin/100+1;
    if(pop.size()>=size_t(limit)&&p.cut<=pop.back().cut)return;
    int at=0;
    for(int i=0;i<int(pop.size());){
        int d=blend.distance(p.x,pop[i].x);
        if(min(d,n-d)<threshold){
            if(p.cut<=pop[i].cut)return;
            pop.erase(pop.begin()+i);
        }
        else{
            if(p.cut<=pop[i].cut)at++;
            i++;
        }
    }
    if(at>=limit)return;
    pop.insert(pop.begin()+at,std::move(p));
    if(int(pop.size())>limit)pop.pop_back();
 }
 int random_index(int scale){
    int s=min((int)pop.size(),scale);
    return min(rng.below(s),rng.below(s));
 }
 void seed(Packed& p,int mode){
    if(pop.empty()){p.randomize();return;}
    fill(p.s.begin(),p.s.end(),U(0));fill(p.active.begin(),p.active.end(),U(0));
    for(int j=0;j<64;j++){
        int ix=j%7==0?0:rng.below(pop.size());
        const auto& a=pop[ix].x;
        const auto& b=pop[random_index(64)].x;
        int dist=blend.distance(a,b);
        int dir=dist>n/2?-1:1;
        bool restrict=mode&&j%4>=2;
        if(min(dist,n-dist)<n/20)restrict=false;
        int rate=j%2?0:8;
        if(mode>1&&j%4==1){
            int nodes=n*(6+rng.below(65))/100;
            int root=rng.below(n);
            int end=0;blend.open[end++]=root;
            fill(blend.diff.begin(),blend.diff.end(),0);blend.diff[root]=1;
            for(int h=0;h<end&&end<nodes;h++)for(auto [v,w]:blend.g.a[blend.open[h]])if(!blend.diff[v]){
                blend.open[end++]=v;blend.diff[v]=1;
            }
            for(int i=0;i<n;i++){
                if(a[i]>0)p.s[i]|=U(1)<<j;
                if(blend.diff[i])p.active[i]|=U(1)<<j;
            }
            continue;
        }
        for(int i=0;i<n;i++){
            if(a[i]>0)p.s[i]|=(U(1)<<j);
            if(!restrict||a[i]!=dir*b[i]||rng.below(100)<rate)p.active[i]|=(U(1)<<j);
        }
    }
 }
 void collect(Packed& p,int rounds){
    auto cuts=p.cuts();
    vector<State> next;next.reserve(64);
    for(int j=0;j<64;j++)next.emplace_back(cuts[j],p.lane(j));
    auto rank=[](const State& x,const State& y){return x.cut>y.cut;};
    stable_sort(next.begin(),next.end(),rank);
    if(!pop.empty()&&next[0].cut<pop[0].cut)next[0]=pop[0];
    for(int j=0;j<rounds;j++){
        int size=64>>min(j,3);
        for(int k=0;k<size;k++){
            int i=rng.below(64);if(i==k)i=(i+1)%64;
            int d=blend.distance(next[k].x,next[i].x);
            blend.combine(next[k],next[i],d>n/2?-1:1,rng);
        }
        stable_sort(next.begin(),next.end(),rank);
    }
    for(auto& a:next)add(std::move(a));
 }
};
