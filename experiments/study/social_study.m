function social_study()
tic;
contact=read_matrix('school',329);
friends=read_matrix('friends',329);
first=contact(1:329,:);
hours=zeros(329);
later=zeros(329);
for day=1:5
    block=contact((day-1)*329+(1:329),:);
    if day<=3, hours=hours+block; else, later=later+block; end
end
mail=read_matrix('email',1005);
graphs={double(first>0),first,double(hours>0),hours,log(1+hours),friends+friends',later, ...
    double((mail+mail')>0),mail+mail',double((mail.*mail')>0)};
for which=1:numel(graphs)
    graph=graphs{which};
    active=sum(graph,2)>0;
    block=graph(active,active);
    groups=9;
    if which>=8, groups=42; end
    output=zeros(size(graph,1),6);
    for regular=0:1
        degree=sum(block,2);
        scale=1./sqrt(degree+regular*mean(degree));
        [vectors,values]=eig((scale*scale').*block);
        [~,order]=sort(-diag(values));
        points=vectors(:,order(1:groups));
        points=points./max(sqrt(sum(points.^2,2)),1e-12);
        for trial=1:3
            output(active,regular*3+trial)=partition_points(points,groups,trial);
        end
    end
    put_matrix(['social_' num2str(which)],output);
    fprintf('social graph %d finished\n',which);
end
vote=read_matrix('ballot',600);
number=sum(abs(vote),2);
indicator=abs(vote);
centered=vote-indicator.*(sum(vote,2)./number);
labels=zeros(600,5);
for mode=1:4
    if mode<=2, network=indicator'*indicator;
    elseif mode==3, network=vote'*vote;
    else, network=centered'*centered; end
    network=network-diag(diag(network));
    degree=sum(abs(network),2);
    scale=1./sqrt(max(degree,1e-12));
    [vectors,values]=eig((scale*scale').*network);
    [~,order]=sort(-diag(values));
    if mode==1, index=2; elseif mode==2, index=600; else, index=1; end
    coordinate=vectors(:,order(index)).*scale;
    [~,ranking]=sort(coordinate);
    labels(ranking(1:300),mode)=1;
end
[~,ranking]=sort(sum(vote,1)./sum(abs(vote),1));
labels(ranking(1:300),5)=1;
put_matrix('wiki_groups',labels);
disp('SOCIAL_OK');
toc;
end

function labels=partition_points(points,groups,trial)
count=size(points,1);
square=sum(points.^2,2);
current=1+floor(count*(trial-1)/3);
centers=zeros(groups,groups);
nearest=inf(count,1);
for slot=1:groups
    centers(slot,:)=points(current,:);
    nearest=min(nearest,sum((points-points(current,:)).^2,2));
    [~,current]=max(nearest);
end
labels=zeros(count,1);
for step=1:60
    distances=square+sum(centers.^2,2)'-2*points*centers';
    [loss,next]=min(distances,[],2);
    if isequal(labels,next), break; end
    labels=next;
    assign=full(sparse((1:count)',labels,ones(count,1),count,groups));
    sizes=sum(assign,1)';
    centers=(assign'*points)./max(sizes,1);
    for empty=find(sizes==0)'
        [~,worst]=max(loss);
        centers(empty,:)=points(worst,:);
        loss(worst)=-inf;
    end
end
end
