#pragma once
// Exact radius-r reassignment on a geographic graph. No heuristic truncation.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <vector>

namespace geo {
using Mask = std::uint64_t;
using Graph = std::vector<std::vector<int>>;
struct Move { int v, from, to, distance; };
struct Stats { std::uint64_t all=0, reached=0, bounded=0, feasible=0; };
inline void require(bool ok,const char* what) {
    if (!ok) throw std::invalid_argument(what);
}

// A nonempty bit mask; fast path for up to 64 vertices.
inline int first(Mask m) {
#if defined(__GNUC__) || defined(__clang__)
    return __builtin_ctzll(m);
#else
    int i=0; while ((m&1)==0) { ++i; m>>=1; } return i;
#endif
}
inline Mask bit(int v) { return Mask(1)<<v; }

class Neighborhood {
    const Graph& adj;
    const std::vector<int> base;
    std::vector<int> label;
    const std::vector<double>& mass;
    const int n,k,low,high,maxRadius;
    const double lo,hi;
    const bool prune;
    std::vector<int> size, queue;
    std::vector<double> volume;
    std::vector<Mask> neighbors, members;
    std::vector<int> mark;
    int stamp=0;
    std::vector<Move> moves;
    std::array<Move,4> active{};
    int radius=0;
    bool canPrune=false;

    bool connected(int c) {
        if (size[c]<1) return false;
        if (n<=64) {
            Mask todo=members[c];
            Mask frontier=todo&(-todo);
            while (frontier) {
                int v=first(frontier);
                todo&=~bit(v);
                frontier=(frontier|neighbors[v])&todo;
            }
            return todo==0;
        }
        // Same test for larger graphs, without constructing an n-by-n matrix.
        if (stamp==std::numeric_limits<int>::max()) {
            std::fill(mark.begin(),mark.end(),0); stamp=0;
        }
        ++stamp;
        int start=int(std::find(label.begin(),label.end(),c)-label.begin());
        queue[0]=start; mark[start]=stamp;
        int tail=1;
        for (int head=0;head<tail;++head) {
            for (int w:adj[queue[head]]) if (label[w]==c && mark[w]!=stamp) {
                mark[w]=stamp; queue[tail++]=w;
            }
        }
        return tail==size[c];
    }
    // Moves are in (destination,vertex) order, as in column-major find.
    // Once no more vertices can enter c, test their attachment in a SUPERSET
    // of the final group: all original members, even those that leave, plus
    // all arrivals. Failed attachment here implies failure after departures.
    bool attached(int begin,int end) const {
        unsigned left=0;
        for (int i=begin;i<end;++i) if (active[i].distance!=1) left|=1u<<i;
        if (!left) return true;
        for (;;) {
            unsigned old=left;
            for (int i=begin;i<end;++i) if (left&(1u<<i)) {
                for (int j=begin;j<end;++j) if (!(left&(1u<<j))) {
                    int u=active[i].v, v=active[j].v;
                    bool link=n<=64 ? (neighbors[u]&bit(v))!=0 :
                        std::find(adj[u].begin(),adj[u].end(),v)!=adj[u].end();
                    if (link) { left&=~(1u<<i); break; }
                }
            }
            if (left==0 || old==left) return left==0;
        }
    }

    void evaluate() {
        auto& s=stats[radius-1];
        ++s.reached;
        std::array<int,8> touched{};
        int count=0;
        for (int i=0;i<radius;++i) {
            const auto& m=active[i];
            for (int c:{m.from,m.to}) {
                if (size[c]<low || size[c]>high || volume[c]<lo || volume[c]>hi) return;
                if (std::find(touched.begin(),touched.begin()+count,c)==touched.begin()+count)
                    touched[count++]=c;
            }
        }
        ++s.bounded;
        for (int j=0;j<count;++j) if (!connected(touched[j])) return;
        ++s.feasible;
        // Store just the changes. The host allocates the final output once.
        require(accepted.size()<size_t(1073741824)/(sizeof(active)+sizeof(int)+sizeof(double)*size_t(n)),
                "Feasible output would exceed 1 GiB. Reduce the radius.");
        accepted.push_back(active);
        lengths.push_back(radius);
    }

