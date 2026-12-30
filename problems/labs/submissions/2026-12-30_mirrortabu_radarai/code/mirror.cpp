// RadarAI, 2026. One independent stochastic run for an odd LABS length.
// Build with clang++ -std=c++17 -O3 -mcpu=native mirror.cpp -o mirror.
// No reference strings or previously solved instances are used.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>
#include <vector>
using namespace std;
using Clock = chrono::steady_clock;
using Bits = uint64_t;

// s[h] is measured from the centre. s[-h] = (-1)^h s[h].
// Fix s[0],s[1] by sign reversal and alternating modulation.
struct Mirror {
    alignas(64) int16_t data[448] = {}, corr[64] = {}, delta[64] = {};
    const int m;
    int energy;
    Bits bits;
    explicit Mirror(int radius) : m(radius) {}
    int16_t* seq() { return data+192; }
    void init(Bits pattern) {
        bits=pattern;
        auto s=seq();
        for(int h=0; h<=m; ++h) {
            s[h]=1-2*((bits>>h)&1);
            s[-h]=(h&1)?-s[h]:s[h];
        }
        energy=0;
        for(int k=1;k<=m;++k){
            int c=0;
            for(int h=-m;h+2*k<=m;++h)c+=s[h]*s[h+2*k];
            corr[k]=c;
            energy+=c*c;
        }
    }
    // delta[h] is the exact energy difference divided by eight.
    // Odd lags vanish. At lag 2k a pair flip changes C by -4*s[h]*z,
    // where z is the sum of the neighbours at this lag not in the pair.
    void score() {
        auto s=seq();
        alignas(64) int16_t norm[64]={}, dot[64]={};
        for(int k=1;k<=m;++k) {
            const int span=2*k;
            const int16_t c=corr[k];
            for(int h=0;h<64;++h){
                int16_t z=s[h-span]+s[h+span];
                dot[h]+=z*c;
                norm[h]+=z*z;
            }
        }
        for(int h=2;h<=m;++h) {
            // At k=h the reflected spin is the other flipped spin.
            int sign=(h&1)?-1:1;
            delta[h]=2*norm[h]-s[h]*dot[h]+sign*corr[h]-2-4*s[-h]*s[3*h];
        }
    }
    void flip(int h) {
        auto s=seq();
        const int a=4*s[h];
        for(int k=1;k<=m;++k)corr[k]-=a*(s[h-2*k]+s[h+2*k]);
        corr[h]+=a*s[-h];
        s[-h]*=-1; s[h]*=-1;
        bits^=Bits(1)<<h;
        energy+=8*delta[h];
    }
    string text() {
        string out;
        for(int i=-m;i<=m;++i)out.push_back(seq()[i]>0?'+':'-');
        return out;
    }
};

int naive(const string& seq) {
    int ans=0, n=seq.size();
    for(int lag=1;lag<n;++lag) {
        int c=0;
        for(int j=lag;j<n;++j)c+=seq[j]==seq[j-lag]?1:-1;
        ans+=c*c;
    }
    return ans;
}

int test() {
    mt19937_64 gen(49);
    int moves=0;
    for(int m=3;m<=63;++m) {
        Mirror x(m);
        for(int rep=0;rep<4;++rep) {
            x.init(gen()&~Bits(3));
            if(x.energy!=naive(x.text()))return 1;
            x.score();
            for(int h=2;h<=m;++h){
                string t=x.text();
                for(int i:{m-h,m+h})t[i]=t[i]=='+'?'-':'+';
                if(x.energy+8*x.delta[h]!=naive(t))return 2;
                moves++;
            }
            for(int i=0;i<48;++i) {
                x.score();
                x.flip(2+gen()%(m-1));
                if(x.energy!=naive(x.text()))return 3;
                moves++;
            }
        }
    }
    cout<<"checked "<<moves<<" flips against direct correlation\n";
    return 0;
}

