#pragma once
// Platform-neutral METIS 5.2.1 binding. Matrix readers supply dense columns or CSC.
#include <metis.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <mutex>
#include <stdexcept>
#include <vector>

namespace fc {
using Ints = std::vector<idx_t>;
inline void ensure(bool ok, const char* msg) {
    if (!ok) throw std::invalid_argument(msg);
}
inline idx_t integer(double v, idx_t lo, idx_t hi, const char* msg) {
    ensure(v >= lo && v <= hi && std::floor(v)==v, msg);
    return static_cast<idx_t>(v);
}
struct Result {
    Ints labels, counts;
    idx_t cut;
};

// A is symmetric, so column j can be treated as adjacency row j.
// CSC row indices are zero based. We do not modify or transfer any host storage.
struct Adjacency {
    idx_t n;
    bool weighted;
    Ints offsets{0}, vertices, weights;
    idx_t sum = 0;
    explicit Adjacency(idx_t nodes, bool useWeights): n(nodes), weighted(useWeights) {
        ensure(n>=2, "A needs at least two vertices.");
    }
    void add(idx_t col, idx_t row, double w) {
        ensure(row>=0 && row<n, "Invalid sparse row index.");
        ensure(std::isfinite(w) && w>=0, "A needs nonnegative finite entries.");
        if (w==0) return;
        if (row==col) {
            ensure(!weighted, "Weighted graphs must have zero diagonal.");
            return; // metispart / metisdice use only off-diagonal structure
        }
        ensure(idx_t(vertices.size())==offsets.back() || vertices.back()<row,
               "Expected strictly increasing row indices per column.");
        constexpr idx_t exact = 9007199254740991LL;
        idx_t value = weighted ? integer(w,1,exact,"METIS requires positive integer edge weights.") : 1;
        ensure(sum<=exact-value, "Sum of stored weights exceeds exact double integer range.");
        sum+=value;
        vertices.push_back(row);
        weights.push_back(value);
    }
    void dense(const double* values) {
        ensure(values!=nullptr, "Missing dense values.");
        for (idx_t j=0;j<n;++j) {
            for (idx_t i=0;i<n;++i) add(j,i,values[j*n+i]);
            offsets.push_back(vertices.size());
        }
    }
    template<class I> void sparse(const I* jc, const I* ir, const double* values, size_t capacity) {
        ensure(jc && jc[0]==0 && size_t(jc[n])<=capacity,"Invalid sparse column pointers.");
        ensure(jc[n] && ir && values,"A must have at least one edge.");
        for (idx_t j=0;j<n;++j) {
            ensure(jc[j]<=jc[j+1] && jc[j+1]<=jc[n],"Invalid CSC offsets.");
            for (I p=jc[j];p<jc[j+1];++p) add(j,idx_t(ir[p]),values[p]);
            offsets.push_back(vertices.size());
        }
    }
    void validate() const {
        ensure(idx_t(offsets.size())==n+1 && !vertices.empty(),"A must have at least one off-diagonal edge.");
        // Validate the transpose by advancing one cursor per column. O(n+nnz).
        Ints cursor=offsets;
        for (idx_t i=0;i<n;++i) {
            for (idx_t p=offsets[i];p<offsets[i+1];++p) {
                auto j=vertices[p], q=cursor[j]++;
                ensure(q<offsets[j+1] && vertices[q]==i && weights[q]==weights[p],
                       "A must be symmetric in the selected weight mode.");
            }
        }
    }
    Result partition(double parts, double randomSeed, double algorithm, double maxShare=0) {
        validate();
        idx_t k=integer(parts,2,n,"k must be an integer from 2 to n.");
        idx_t seed=integer(randomSeed,-1,2147483647,"Use seed -1 or a nonnegative 32-bit integer.");
        idx_t recursive=integer(algorithm,0,1,"algorithm must be 0 (k-way) or 1 (recursive).");
        idx_t options[METIS_NOPTIONS], constraints=1, nodes=n;
        Ints vertexWeights;
        real_t imbalance[2]={};
        if (maxShare!=0) {
            ensure(weighted && maxShare>=1.0/k && maxShare<=1,
                   "maxShare needs weighted=1 and must lie in [1/k,1].");
            // For each vertex, constrain both its count and its incident volume.
            // The METIS bounds are targets; strict checking/repair is done separately.
            constraints=2;
            vertexWeights.resize(2*n);
            for (idx_t i=0;i<n;++i) {
                vertexWeights[2*i]=1;
                for (idx_t p=offsets[i];p<offsets[i+1];++p)
                    vertexWeights[2*i+1]+=weights[p];
            }
            imbalance[0]=real_t(std::max(1.001, std::ceil(double(n)/k)*k/n));
            imbalance[1]=real_t(std::max(1.001, maxShare*k));
        }
        Result r{Ints(n),Ints(k),0};
        // The bundled GKlib RNG has process-local state.
        static std::mutex lock;
        std::lock_guard<std::mutex> guard(lock);
        METIS_SetDefaultOptions(options);
        options[METIS_OPTION_SEED]=seed;
        options[METIS_OPTION_NUMBERING]=0;
        options[METIS_OPTION_OBJTYPE]=METIS_OBJTYPE_CUT;
        options[METIS_OPTION_ONDISK]=0;
        auto solve = recursive ? METIS_PartGraphRecursive : METIS_PartGraphKway;
        int status=solve(&nodes,&constraints,offsets.data(),vertices.data(),
                         constraints==2 ? vertexWeights.data() : nullptr,nullptr,
                         weights.data(),&k,nullptr,constraints==2 ? imbalance : nullptr,
                         options,&r.cut,r.labels.data());
        if (status!=METIS_OK) throw std::runtime_error("METIS partitioning failed.");
        idx_t cut=0;
        for (idx_t i=0;i<n;++i) {
            auto c=r.labels[i];
            ensure(c>=0 && c<k,"METIS returned an invalid part.");
            ++r.counts[c];
            for (idx_t p=offsets[i];p<offsets[i+1];++p) {
                auto j=vertices[p];
                if (j>i && c!=r.labels[j]) cut+=weights[p];
            }
        }
        ensure(cut==r.cut,"METIS cut differs from direct edge sum.");
        for (auto& c:r.labels) ++c;
        return r;
    }
};
}
