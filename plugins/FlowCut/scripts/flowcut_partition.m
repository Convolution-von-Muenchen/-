function [g,info]=flowcut_partition(W,k,budget,lambda,bounds,seed,mode,init)
% A complete fixed-size partition from one graph or a stack of training graphs.
% init = 0 structure only, 1 integer weights, 2 weights + two balance targets.
% mode = 0 uniform, 1 weight first, 2 weight both, 3 linear mixture.
if nargin<3, budget=1600; end
if nargin<4, lambda=0.5; end
if nargin<5, bounds=[0,1]; end
if nargin<6, seed=0; end
if nargin<7, mode=2; end
if nargin<8, init=1; end
assert(numel(bounds)==2 && bounds(1)>=0 && bounds(1)<=1/k && bounds(2)>=1/k && bounds(2)<=1);
assert(isscalar(init) && any(init==[0 1 2]));
assert(all(isfinite(W(:))) && min(W(:))>=0);
% W must contain only training days. Keep the edge counts integral for METIS.
A=sum(W,3);
cap=0;
if init==2, cap=bounds(2); end
[raw,cut,sizes]=flowcut_metis(sparse(A),k,seed,0,double(init>0),cap);
[start,changes,target]=flowcut_balance(A,raw,k,bounds);
[g,H,s]=flowcut_refine(W,start,budget,mode,lambda,bounds,seed);
[J,r,v]=flowcut_score(W,g,lambda);
assert(abs(J-H(end))<1e-10 && isequal(sort(g),sort(start)));
assert(min(v)>=bounds(1)-1e-12 && max(v)<=bounds(2)+1e-12);
if s(4)~=0, warning('Search stopped early after repeated infeasible proposals.'); end
info=struct('raw',raw,'rawCut',cut,'rawSizes',sizes,'initial',start,'target',target,...
    'changes',changes,'history',H,'stats',s,'J',J,'ratios',r,'shares',v);
end
