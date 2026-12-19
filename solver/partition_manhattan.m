function partition_manhattan(task)
if nargin==0, task='all'; end
assert(strcmp(task,'all') || strcmp(task,'main') || strcmp(task,'rolling') || strcmp(task,'scale') || strcmp(task,'small'));
assert(exist('data/days.txt','file')>0);
if ~exist('results/solver','dir'), mkdir('results/solver'); end
tic;
adj=read_table('adj',64);
centers=read_table('centers',2);
calendar=read_table('days',4);
loadrows=read_table('loads',64);
flows=read_table('flows',64);
ids=1:64;
train=1:123;
if strcmp(task,'main') || strcmp(task,'all')
    model=build(adj,centers,calendar,loadrows,flows,ids,train,4);
    run_main(model,'');
end
if strcmp(task,'rolling') || strcmp(task,'all')
    last=[153 184 215];
    first=[32 63 93];
    for index=1:3
        model=build(adj,centers,calendar,loadrows,flows,ids,first(index):last(index),4);
        run_main(model,['roll' num2str(index) '_']);
    end
end
if strcmp(task,'scale') || strcmp(task,'all')
    for trial=1:6
        days=[7 14 30 60 123 123];
        classes=[4 4 4 4 3 5];
        model=build(adj,centers,calendar,loadrows,flows,ids,124-days(trial):123,classes(trial));
        pool=propose(model);
        fprintf('scale %d candidates %d\n',trial,size(pool,1));
        values=metrics(pool,model);
        record=fit(pool,values,model,[1 .5 .5 3 4 .2/model.classes inf]);
        write_table(['scale' num2str(trial)],record);
    end
end
if strcmp(task,'small') || strcmp(task,'all')
    cases=read_table('cases',17);
    for trial=1:size(cases,1)
        count=cases(trial,2);
        ids=cases(trial,4:3+count);
        model=build(adj,centers,calendar,loadrows,flows,ids,train,4);
        pool=propose(model);
        assert(~isempty(pool));
        values=metrics(pool,model);
        exact=read_table(['covers' num2str(trial)],count);
        scores=metrics(exact,model);
        report=[];
        for gamma=[0 3 10]
            rule=[gamma .5 .5 gamma 4 .05 inf];
            record=fit(pool,values,model,rule);
            [better,explored]=refine(record,model,rule);
            [multi,others]=restart(pool,values,model,rule,better);
            [optimum,index]=min(objective(scores,rule));
            assert(record(11)>=optimum-1e-10);
            report=[report;record optimum exact(index,:) better(9:11) better(end-count+1:end) multi(11) multi(end-count+1:end)];
        end
        write_table(['small' num2str(trial)],report);
        fprintf('case %d candidates %d exact %d\n',trial,size(pool,1),size(exact,1));
    end
end
toc;
disp('SOLVE_OK');
end

function model=build(adj,centers,calendar,loadrows,flows,ids,train,classes)
model.count=numel(ids);
model.paired=false;
model.classes=classes;
model.adj=adj(ids,ids);
model.centers=centers(ids,:);
model.minimum=5;
model.maximum=36;
if model.count<64
    model.minimum=2;
    model.maximum=7;
end
model.weekend=calendar(train,2)>0;
[left,right]=find(tril(ones(model.count),-1));
model.left=left;
model.right=right;
indices=left+(right-1)*model.count;
model.border=model.adj(indices)/(sum(model.adj(:))/2);
model.daily=zeros(numel(indices),numel(train));
for day=1:numel(train)
    block=flows((train(day)-1)*192+ids,ids);
    block=block+block';
    model.daily(:,day)=block(indices)/sum(block(indices));
end
model.flow=zeros(model.count);
model.flow(indices)=mean(model.daily,2);
model.flow=model.flow+model.flow';
orders=loadrows(8*train-7,ids);
model.mass=sum(orders,1)'/sum(orders(:));
for kind=1:2
    values=[loadrows(8*train-8+kind,ids);loadrows(8*train-6+kind,ids);loadrows(8*train-4+kind,ids)];
    model.loads{kind}=(values./sum(values,2))';
end
end

