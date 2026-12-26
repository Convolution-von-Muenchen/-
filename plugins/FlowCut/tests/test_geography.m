function test_geography()
% A path where moving vertex 4, then 5 as a joint pair makes a connected
% group, although 5 by itself has no original neighbour in group 1.
A=diag(ones(8,1),1); A=A+A'; g=[1 1 1 2 2 2 2 2 2];
[Z,S]=flowcut_neighbors(g,A,ones(9,1),[3 6],[0 1],2,1);
[Y,Q]=flowcut_neighbors(g,sparse(A),ones(9,1),[3 6],[0 1],2,0);
assert(isequal(Z,Y) && sum(Q(:,1))==45 && sum(S(:,2))<45 && size(Z,1)==2);
assert(any(all(bsxfun(@eq,Z,[1 1 1 1 1 2 2 2 2]),2)));
Z=[g;Z;3-g];
m.adj=A; m.mass=ones(9,1); m.sizes=[3 6];m.bounds=[0 1];
m.month=[1;1;2]; m.params=[0.4 0.6 2 0.04];
m.flow=reshape(1:108,36,3); m.flow=bsxfun(@rdivide,m.flow,sum(m.flow,1));
m.loads=reshape(2:55,9,6);m.loads=bsxfun(@rdivide,m.loads,sum(m.loads,1));
[a,b]=find(tril(ones(9),-1));m.border=A(a+(b-1)*9)/8;
[v,stat]=flowcut_catalog(Z,m.flow,m.loads,m.month,m.border,m.params,2);
u=flowcut_local(g,Z(1:3,:),m.flow,m.loads,m.month,m.border,m.params);
assert(max(abs(u-v(1:3)))<1e-12 && abs(v(1)-v(4))<1e-12 && stat(2)==6);
for j=1:4
    h=Z(j,:);cut=double(h(a)~=h(b));cut=reshape(cut,1,[]);
    C=cut*m.flow; E=max(abs(double(h==1)*m.loads-0.5)-0.04,0);
    score=0.6*cut*m.border+0.5*(0.6*mean(C(1:2))+0.4*max(C(1:2))+C(3))+mean(E(1:4))+mean(E(5:6));
    assert(abs(v(j)-score)<1e-12);
end
[h,cost,path]=flowcut_solve(Z,m,2);
assert(cost<=min(v)+1e-12 && isequal(h,path(end,4:end)));
% >64 nodes, fallback to general block sums and queue-based connectivity.
A=diag(ones(64,1),1);A=A+A';g=[ones(1,32) 2*ones(1,33)];
Z=flowcut_neighbors(g,sparse(A),ones(65,1),[5 50],[0 1],1,1);
assert(size(Z,1)==2);
F=ones(2080,1)/2080;L=ones(65,1)/65;
v=flowcut_catalog(Z,F,L,1,F,[0 0 0 0],2);
u=flowcut_local(g,Z,F,L,1,F,[0 0 0 0]);
assert(max(abs(u-v))<1e-12 && abs(v(1)-sum(Z(1,:)==1)*sum(Z(1,:)==2)/2080)<1e-12);
for j=1:3
    caught=0;
    try
        if j==1, x=flowcut_catalog(Z,2*F,L,1,F,[0 0 0 0],2);
        elseif j==2, x=flowcut_local(g,3-g,F,L,1,F,[0 0 0 0]);
        else, x=flowcut_neighbors(g,A,ones(65,1),[5 50],[0 1],5,1);end
    catch
        caught=1;
    end
    assert(caught);
end
disp('Geographic search, cached and local scores, fallback and input checks passed');
end
