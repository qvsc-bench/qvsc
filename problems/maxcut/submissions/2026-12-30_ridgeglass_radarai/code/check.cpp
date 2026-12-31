#include "packed.hpp"
int main(){
 Graph g(cin);Random r(381773);Packed p(g,r);
 p.randomize();
 // Compare bit-sliced updates with scalar edge evaluation using identical thresholds.
 vector<vector<int8_t>> scalar;
 for(int i=0;i<64;++i)scalar.push_back(p.lane(i));
 for(int sweep=0;sweep<7;sweep++){
    p.heat(sweep==0?.012:sweep==1?.048:.44*pow(1.5,sweep));
    for(auto& x:p.active)x=sweep<2?~U(0):r.word();r.shuffle(p.ord);
    Random shadow=r;
    p.sweep(sweep%2);
    for(int j=0;j<g.n;j++){
        int i=p.ord[sweep%2?g.n-1-j:j]; int n=0;for(auto [v,w]:g.a[i])n+=abs(w);
        auto& z=p.table[n][shadow.word()>>(64-9)];
        for(int t=0;t<64;t++){
            int threshold=0;for(int k=0;k<8;k++)threshold|=(int(z.b[k]>>t)&1)<<k;
            int gold=0;
            for(auto [v,w]:g.a[i])gold+=abs(w)*((scalar[t][i]==scalar[t][v])==(w>0));
            if(gold>=threshold&&((p.active[i]>>t)&1))scalar[t][i]*=-1;
        }
    }
    for(int i=0;i<64;++i)assert(p.lane(i)==scalar[i]);
 }
 cout<<g.n<<" vertices | "<<g.m<<" edges | "<<7ll*64*g.n<<" scalar updates matched"<<endl;
}
