function [trace,audit]=refine_flowcut(use_standard_names)
% Run from the repository root after python -m extensions.seeds.
% Default output is separate. Pass true to produce the two files consumed
% by python -m extensions.followup --check-baltamatica instead.
if nargin<1, use_standard_names=false; end
prefix='tmp/flowcut_';
if use_standard_names, prefix='tmp/bt_'; end
model.adj=matrix_file('data/adj.txt',64);
mass=matrix_file('tmp/mass.txt',64)';
model.mass=mass/sum(mass);
duration=matrix_file('tmp/duration.txt',64);
model.loads=(duration./sum(duration,2))';
flows=matrix_file('tmp/flows.txt',2016);
model.flow=(flows./sum(flows,2))';
model.month=matrix_file('tmp/months.txt',1);
idx=find(tril(ones(64),-1));
model.border=model.adj(idx)/138;
model.params=[0.5 0.5 3 0.05];
model.sizes=[5 36];
model.bounds=[0.15 0.35];
initial=matrix_file('tmp/seeds.txt',64);
scores=flowcut_catalog(initial,model.flow,model.loads,model.month,model.border,model.params,4);
[~,index]=min(scores);
[~,~,trace,audit]=flowcut_district(initial(index,:),model,2);
write_matrix([prefix 'trace.txt'],trace);
write_matrix([prefix 'neighborhood.txt'],audit);
fprintf('FlowCut: %d iterations, J %.12f\n',size(trace,1),trace(end,3));
disp('REFINE_FLOWCUT_OK');
end

function values=matrix_file(path,width)
handle=fopen(path,'r'); assert(handle>=0);
values=fscanf(handle,'%f',[width,Inf])';
fclose(handle);
end

function write_matrix(path,rows)
handle=fopen(path,'w'); assert(handle>=0);
for i=1:size(rows,1)
    fprintf(handle,'%.16g ',rows(i,:)); fprintf(handle,'\n');
end
fclose(handle);
end
