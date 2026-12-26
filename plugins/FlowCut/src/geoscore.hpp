#pragma once
// Local and arbitrary assignments use the same objective. All inputs are
// read-only columns. Each run owns its caches, including monthly scratch.
#include "metis_core.hpp"
#include <array>
#include <future>
#include <numeric>
#include <thread>

namespace fc {
using Vector=std::vector<double>;
// Only pure C++ on workers. The caller joins every job before returning to
// the host, and the final order and reductions within each row are fixed.
template<class Fn>
void splitRows(size_t rows,size_t workers,Fn fn) {
    if (workers==1 || rows<256) { fn(0,rows); return; }
    std::vector<std::future<void>> jobs;
    for (size_t i=1;i<workers;++i)
        jobs.emplace_back(std::async(std::launch::async,fn,i*rows/workers,(i+1)*rows/workers));
    fn(0,rows/workers);
    for (auto& job:jobs) job.get();
}
struct CalendarScratch {
    Vector sum,peak,gap;
    explicit CalendarScratch(size_t m):sum(m),peak(m),gap(m) {}
};
struct CalendarScore {
    const size_t n, k, D, T, E, windows, stride;
    const double* F;
    const double* B;
    const double* cfg;
    std::vector<size_t> month,days;
    Vector L;
    size_t M;

    static void normalized(const double* p,size_t len) {
        double total=0;
        for (size_t i=0;i<len;++i) {
            ensure(p[i]>=0,"Weights and loads must be nonnegative.");
            total+=p[i];
        }
        ensure(std::abs(total-1)<1e-9,"Normalize each flow/load column and the border vector to unit sum.");
    }
    CalendarScore(size_t nodes,size_t groups,size_t dates,size_t times,const double* flows,
                  const double* loads,const double* months,const double* border,const double* params):
        n(nodes),k(groups),D(dates),T(times),E(n*(n-1)/2),windows(T/D),stride(D+1),
        F(flows),B(border),cfg(params),month(D),days(D) {
        ensure(cfg[0]>=0 && cfg[0]<=1 && cfg[1]>=0 && cfg[2]>=0 && std::isfinite(cfg[1]+cfg[2]) &&
               cfg[3]>=0 && cfg[3]<=1,"Invalid objective parameters.");
        ensure(double(n)*T+2.0*k*T<67108864.0,"Load cache exceeds 512 MiB.");
        for (size_t d=0;d<D;++d) {
            month[d]=size_t(integer(months[d],1,D,"Month IDs must be 1..M."))-1;
            ++days[month[d]];
            normalized(F+d*E,E);
        }
        M=*std::max_element(month.begin(),month.end())+1;
        days.resize(M);
        ensure(*std::min_element(days.begin(),days.end())>0,"Month IDs must be consecutive.");
        normalized(B,E);
        L.resize(n*T);
        for (size_t t=0;t<T;++t) {
            normalized(loads+t*n,n);
            for (size_t v=0;v<n;++v) L[v*T+t]=loads[t*n+v];
        }
    }
    double objective(const double* cuts,const Vector& loads,CalendarScratch& scratch) const {
        auto& sum=scratch.sum; auto& peak=scratch.peak; auto& gap=scratch.gap;
        std::fill(sum.begin(),sum.end(),0);
        std::fill(peak.begin(),peak.end(),0);
        std::fill(gap.begin(),gap.end(),0);
        double center=1.0/k;
        for (size_t d=0;d<D;++d) {
            size_t m=month[d];
            sum[m]+=cuts[d]; peak[m]=std::max(peak[m],cuts[d]);
            for (size_t t=d*windows;t<(d+1)*windows;++t) {
                double deviation=0;
                for (size_t c=0;c<k;++c)
                    deviation=std::max(deviation,std::abs(loads[c*T+t]-center));
                gap[m]+=std::max(0.0,deviation-cfg[3]);
            }
        }
        double value=0;
        for (size_t m=0;m<M;++m)
            value+=(1-cfg[0])*sum[m]/days[m]+cfg[0]*peak[m]+cfg[2]*gap[m]/(days[m]*windows);
        return value/M+cfg[1]*cuts[D];
    }
    void addLoad(Vector& loads,size_t v,size_t c) const {
        for (size_t t=0;t<T;++t) loads[c*T+t]+=L[v*T+t];
    }
    Vector local(const std::vector<size_t>& base,const double* Z,size_t rows,size_t workers) const {
        struct Move {size_t v,from,to;};
        ensure(double(n)*k*stride<67108864.0,"Link cache exceeds 512 MiB.");
        // The last column is the cut on the adjacency graph (border term).
        Vector links(n*k*stride),original(stride),loads(k*T),scores(rows);
        auto link=[&](size_t v,size_t c){ return links.data()+(v*k+c)*stride; };
        for (size_t d=0;d<stride;++d) {
            const double* col=d==D ? B : F+d*E;
            size_t pos=0;
            for (size_t u=0;u<n;++u) for (size_t v=u+1;v<n;++v,++pos) {
                double w=col[pos];
                link(u,base[v])[d]+=w;
                link(v,base[u])[d]+=w;
                if (base[u]!=base[v]) original[d]+=w;
            }
        }
        for (size_t i=0;i<n;++i) addLoad(loads,i,base[i]);
        if (rows<1024 || double(workers)*k*T>16777216) workers=1;
        auto solve=[&](size_t first,size_t last) {
        CalendarScratch scratch(M);
        Vector cuts(stride),trial(k*T);
        for (size_t h=first;h<last;++h) {
            std::array<Move,4> moves{};
            size_t count=0;
            for (size_t i=0;i<n;++i) {
                size_t c=size_t(integer(Z[i*rows+h],1,k,"Invalid proposed label."))-1;
                if (c==base[i]) continue;
                ensure(count<moves.size(),"A row of Z changes more than four vertices.");
                moves[count++]={i,base[i],c};
            }
            cuts=original; trial=loads;
            for (size_t m=0;m<count;++m) {
                auto a=moves[m];
                auto src=link(a.v,a.from), dest=link(a.v,a.to);
                for (size_t d=0;d<stride;++d) cuts[d]+=src[d]-dest[d];
                for (size_t t=0;t<T;++t) {
                    double w=L[a.v*T+t];
                    trial[a.from*T+t]-=w; trial[a.to*T+t]+=w;
                }
                // Single-node deltas both used the other endpoint's OLD label.
                // Restore the joint edge's exact contribution for this pair.
                for (size_t q=0;q<m;++q) {
                    auto b=moves[q];
                    int coeff=int(a.to!=b.to)+int(a.from!=b.from)-int(a.to!=b.from)-int(a.from!=b.to);
                    if (!coeff) continue;
                    const size_t u=b.v,v=a.v; // moves are sorted by vertex
                    size_t pos=u*(2*n-u-1)/2+v-u-1;
                    for (size_t d=0;d<D;++d) cuts[d]+=coeff*F[d*E+pos];
                    cuts[D]+=coeff*B[pos];
                }
            }
            scores[h]=objective(cuts.data(),trial,scratch);
        }
        };
        splitRows(rows,workers,solve);
        return scores;
    }