    void visit(int next,int depth,int begin,int needed) {
        if (depth==radius) {
            if (!canPrune || attached(begin,depth)) evaluate();
            return;
        }
        if (depth>=4) throw std::logic_error("Unexpected search depth.");
        const int last=int(moves.size())-(radius-depth);
        bool closed=false;
        for (int p=next;p<=last;++p) {
            const auto& m=moves[p];
            int firstArrival=begin, farthest=needed;
            if (depth && active[depth-1].to!=m.to) {
                if (canPrune && !closed && !attached(begin,depth)) break;
                closed=true;
                firstArrival=depth; farthest=0;
            }
            if (label[m.v]!=base[m.v]) continue; // cannot move a vertex twice
            if (canPrune) {
                farthest=std::max(farthest,m.distance);
                if (farthest>radius-firstArrival) continue;
            }
            active[depth]=m;
            auto oldFrom=volume[m.from],oldTo=volume[m.to];
            --size[m.from]; ++size[m.to];
            volume[m.from]-=mass[m.v]; volume[m.to]+=mass[m.v];
            label[m.v]=m.to;
            if (n<=64) { members[m.from]^=bit(m.v); members[m.to]^=bit(m.v); }
            visit(p+1,depth+1,firstArrival,farthest);
            if (n<=64) { members[m.from]^=bit(m.v); members[m.to]^=bit(m.v); }
            label[m.v]=m.from;
            volume[m.from]=oldFrom; volume[m.to]=oldTo;
            ++size[m.from]; --size[m.to];
        }
    }
public:
    std::vector<Stats> stats;
    std::vector<std::array<Move,4>> accepted;
    std::vector<int> lengths;
    Neighborhood(const Graph& graph,const std::vector<int>& input,const std::vector<double>& weights,
                 int minSize,int maxSize,double minVolume,double maxVolume,int R,bool optimize)
        :adj(graph),base(input),label(input),mass(weights),n(int(input.size())),
         k(1+*std::max_element(input.begin(),input.end())),low(minSize),high(maxSize),maxRadius(R),
         lo(minVolume-1e-12),hi(maxVolume+1e-12),prune(optimize),size(k),queue(n),volume(k),
         neighbors(n),members(k),mark(n),stats(R) {
        require(k>=2 && k<=n && low>=1 && low<=high && minVolume>=0 && maxVolume<=1 &&
                minVolume<=maxVolume && maxRadius>=1 && maxRadius<=4,"Invalid group limits.");
        for (int i=0;i<n;++i) {
            int c=base[i];
            ++size[c]; volume[c]+=mass[i];
            if (n<=64) {
                members[c]|=bit(i);
                for (int w:adj[i]) neighbors[i]|=bit(w);
            }
        }
        for (int c=0;c<k;++c) {
            require(size[c]>=low && size[c]<=high && volume[c]>=lo && volume[c]<=hi &&
                    connected(c),"Starting groups must be connected and satisfy both bounds.");
        }
        long double total=1;
        for (int r=1;r<=R;++r) {
            total=total*(n-r+1)*(k-1)/r;
            require(total<=500000000.0L,"Too many moves for a single call. Reduce radius.");
            stats[r-1].all=std::uint64_t(total+0.5L);
        }
        for (int c=0;c<k;++c) {
            std::vector<int> distance(n,n+1);
            int tail=0;
            for (int v=0;v<n;++v) if (base[v]==c) {
                queue[tail++]=v; distance[v]=0;
            }
            for (int h=0;h<tail;++h) {
                int v=queue[h];
                for (int w:adj[v]) if (distance[w]==n+1) {
                    distance[w]=distance[v]+1; queue[tail++]=w;
                }
            }
            for (int v=0;v<n;++v) if (base[v]!=c) moves.push_back({v,base[v],c,distance[v]});
        }
        for (radius=1;radius<=maxRadius;++radius) {
            // If a whole final group could be newcomers, attachment is not necessary.
            canPrune=prune && low>radius;
            visit(0,0,0,0);
            if (!canPrune) require(stats[radius-1].reached==stats[radius-1].all,"Move count mismatch.");
        }
    }
    void output(double* dst) const {
        auto rows=accepted.size();
        for (int v=0;v<n;++v) std::fill_n(dst+v*rows,rows,double(base[v]+1));
        for (size_t i=0;i<rows;++i) for (int j=0;j<lengths[i];++j) {
            auto m=accepted[i][j];
            dst[i+rows*m.v]=double(m.to+1);
        }
    }
};
}
