function [g,changes,target]=flowcut_balance(A,raw,k,bounds)
% Repair a provisional cut on the aggregate training graph.
% First fill size deficits, then swap across groups without changing counts.
% Break ties in the volume violation by the change in aggregate cut weight.
n=size(A,1); g=raw(:); lo=bounds(1); hi=bounds(2);
assert(n==size(A,2) && k==floor(k) && k>=2 && k<=n);
assert(numel(g)==n && all(g==floor(g)) && min(g)>=1 && max(g)<=k);
assert(numel(bounds)==2 && lo>=0 && lo<=1/k && hi>=1/k && hi<=1);
A=full(A);
assert(isequal(A,A') && all(diag(A)==0) && min(A(:))>=0 && isfinite(sum(A(:))) && sum(A(:))>0);
mass=sum(A,2)/sum(A(:));
if max(mass)>hi+1e-12, error('One vertex exceeds the volume cap.'); end
B=double(bsxfun(@eq,g,1:k)); counts=sum(B,1)';
% Give the larger groups to the currently largest parts; break ties by label.
target=floor(n/k)*ones(k,1);
[~,order]=sort(-counts+(1:k)'/(k+1));
extra=mod(n,k);
if extra>0, target(order(1:extra))=target(order(1:extra))+1; end
bad=@(x) max(0,lo-x)+max(0,x-hi);
changes=[0;0];
while true
    B=double(bsxfun(@eq,g,1:k));
    counts=sum(B,1)'; v=B'*mass;
    resize=any(counts~=target);
    if ~resize && max(bad(v))<=1e-12, break; end
    H=A*B;
    if resize
        % Enumerate (vertex, destination group) moves that repair one deficit.
        [a,j]=find(bsxfun(@and,counts(g)>target(g),(counts<target)'));
        i=g(a); d=-mass(a);
        dc=H(a+n*(i-1))-H(a+n*(j-1));
    else
        % For swaps we must exclude the edge joining the two swapped vertices.
        [a,b]=find(triu(bsxfun(@ne,g,g'),1));
        i=g(a); j=g(b); d=mass(b)-mass(a);
        dc=H(a+n*(i-1))-H(a+n*(j-1))+H(b+n*(j-1))-H(b+n*(i-1))+2*A(a+n*(b-1));
    end
    violation=bad(v(i)+d)+bad(v(j)-d)-bad(v(i))-bad(v(j));
    best=min(violation);
    if ~resize && (best>=-1e-14 || changes(2)>=n*n)
        error('Volume repair stalled. Try a different initial partition or review bounds.');
    end
    tied=find(violation<=best+1e-15);
    [~,pick]=min(dc(tied)); p=tied(pick);
    g(a(p))=j(p);
    if resize
        changes(1)=changes(1)+1;
    else
        g(b(p))=i(p);
        changes(2)=changes(2)+1;
    end
end
end
