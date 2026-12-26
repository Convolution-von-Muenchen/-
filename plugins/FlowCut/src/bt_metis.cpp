// Baltamatica SDK gateway. Calls the public METIS C API via metis_core.hpp.
#include <bex/bex.h>
#include "metis_core.hpp"

namespace {
double scalar(const bxArray* a) {
    fc::ensure(!bxIsSparse(a) && bxIsRealDouble(a) && bxGetNumberOfElements(a)==1,
               "Parameters must be real double scalars.");
    return bxGetScalar(a);
}
bxArray* vectorOutput(const fc::Ints& v) {
    auto* a=bxCreateDoubleMatrix(v.size(),1,bxREAL);
    std::copy(v.begin(),v.end(),bxGetDoublesRW(a));
    return a;
}
}

void btMetis(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    fc::ensure(nlhs>=1 && nlhs<=3 && nrhs>=2 && nrhs<=6,
               "Use [g,cut,counts]=flowcut_metis(A,k,seed,algorithm,weighted,maxShare).");
    auto* a=in[0];
    fc::ensure(bxGetNumberOfDimensions(a)==2 && bxGetM(a)==bxGetN(a),"A must be square.");
    double seed=nrhs>2 ? scalar(in[2]) : -1;
    double method=nrhs>3 ? scalar(in[3]) : 0;
    double weighted=nrhs>4 ? scalar(in[4]) : 1;
    fc::Adjacency graph(bxGetM(a),fc::integer(weighted,0,1,"weighted must be 0 or 1.")!=0);
    if (bxIsSparse(a)) {
        fc::ensure(bxIsSparseRealDouble(a),"Use a real sparse double adjacency matrix.");
        graph.sparse(bxGetJcRO(a),bxGetIrRO(a),bxGetSparseDoublesRO(a),bxGetNzmax(a));
    } else {
        fc::ensure(bxIsRealDouble(a),"Use a real double adjacency matrix.");
        graph.dense(bxGetDoublesRO(a));
    }
    auto result=graph.partition(scalar(in[1]),seed,method,nrhs>5 ? scalar(in[5]) : 0.0);
    out[0]=vectorOutput(result.labels);
    if (nlhs>1) out[1]=bxCreateDoubleScalar(double(result.cut));
    if (nlhs>2) out[2]=vectorOutput(result.counts);
}
