function test_manhattan()
% Needs python -m extensions.seeds. Check the same files as Table 4.
addpath('extensions');
refine_flowcut();
trace=read_rows('tmp/flowcut_trace.txt',67);
audit=read_rows('tmp/flowcut_neighborhood.txt',5);
baseline=read_rows('extensions/data/baltamatica_trace.txt',67);
counts=read_rows('extensions/data/baltamatica_neighborhood.txt',5);
assert(isequal(size(trace),size(baseline)) && isequal(size(audit),size(counts)));
assert(isequal(trace(:,[1 2 4:end]),baseline(:,[1 2 4:end])));
assert(isequal(audit(:,1:4),counts(:,1:4)));
assert(max(abs(trace(:,3)-baseline(:,3)))<1e-11);
assert(max(abs(audit(:,5)-counts(:,5)))<1e-11);
disp('FLOWCUT_MANHATTAN_OK');
end

function rows=read_rows(path,width)
fid=fopen(path,'r'); assert(fid>=0);
rows=fscanf(fid,'%f',[width,Inf])'; fclose(fid);
end
