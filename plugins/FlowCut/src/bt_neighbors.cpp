#include <bex/bex.h>
#include "metis_core.hpp"
#include "neighborhood.hpp"
#include <numeric>

namespace {
const double* vals(const bxArray* a,baSize length) {
    fc::ensure(!bxIsSparse(a) && bxIsRealDouble(a) && bxGetNumberOfElements(a)==length,
               "Expected a full real double array of the requested length.");
    return bxGetDoublesRO(a);
}
}
void btNeighbors(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    fc::ensure(nlhs>=1 && nlhs<=2 && (nrhs==6 || nrhs==7),
        "Use [Z,counts]=flowcut_neighbors(g,A,load,[minN maxN],[minShare maxShare],radius,prune).");
    auto A=in[1];
    fc::ensure(bxGetNumberOfDimensions(A)==2 && bxGetM(A)==bxGetN(A) &&
               bxGetM(A)>=2 && bxGetM(A)<=2147483647,"Expected a square adjacency.");
    int n=int(bxGetM(A));
    auto x=vals(in[0],n), demand=vals(in[2],n);
    auto limits=vals(in[3],2), bounds=vals(in[4],2);
    int low=int(fc::integer(limits[0],1,n,"Invalid lower size limit."));
    int high=int(fc::integer(limits[1],low,2147483647,"Invalid upper size limit."));
    int R=int(fc::integer(*vals(in[5],1),1,4,"Use radius 1 to 4."));
    bool prune=nrhs<7 || fc::integer(*vals(in[6],1),0,1,"Use prune=0 or 1.");
    std::vector<int> labels(n);
    std::vector<double> mass(n);
    double total=0;
    for (int i=0;i<n;++i) {
        labels[i]=int(fc::integer(x[i],1,n,"Labels must be integers in 1..k."))-1;
        fc::ensure(std::isfinite(demand[i]) && demand[i]>=0,"Loads must be finite and nonnegative.");
        total+=demand[i];
    }
    fc::ensure(std::isfinite(total) && total>0,"Need positive total load.");
    for (int i=0;i<n;++i) mass[i]=demand[i]/total;
    fc::Adjacency matrix(n,false);
    if (bxIsSparse(A)) {
        fc::ensure(bxIsSparseRealDouble(A),"Use a real double adjacency matrix.");
        matrix.sparse(bxGetJcRO(A),bxGetIrRO(A),bxGetSparseDoublesRO(A),bxGetNzmax(A));
    } else matrix.dense(vals(A,baSize(n)*n));
    matrix.validate();
    geo::Graph adj(n);
    for (int i=0;i<n;++i)
        adj[i].assign(matrix.vertices.begin()+matrix.offsets[i],matrix.vertices.begin()+matrix.offsets[i+1]);
    geo::Neighborhood pool(adj,labels,mass,low,high,bounds[0],bounds[1],R,prune);
    out[0]=bxCreateDoubleMatrix(pool.accepted.size(),n,bxREAL);
    if (!pool.accepted.empty()) pool.output(bxGetDoublesRW(out[0]));
    if (nlhs>1) {
        out[1]=bxCreateDoubleMatrix(R,4,bxREAL);
        double* p=bxGetDoublesRW(out[1]);
        for (int r=0;r<R;++r) {
            auto s=pool.stats[r];
            p[r]=double(s.all); p[R+r]=double(s.reached);
            p[2*R+r]=double(s.bounded); p[3*R+r]=double(s.feasible);
        }
    }
}
