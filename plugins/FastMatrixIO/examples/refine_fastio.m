function [trace,audit]=refine_fastio()
% Run from the taxi repository after loading FlowCut and FastMatrixIO.
% Same solver and outputs as refine_flowcut, with separate temporary files.
prefix='tmp/fastio_';
model.adj=fastreadmatrix('data/adj.txt',64);
mass=fastreadmatrix('tmp/mass.txt',64)';
model.mass=mass/sum(mass);
duration=fastreadmatrix('tmp/duration.txt',64);
model.loads=(duration./sum(duration,2))';
flows=fastreadmatrix('tmp/flows.txt',2016);
model.flow=(flows./sum(flows,2))';
model.month=fastreadmatrix('tmp/months.txt',1);
idx=find(tril(ones(64),-1));
model.border=model.adj(idx)/138;
model.params=[0.5 0.5 3 0.05];
model.sizes=[5 36];
model.bounds=[0.15 0.35];
initial=fastreadmatrix('tmp/seeds.txt',64);
scores=flowcut_catalog(initial,model.flow,model.loads,model.month,model.border,model.params,4);
[~,index]=min(scores);
[~,~,trace,audit]=flowcut_district(initial(index,:),model,2);
write_matrix([prefix 'trace.txt'],trace);
write_matrix([prefix 'neighborhood.txt'],audit);
fprintf('FlowCut: %d iterations, J %.12f\n',size(trace,1),trace(end,3));
disp('REFINE_FASTIO_OK');
end

function write_matrix(path,rows)
handle=fopen(path,'w'); assert(handle>=0);
for i=1:size(rows,1)
    fprintf(handle,'%.16g ',rows(i,:)); fprintf(handle,'\n');
end
fclose(handle);
end
