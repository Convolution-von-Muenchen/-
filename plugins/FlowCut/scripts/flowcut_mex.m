function [map,edgecut]=flowcut_mex(command,A,k,options)
% Subset of dgleich/metismex for graph partitioning. Only the seed option
% is accepted. Return zero-based row labels and the unweighted edge cut.
seed=-1;
if nargin>=4 && ~isempty(options)
    if ~isstruct(options) || numel(options)~=1
        error('Use an options struct with a seed field.');
    end
    fields=fieldnames(options);
    if numel(fields)>1 || (numel(fields)==1 && ~isfield(options,'seed'))
        error('This metismex subset supports only the seed option.');
    end
    if isfield(options,'seed'), seed=options.seed; end
end
if strcmpi(command,'PartGraphKway')
    method=0;
elseif strcmpi(command,'PartGraphRecursive')
    method=1;
else
    error('Supported commands are PartGraphKway and PartGraphRecursive.');
end
[g,edgecut]=flowcut_metis(A,k,seed,method,0);
map=g'-1;
end
