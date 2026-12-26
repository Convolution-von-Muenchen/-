function [g,H,stats]=flowcut_batch(W,start,pairs,lambda,bounds,block)
% Vectorized implementation in Baltamatica M code.
% Preserve sequential greedy semantics: commit only the first improvement in
% a block. Re-test its suffix with the updated partition and cache.
if nargin<6, block=128; end
g=start(:); n=numel(g); T=size(W,3); k=max(g); L=size(pairs,1);
assert(block>=1 && block==floor(block) && n==size(W,1) && n==size(W,2));
assert(size(pairs,2)==2 && all(pairs(:)>=1) && all(pairs(:)<=n) && all(pairs(:)==floor(pairs(:))));
assert(k>=2 && k<=n && all(g==floor(g)) && min(g)==1);
assert(all(isfinite(W(:))) && min(W(:))>=0 && lambda>=0 && lambda<=1);
assert(numel(bounds)==2 && bounds(1)>=0 && bounds(1)<=bounds(2) && bounds(2)<=1);
for t=1:T
    A=W(:,:,t); assert(isequal(A,A') && all(diag(A)==0));
end
B=double(bsxfun(@eq,g,1:k)); assert(all(sum(B,1)>0));
D=reshape(W,n*n,T); den=sum(D,1)/2; assert(min(den)>0);
mass=sum(sum(W,3),2); mass=mass/sum(mass);
vol=B'*mass; lo=bounds(1)-1e-12; hi=bounds(2)+1e-12;
assert(min(vol)>=lo && max(vol)<=hi);
mask=double(bsxfun(@ne,g,g'));
r=(mask(:)'*D)./(2*den); J=(1-lambda)*mean(r)+lambda*max(r);
% C(v+n*(c-1),t) is the connection of node v to group c on day t.
X=reshape(permute(W,[1 3 2]),n*T,n)*B;
C=reshape(permute(reshape(X,n,T,k),[1 3 2]),n*k,T);
H=zeros(L+1,1); H(1)=J;
pos=1; scored=0; accepted=0; trials=0;
while pos<=L
    last=min(pos+block-1,L);
    a=pairs(pos:last,1); b=pairs(pos:last,2);
    i=g(a); j=g(b); d=mass(b)-mass(a);
    x=vol(i)+d; y=vol(j)-d;
    ok=find(i~=j & x>=lo & y>=lo & x<=hi & y<=hi);
    if isempty(ok)
        H(pos+1:last+1)=J; pos=last+1; continue;
    end
    a=a(ok); b=b(ok); i=i(ok); j=j(ok);
    delta=C(a+n*(i-1),:)-C(a+n*(j-1),:)+C(b+n*(j-1),:)-C(b+n*(i-1),:)+2*D(a+n*(b-1),:);
    R=bsxfun(@plus,r,bsxfun(@rdivide,delta,den));
    costs=(1-lambda)*mean(R,2)+lambda*max(R,[],2);
    hits=find(costs<J-1e-12);
    trials=trials+numel(ok);
    if isempty(hits)
        H(pos+1:last+1)=J; scored=scored+numel(ok); pos=last+1;
    else
        q=hits(1); stop=pos+ok(q)-1; scored=scored+q; accepted=accepted+1;
        if stop>pos, H(pos+1:stop)=J; end
        J=costs(q); r=R(q,:); H(stop+1)=J;
        u=a(q); v=b(q); left=i(q); right=j(q);
        g(u)=right; g(v)=left; vol(left)=x(ok(q)); vol(right)=y(ok(q));
        diff=D((1:n)+n*(v-1),:)-D((1:n)+n*(u-1),:);
        il=(1:n)+n*(left-1); ir=(1:n)+n*(right-1);
        C(il,:)=C(il,:)+diff; C(ir,:)=C(ir,:)-diff;
        pos=stop+1;
    end
end
% stats(5) counts actual candidate evaluations, including discarded suffixes.
stats=[scored;L;accepted;0;trials];
end
