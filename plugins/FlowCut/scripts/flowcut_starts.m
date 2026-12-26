function position=flowcut_starts(ranked,count)
% Farthest-first traversal in pairwise co-membership distance, starting
% from the best row. Equal distances go to the earlier training rank.
n=size(ranked,2); p=size(ranked,1);
assert(count>=1 && count<=p && count==floor(count));
[a,b]=find(tril(ones(n),-1));
same=ranked(:,a)==ranked(:,b);
position=zeros(count,1);
position(1)=1;
distance=inf(p,1);
for j=2:count
    last=position(j-1);
    delta=sum(bsxfun(@ne,same,same(last,:)),2);
    distance=min(distance,delta);
    distance(last)=-1;
    [~,position(j)]=max(distance);
end
end
