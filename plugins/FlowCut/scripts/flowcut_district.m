function [current,cost,path,audit]=flowcut_district(start,model,radius)
% Each path row contains [step, feasible count, J, labels...].
% Optional audit rows contain [step, distance, feasible, improving, best J].
% See extensions/refine_flowcut.m for the input fields.
if nargin<3, radius=2; end
current=reshape(start,1,[]);
path=zeros(100,3+numel(start));
audit=[];
for step=1:100
    choices=flowcut_neighbors(current,model.adj,model.mass,model.sizes,model.bounds,radius,1);
    scores=flowcut_local(current,[current;choices],model.flow,model.loads,model.month,model.border,model.params);
    cost=scores(1);
    path(step,:)=[step size(choices,1) cost current];
    candidates=scores(2:end);
    if nargout>=4
        distance=sum(bsxfun(@ne,choices,current),2);
        for r=1:radius
            values=candidates(distance==r);
            lowest=inf;
            if ~isempty(values), lowest=min(values); end
            audit=[audit;step r numel(values) sum(values<cost-1e-11) lowest];
        end
    end
    if isempty(choices), path=path(1:step,:); return; end
    [value,index]=min(candidates);
    if value>=cost-1e-11, path=path(1:step,:); return; end
    current=choices(index,:);
end
error('flowcut_district did not converge in 100 iterations.');
end
