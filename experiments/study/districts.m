function districts(startday,days,output)
tic;
if nargin==0, startday=1; days=31; output='districts'; end
count=64;
adj=read_matrix('adj',count);
centers=read_matrix('centers',2);
pickup=read_matrix('pickup',count);
od=read_matrix('od',count);
[left,right]=find(tril(ones(count),-1));
rush=read_matrix('rush',count);
period=startday:(startday+days-1);
flow=zeros(count,count);
daily=zeros(numel(left),days);
for day=1:days
    block=od((period(day)-1)*count+(1:count),:);
    block=block+block';
    block=block-diag(diag(block));
    block=block/(sum(block(:))/2);
    flow=flow+block/days;
    daily(:,day)=block(left+(right-1)*count);
end
demand=pickup(period,:);
mass=sum(demand,1)/sum(demand(:));
params=struct('left',left,'right',right,'daily',daily,'mass',mass,'adj',adj, ...
    'loads',(demand./sum(demand,2))','border',adj(left+(right-1)*count)/(sum(adj(:))/2));
[aa,bb,cc]=ndgrid(5:49,10:54,15:59);
valid=(bb-aa>=5 & cc-bb>=5 & max(max(aa,64-cc),max(bb-aa,cc-bb))<=36);
cuts=[aa(valid) bb(valid) cc(valid)];
angles=(0:11)*pi/12;
scores=centers*[cos(angles);sin(angles)];
for factor=[0 .01 .03 .1 .3 1 3 10 inf]
    geo=adj/(sum(adj(:))/2);
    if isinf(factor), combined=geo; else, combined=flow+factor*geo; end
    scale=1./sqrt(sum(combined,2));
    normalized=(scale*scale').*combined;
    [vectors,values]=eig((normalized+normalized')/2);
    [~,order]=sort(-diag(values));
    scores(:,end+1)=vectors(:,order(2)).*scale;
end
candidates=[];
for axis=1:size(scores,2)
    [~,order]=sort(scores(:,axis));
    rank=zeros(1,count);
    rank(order)=1:count;
    accumulated=cumsum(mass(order));
    volume=reshape(accumulated(cuts),size(cuts));
    shares=[volume(:,1) diff(volume,1,2) 1-volume(:,3)];
    eligible=cuts(all(shares>=.15 & shares<=.35,2),:);
    if isempty(eligible), continue; end
    groups=1+(rank>eligible(:,1))+(rank>eligible(:,2))+(rank>eligible(:,3));
    candidates=[candidates;axis*ones(size(groups,1),1) groups];
end
fprintf('candidates %d\n',size(candidates,1));
metrics=zeros(size(candidates,1),5);
for start=1:500:size(candidates,1)
    rows=start:min(start+499,size(candidates,1));
    batch=candidates(rows,2:end);
    metrics(rows,:)=[evaluate(batch,params) contiguous(batch,adj)];
end
fprintf('connected %d\n',sum(metrics(:,5)));
counts=zeros(size(scores,2),3);
for axis=1:size(scores,2)
    included=candidates(:,1)==axis;
    counts(axis,:)=[axis sum(included) sum(metrics(included,5))];
end
put_matrix([output '_counts'],counts);
settings=[0 0 0 0 .15;1 0 0 1 .15;2 0 0 1 .15;3 0 0 0 .15;4 0 0 1 .15; ...
    5 .1 0 1 .15;6 .1 1 1 .15;7 .1 3 1 .15;8 .1 10 1 .15;9 .1 3 1 .20; ...
    10 .1 3 1 .22;11 0 3 1 .15;12 .5 3 1 .15;13 .1 3 0 .15; ...
    14 .5 3 1 .15;15 .5 3 1 .15;16 .5 3 1 .15;17 .5 3 1 .15;18 .5 3 1 .15];
if startday>1, settings=settings(ismember(settings(:,1),[4 12 14 15 16 17 18]),:); end
extra=[demand;rush(2*period-1,:);rush(2*period,:)];
peak=params;
peak.loads=(extra./sum(extra,2))';
peakloss=zeros(size(metrics,1),1);
for start=1:500:size(candidates,1)
    rows=start:min(start+499,size(candidates,1));
    peakloss(rows)=violation(candidates(rows,2:end),peak.loads);
end
result=[];
for row=1:size(settings,1)
    rule=settings(row,:);
    model=params;
    target=metrics(:,1:3);
    if rule(1)==17, model=peak; target(:,3)=peakloss; end
    eligible=metrics(:,4)>=rule(5)-1e-12;
    if rule(4), eligible=eligible & metrics(:,5)>0; end
    if rule(1)==0, eligible=eligible & candidates(:,1)==13; end
    if rule(1)==1, eligible=eligible & candidates(:,1)<=12; end
    if rule(1)==2, eligible=eligible & candidates(:,1)==21; end
    if rule(1)==14, eligible=eligible & candidates(:,1)<=12; end
    if rule(1)==15, eligible=eligible & candidates(:,1)==13; end
    if rule(1)==16, eligible=eligible & candidates(:,1)==21; end
    if rule(1)==18, eligible=eligible & (candidates(:,1)<=12 | candidates(:,1)==21); end
    if ~any(eligible), fprintf('infeasible sweep %d\n',rule(1)); continue; end
    weights=[1;rule(2);rule(3)];
    if rule(1)==1 || rule(1)==2, weights=[0;1;0]; end
    if rule(1)==18, weights(1)=0; end
    cost=target*weights;
    cost(~eligible)=inf;
    [~,index]=min(cost);
    group=candidates(index,2:end);
    logrow=[rule candidates(index,1) 0 target(index,:) metrics(index,4) group];
    result=[result;logrow];
    if rule(1)>=3
        [group,steps]=improve(group,model,rule,weights);
        result=[result;rule candidates(index,1) steps evaluate(group,model) group];
    end
    fprintf('district %d done\n',rule(1));
end
put_matrix(output,result);
disp('DISTRICTS_OK');
toc;
end

function out=evaluate(groups,params)
cuts=double(groups(:,params.left)~=groups(:,params.right));
ratios=cuts*params.daily;
score=.5*mean(ratios,2)+.5*max(ratios,[],2);
margin=ones(size(groups,1),1);
for region=1:4
    member=double(groups==region);
    margin=min(margin,.25-abs(member*params.mass'-.25));
end
out=[score cuts*params.border violation(groups,params.loads) margin];
end

function loss=violation(groups,loads)
penalty=zeros(size(groups,1),size(loads,2));
for region=1:4
    penalty=max(penalty,abs(double(groups==region)*loads-.25)-.05);
end
loss=mean(penalty,2);
end

function answer=contiguous(groups,adj)
answer=true(size(groups,1),1);
for region=1:4
    member=(groups==region);
    [~,roots]=max(double(member),[],2);
    reached=false(size(member));
    reached((1:size(groups,1))'+(roots-1)*size(groups,1))=true;
    for step=1:64
        next=reached | ((double(reached)*adj>0) & member);
        if isequal(next,reached), break; end
        reached=next;
    end
    answer=answer & all(reached==member,2);
end
end

function [group,steps]=improve(group,params,rule,weights)
steps=0;
current=evaluate(group,params);
cost=current(1:3)*weights;
nodes=1:64;
for iteration=1:80
    options=[];
    for region=1:4
        mask=(group~=region);
        if rule(4), mask=mask & double(group==region)*params.adj>0; end
        changed=nodes(mask);
        if isempty(changed), continue; end
        pool=repmat(group,numel(changed),1);
        pool((1:numel(changed))+(changed-1)*numel(changed))=region;
        options=[options;pool];
    end
    valid=true(size(options,1),1);
    for region=1:4
        volume=double(options==region)*params.mass';
        sizegroup=sum(options==region,2);
        valid=valid & abs(volume-.25)<=.25-rule(5)+1e-12 & sizegroup>=5 & sizegroup<=36;
    end
    options=options(valid,:);
    if isempty(options), break; end
    scores=evaluate(options,params);
    costs=scores(:,1:3)*weights;
    if rule(4), costs(~contiguous(options,params.adj))=inf; end
    [best,chosen]=min(costs);
    if best>=cost-1e-11, break; end
    group=options(chosen,:);
    cost=best;
    steps=iteration;
end
end
