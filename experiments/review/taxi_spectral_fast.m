function [ids,raw,balanced] = taxi_spectral_fast(folder)
if nargin<1, folder='../taxi/city'; end
handle=fopen(fullfile(folder,'edges.csv'),'r');
if handle<0, error('Cannot open edges.csv'); end
header=fgetl(handle);
edges=fscanf(handle,'%f,%f,%f,%f',[4,Inf])';
fclose(handle);
edges=edges(edges(:,1)<=21,:);
ids=unique([edges(:,2);edges(:,3)]);
count=numel(ids);
[~,source]=ismember(edges(:,2),ids);
[~,target]=ismember(edges(:,3),ids);
average=zeros(count);
mass=zeros(count,1);
for day=1:21
    selected=edges(:,1)==day;
    flow=full(sparse(source(selected),target(selected),edges(selected,4),count,count));
    flow=flow+flow';
    average=average+flow/(sum(flow(:))/2)/21;
    mass=mass+sum(flow,2);
end
mass=mass/sum(mass);
parts={(1:count)'};
for level=1:2
    halves={};
    for group=1:numel(parts)
        nodes=parts{group};
        block=average(nodes,nodes);
        degree=sum(block,2);
        scale=zeros(size(degree));
        scale(degree>0)=1./sqrt(degree(degree>0));
        laplacian=diag(double(degree>0))-(scale*scale').*block;
        [vectors,values]=eig((laplacian+laplacian')/2);
        [~,order]=sort(diag(values));
        coordinate=vectors(:,order(2)).*scale;
        [~,pivot]=max(abs(coordinate));
        if coordinate(pivot)<0, coordinate=-coordinate; end
        [~,order]=sort(coordinate);
        nodes=nodes(order);
        middle=floor(numel(nodes)/2);
        halves{end+1}=nodes(1:middle);
        halves{end+1}=nodes(middle+1:end);
    end
    parts=halves;
end
raw=zeros(count,1);
for group=1:4, raw(parts{group})=group; end
balanced=raw;
violation=@(share) max(.15-share,0)+max(share-.35,0);
[right,left]=find(tril(ones(count),-1));
delta=mass(right)-mass(left);
while true
    volume=zeros(4,1);
    for group=1:4, volume(group)=sum(mass(balanced==group)); end
    if sum(violation(volume))<1e-12, break; end
    first=balanced(left);
    second=balanced(right);
    change=violation(volume(first)+delta)+violation(volume(second)-delta) ...
        -violation(volume(first))-violation(volume(second));
    change(first==second)=inf;
    [best,index]=min(change);
    assert(best < -1e-12);
    pair=[left(index) right(index)];
    balanced(pair)=balanced(pair([2 1]));
end
end
