// Load packages from publicly available ITensor repository first.

#include "itensor/all.h"
#include <iostream>
#include <fstream>
#include <cmath>

using namespace std;
using namespace itensor;

int pos(int g[], int row, int col, int Lx, int Ly)
{
    int i, sum = 0;

    if (row < 1 || row > Ly || col < 1 || col > Lx)
       i = -1;
    else
    {
    if (col%2 == 1)
    {
        i = (col-1)*Ly + row;
    }
    else
    {
        i = (col-1)*Ly + (Ly-row+1);
    }

    if (g[i-1] < 1)
       i = -1;
    else
	{
	for (int j = 1; j < i; j++) 
		{
		sum += g[j-1];
   		}
	i = sum+1;
	}
    }
    return i;
    
}


int main(int argc, const char * argv[])
{
    //Default parameters
    int Nx = 6; int Ny = 6; int pbc = 0; int index = 1;
    float d = 1.20; 
    float r = 1.20; 
    
    // Loop over and print the arguments
    for (int i = 0; i < argc; ++i)
        cout << "Argument: " << i << " " << argv[i] << "\n";
    
    // Save arguments to variables
    Nx = strtol(argv[1], nullptr, 0);
    Ny = strtol(argv[2], nullptr, 0);
    d = strtof(argv[3], nullptr);
    r = strtof(argv[4], nullptr);
    index = strtol(argv[5], nullptr, 0);
    

    int N = Nx*Ny;
    cout << N;

    ifstream File; char inputfile[64];
    sprintf(inputfile, "%ix%i_%i_I.txt", Nx,Ny,index);
    File.open(inputfile);

    int graph[N];       
    for(int a = 0; a < N; a++)
	File >> graph[a];
    File.close();
    int sum = 0;
    for(int i = 0; i < N; i++)
    {
        cout << graph[i] << " ";
        sum  += graph[i];
    }
    N = sum;
   
    int i; int j; int k; int l;
    
    float o = 1.0; 
    float V_1 = o*pow(r,6); 
    float V_2 = V_1; 
    
    auto sites = SpinHalf(N);
    auto ampo = AutoMPO(sites);
    for(int j = 1; j <= N; ++j)
    {
	ampo += o,"Sx",j;
	ampo += -d,"projUp",j;
    }
    
  
    for(int col = 1; col <= Nx; ++col)
    {
        for(int row = 1; row < Ny; ++row)
        {
            i = pos(graph,row,col,Nx,Ny);
            j = pos(graph,row+1,col,Nx,Ny);
	    if (i>0 && j>0)
	    {
                ampo += V_1,"projUp",i, "projUp",j;
	    }
        }
    }
    for(int col = 1; col < Nx; ++col)
    {
        for(int row = 1; row <= Ny; ++row)
        {
            i = pos(graph,row,col,Nx,Ny);
            k = pos(graph,row,col+1,Nx,Ny);
	    if (i>0 && k>0)
	    {
                 ampo += V_1,"projUp",i, "projUp",k;
	    }
        }
    }
    
    for(int col = 1; col < Nx; ++col)
    {
        for(int row = 1; row < Ny; ++row)
        {
            i = pos(graph,row,col,Nx,Ny);
            j = pos(graph,row+1,col+1,Nx,Ny);
	    if (i>0 && j>0)
	    {
            	ampo += V_2,"projUp",i, "projUp",j;
	    }
            
            i = pos(graph,row,col+1,Nx,Ny);
            j = pos(graph,row+1,col,Nx,Ny);
	    if (i>0 && j>0)
	    {
            	ampo += V_2,"projUp",i, "projUp",j;
	    }
        }
    }
    
// Add tails as necessary.

    auto H = MPO(ampo);
    auto psi = MPS(sites);
    

// Adjust parameters below as required.

    auto s = Sweeps(5);
    s.maxm() = 20;
    s.minm() = 10;
    s.cutoff() = 1E-12;
    
    auto res = dmrg(psi,H,s,{"Quiet",true});
    auto energy = res.En;
    
    FILE * myfile; char filename[64];    
    
    // Record the ground-state properties
    sprintf(filename, "SqGS_%i_%i_%i.txt", Nx,Ny,index);
    myfile = fopen(filename,"a");
    fprintf(myfile, "%d \t %d \t %.10f \t %.10f \t %.10f \n",Nx, Ny, d, r, energy);
    fclose(myfile);
   
    //-------------------------------------------------------------------
    

    auto wfs = std::vector<MPS>(1);
    wfs.at(0) = psi;
    
    auto psi1 = MPS(sites);
    
// Adjust parameters below as required.

    auto sE = Sweeps(5);
    sE.maxm() = 20;
    sE.minm() = 10;
    sE.cutoff() = 1E-12;

// Adjust weight as required.

    auto res1 = dmrg(psi1,H,wfs,sE,{"Quiet=",true,"Weight=",2.0});
    auto en1 = res1.En;
    
    
    sprintf(filename, "SqExc_%i_%i_%i.txt", Nx,Ny,index);
    myfile = fopen(filename,"a");
    fprintf(myfile, "%d \t %d \t %.10f \t %.10f \t %.10f \t %.10f \t %.10f \n",Nx, Ny, d, r, energy, en1, en1-energy);
    fclose(myfile);
    
   
    return 0;
}
