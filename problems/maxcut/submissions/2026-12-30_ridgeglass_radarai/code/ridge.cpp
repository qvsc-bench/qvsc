// RidgeGlass v1. Integer Max-Cut on sparse hardware connectivity graphs.
// 64 bit-parallel annealing lanes, geometric reheating and component recombination.
#include "merge.hpp"
#include <iomanip>
int main(int argc,char** argv){
    if(argc!=4){cerr<<"ridge SEED TARGET SECONDS < normalised-graph.mc\n";return 2;}
    auto t=RealTime::now();
    Random r(stoull(argv[1]));
    const int target=stoi(argv[2]);
    const double budget=stod(argv[3]);
    Graph g(cin);
    Packed pop(g,r);
    Elite island(g,r),global(g,r);global.margin=4;
    cout<<setprecision(12);
    int best=0,cycle=0;
    // The trivial empty cut is valid even if the first anneal runs out of time.
    cout<<"0 0 "<<string(g.n,'0')<<endl;
    auto finish=[&](){cout<<"done "<<elapsed(t)<<" "<<cycle<<endl;return 0;};
    const double scale=g.n>=2500?1.:g.n>=1000?.55:g.n>=300?.28:.12;
    constexpr int margins[]={4,2,5,3,3,1};
    while(best<target&&elapsed(t)<budget){
        int epoch=cycle/40;
        if(cycle%40==0){
            island.pop.clear();
            island.margin=margins[epoch%6];
            if(epoch%4==3)for(auto& item:global.pop)island.add(item);
        }
        const bool restart=(cycle%5==0);
        if(restart){
            pop.randomize();
            fill(pop.active.begin(),pop.active.end(),~U(0));
        }else island.seed(pop,2);
        int steps=restart?40:20;
        int sweeps=int(scale*(restart?240:84));
        if(epoch%6==4)sweeps*=2;
        double start=restart?.49:cycle%3==0?.78:cycle%2==1?1.10:1.55;
        if(epoch%6==2)start*=.74;
        r.shuffle(pop.ord);
        for(int j=0;j<steps;j++){
            if(elapsed(t)>=budget)return finish();
            pop.heat(start*pow(3.95/start,j/(steps-1.)));
            for(int q=0;q<sweeps;q++){
                if(q%32==0&&elapsed(t)>=budget)return finish();
                pop.sweep(q%2);
            }
        }
        fill(pop.active.begin(),pop.active.end(),~U(0));
        pop.heat(31.);
        for(int j=0;j<12;++j)pop.sweep(j%2);
        island.collect(pop,9);
        ++cycle;
        const State& top=island.pop.front();
        if(g.cut(top.x)!=top.cut)throw logic_error("incorrect combined cut");
        if(top.cut>best){
            best=top.cut;
            string bits;
            for(int x:top.x)bits+=x>0?'1':'0';
            cout<<elapsed(t)<<" "<<best<<" "<<bits<<endl;
        }
        if(cycle%5==0)for(const auto& item:island.pop)global.add(item);
    }
    return finish();
}