// Small, diverse population. Search both from fresh points and around
// previously found minima, using a short tabu walk for every child.
int main(int argc,char** argv){
    const auto start=Clock::now();
    if(argc==2 && string(argv[1])=="--test")return test();
    if(argc!=5)return 4;
    const int n=atoi(argv[1]), limit=atoi(argv[2]), seed=atoi(argv[3]);
    const double budget=atof(argv[4]);
    if(n<9||n>127||n%2==0||budget<=0)return 5;
    const int m=n/2, dim=m-1;
    const Bits mask=(~Bits(0)>>(63-m))&~Bits(3);
    auto elapsed=[&](){return chrono::duration<double>(Clock::now()-start).count();};
    mt19937_64 g(Bits(seed)+1000003*Bits(n));
    auto rnd=[&](int ub){return int(g()%ub);};
    auto site=[&](){return 2+rnd(dim);};
    Mirror state(m);
    vector<pair<int,Bits>> pool;
    int best=1<<30;
    Bits sol=0;
    uint64_t evals=0, episodes=0, last_gain=0;
    double first=0;
    uint64_t eval_first=0;
    auto improve=[&](){
        if(state.energy>=best)return;
        best=state.energy;
        sol=state.bits;
        first=elapsed();
        eval_first=evals;
        last_gain=episodes;
    };
    do {
        ++episodes;
        if(episodes%4096==0 || episodes-last_gain>2600) {
            pool.clear();
            last_gain=episodes;
        }
        Bits child=g()&mask;
        if(pool.size()>=10 && rnd(100)<79) {
            int size=pool.size();
            auto parent=[&](){return pool[min(rnd(size),rnd(size))].second;};
            child=parent();
            int kind=rnd(100);
            if(kind<45) {
                Bits select=~Bits(0)<<site();
                if(kind<10)select=g();
                child^=(child^parent())&select;
            }else if(kind<57) {
                // Reverse a short region on one side before reflecting.
                int length=2+rnd(min(dim-1,11)), a=2+rnd(dim+1-length);
                for(int i=a,j=a+length-1;i<j;i++,j--)
                    if(((child>>i)^(child>>j))&1)child^=(Bits(1)<<i)|(Bits(1)<<j);
            }
            for(int j=1+rnd(kind<45?3:6);j>0;--j)child^=Bits(1)<<site();
        }
        state.init(child);
        ++evals;
        improve();
        pair<int,Bits> local={state.energy,state.bits};
        int wait[64]={};
        const int rounds=dim+rnd(2*dim+1);
        for(int t=0;t<rounds && best>limit;t++){
            state.score();
            evals+=dim;
            int choice=-1, lowest=1<<28, ties=0;
            for(int h=2;h<=m;++h) {
                int e=state.energy+8*state.delta[h];
                if(wait[h]>t && e>=local.first)continue;
                if(e<lowest){choice=h;lowest=e;ties=1;}
                else if(e==lowest && !rnd(++ties))choice=h;
            }
            if(choice<0)break;
            wait[choice]=t+3+rnd(1+dim/10);
            state.flip(choice);
            if(state.energy<local.first) {
                local={state.energy,state.bits};
                improve();
            }
        }
        bool use=pool.size()<60 || pool.back().first>=local.first;
        if(use) {
            for(auto it=pool.begin();it!=pool.end();++it){
                if(__builtin_popcountll(it->second^local.second)<3) {
                    if(it->first>local.first)pool.erase(it);
                    else use=false;
                    break;
                }
            }
            if(use) {
                pool.insert(lower_bound(pool.begin(),pool.end(),local),local);
                if(pool.size()>60)pool.pop_back();
            }
        }
    } while(best>limit && elapsed()<budget);
    state.init(sol);
    if(state.energy!=best||naive(state.text())!=best)return 6;
    cout<<setprecision(12)<<n<<" "<<seed<<" "<<best<<" "<<evals<<" "<<first<<" "
        <<eval_first<<" "<<episodes<<" "<<elapsed()<<" "<<state.text()<<"\n";
}
