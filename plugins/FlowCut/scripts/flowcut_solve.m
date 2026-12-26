function [g,J,trace,idx]=flowcut_solve(seeds,model,radius)
% Select from a PRE-FILTERED archive and refine the winning map.
% Model fields: adj, mass, sizes, bounds, flow, loads, month, border, params.
if nargin<3, radius=2; end
k=max(seeds(1,:));
scores=flowcut_catalog(seeds,model.flow,model.loads,model.month,model.border,model.params,k);
[~,idx]=min(scores);
[g,J,trace]=flowcut_district(seeds(idx,:),model,radius);
end
