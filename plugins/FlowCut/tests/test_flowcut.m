function test_flowcut()
% Exact small examples, multiple time slices and an infeasible neighborhood.
A=[0,5,1,0;5,0,0,1;1,0,0,4;0,1,4,0];
g=[1;2;1;2];
[J,r,v]=flowcut_score(A,g,0.5);
assert(abs(J-9/11)<1e-12 && abs(r-J)<1e-12 && max(abs(v-0.5))<1e-12);
for mode=0:3
    [h,H,s]=flowcut_refine(A,g,100,mode,0.5,[0.15,0.85],1);
    assert(abs(H(end)-2/11)<1e-12 && abs(H(1)-J)<1e-12);
    assert(s(1)==100 && s(4)==0 && isequal(sort(h),sort(g)));
end
W=zeros(4,4,2); W(:,:,1)=A; W(:,:,2)=A([1 3 2 4],[1 3 2 4]);
[J,r]=flowcut_score(W,g,0.5);
assert(max(abs(r-[9;2]/11))<1e-12 && abs(J-(0.5+9/11)/2)<1e-12);
% The only positive-weight vertices share a label. Double weighting cannot swap.
B=zeros(4); B(1,3)=1; B(3,1)=1;
[h,H,s]=flowcut_refine(B,g,10,2,0.5,[0,1],1);
assert(s(1)==0 && s(4)==1 && isequal(h,g) && numel(H)==1);
disp('FlowCut small tests passed');
end