    // Arbitrary partitions: pack the separation indicators of eight pairs
    // in a byte. Cache all subset sums for just ONE block of edges at a time.
    // A batch of 2048 trial maps shares that table across all days and B.
    Vector blocks(const double* Z,size_t rows) const {
        CalendarScratch scratch(M);
        constexpr size_t width=8, patterns=1u<<width;
        ensure(stride*(patterns+width)<33554432,"Too many daily periods.");
        const size_t batch=std::min(size_t(2048),size_t(8388608)/std::max(n,stride));
        ensure(batch>0,"Input dimensions too large.");
        Vector lookup(patterns*stride),weights(width*stride),cuts(batch*stride),loads(k*T),scores(rows);
        std::vector<unsigned char> key(batch);
        std::vector<int> labels(batch*n);
        for (size_t first=0;first<rows;first+=batch) {
            size_t count=std::min(rows-first,batch);
            for (size_t i=0;i<n;++i) for (size_t j=0;j<count;++j)
                labels[i*count+j]=int(integer(Z[i*rows+first+j],1,k,"Invalid catalog label."))-1;
            std::fill_n(cuts.begin(),count*stride,0.0);
            size_t u=0,v=1;
            for (size_t e=0;e<E;e+=width) {
                std::fill_n(key.begin(),count,0);
                for (size_t b=0;b<std::min(width,E-e);++b) {
                    const int *a=labels.data()+u*count,*z=labels.data()+v*count;
                    for (size_t j=0;j<count;++j) key[j]|=unsigned(a[j]!=z[j])<<b;
                    if (++v==n) { ++u; v=u+1; }
                    double* col=weights.data()+b*stride;
                    for (size_t d=0;d<D;++d) col[d]=F[d*E+e+b];
                    col[D]=B[e+b];
                    // mask = lower bits + this bit, so all parents exist.
                    size_t span=size_t(1)<<b;
                    for (size_t h=0;h<span;++h) {
                        const double* src=lookup.data()+h*stride;
                        double* dst=lookup.data()+(h+span)*stride;
                        for (size_t d=0;d<stride;++d) dst[d]=src[d]+col[d];
                    }
                }
                for (size_t j=0;j<count;++j) if (key[j]) {
                    auto x=lookup.data()+stride*key[j], y=cuts.data()+stride*j;
                    for (size_t d=0;d<stride;++d) y[d]+=x[d];
                }
            }
            for (size_t j=0;j<count;++j) {
                std::fill(loads.begin(),loads.end(),0);
                for (size_t i=0;i<n;++i) addLoad(loads,i,labels[i*count+j]);
                scores[first+j]=objective(cuts.data()+j*stride,loads,scratch);
            }
        }
        return scores;
    }
};
} // namespace fc
