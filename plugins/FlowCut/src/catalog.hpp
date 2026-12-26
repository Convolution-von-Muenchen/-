#pragma once
#include "geoscore.hpp"
#include <cstdint>
#include <unordered_map>

namespace fc {
using GroupBits=std::uint64_t;
inline size_t trailing(GroupBits bits) {
#if defined(__GNUC__) || defined(__clang__)
    return size_t(__builtin_ctzll(bits));
#else
    size_t n=0;
    while (!(bits&1)) { ++n; bits>>=1; }
    return n;
#endif
}

// Rather than accumulating a cut independently on every map, compute the
// total weight minus the sum of within-group weights. Identical groups in
// different maps (including renamed groups) share their full time series.
// Each row remains independent; using multiple workers does not reorder
// arithmetic within a row. No global state or pointer survives the call.
inline Vector catalog(const CalendarScore& m,const double* Z,size_t rows,size_t workers,
                      size_t& computed,size_t& tiles) {
    size_t width=m.stride+m.T;
    // Keep group features under 160 MiB, and the transposed flows under
    // 128 MiB. Use the general block-sum path for larger node sets.
    size_t maxGroups=20971520/width;
    if (m.n>64 || maxGroups<2*m.k || double(m.E)*m.stride>16777216.0)
        return m.blocks(Z,rows);
    Vector result(rows),pairs(m.E*m.stride),total(m.stride);
    for (size_t d=0;d<m.stride;++d) {
        auto x=d==m.D?m.B:m.F+d*m.E;
        for (size_t e=0;e<m.E;++e) {
            total[d]+=x[e];
            pairs[e*m.stride+d]=x[e];
        }
    }
    std::vector<GroupBits> byGroup(m.k);
    for (size_t first=0;first<rows;) {
        size_t end=std::min(rows,first+65536);
        std::vector<GroupBits> unique;
        std::unordered_map<GroupBits,size_t> ids;
        std::vector<size_t> ref;
        ref.reserve((end-first)*m.k);
        size_t last=first;
        for (;last<end && unique.size()+m.k<=maxGroups;++last) {
            std::fill(byGroup.begin(),byGroup.end(),0);
            for (size_t v=0;v<m.n;++v) {
                auto c=integer(Z[v*rows+last],1,m.k,"Invalid catalog label.")-1;
                byGroup[c]|=GroupBits(1)<<v;
            }
            for (auto subset:byGroup) {
                auto r=ids.emplace(subset,unique.size());
                if (r.second) unique.push_back(subset);
                ref.push_back(r.first->second);
            }
        }
        ++tiles; computed+=unique.size();
        Vector features(width*unique.size(),0.0);
        splitRows(unique.size(),workers,[&](size_t a,size_t b) {
            for (size_t id=a;id<b;++id) {
                double* data=features.data()+id*width;
                GroupBits left=unique[id];
                while (left) {
                    size_t u=trailing(left);
                    left&=left-1;
                    for (size_t t=0;t<m.T;++t) data[m.stride+t]+=m.L[u*m.T+t];
                    for (GroupBits sub=left;sub;sub&=sub-1) {
                        size_t v=trailing(sub);
                        size_t e=u*(2*m.n-u-1)/2+v-u-1;
                        auto col=pairs.data()+e*m.stride;
                        for (size_t d=0;d<m.stride;++d) data[d]+=col[d];
                    }
                }
            }
        });
        splitRows(last-first,workers,[&](size_t a,size_t b) {
            CalendarScratch scratch(m.M);
            Vector cuts(m.stride),loads(m.k*m.T);
            for (size_t i=a;i<b;++i) {
                cuts=total;
                for (size_t c=0;c<m.k;++c) {
                    auto data=features.data()+width*ref[i*m.k+c];
                    for (size_t d=0;d<m.stride;++d) cuts[d]-=data[d];
                    std::copy_n(data+m.stride,m.T,loads.data()+m.T*c);
                }
                for (auto& w:cuts) w=std::max(0.0,w);
                result[first+i]=m.objective(cuts.data(),loads,scratch);
            }
        });
        first=last;
    }
    return result;
}
} // namespace fc
