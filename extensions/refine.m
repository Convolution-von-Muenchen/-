function refine()
% Search the full one- and two-zone neighbourhood for the 2025 monthly objective.
model.adj=matrix_file('data/adj.txt',64);
model.mass=matrix_file('tmp/mass.txt',64)';
model.mass=model.mass/sum(model.mass);
model.loads=matrix_file('tmp/duration.txt',64);
model.loads=(model.loads./sum(model.loads,2))';
model.flow=matrix_file('tmp/flows.txt',2016);
model.flow=(model.flow./sum(model.flow,2))';
model.month=matrix_file('tmp/months.txt',1);
[model.left,model.right]=find(tril(ones(64),-1));
model.border=model.adj(model.left+(model.right-1)*64)/138;
initial=matrix_file('tmp/seeds.txt',64);
scores=quality(initial,model);
[~,index]=min(scores);
current=initial(index,:);
trace=[];
audit=[];
for step=1:100
    choices=feasible(current,model);
    values=quality(choices,model);
    [best,selected]=min(values);
    cost=quality(current,model);
    trace=[trace;step size(choices,1) cost current];
    % Record each exact distance separately to check the single-move barrier.
    distance=sum(choices~=current,2);
    for radius=1:2
        local=values(distance==radius);
        if isempty(local), lowest=inf; else, lowest=min(local); end
        audit=[audit;step radius numel(local) sum(local<cost-1e-11) lowest];
    end
    fprintf('Iteration %d: %d options, J %.9f\n',step,size(choices,1),cost);
    if best>=cost-1e-11, break; end
    current=choices(selected,:);
end
assert(step<100);
handle=fopen('tmp/bt_trace.txt','w');
for index=1:size(trace,1)
    fprintf(handle,'%.16g ',trace(index,:));
    fprintf(handle,'\n');
end
fclose(handle);
handle=fopen('tmp/bt_neighborhood.txt','w');
assert(handle>=0);
for index=1:size(audit,1)
    fprintf(handle,'%d %d %d %d %.16g\n',audit(index,:));
end
fclose(handle);
disp('REFINE_OK');
end

function options=feasible(group,model)
[node,region]=find(group'~=(1:4));
changes=zeros(numel(node),64);
indices=(1:numel(node))'+(node-1)*numel(node);
changes(indices)=region-reshape(group(node),[],1);
[first,second]=find(tril(ones(numel(node)),-1));
keep=node(first)~=node(second);
options=group+[changes;changes(first(keep),:)+changes(second(keep),:)];
assert(size(options,1)==18336);
for label=1:4
    member=double(options==label);
    mass=member*model.mass;
    sizes=sum(member,2);
    marked=(sizes>=5 & sizes<=36 & mass>=.15-1e-12 & mass<=.35+1e-12);
    options=options(marked,:);
    member=member(marked,:)>0;
    [~,seed]=max(double(member),[],2);
    reached=false(size(member));
    reached((1:size(member,1))'+(seed-1)*size(member,1))=true;
    for iteration=1:64
        next=reached | (member & (double(reached)*model.adj>0));
        if isequal(reached,next),break;end
        reached=next;
    end
    options=options(all(member==reached,2),:);
end
end

function values=quality(groups,model)
values=zeros(size(groups,1),1);
for first=1:256:size(groups,1)
    rows=first:min(first+255,size(groups,1));
    block=groups(rows,:);
    different=double(block(:,model.left)~=block(:,model.right));
    cuts=different*model.flow;
    gap=zeros(size(block,1),size(model.loads,2));
    for label=1:4
        gap=max(gap,abs(double(block==label)*model.loads-.25));
    end
    average=zeros(size(block,1),1);
    for month=1:12
        days=model.month==month;
        local=cuts(:,days);
        windows=reshape(repmat(days',3,1),[],1);
        average=average+.5*(mean(local,2)+max(local,[],2))+3*mean(max(gap(:,windows)-.05,0),2);
    end
    values(rows)=average/12+.5*different*model.border;
end
end

function values=matrix_file(path,width)
handle=fopen(path,'r');
assert(handle>=0);
values=fscanf(handle,'%f',[width,Inf])';
fclose(handle);
end
