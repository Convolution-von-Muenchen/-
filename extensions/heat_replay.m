function heat_replay()
source=fopen('experiments/study/data/school.txt','r');
assert(source>=0);
events=fscanf(source,'%f',[329,Inf])';
fclose(source);
if ~exist('tmp','dir'), mkdir('tmp'); end
target=fopen('tmp/school_heat.bin','wb');
assert(target>=0);
for day=3:5
    contact=zeros(329);
    for past=1:day-1
        contact=contact+events((past-1)*329+(1:329),:);
    end
    edges=double(contact>0);
    scale=1./sqrt(max(1,sum(edges,2)));
    normalized=(scale*scale').*edges;
    [vectors,values]=eig((normalized+normalized')/2);
    for tau=[.25 .5 1 2 4 8 16]
        kernel=(vectors.*exp(tau*(diag(values)'-1)))*vectors';
        fwrite(target,kernel','double');
    end
end
fclose(target);
disp('HEAT_OK');
end
