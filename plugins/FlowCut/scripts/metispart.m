function [p1,p2]=metispart(A,xy,seed)
% Binary split. Matches the non-plotting metispart(A) usage in dgleich/metismex.
% Ignore diagonal and edge magnitudes. Return vertex indices starting at 1.
if nargin>=2 && ~isempty(xy), error('Plotting is not supported. Pass [] as xy.'); end
if nargin<3, seed=-1; end
map=flowcut_mex('PartGraphRecursive',A,2,struct('seed',seed));
p1=find(map==0); p2=find(map~=0);
end