function pool=propose(model)
count=model.count;
angles=(0:11)*pi/12;
axes=model.centers*[cos(angles);sin(angles)];
geo=model.adj/(sum(model.adj(:))/2);
for factor=[0 .01 .03 .1 .3 1 3 10 inf]
    if isinf(factor), network=geo; else, network=model.flow+factor*geo; end
    scale=1./sqrt(sum(network,2));
    normalized=(scale*scale').*network;
    [vectors,values]=eig((normalized+normalized')/2);
    [~,order]=sort(-diag(values));
    axes(:,end+1)=vectors(:,order(2)).*scale;
end
pool=[];
for axis=1:size(axes,2)
    [~,order]=sort(axes(:,axis));
    prefix=[0;cumsum(model.mass(order))];
    paths=0;
    for layer=1:model.classes-1
        ends=1:count;
        tails=paths(:,end);
        widths=ends-tails;
        weights=prefix(ends+1)'-reshape(prefix(tails+1),[],1);
        left=model.classes-layer;
        eligible=widths>=model.minimum & widths<=model.maximum & weights>=.6/model.classes-1e-12 & weights<=1.4/model.classes+1e-12;
        eligible=eligible & ends<=count-left*model.minimum & ends>=count-left*model.maximum;
        eligible=eligible & 1-prefix(ends+1)'>=left*.6/model.classes-1e-12 & 1-prefix(ends+1)'<=left*1.4/model.classes+1e-12;
        [source,finish]=find(eligible);
        if isempty(source), paths=[]; break; end
        paths=[paths(source,:) finish(:)];
    end
    if isempty(paths), continue; end
    rank=zeros(1,count);
    rank(order)=1:count;
    groups=ones(size(paths,1),count);
    for column=2:model.classes
        groups=groups+(rank>paths(:,column));
    end
    for offset=1:512:size(groups,1)
        block=groups(offset:min(offset+511,size(groups,1)),:);
        valid=connected(block,model);
        if any(valid), pool=[pool;block(valid,:)]; end
    end
end
end

function valid=connected(groups,model)
valid=true(size(groups,1),1);
for region=1:model.classes
    member=groups==region;
    [~,start]=max(double(member),[],2);
    reached=false(size(member));
    reached((1:size(groups,1))'+(start-1)*size(groups,1))=true;
    for step=1:model.count
        next=reached | ((double(reached)*model.adj>0)&member);
        if isequal(next,reached), break; end
        reached=next;
    end
    valid=valid & all(reached==member,2);
end
end

function result=metrics(groups,model)
result=zeros(size(groups,1),9);
for offset=1:512:size(groups,1)
    rows=offset:min(offset+511,size(groups,1));
    block=groups(rows,:);
    cut=double(block(:,model.left)~=block(:,model.right));
    ratio=cut*model.daily;
    result(rows,1:3)=[mean(ratio,2) max(ratio,[],2) cut*model.border];
    total=zeros(numel(rows),size(model.loads{2},2));
    for kind=1:2
        worst=zeros(size(total));
        for region=1:model.classes
            worst=max(worst,abs(double(block==region)*model.loads{kind}-1/model.classes));
        end
        if kind==1
            result(rows,4)=mean(max(worst-.2/model.classes,0),2);
        else
            tolerances=[.02 .03 .2/model.classes .075 .10];
            for index=1:5
                result(rows,4+index)=mean(max(worst-tolerances(index),0),2);
            end
        end
    end
end
end

function cost=objective(values,rule)
cost=(1-rule(2))*values(:,1)+rule(2)*values(:,2)+rule(3)*values(:,3)+rule(4)*values(:,rule(5)+3);
cost(values(:,rule(5)+3)>rule(7)+1e-12)=inf;
end

function options=neighbors(group,model)
options=[];
for region=1:model.classes
    nodes=find((group~=region)&((double(group==region)*model.adj)>0));
    if isempty(nodes), continue; end
    batch=repmat(group,numel(nodes),1);
    batch((1:numel(nodes))+(reshape(nodes,1,[])-1)*numel(nodes))=region;
    options=[options;batch];
end
if isempty(options), return; end
if model.paired
    changes=options-group;
    [first,second]=find(tril(ones(size(changes,1)),-1));
    compatible=sum(abs(changes(first,:).*changes(second,:)),2)==0;
    options=[options;group+changes(first(compatible),:)+changes(second(compatible),:)];
end
valid=true(size(options,1),1);
for region=1:model.classes
    member=double(options==region);
    volume=member*model.mass;
    sizes=sum(member,2);
    valid=valid & volume>=.6/model.classes-1e-12 & volume<=1.4/model.classes+1e-12 & sizes>=model.minimum & sizes<=model.maximum;
end
options=options(valid,:);
if ~isempty(options), options=options(connected(options,model),:); end
end

function [record,visited]=fit(pool,values,model,rule)
[start,index]=min(objective(values,rule));
if ~isfinite(start), record=[]; visited=[]; return; end
group=pool(index,:);
initial=group;
best=start;
visited=group;
steps=0;
for step=1:100
    options=neighbors(group,model);
    if isempty(options), break; end
    visited=[visited;options];
    [next,choice]=min(objective(metrics(options,model),rule));
    if next>=best-1e-11, break; end
    steps=steps+1;
    best=next;
    group=options(choice,:);
end
record=[rule size(pool,1) steps start best initial group];
end

function [better,visited]=refine(record,model,rule)
model.paired=true;
group=record(end-model.count+1:end);
[better,visited]=fit(group,metrics(group,model),model,rule);
end

function [best,visited]=restart(pool,values,model,rule,best)
[~,rank]=sort(objective(values,rule));
seen=[];
visited=[];
for index=1:numel(rank)
    row=rank(index);
    group=pool(row,:);
    code=double(group(model.left)~=group(model.right));
    if ~isempty(seen) && any(all(seen==code,2)), continue; end
    seen=[seen;code];
    if index==1, continue; end
    [record,path]=fit(group,values(row,:),model,rule);
    [option,others]=refine(record,model,rule);
    visited=[visited;path;others];
    if option(11)<best(11), best=option; end
    if size(seen,1)==5, break; end
end
end

function part=submodel(model,keep)
part=model;
part.daily=model.daily(:,keep);
for kind=1:2
    part.loads{kind}=model.loads{kind}(:,[keep;keep;keep]);
end
end

function run_main(model,prefix)
pool=propose(model);
fprintf('main connected pool %d\n',size(pool,1));
values=metrics(pool,model);
settings=[1 .5 .5 3 1 .05 inf;2 .5 .5 3 4 .05 inf;3 .5 0 0 4 .05 inf];
for gamma=[0 .1 .25 .5 1 2 3 5 10 20 50]
    settings=[settings;10+size(settings,1) 0 0 gamma 4 .05 inf];
end
for index=[2 3 5 6]
    levels=[0 .02 .03 .05 .075 .1];
    settings=[settings;30+index .5 .5 3 index levels(index) inf];
end
for factor=[0 .1 1 2]
    settings=[settings;40+size(settings,1) .5 factor 3 4 .05 inf];
end
for risk=[0 .25 .75 1]
    settings=[settings;50+size(settings,1) risk .5 3 4 .05 inf];
end
archive=pool;
output=[];
for index=1:size(settings,1)
    [record,visited]=fit(pool,values,model,settings(index,:));
    output=[output;record];
    archive=[archive;visited];
end
if isempty(prefix), write_table('static',output); end
fprintf('weighted fits %d\n',size(output,1));
paired=[];
for index=[1 2 3 4 8 10 12 14]
    [better,visited]=refine(output(index,:),model,settings(index,:));
    paired=[paired;better];
    archive=[archive;visited];
    if index<=2
        [multi,others]=restart(pool,values,model,settings(index,:),better);
        archive=[archive;others];
    end
end
if isempty(prefix), write_table('paired',paired); end
for category=1:2
    part=submodel(model,model.weekend==(category-1));
    scores=metrics(pool,part);
    for index=[2 15 20]
        [record,visited]=fit(pool,scores,part,settings(index,:));
        archive=[archive;visited];
        [better,visited]=refine(record,part,settings(index,:));
        archive=[archive;visited];
    end
end
fprintf('paired paths %d\n',size(archive,1));
archive=unique(archive,'rows');
targets=metrics(archive,model);
extra=[];
constrained=[];
for cap=[0 .001 .0025 .005 .0075 .01 .0125 .015 .02 .025 .03 .04 .05 .06 .08 .1]
    rule=[100+size(constrained,1) 0 0 0 4 .05 cap];
    [record,visited]=fit(archive,targets,model,rule);
    if ~isempty(record)
        constrained=[constrained;record];
        extra=[extra;visited];
    end
end
if isempty(prefix), write_table('epsilon',constrained); end
archive=unique([archive;extra],'rows');
targets=metrics(archive,model);
if isempty(prefix), write_table('archive',[targets archive]); end
shared=[];
for index=1:size(settings,1)
    [best,chosen]=min(objective(targets,settings(index,:)));
    shared=[shared;settings(index,:) chosen best archive(chosen,:)];
end
write_table([prefix 'shared'],shared);
if ~isempty(prefix), return; end
limits=[];
for cap=[0 .001 .0025 .005 .0075 .01 .0125 .015 .02 .025 .03 .04 .05 .06 .08 .1]
    rule=[0 0 0 0 4 .05 cap];
    [best,chosen]=min(objective(targets,rule));
    if ~isfinite(best), chosen=0; end
    limits=[limits;cap chosen best];
end
write_table('limits',limits);
fprintf('archive %d\n',size(archive,1));
dual_fit(archive,model);
end

function dual_fit(archive,model)
rule=[2 .5 .5 3 4 .05 inf];
weight=mean(double(~model.weekend));
for category=1:2
    part=submodel(model,model.weekend==(category-1));
    scores(:,category)=objective(metrics(archive,part),rule);
end
work=weight*scores(:,1);
rest=(1-weight)*scores(:,2);
bound=min(work+rest)+1e-11;
first=find(work+min(rest)<=bound);
second=find(rest+min(work)<=bound);
fprintf('pair matrix %d x %d\n',numel(first),numel(second));
shuffles=perms(1:4);
eta=[0 .005 .01 .025 .05 .1 .2 .4 .8 1.6 3.2 10];
limits=[0 1 2 3 4 5 6 8 12 16 24 64];
settings=[eta' 64*ones(numel(eta),1);zeros(numel(limits),1) limits'];
best=inf(size(settings,1),1);
pairs=zeros(size(settings,1),6+2*model.count);
for offset=1:128:numel(first)
    rows=first(offset:min(offset+127,numel(first)));
    morning=archive(rows,:);
    evening=archive(second,:);
    for source=1:4
        for target=1:4
            overlap{source,target}=double(morning==source)*double(evening==target)';
        end
    end
    matched=-ones(numel(rows),numel(second));
    mapping=ones(size(matched));
    for perm=1:24
        agreement=zeros(size(matched));
        for label=1:4
            agreement=agreement+overlap{shuffles(perm,label),label};
        end
        mapping(agreement>matched)=perm;
        matched=max(matched,agreement);
    end
    changed=model.count-matched;
    basic=reshape(work(rows),[],1)+reshape(rest(second),1,[]);
    for index=1:size(settings,1)
        total=basic+settings(index,1)*changed/model.count;
        total(changed>settings(index,2))=inf;
        [value,chosen]=min(total(:));
        if value<best(index)
            best(index)=value;
            [weekday,weekend]=ind2sub(size(total),chosen);
            aligned=shuffles(mapping(chosen),evening(weekend,:));
            pairs(index,:)=[settings(index,:) changed(chosen) basic(chosen) value weight morning(weekday,:) aligned];
        end
    end
end
assert(all(isfinite(best)));
write_table('dual',pairs);
end

function write_table(name,values)
handle=fopen(['results/solver/' name '.bin'],'wb');
assert(handle>=0);
fwrite(handle,[size(values,1) size(values,2)],'double');
fwrite(handle,values','double');
fclose(handle);
end

function values=read_table(name,width)
handle=fopen(['data/' name '.txt'],'r');
assert(handle>=0);
values=fscanf(handle,'%f',[width,Inf])';
fclose(handle);
end
