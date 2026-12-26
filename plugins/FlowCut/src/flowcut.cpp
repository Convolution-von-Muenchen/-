// Baltamatica 2026, SDK 4.0. Only C ABI calls cross the DLL boundary.
#include <bex/bex.h>
#include <algorithm>
#include <cmath>
#include <numeric>
#include <random>
#include <stdexcept>
#include <vector>

namespace {
using Vec = std::vector<double>;
constexpr double eps = 1e-12;
constexpr auto scoreHelp = "[J, ratios, shares] = flowcut_score(W, labels, lambda)";
constexpr auto refineHelp = "[labels, history, stats] = flowcut_refine(W, labels, budget, mode, lambda, bounds, seed)";
void require(bool ok, const char* message) {
    if (!ok) throw std::invalid_argument(message);
}
const double* dense(const bxArray* x) {
    require(bxIsDouble(x) && !bxIsComplex(x) && !bxIsSparse(x) && bxGetNumberOfElements(x)>0,
            "Expected nonempty real full double arrays.");
    return bxGetDoublesRO(x);
}
double scalar(const bxArray* x, double hi, bool integer=false) {
    const double v = *dense(x);
    require(bxGetNumberOfElements(x)==1 && v>=0 && v<=hi && (!integer || std::floor(v)==v),
            "Invalid scalar parameter. See help for ranges.");
    return v;
}
bxArray* column(const Vec& v) {
    auto* out = bxCreateDoubleMatrix(v.size(),1,bxREAL);
    std::copy(v.begin(),v.end(),bxGetDoublesRW(out));
    return out;
}
double objective(const Vec& r, double lambda) {
    return (1-lambda)*std::accumulate(r.begin(),r.end(),0.0)/r.size()
           + lambda * *std::max_element(r.begin(),r.end());
}

struct Graph {
    size_t n, periods;
    const double* W;
    std::vector<size_t> g;
    Vec mass, shares, totals, ratios;
    Graph(const bxArray* matrix, const bxArray* labels) {
        W=dense(matrix);
        auto dims=bxGetDimensions(matrix);
        auto nd=bxGetNumberOfDimensions(matrix);
        require((nd==2 || nd==3) && dims[0]==dims[1] && dims[0]>=2, "W must be n by n or n by n by T.");
        n=dims[0]; periods=nd==2 ? 1 : dims[2];
        const double* l=dense(labels);
        require(size_t(bxGetNumberOfElements(labels))==n && bxGetNumberOfDimensions(labels)==2 &&
                (bxGetDimensions(labels)[0]==1 || bxGetDimensions(labels)[1]==1), "One label per vertex required.");
        for (size_t i=0;i<n;++i) {
            require(l[i]>=1 && l[i]<=n && l[i]==std::floor(l[i]), "Labels must be integers 1..k.");
            g.push_back(size_t(l[i])-1);
        }
        const size_t k=1+*std::max_element(g.begin(),g.end());
        std::vector<size_t> sizes(k);
        for (auto label:g) ++sizes[label];
        require(k>=2 && *std::min_element(sizes.begin(),sizes.end())>0, "Use at least two nonempty groups numbered 1..k.");
        mass.resize(n); shares.resize(k); totals.resize(periods); ratios.resize(periods);
        for (size_t t=0;t<periods;++t) {
            const double* A=W+t*n*n;
            for (size_t i=0;i<n;++i) {
                require(A[i*n+i]==0, "Diagonal of W must be zero.");
                for (size_t j=0;j<i;++j) {
                    double w=A[i*n+j];
                    require(std::isfinite(w) && w>=0 && w==A[j*n+i], "W must be finite, symmetric and nonnegative.");
                    totals[t]+=w;
                    mass[i]+=w; mass[j]+=w;
                    if (g[i]!=g[j]) ratios[t]+=w;
                }
            }
            require(totals[t]>0, "Empty period in W.");
            ratios[t]/=totals[t];
        }
        const double sum=std::accumulate(mass.begin(),mass.end(),0.0);
        require(std::isfinite(sum), "Weights too large. Rescale W.");
        for (size_t i=0;i<n;++i) shares[g[i]]+=(mass[i]/=sum);
    }
    // Only edges incident to a or b can change. The edge between them stays cut.
    void trial(size_t a, size_t b, Vec& next) const {
        for (size_t t=0;t<periods;++t) {
            auto A=W+t*n*n;
            double delta=0;
            for (size_t v=0;v<n;++v) {
                if (v==a || v==b) continue;
                int sign=int(g[v]==g[a])-int(g[v]==g[b]);
                delta+=sign*(A[a*n+v]-A[b*n+v]);
            }
            next[t]=ratios[t]+delta/totals[t];
        }
    }
};

void score(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    require(nrhs==3 && nlhs>=1 && nlhs<=3,scoreHelp);
    Graph G(in[0],in[1]);
    out[0]=column({objective(G.ratios,scalar(in[2],1))});
    if (nlhs>1) out[1]=column(G.ratios);
    if (nlhs>2) out[2]=column(G.shares);
}
constexpr auto replayHelp="[g,H,stats]=flowcut_replay(W,g,pairs,lambda,bounds)";
template<bool replay> void optimize(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    require(nrhs==(replay?5:7) && nlhs>=1 && nlhs<=3,replay ? replayHelp : refineHelp);
    Graph G(in[0],in[1]);
    const double* pairs=replay ? dense(in[2]) : nullptr;
    if (replay) require(bxGetNumberOfDimensions(in[2])==2 && bxGetN(in[2])==2,
                        "pairs must be an m-by-2 matrix of 1-based indices.");
    size_t budget=replay ? size_t(bxGetM(in[2])) : size_t(scalar(in[2],10000000,true));
    int mode=replay ? 0 : int(scalar(in[3],3,true));
    double lambda=scalar(in[replay?3:4],1);
    auto bounds=dense(in[replay?4:5]);
    require(bxGetNumberOfElements(in[replay?4:5])==2 && bounds[0]>=0 && bounds[0]<=bounds[1] && bounds[1]<=1,
            "bounds must be [lower upper] in [0,1].");
    auto valid=[&](double x){return x>=bounds[0]-eps && x<=bounds[1]+eps;};
    for (double s:G.shares) require(valid(s),"Initial partition violates bounds.");
    std::mt19937 rng(replay ? 0U : static_cast<unsigned>(scalar(in[6],4294967295.0,true)));
    std::uniform_int_distribution<size_t> uniform(0,G.n-1);
    std::discrete_distribution<size_t> weighted(G.mass.begin(),G.mass.end());
    std::uniform_real_distribution<double> coin(0,1);
    Vec next(G.periods), history{objective(G.ratios,lambda)};
    size_t draws=0,accepted=0,attempts=0,scored=0;
    auto pairIndex=[&](double x) {
        require(x>=1 && x<=G.n && x==std::floor(x),"Index outside 1..n in pairs.");
        return size_t(x)-1;
    };
    while (history.size()<=budget) {
        // Bound rejection sampling even if no feasible pair has positive probability.
        if (!replay && ++attempts>10000) break;
        size_t a,b;
        if (replay) {
            a=pairIndex(pairs[draws]); b=pairIndex(pairs[draws+budget]);
        } else {
            bool weightFirst=mode==1 || mode==2;
            if (mode==3) weightFirst=coin(rng)<1.0-double(history.size()-1)/budget;
            a=weightFirst ? weighted(rng) : uniform(rng);
            b=mode==2 ? weighted(rng) : uniform(rng);
        }
        ++draws;
        auto i=G.g[a], j=G.g[b];
        double d=G.mass[b]-G.mass[a];
        if (i==j || !valid(G.shares[i]+d) || !valid(G.shares[j]-d)) {
            if (replay) history.push_back(history.back());
            continue;
        }
        attempts=0;
        ++scored;
        G.trial(a,b,next);
        double cost=objective(next,lambda);
        double best=history.back();
        if (cost<best-eps) {
            std::swap(G.g[a],G.g[b]);
            G.shares[i]+=d; G.shares[j]-=d;
            G.ratios.swap(next); best=cost; ++accepted;
        }
        history.push_back(best);
    }
    Vec labels;
    for (auto l:G.g) labels.push_back(double(l+1));
    out[0]=column(labels);
    if (nlhs>1) out[1]=column(history);
    if (nlhs>2) out[2]=column({double(scored),double(draws),double(accepted),double(history.size()<=budget)});
}
template<bexfun_t fn>
void invoke(int nlhs,bxArray* out[],int nrhs,const bxArray* in[]) {
    try { fn(nlhs,out,nrhs,in); }
    catch (const std::exception& e) { bxErrMsgTxt(e.what()); }
    catch (...) { bxErrMsgTxt("Unexpected FlowCut error."); }
}
}
void btMetis(int,bxArray*[],int,const bxArray*[]);
void btNeighbors(int,bxArray*[],int,const bxArray*[]);
void btLocal(int,bxArray*[],int,const bxArray*[]);
void btCatalog(int,bxArray*[],int,const bxArray*[]);
extern "C" BEX_EXPORT bexfun_info_t* bxPluginFunctions() {
    static bexfun_info_t functions[]={
        {"flowcut_catalog",invoke<btCatalog>,
         "[J,counts]=flowcut_catalog(Z,F,L,month,border,[lambda beta gamma tolerance],k,workers=4)."},
        {"flowcut_local",invoke<btLocal>,
         "J=flowcut_local(g,Z,F,L,month,border,[lambda beta gamma tolerance],workers=4)."},
        {"flowcut_neighbors",invoke<btNeighbors>,
         "[Z,counts]=flowcut_neighbors(g,A,load,[minN maxN],[low high],radius,prune=1). Rows are feasible moves."},
        {"flowcut_metis",invoke<btMetis>,
         "[g,cut,counts]=flowcut_metis(A,k,seed=-1,algorithm=0,weighted=1,maxShare=0). 0=k-way, 1=recursive; g uses 1..k."},
        {"flowcut_score",invoke<score>,scoreHelp},
        {"flowcut_refine",invoke<optimize<false>>,refineHelp},
        {"flowcut_replay",invoke<optimize<true>>,replayHelp},
        {"",nullptr,nullptr}
    };
    return functions;
}
