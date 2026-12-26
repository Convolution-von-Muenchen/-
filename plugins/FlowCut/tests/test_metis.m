function test_metis()
% Two 5-cliques, two bridges. Verify the cut independently of label IDs.
A=blkdiag(ones(5),ones(5));
A(1,10)=1; A(10,1)=1; A(5,6)=1; A(6,5)=1;
[p,q]=metispart(sparse(A));
assert(isequal(sort([p q]),1:10) && length(p)==5 && sum(sum(A(p,q)))==2);
D=A-eye(10);
labels=metisdice(sparse(A),2);
assert(isequal(size(labels),[1 10]) && min(labels)==0 && max(labels)==1);
assert(isequal(labels,flowcut_metis(D,2,-1,0,0)'-1));
[row,ncut]=flowcut_mex('PartGraphKway',sparse(A),2);
assert(isequal(row,labels) && ncut==2);
[row,ncut]=flowcut_mex('PartGraphRecursive',sparse(A),2,struct('seed',42));
[a,b]=metispart(A,[],42);
assert(isequal(a,find(row==0)) && isequal(b,find(row==1)) && ncut==2);
% Bridge weights sum to 5, while their count stays at two.
F=10*D; F(1,10)=2; F(10,1)=2; F(5,6)=3; F(6,5)=3;
for method=0:1
    for w=0:1
        [g,c,sizes]=flowcut_metis(sparse(F),2,7,method,w);
        [h,d]=flowcut_metis(F,2,7,method,w);
        assert(isequal(g,h) && c==d && isequal(sizes,[5;5]));
        assert(c==2+3*w && sum(sum(F(g==1,g==2)))==5);
    end
end
% For a tiny problem the exact optima can be enumerated independently.
comb=nchoosek(1:10,5); optimum=inf;
for j=1:size(comb,1)
    z=zeros(10,1); z(comb(j,:))=1;
    optimum=min(optimum,sum(sum(F(z==0,z==1))));
end
assert(optimum==5 && c==optimum);
% Exercise the scripted high-level API, both sorts of repair, and replay.
W=zeros(10,10,2); W(:,:,1)=D; W(:,:,2)=F;
[z,state]=flowcut_partition(W,2,40,0.5,[0.3 0.7],0,2,2);
assert(isequal(sort(z),[ones(5,1);2*ones(5,1)]) && state.stats(1)==40);
assert(max(abs(state.ratios-[2/22;5/205]))<1e-11);
[z,edits]=flowcut_balance(D,[ones(7,1);2*ones(3,1)],2,[0.30 0.70]);
assert(sum(z==1)==5 && edits(1)==2);
T=[0,5,1,0;5,0,0,1;1,0,0,4;0,1,4,0];
[z,edits]=flowcut_balance(T,[1;1;2;2],2,[0.49 0.51]);
assert(edits(2)==1);
[z,H,s]=flowcut_replay(T,[1;2;1;2],[1 3;2 3;1 4],0.5,[0.1 0.9]);
assert(isequal(s,[2;3;1;0]) && max(abs(H-[9;9;2;2]/11))<1e-12);
% Invalid inputs must fail inside the host without disabling subsequent calls.
for j=1:10
    rejected=0;
    try
        if j==1, x=flowcut_metis(F(:,1:3),2);
        elseif j==2, x=flowcut_metis(sparse(triu(D)),2);
        elseif j==3, x=flowcut_metis(F/3,2);
        elseif j==4, x=flowcut_metis(A,2);
        elseif j==5, x=flowcut_metis(D,1);
        elseif j==6, x=flowcut_metis(zeros(4),2);
        elseif j==7, x=flowcut_metis(D,2,0,0,1,0.4);
        elseif j==8, x=flowcut_replay(T,[1;2;1;2],[1 5],0.5,[0.1 0.9]);
        elseif j==9, x=flowcut_mex('NodeND',A,2);
        else, x=flowcut_mex('PartGraphKway',A,2,struct('objtype','vol')); end
    catch
        rejected=1;
    end
    assert(rejected==1);
end
[~,cost]=flowcut_metis(sparse(F),2,7,1);
assert(cost==5);
disp('METIS, sparse/dense, exact small cut, balance, replay and input checks passed');
end
