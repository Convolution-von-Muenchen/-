// Baltamatica interface to the calendar model. The solver never retains
// pointers owned by Baltamatica across calls.
#include <bex/bex.h>
#include "catalog.hpp"

namespace {
const double* dense(const bxArray* a) {
    fc::ensure(!bxIsSparse(a) && bxIsRealDouble(a) && bxGetNumberOfDimensions(a)==2,
               "Use full real double matrices.");
    return bxGetDoublesRO(a);
}
void evaluate(bxArray* out[],const bxArray* in[],bool local,int nlhs,int nrhs) {
    const auto p=in+(local?1:0);
    const double *Z=dense(p[0]),*F=dense(p[1]),*L=dense(p[2]),*dates=dense(p[3]),
                 *B=dense(p[4]),*cfg=dense(p[5]);
    const size_t n=bxGetN(p[0]),rows=bxGetM(p[0]),D=bxGetN(p[1]),T=bxGetN(p[2]);
    fc::ensure(n>=2 && n<=100000 && rows<134217728,"Invalid partition matrix dimensions.");
    const size_t E=n*(n-1)/2;
    fc::ensure(D>0 && D<=1000000 && size_t(bxGetM(p[1]))==E && size_t(bxGetM(p[2]))==n &&
               T>0 && T%D==0 && size_t(bxGetNumberOfElements(p[3]))==D &&
               size_t(bxGetNumberOfElements(p[4]))==E && bxGetNumberOfElements(p[5])==4,
               "Invalid sizes for F, L, month, border or objective parameters.");
    size_t k=0;
    std::vector<size_t> base;
    if (local) {
        const double* g=dense(in[0]);
        fc::ensure(size_t(bxGetNumberOfElements(in[0]))==n && (bxGetM(in[0])==1 || bxGetN(in[0])==1),
                   "Use a base vector of n labels.");
        base.resize(n);
        for (size_t i=0;i<n;++i) base[i]=size_t(fc::integer(g[i],1,n,"Invalid base label."))-1;
        k=*std::max_element(base.begin(),base.end())+1;
        std::vector<int> present(k);
        for (auto c:base) present[c]=1;
        fc::ensure(k>=2 && std::find(present.begin(),present.end(),0)==present.end(),"Use nonempty groups 1..k.");
    } else {
        fc::ensure(bxGetNumberOfElements(p[6])==1,"Expected a scalar k.");
        k=size_t(fc::integer(*dense(p[6]),2,n,"Use 2 <= k <= n."));
    }
    size_t workers=std::max(1u,std::min(4u,std::thread::hardware_concurrency()));
    if (nrhs==8) {
        fc::ensure(bxGetNumberOfElements(in[7])==1,"Use an integer worker count.");
        workers=size_t(fc::integer(*dense(in[7]),1,16,"Workers must be 1..16."));
    }
    fc::CalendarScore data(n,k,D,T,F,L,dates,B,cfg);
    size_t computed=0,tiles=0;
    auto scores=local?data.local(base,Z,rows,workers):fc::catalog(data,Z,rows,workers,computed,tiles);
    out[0]=bxCreateDoubleMatrix(rows,1,bxREAL);
    if (rows) std::copy(scores.begin(),scores.end(),bxGetDoublesRW(out[0]));
    if (nlhs==2) {
        out[1]=bxCreateDoubleMatrix(1,3,bxREAL);
        auto stats=bxGetDoublesRW(out[1]);
        stats[0]=double(rows*k); stats[1]=double(computed); stats[2]=double(tiles);
    }
}
}
void btLocal(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    fc::ensure(nlhs==1 && (nrhs==7 || nrhs==8),
        "Use J=flowcut_local(g,Z,F,L,month,border,[lambda beta gamma tolerance],workers=4).");
    evaluate(out,in,true,nlhs,nrhs);
}
void btCatalog(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    fc::ensure(nlhs>=1 && nlhs<=2 && (nrhs==7 || nrhs==8),
        "Use [J,counts]=flowcut_catalog(Z,F,L,month,border,[lambda beta gamma tolerance],k,workers=4).");
    evaluate(out,in,false,nlhs,nrhs);
}
